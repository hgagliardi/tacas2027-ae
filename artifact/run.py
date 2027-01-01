#!/usr/bin/env python3
"""Run a grid of GR(1) synthesis experiments (cases x configurations x repetitions)
with MTSA (LTSABatch) and collect the METRIC_* lines that MTSA prints.

A *configuration* is an engine (monolithic explicit, monolithic symbolic or
compositional) plus, for the compositional engine, a set of acceleration
techniques (reachable, winning, soe). Configurations are either named in
configs/base.toml ([configs.<name>]) or built on the fly from their name:

    comp                       compositional, no technique enabled
    comp+reachable+winning     compositional with two techniques
    comp+r+w+s                 same with one-letter aliases (r, w, s)

Usage: always through ./artifact.sh (see artifact.py), which maps

    ./artifact.sh smoke|subset|full [options]  ->  run.py --config configs/<level>.toml [options]
    ./artifact.sh resume results/<run>         ->  run.py --resume results/<run>
    ./artifact.sh check                        ->  run.py --config configs/smoke.toml --check

For example:

    ./artifact.sh full --configs mono-symbolic comp+r+w+s --cases 'cases/AT/*.lts' --timeout 300

Each run creates <out-root>/<name>_<date>_<time>/ with
    settings.json     effective configuration (used by --resume)
    config.toml       copy of the level configuration
    VERSION           version of the MTSA jar
    env.txt           machine, CPU, memory, Java, Docker image
    results.jsonl     one line per execution, appended as executions finish
    results.csv       same, as CSV (columns = fixed columns + every METRIC_*)
    logs/<id>.log     command + full stdout/stderr of each execution
    cases/<engine>/<case>  copy of a case with the engine's keyword (if it changes)

Standard library only (Python >= 3.11).
"""

import argparse
import csv
import glob
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import tomllib
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
METRIC_RE = re.compile(r"^METRIC_([A-Za-z0-9_]+):\s*(.*)$")
MEMOUT_RE = re.compile(r"OutOfMemoryError|Cannot allocate memory|GC overhead limit")
FIXED_COLUMNS = ["run_id", "case", "config", "rep", "status", "exit_code", "wall_time_s",
                 "time_s", "result", "started_at"]
# Statuses that --resume does not run again ("error" is retried).
DONE_STATUSES = {"ok", "timeout", "memout", "skipped"}
# Statuses that make larger instances of the same family skippable.
DOMINATING_STATUSES = {"timeout", "memout"}
TECHNIQUE_ALIASES = {"r": "reachable", "w": "winning", "s": "soe"}
# Instances of scalable families: AT-3-5, DP-10, ...
DASH_PARAMS_RE = re.compile(r"^(.*?)((?:-\d+)+)$")


# ----------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------

def load_toml(path):
    """A TOML file, merged over the file named by its `include` key (recursively)."""
    path = Path(path)
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    inc = cfg.pop("include", None)
    if inc is None:
        return cfg
    base = load_toml(path.parent / inc)
    return deep_merge(base, cfg)


def deep_merge(base, over):
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_settings(config_path, overrides=None):
    """Level config (+ included base) + command-line overrides -> settings dict."""
    overrides = overrides or {}
    cfg = load_toml(config_path)
    mtsa, run = cfg["mtsa"], cfg["run"]
    settings = {
        "level": run.get("level", Path(config_path).stem),
        "classpath": mtsa["classpath"],
        "java": os.environ.get("ARTIFACT_JAVA", mtsa.get("java", "java")),
        "java_opts": list(mtsa.get("java_opts", [])),
        "main_class": mtsa.get("main_class", "ltsa.ui.LTSABatch"),
        "args": list(mtsa.get("args", ["-i", "{case}", "-c", "{controller}"])),
        "case_keyword": mtsa["case_keyword"],
        "controller": mtsa.get("controller", "DirectedController"),
        "result_metric": mtsa.get("result_metric", ""),
        "time_metric": mtsa.get("time_metric", ""),
        "engines": cfg.get("engines", {}),
        "techniques": cfg.get("techniques", {}),
        "config_defs": cfg.get("configs", {}),
        "results": cfg.get("results", {}),
        "cases": run["cases"],
        "configs": run["configs"],
        "repetitions": run.get("repetitions", 1),
        "timeout_s": run.get("timeout_s", 900),
        "skip_dominated": run.get("skip_dominated", False),
        # Globs of the cases `--check` runs (legacy: a single `check_case`).
        "check_cases": list(run.get("check_cases")
                            or ([run["check_case"]] if run.get("check_case") else [])),
    }
    if os.environ.get("ARTIFACT_XMX"):
        settings["java_opts"] = [o for o in settings["java_opts"] if not o.startswith("-Xmx")]
        settings["java_opts"].insert(0, f"-Xmx{os.environ['ARTIFACT_XMX']}")
    for key in ("cases", "configs", "repetitions", "timeout_s", "skip_dominated"):
        if overrides.get(key) is not None:
            settings[key] = overrides[key]
    for name in settings["configs"]:
        config_def(settings, name)  # validates
    return settings


def config_def(settings, name):
    """Resolve a configuration name to {engine, techniques, label, java_opts, keyword}."""
    defs = settings["config_defs"]
    if name in defs:
        d = defs[name]
        engine = d.get("engine", "compositional")
        techniques = list(d.get("techniques", []))
        label = d.get("label", name)
    elif name == "comp" or name.startswith("comp+"):
        engine = "compositional"
        techniques = [TECHNIQUE_ALIASES.get(t, t) for t in name.split("+")[1:]]
        label = "Comp" + "".join(f"+{t}" for t in techniques)
    else:
        known = sorted(defs) + ["comp[+reachable][+winning][+soe]"]
        sys.exit(f"Unknown configuration '{name}'. Known: {known}")

    engines, techs = settings["engines"], settings["techniques"]
    if engine not in engines:
        sys.exit(f"Configuration '{name}': unknown engine '{engine}' (known: {sorted(engines)})")
    unknown = [t for t in techniques if t not in techs]
    if unknown:
        sys.exit(f"Configuration '{name}': unknown techniques {unknown} (known: {sorted(techs)})")
    if techniques and engine != "compositional":
        sys.exit(f"Configuration '{name}': techniques only apply to the compositional engine")

    e = engines[engine]
    opts = list(e.get("java_opts", []))
    if engine == "compositional":
        # Every technique is set explicitly on or off, so MTSA defaults never matter.
        for t, tdef in techs.items():
            opts += list(tdef.get("on" if t in techniques else "off", []))
    return {"engine": engine, "techniques": techniques, "label": label,
            "java_opts": opts, "keyword": e.get("keyword", settings["case_keyword"]),
            "args": list(e.get("args", []))}


def natural_key(s):
    """Natural order (AT-1-2 before AT-1-10): small instances of each family run first,
    which is what --skip-dominated relies on."""
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]


def expand_cases(patterns):
    cases = set()
    for pattern in patterns:
        for match in glob.glob(pattern, root_dir=ROOT, recursive=True):
            if Path(match).suffix in (".lts", ".fsp"):
                cases.add(Path(match).as_posix())
    return sorted(cases, key=natural_key)


def case_scale(case):
    """(family, params) of an instance of a scalable family, or None.
        cases/AT/AT-3-5.lts -> ('cases/AT/AT', 2), (3, 5)"""
    p = Path(case)
    m = DASH_PARAMS_RE.match(p.stem)
    if not m or not m.group(1):
        return None
    values = tuple(int(v) for v in m.group(2).split("-")[1:])
    return ((p.parent / m.group(1)).as_posix(), len(values)), values


def dominates(small, big):
    return all(a <= b for a, b in zip(small, big))


def run_id_for(case, config, rep):
    slug = Path(case).with_suffix("").as_posix()
    if slug.startswith("cases/"):
        slug = slug[len("cases/"):]
    safe_config = config.replace("+", "_")
    return f"{slug.replace('/', '__')}__{safe_config}__r{rep}"


# ----------------------------------------------------------------------
# Running MTSA
# ----------------------------------------------------------------------

def case_for_config(settings, case, cdef, out_dir, rid):
    """The case as is, or a copy in out_dir/cases/ with the engine's keyword."""
    if cdef["keyword"] == settings["case_keyword"]:
        return case
    kw_re = re.compile(r"\b" + re.escape(settings["case_keyword"]) + r"\b(?=\s*\|\|)")
    new_text, n = kw_re.subn(cdef["keyword"], (ROOT / case).read_text())
    if n == 0:
        raise ValueError(f"{case}: no '{settings['case_keyword']} ||' to replace with "
                         f"'{cdef['keyword']}'")
    # Same file name as the original (MTSA output and logs stay readable).
    copy = out_dir / "cases" / cdef["engine"] / case
    copy.parent.mkdir(parents=True, exist_ok=True)
    copy.write_text(new_text)
    return str(copy)


def mtsa_command(settings, case_path, cdef):
    args = [a.format(case=case_path, controller=settings["controller"])
            for a in settings["args"] + cdef["args"]]
    return [settings["java"], *settings["java_opts"], *cdef["java_opts"],
            "-cp", os.pathsep.join(settings["classpath"]), settings["main_class"], *args]


def parse_metrics(log_path):
    metrics = {}
    with open(log_path, errors="replace") as f:
        for line in f:
            m = METRIC_RE.match(line.strip())
            if m:
                metrics[m.group(1).lower()] = m.group(2)
    return metrics


def log_has_memout(log_path):
    with open(log_path, errors="replace") as f:
        return any(MEMOUT_RE.search(line) for line in f)


def run_one(settings, case, config, rep, out_dir):
    rid = run_id_for(case, config, rep)
    log_path = out_dir / "logs" / f"{rid}.log"
    cdef = config_def(settings, config)
    started_at = datetime.now().isoformat(timespec="seconds")
    base = {"run_id": rid, "case": case, "config": config, "rep": rep,
            "started_at": started_at}
    try:
        case_path = case_for_config(settings, case, cdef, out_dir, rid)
    except ValueError as e:
        log_path.write_text(f"{e}\n")
        return {**base, "status": "error", "exit_code": None, "wall_time_s": 0.0,
                "time_s": None, "result": None}
    cmd = mtsa_command(settings, case_path, cdef)

    t0 = time.monotonic()
    exit_code, timed_out = None, False
    with open(log_path, "w") as log:
        log.write("$ " + " ".join(cmd) + "\n\n")
        log.flush()
        try:
            proc = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                  timeout=settings["timeout_s"])
            exit_code = proc.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
    wall = round(time.monotonic() - t0, 3)

    metrics = parse_metrics(log_path)
    rm, tm = settings["result_metric"], settings["time_metric"]
    result = metrics.get(rm) if rm else None
    if timed_out:
        status = "timeout"
    elif log_has_memout(log_path):
        status = "memout"
    elif exit_code == 0 and (not rm or rm in metrics):
        status = "ok"
    else:
        status = "error"
    time_s = None
    if status == "ok":
        try:
            time_s = float(metrics[tm]) if tm and tm in metrics else wall
        except ValueError:
            time_s = wall
    return {**base, "status": status, "exit_code": exit_code, "wall_time_s": wall,
            "time_s": time_s, "result": result, **metrics}


# ----------------------------------------------------------------------
# Results files
# ----------------------------------------------------------------------

def read_results(out_dir):
    """Last row of each run_id (a retry overrides the previous error)."""
    rows = {}
    path = Path(out_dir) / "results.jsonl"
    if path.exists():
        with open(path) as f:
            for line in f:
                if line.strip():
                    row = json.loads(line)
                    rows[row["run_id"]] = row
    return rows


def write_csv(out_dir):
    rows = list(read_results(out_dir).values())
    extra = sorted({k for row in rows for k in row} - set(FIXED_COLUMNS))
    with open(Path(out_dir) / "results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIXED_COLUMNS + extra)
        writer.writeheader()
        writer.writerows(rows)


def append_result(out_dir, row):
    with open(Path(out_dir) / "results.jsonl", "a") as f:
        f.write(json.dumps(row) + "\n")
    write_csv(out_dir)


# ----------------------------------------------------------------------
# Environment
# ----------------------------------------------------------------------

def capture(cmd):
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=60)
        return (p.stdout + p.stderr).strip(), p.returncode == 0
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"<{e}>", False


def cpu_model():
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith(("model name", "Model")):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def mem_total():
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return "?"


def cgroup_memory_limit():
    for p in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            return Path(p).read_text().strip()
        except OSError:
            continue
    return "?"


def environment_report(settings):
    java_version, _ = capture([settings["java"], "-version"])
    lines = [
        f"date: {datetime.now().isoformat(timespec='seconds')}",
        f"hostname: {socket.gethostname()}",
        f"platform: {platform.platform()}",
        f"machine: {platform.machine()}",
        f"cpu: {cpu_model()}",
        f"cpu_count: {os.cpu_count()}",
        f"mem_total: {mem_total()}",
        f"container_memory_limit: {cgroup_memory_limit()}",
        f"python: {sys.version.split()[0]}",
        f"java_opts: {' '.join(settings['java_opts'])}",
        f"docker_image: {os.environ.get('ARTIFACT_IMAGE', '<not in docker>')}",
        "java:",
        *("  " + l for l in java_version.splitlines()),
    ]
    return "\n".join(lines) + "\n"


def check(settings):
    """Validate Java, the jars and run every check case with every configuration."""
    ok = True

    def report(name, good, detail):
        nonlocal ok
        ok = ok and good
        print(f"[{'OK' if good else 'FAIL'}] {name}: {detail}")

    out, good = capture([settings["java"], "-version"])
    vline = next((l for l in out.splitlines() if "version" in l), out.splitlines()[0] if out else "?")
    report("java", good, vline)
    for entry in settings["classpath"]:
        report("jar", (ROOT / entry).exists(), entry)
    version = ROOT / "jar" / "VERSION"
    if version.exists():
        print("     " + version.read_text().replace("\n", "\n     ").rstrip())
    patterns = settings["check_cases"]
    cases = expand_cases(patterns)
    report("check cases", bool(cases),
           f"{len(cases)} case(s) from {', '.join(patterns) or '<none>'}")
    if not ok:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "logs").mkdir()
        for case in cases:
            for config in settings["configs"]:
                row = run_one(settings, case, config, 0, tmp)
                report(f"mtsa {Path(case).stem} {config}", row["status"] == "ok",
                       f"status={row['status']} result={row['result']} time={row['time_s']}s")
                if row["status"] != "ok":
                    print((tmp / "logs" / f"{row['run_id']}.log").read_text()[-3000:])
    return ok


# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------

def build_parser():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default=str(ROOT / "configs" / "smoke.toml"),
                   help="level configuration (configs/smoke|subset|full.toml)")
    p.add_argument("--cases", nargs="+", help="case globs, relative to this folder")
    p.add_argument("--configs", nargs="+", help="configuration names (see configs/base.toml)")
    p.add_argument("--reps", type=int)
    p.add_argument("--timeout", type=int, help="seconds per execution")
    p.add_argument("--skip-dominated", dest="skip_dominated", action="store_true", default=None,
                   help="after a timeout/memout on X-n-k, skip X-n'-k' with n'>=n, k'>=k")
    p.add_argument("--no-skip-dominated", dest="skip_dominated", action="store_false")
    p.add_argument("--name", help="name of the output folder (default: the level)")
    p.add_argument("--out-root", default=str(ROOT / "results"))
    p.add_argument("--resume", metavar="DIR", help="resume a run (uses its settings.json)")
    p.add_argument("--check", action="store_true", help="validate the environment and exit")
    return p


def main(argv=None):
    """Runs the grid; returns the output folder (or exits)."""
    args = build_parser().parse_args(argv)

    if args.resume:
        out_dir = Path(args.resume).resolve()
        settings = json.loads((out_dir / "settings.json").read_text())
    else:
        settings = load_settings(args.config, {
            "cases": args.cases, "configs": args.configs, "repetitions": args.reps,
            "timeout_s": args.timeout, "skip_dominated": args.skip_dominated})

    if args.check:
        sys.exit(0 if check(settings) else 1)

    cases = expand_cases(settings["cases"])
    if not cases:
        sys.exit(f"No case matches {settings['cases']}")
    missing = [e for e in settings["classpath"] if not (ROOT / e).exists()]
    if missing:
        sys.exit(f"Missing {missing}")

    if not args.resume:
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        out_dir = Path(args.out_root) / f"{args.name or settings['level']}_{stamp}"
        (out_dir / "logs").mkdir(parents=True)
        (out_dir / "settings.json").write_text(json.dumps(settings, indent=2) + "\n")
        shutil.copy(args.config, out_dir / "config.toml")
        version = ROOT / "jar" / "VERSION"
        if version.exists():
            shutil.copy(version, out_dir / "VERSION")
        (out_dir / "env.txt").write_text(environment_report(settings))

    # Repetition is the outer loop: machine drift over time is spread over cases and
    # configurations instead of biasing one of them.
    grid = [(case, config, rep)
            for rep in range(1, settings["repetitions"] + 1)
            for case in cases
            for config in settings["configs"]]
    done = {rid for rid, row in read_results(out_dir).items() if row["status"] in DONE_STATUSES}
    pending = [g for g in grid if run_id_for(*g) not in done]

    skip_dominated = settings.get("skip_dominated", False)
    failures = {}  # (config, family) -> [(params, run_id)] that timed out / ran out of memory

    def note_failure(row):
        scale = case_scale(row["case"])
        if row["status"] in DOMINATING_STATUSES and scale is not None:
            family, params = scale
            failures.setdefault((row["config"], family), []).append((tuple(params), row["run_id"]))

    def dominated_by(case, config):
        scale = case_scale(case)
        if scale is None:
            return None
        family, params = scale
        for small, rid in failures.get((config, family), []):
            if dominates(small, params):
                return rid
        return None

    if skip_dominated:
        for row in read_results(out_dir).values():
            note_failure(row)

    try:
        rel = out_dir.relative_to(ROOT)
    except ValueError:
        rel = out_dir
    print(f"Output: {rel}")
    print(f"{len(cases)} cases x {len(settings['configs'])} configurations x "
          f"{settings['repetitions']} reps = {len(grid)} executions "
          f"({len(grid) - len(pending)} already done), timeout {settings['timeout_s']} s"
          + (", skipping dominated instances" if skip_dominated else ""))

    try:
        for i, (case, config, rep) in enumerate(pending, 1):
            rid = run_id_for(case, config, rep)
            print(f"[{i}/{len(pending)}] {case} {config} r{rep} ... ", end="", flush=True)
            by = dominated_by(case, config) if skip_dominated else None
            if by is not None:
                row = {"run_id": rid, "case": case, "config": config, "rep": rep,
                       "status": "skipped", "exit_code": None, "wall_time_s": 0.0,
                       "time_s": None, "result": None,
                       "started_at": datetime.now().isoformat(timespec="seconds"),
                       "skipped_by": by}
                append_result(out_dir, row)
                print("skipped (a smaller instance failed)")
                continue
            row = run_one(settings, case, config, rep, out_dir)
            append_result(out_dir, row)
            note_failure(row)
            print(f"{row['status']} ({row['wall_time_s']} s)")
    except KeyboardInterrupt:
        print(f"\nInterrupted. To resume:  ./artifact.sh resume {rel}")
        sys.exit(130)

    summary = {}
    for row in read_results(out_dir).values():
        summary[row["status"]] = summary.get(row["status"], 0) + 1
    print(f"Done: {summary}. Results in {rel}/results.csv")
    return out_dir


if __name__ == "__main__":
    main()
