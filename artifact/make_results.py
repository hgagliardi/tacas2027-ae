#!/usr/bin/env python3
"""Build the paper's tables and figure from a results folder of run.py.

    python3 make_results.py results/subset_2027-01-05_101500
    python3 make_results.py results/subset_... --reference ../paper-results/full/results.csv

Writes <run>/summary/:
    summary.md            everything below, as Markdown (also printed)
    rq1_table.csv         per configuration: solved / timeout / memout / ... and time
    rq1_survival.pdf/png  survival plot (instances solved vs. per-instance time), Fig. RQ1
    rq1_speedup.csv       baseline vs. proposed on the instances both solve
    rq2_table.csv         per family and configuration: solved and largest instance solved
    disagreements.csv     instances where two configurations report different results
    comparison.csv        this run vs. the paper's results on the same instances

Standard library only; the plot needs matplotlib (skipped with a notice if missing).
"""

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import run as runner

STATUSES = ["ok", "timeout", "memout", "skipped", "error"]


# ----------------------------------------------------------------------
# Loading
# ----------------------------------------------------------------------

def load_rows(path):
    """Rows of a run folder (results.jsonl) or of a results.csv file."""
    path = Path(path)
    if path.is_dir():
        if (path / "results.jsonl").exists():
            return list(runner.read_results(path).values())
        path = path / "results.csv"
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["rep"] = int(r.get("rep") or 1)
        r["time_s"] = float(r["time_s"]) if r.get("time_s") not in (None, "") else None
    return rows


def aggregate(rows):
    """(case, config) -> {status, time_s, result}. With repetitions, an instance is
    solved if some repetition solved it; its time is the median over solved reps."""
    by_key = defaultdict(list)
    for r in rows:
        by_key[(r["case"], r["config"])].append(r)
    agg = {}
    for key, rs in by_key.items():
        ok = [r for r in rs if r["status"] == "ok"]
        if ok:
            agg[key] = {"status": "ok",
                        "time_s": statistics.median(float(r["time_s"]) for r in ok),
                        "result": norm(ok[0].get("result")),
                        "row": ok[0]}
        else:
            statuses = [r["status"] for r in rs]
            status = min(statuses, key=lambda s: STATUSES.index(s) if s in STATUSES else 99)
            agg[key] = {"status": status, "time_s": None, "result": None, "row": rs[0]}
    return agg


def norm(v):
    return None if v in (None, "") else str(v).strip().lower()


def family_of(case):
    scale = runner.case_scale(case)
    return Path(scale[0][0]).name if scale else Path(case).parent.name


def params_of(case):
    scale = runner.case_scale(case)
    return scale[1] if scale else ()


def fmt_time(t):
    return "-" if t is None else (f"{t:.1f}" if t < 1000 else f"{t:.0f}")


def fmt_params(p):
    return "-" if not p else "-".join(map(str, p))


# ----------------------------------------------------------------------
# Tables
# ----------------------------------------------------------------------

def rq1_table(agg, configs, labels, cases):
    solved_by_all = [c for c in cases
                     if all(agg.get((c, k), {}).get("status") == "ok" for k in configs)]
    rows = []
    for k in configs:
        counts = {s: 0 for s in STATUSES}
        total = 0.0
        for c in cases:
            a = agg.get((c, k))
            if a is None:
                continue
            counts[a["status"]] = counts.get(a["status"], 0) + 1
            if a["status"] == "ok":
                total += a["time_s"]
        common = sum(agg[(c, k)]["time_s"] for c in solved_by_all)
        rows.append({"config": k, "label": labels[k],
                     "instances": sum(counts.values()), **counts,
                     "time_solved_s": round(total, 1),
                     f"time_common_{len(solved_by_all)}_s": round(common, 1)})
    return rows, len(solved_by_all)


def speedup(agg, cases, baseline, proposed):
    rows = []
    for c in cases:
        b, p = agg.get((c, baseline)), agg.get((c, proposed))
        if b and p and b["status"] == "ok" and p["status"] == "ok":
            ratio = b["time_s"] / p["time_s"] if p["time_s"] > 0 else float("inf")
            rows.append({"case": c, f"{baseline}_s": round(b["time_s"], 3),
                         f"{proposed}_s": round(p["time_s"], 3), "speedup": round(ratio, 3)})
    return rows


def rq2_table(agg, configs, cases, state_metric):
    fams = defaultdict(list)
    for c in cases:
        fams[family_of(c)].append(c)
    rows = []
    for fam in sorted(fams, key=runner.natural_key):
        fcases = fams[fam]
        row = {"family": fam, "instances": len(fcases)}
        for k in configs:
            solved = [c for c in fcases if agg.get((c, k), {}).get("status") == "ok"]
            row[f"{k}_solved"] = len(solved)
            largest = max(solved, key=lambda c: (prod(params_of(c)), params_of(c)), default=None)
            row[f"{k}_largest"] = fmt_params(params_of(largest)) if largest else "-"
            if state_metric:
                vals = [float(agg[(c, k)]["row"][state_metric]) for c in solved
                        if agg[(c, k)]["row"].get(state_metric) not in (None, "")]
                row[f"{k}_max_log10_states"] = round(max(vals), 1) if vals else None
        rows.append(row)
    return rows


def prod(t):
    out = 1
    for x in t:
        out *= x
    return out


def disagreements(agg, cases, configs):
    rows = []
    for c in cases:
        results = {k: agg[(c, k)]["result"] for k in configs
                   if agg.get((c, k), {}).get("status") == "ok" and agg[(c, k)]["result"]}
        if len(set(results.values())) > 1:
            rows.append({"case": c, **results})
    return rows


def comparison(agg, ref_agg, cases, configs, timeout):
    """Per configuration: solved here vs. solved in the reference on the same instances.
    'expected' = solved in the reference within this run's timeout."""
    rows = []
    for k in configs:
        keys = [(c, k) for c in cases if (c, k) in ref_agg and (c, k) in agg]
        if not keys:
            continue
        here = {key for key in keys if agg[key]["status"] == "ok"}
        ref = {key for key in keys if ref_agg[key]["status"] == "ok"}
        expected = {key for key in ref if ref_agg[key]["time_s"] <= timeout}
        rows.append({"config": k, "instances": len(keys),
                     "solved_here": len(here), "solved_paper": len(ref),
                     "solved_paper_within_this_timeout": len(expected),
                     "only_here": len(here - ref), "only_paper": len(expected - here)})
    return rows


# ----------------------------------------------------------------------
# Output
# ----------------------------------------------------------------------

def write_csv(path, rows):
    if not rows:
        path.write_text("")
        return
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def md_table(rows, cols=None):
    if not rows:
        return "_(none)_\n"
    cols = cols or list(dict.fromkeys(k for r in rows for k in r))
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        out.append("| " + " | ".join("-" if r.get(c) is None else str(r.get(c))
                                     for c in cols) + " |")
    return "\n".join(out) + "\n"


def survival_plot(agg, configs, labels, cases, timeout, out_base):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return "matplotlib not installed: plot skipped"
    fig, ax = plt.subplots(figsize=(6.5, 4))
    markers = "osD^v<>p*h"
    for i, k in enumerate(configs):
        times = sorted(agg[(c, k)]["time_s"] for c in cases
                       if agg.get((c, k), {}).get("status") == "ok")
        if times:
            ax.plot(range(1, len(times) + 1), [max(t, 1e-2) for t in times],
                    marker=markers[i % len(markers)], markersize=3, linewidth=1.2,
                    markevery=max(1, len(times) // 15), label=f"{labels[k]} ({len(times)})")
    ax.axhline(timeout, color="grey", linestyle="--", linewidth=0.8)
    ax.text(1.0, timeout * 1.08, f"timeout ({timeout} s) ", fontsize=7, color="grey",
            ha="right", transform=ax.get_yaxis_transform())
    ax.set_yscale("log")
    ax.set_xlabel("instances solved")
    ax.set_ylabel("synthesis time per instance (s, log)")
    ax.grid(True, which="both", alpha=0.3, linewidth=0.5)
    ax.legend(fontsize=7, loc="upper left")
    fig.tight_layout()
    fig.savefig(out_base.with_suffix(".pdf"))
    fig.savefig(out_base.with_suffix(".png"), dpi=160)
    plt.close(fig)
    return f"{out_base.name}.pdf / .png"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run_dir", type=Path)
    p.add_argument("--timeout", type=int, help="timeout of the run (only without settings.json)")
    p.add_argument("--reference", type=Path,
                   help="paper results (results.csv or run folder) to compare against")
    args = p.parse_args(argv)

    run_dir = args.run_dir.resolve()
    if run_dir.is_file():  # a bare results.csv
        run_dir = run_dir.parent
    rows = load_rows(run_dir)
    if not rows:
        sys.exit(f"No results in {run_dir}")
    if (run_dir / "settings.json").exists():
        settings = json.loads((run_dir / "settings.json").read_text())
    else:  # e.g. results copied without their settings: use the full level's definitions
        settings = runner.load_settings(runner.ROOT / "configs" / "full.toml")
        settings["configs"] = list(dict.fromkeys(r["config"] for r in rows))
        settings["timeout_s"] = args.timeout or settings["timeout_s"]
    res_cfg = settings.get("results", {})
    agg = aggregate(rows)
    cases = sorted({r["case"] for r in rows}, key=runner.natural_key)
    run_configs = list(dict.fromkeys(settings["configs"]))
    plot_order = [k for k in res_cfg.get("plot_configs", []) if k in run_configs]
    configs = plot_order + [k for k in run_configs if k not in plot_order]
    labels = {k: runner.config_def(settings, k)["label"] for k in configs}
    timeout = settings["timeout_s"]
    out = run_dir / "summary"
    out.mkdir(exist_ok=True)

    md = [f"# Results: `{run_dir.name}`\n",
          f"{len(cases)} instances x {len(configs)} configurations, timeout {timeout} s.\n"]

    t1, n_common = rq1_table(agg, configs, labels, cases)
    write_csv(out / "rq1_table.csv", t1)
    md += ["## RQ1: instances solved per configuration\n", md_table(t1),
           f"\n`time_common_{n_common}_s`: total time on the {n_common} instances solved by "
           "every configuration.\n"]

    plot = survival_plot(agg, configs, labels, cases, timeout, out / "rq1_survival")
    md.append(f"\nSurvival plot (paper's RQ1 figure): {plot}\n")

    base, prop = res_cfg.get("baseline"), res_cfg.get("proposed")
    if base in configs and prop in configs:
        sp = speedup(agg, cases, base, prop)
        write_csv(out / "rq1_speedup.csv", sp)
        if sp:
            ratios = [r["speedup"] for r in sp]
            faster = sum(1 for x in ratios if x > 1)
            tb = sum(r[f"{base}_s"] for r in sp)
            tp = sum(r[f"{prop}_s"] for r in sp)
            md.append(f"\n**{labels[prop]} vs. {labels[base]}** on the {len(sp)} instances "
                      f"both solve: {prop} is faster on {faster}; total time "
                      f"{tb:.1f} s vs. {tp:.1f} s; median per-instance speedup "
                      f"{statistics.median(ratios):.2f}x.\n")

    t2 = rq2_table(agg, [k for k in (base, prop) if k in configs] or configs, cases,
                   res_cfg.get("state_space_metric", ""))
    write_csv(out / "rq2_table.csv", t2)
    md += ["\n## RQ2: scale per family\n",
           "Instances solved and largest instance solved (parameters n-k or n).\n\n",
           md_table(t2)]
    t2_all = rq2_table(agg, configs, cases, res_cfg.get("state_space_metric", ""))
    write_csv(out / "rq2_table_all_configs.csv", t2_all)

    dis = disagreements(agg, cases, configs)
    write_csv(out / "disagreements.csv", dis)
    md += ["\n## Sanity check: results across configurations\n",
           ("All configurations that solved an instance report the same result.\n" if not dis
            else f"**{len(dis)} instances with different results** (see disagreements.csv):\n\n"
            + md_table(dis))]

    if args.reference:
        if args.reference.exists():
            ref_agg = aggregate(load_rows(args.reference))
            cmp_rows = comparison(agg, ref_agg, cases, configs, timeout)
            write_csv(out / "comparison.csv", cmp_rows)
            md += ["\n## Comparison with the paper's results (same instances)\n",
                   "`solved_paper_within_this_timeout` counts instances the paper solved in "
                   f"at most {timeout} s, i.e. what this run should solve on comparable "
                   "hardware. Small differences near the timeout are expected on other "
                   "machines.\n\n", md_table(cmp_rows)]
        else:
            md.append(f"\n_(reference {args.reference} not found: comparison skipped)_\n")

    text = "".join(m if m.endswith("\n") else m + "\n" for m in md)
    (out / "summary.md").write_text(text)
    print(text)
    print(f"Tables and figure in {out}")


if __name__ == "__main__":
    main()
