#!/usr/bin/env python3
"""Single entry point of the artifact (what ./artifact.sh runs inside Docker).

    python3 artifact.py check                     validate Java + jars, run one tiny case
    python3 artifact.py smoke                     smoke test (< 10 min)
    python3 artifact.py subset                    representative subset (see README)
    python3 artifact.py full                      full benchmark of the paper (days)
    python3 artifact.py resume results/<run>      continue an interrupted run
    python3 artifact.py results results/<run>     (re)build tables and figure of a run
    python3 artifact.py estimate subset           estimated running time of a level
    python3 artifact.py configs                   list configurations and techniques

smoke / subset / full accept the options of run.py, for example:

    python3 artifact.py full --cases 'cases/AT/*.lts' --configs mono-symbolic comp-RWS
    python3 artifact.py full --cases cases/DP/DP-8.lts --timeout 900
    python3 artifact.py subset --configs comp comp+soe comp+reachable+soe

After a run, tables and the survival plot are written to results/<run>/summary/ and
compared with the paper's results (paper-results/full/results.csv).
"""

import sys
from pathlib import Path

import estimate
import make_results
import run as runner

ROOT = runner.ROOT
LEVELS = ("smoke", "subset", "full")
REFERENCE = ROOT / "paper-results" / "full" / "results.csv"


def summarize(out_dir):
    args = [str(out_dir)]
    if REFERENCE.exists():
        args += ["--reference", str(REFERENCE)]
    make_results.main(args)


def list_configs():
    s = runner.load_settings(ROOT / "configs" / "full.toml")
    print("Named configurations (configs/base.toml):")
    for name in s["config_defs"]:
        d = runner.config_def(s, name)
        print(f"  {name:<16} {d['label']:<28} engine={d['engine']} "
              f"techniques={d['techniques'] or '-'}")
    print("\nTechniques of the compositional engine:", ", ".join(s["techniques"]),
          "(aliases: r, w, s)")
    print("Any combination can be used by name: comp, comp+soe, comp+r+w, comp+reachable+soe")
    print("\nLevels:", ", ".join(LEVELS))


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "help"):
        print(__doc__)
        return
    cmd, rest = sys.argv[1], sys.argv[2:]
    if cmd == "check":
        runner.main(["--config", str(ROOT / "configs" / "smoke.toml"), "--check", *rest])
    elif cmd in LEVELS:
        out = runner.main(["--config", str(ROOT / "configs" / f"{cmd}.toml"), *rest])
        summarize(out)
    elif cmd == "resume":
        if not rest:
            sys.exit("usage: artifact.py resume results/<run>")
        out = runner.main(["--resume", rest[0]])
        summarize(out)
    elif cmd == "results":
        if not rest:
            sys.exit("usage: artifact.py results results/<run> [--reference FILE]")
        if "--reference" in rest or not REFERENCE.exists():
            make_results.main(rest)
        else:
            make_results.main([*rest, "--reference", str(REFERENCE)])
    elif cmd == "estimate":
        if not rest:
            sys.exit("usage: artifact.py estimate <level> [--timeout S] [--slowdown X]")
        if "--reference" not in rest:
            rest += ["--reference", str(REFERENCE)]
        estimate.main(rest)
    elif cmd == "configs":
        list_configs()
    else:
        sys.exit(f"Unknown command '{cmd}'. Run with --help.")


if __name__ == "__main__":
    main()
