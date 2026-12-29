#!/usr/bin/env python3
"""Estimate how long a level (smoke / subset / full) takes, from the paper's results.

    python3 estimate.py configs/subset.toml --reference ../paper-results/full/results.csv
    python3 estimate.py configs/subset.toml --reference ... --timeout 600 --slowdown 1.5

For every (case, configuration) of the level the estimate is the reference time if the
reference solved it within the level's timeout, and the timeout otherwise; instances
that --skip-dominated would skip cost nothing. `--slowdown` scales the reference times
(e.g. 1.5 for a machine 50% slower than the one of the paper) and `--overhead` adds the
JVM start-up per execution. Instances without a reference result count as the timeout.
"""

import argparse
from collections import defaultdict
from pathlib import Path

import make_results as mr
import run as runner


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("level", help="configs/<level>.toml or just the level name")
    p.add_argument("--reference", type=Path, required=True)
    p.add_argument("--timeout", type=int)
    p.add_argument("--configs", nargs="+")
    p.add_argument("--slowdown", type=float, default=1.0)
    p.add_argument("--overhead", type=float, default=2.0, help="seconds per execution")
    args = p.parse_args(argv)

    level = Path(args.level)
    if not level.suffix:
        level = runner.ROOT / "configs" / f"{args.level}.toml"
    s = runner.load_settings(level, {"timeout_s": args.timeout, "configs": args.configs})
    cases = runner.expand_cases(s["cases"])
    ref = mr.aggregate(mr.load_rows(args.reference))
    timeout = s["timeout_s"]

    per_config = defaultdict(float)
    counts = defaultdict(lambda: defaultdict(int))
    for k in s["configs"]:
        failed = defaultdict(list)  # family -> params that fail (timeout)
        for c in cases:  # natural order, as run.py
            scale = runner.case_scale(c)
            if s["skip_dominated"] and scale and any(
                    runner.dominates(f, scale[1]) for f in failed[scale[0]]):
                counts[k]["skipped"] += 1
                continue
            r = ref.get((c, k))
            t = r["time_s"] * args.slowdown if r and r["status"] == "ok" else None
            if t is not None and t <= timeout:
                per_config[k] += t + args.overhead
                counts[k]["solved"] += 1
            else:
                per_config[k] += timeout + args.overhead
                counts[k]["timeout" if r else "no_reference"] += 1
                if scale:
                    failed[scale[0]].append(scale[1])

    print(f"{level.name}: {len(cases)} cases, timeout {timeout} s, "
          f"slowdown {args.slowdown}, skip_dominated={s['skip_dominated']}\n")
    print(f"{'configuration':<22}{'hours':>8}  counts")
    for k in s["configs"]:
        print(f"{k:<22}{per_config[k] / 3600:8.2f}  {dict(counts[k])}")
    total = sum(per_config.values()) / 3600
    print(f"{'TOTAL':<22}{total:8.2f}")


if __name__ == "__main__":
    main()
