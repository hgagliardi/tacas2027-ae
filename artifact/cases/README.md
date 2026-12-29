# Benchmark instances

One folder per family, one `.lts` file (MTSA's FSP language) per instance:

| Family | Parameters | Origin |
|---|---|---|
| AT  Air Traffic        | n-k | Ciolek et al. 2020, as GR(1) control problems |
| BW  Bidding Workflow   | n-k | idem |
| TA  Travel Agency      | n-k | idem |
| TL  Transfer Line      | n-k | idem |
| CM  Cat and Mouse      | n-k | idem |
| RS  Robot Search Mission | n-k | Zudaire et al. 2021 |
| DP  Dining Philosophers | n | classic |
| GR  Gripper            | n | AI planning |

`n` is the number of intervening components and `k` the number of states per
component (paper, Section "Benchmark and Setup"). All instances are realizable except
the AT instances with n > k (TODO(author): check the exact condition).

## Naming

`<FAMILY>-<n>-<k>.lts` or `<FAMILY>-<n>.lts`. The runner uses the numbers to skip
instances dominated by a timeout (`--skip-dominated`) and `make_results.py` uses the
prefix to group results by family. Other names work, without those two features.

## Format of a GR(1) control problem

TODO(author): a minimal example (plant, fluents, `controllerSpec` with the GR(1) goal,
controllable actions, and the `<keyword> ||DirectedController = Plant~{Goal}.` line),
and how to regenerate the families (generator scripts, if any, go in this folder).
