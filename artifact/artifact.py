#!/usr/bin/env python3
"""Single entry point of the artifact. Always run it through ./artifact.sh, which runs
it inside Docker:

    ./artifact.sh check                     validate Java + jars, run every smoke case
    ./artifact.sh smoke                     smoke test (< 10 min)
    ./artifact.sh subset                    representative subset (see README)
    ./artifact.sh full                      full benchmark of the paper (days)
    ./artifact.sh resume results/<run>      continue an interrupted run
    ./artifact.sh results results/<run>     (re)build tables and figure of a run
    ./artifact.sh configs                   list configurations and techniques

smoke / subset / full accept the options of the runner: --cases, --configs, --timeout,
--reps, --name, --skip-dominated / --no-skip-dominated (all of them with
`./artifact.sh full --help`). For example:

    ./artifact.sh full --cases 'cases/AT/*.lts' --configs mono-symbolic comp-RWS
    ./artifact.sh full --cases cases/DP/DP-8.lts --timeout 900
    ./artifact.sh subset --configs comp comp+soe comp+reachable+soe

After a run, tables and the survival plot are written to results/<run>/summary/.
"""

import sys
from pathlib import Path

import make_results
import run as runner

ROOT = runner.ROOT
LEVELS = ("smoke", "subset", "full")


def summarize(out_dir):
    make_results.main([str(out_dir)])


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
            sys.exit("usage: ./artifact.sh resume results/<run>")
        out = runner.main(["--resume", rest[0]])
        summarize(out)
    elif cmd == "results":
        if not rest:
            sys.exit("usage: ./artifact.sh results results/<run>")
        make_results.main(rest)
    elif cmd == "configs":
        list_configs()
    else:
        sys.exit(f"Unknown command '{cmd}'. Run ./artifact.sh --help.")


if __name__ == "__main__":
    main()
