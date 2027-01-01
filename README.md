# Artifact: Accelerated Symbolic Synthesis for Compositional GR(1) DES Control

Artifact of the TACAS 2027 paper **"Accelerated Symbolic Synthesis for Compositional
GR(1) DES Control"** (EasyChair submission #1359).

- **Archive (DOI):** https://doi.org/10.5281/zenodo.TODO(author)
- **Contents:** the MTSA controller synthesis tool (jar + full source code) with the
  compositional GR(1) algorithm of the paper, every benchmark instance, the scripts
  that run the experiments and build the paper's figure and tables, and the raw
  results reported in the paper.

```bash
./artifact.sh check                  # validate the setup: every smoke case, every configuration (Sec. 5)
./artifact.sh smoke                  # smoke test, < 10 min (Sec. 5)
./artifact.sh subset                 # representative subset of the paper (Sec. 6.2)
./artifact.sh full                   # full benchmark; can be run per family or instance (Sec. 6.3)
./artifact.sh resume results/<run>   # continue an interrupted run (Sec. 6.2)
./artifact.sh results results/<run>  # rebuild tables and figure of a run (Sec. 7)
./artifact.sh configs                # list configurations and techniques (Sec. 8.1)
./artifact.sh shell                  # bash inside the container (Sec. 8.3)
./artifact.sh --help                 # this list
```

---

## 1. Badges

We apply for all three badges: **Available**, **Functional** and **Reusable**.

- *Available:* the artifact is archived on Zenodo with the DOI above, under the
  licenses in `LICENSE`.
- *Functional:* `subset` reproduces the paper's claims (RQ1 and RQ2) in a few hours.
  `full` reproduces every number of the paper, and any family or single instance can
  be run on its own (Section 6).
- *Reusable:* the source of MTSA is included (artifact/source) and can be rebuilt. Configurations are
  combinations of independent techniques that can be switched on and off by name, new
  benchmarks are added by dropping files in a folder, and the runner is a documented,
  dependency-free Python script (Section 8).

## 2. Contents

```
README.md            this file
LICENSE              licenses
artifact.sh          the only command you need (runs everything inside Docker)
image/               prebuilt Docker images: tacas27-gr1-amd64.tar.gz, tacas27-gr1-arm64.tar.gz
Dockerfile           recipe of the image (build_image.sh rebuilds it)
build_image.sh       rebuilds the Docker image (needs network)
artifact/            everything that goes into the image
  artifact.py          entry point: check / smoke / subset / full / resume / results / configs
  run.py               experiment runner (cases x configurations x repetitions)
  make_results.py      figure and tables of the paper from a results folder
  configs/             base.toml (tool, engines, techniques, configurations)
                       smoke.toml, subset.toml, full.toml (what each level runs)
  cases/               benchmark instances, one folder per family; smoke/ has the cases of `check`
  jar/                 mtsa.jar, javabdd.jar, VERSION (commit they were built from)
source/              MTSA source code at the commit of jar/VERSION
results/             created on first run: your results (one folder per run)
```

## 3. Requirements

You only need **Docker**. Everything else (Java, Python, MTSA, the benchmarks) is inside
the image.

- Docker Engine (Linux) or Docker Desktop (macOS/Windows), any recent version:
  https://docs.docker.com/get-docker/
- **8 GB of memory available to Docker.** On macOS/Windows set it in Docker Desktop >
  Settings > Resources.
- An amd64 (x86-64) or arm64 (e.g. Apple Silicon) machine. The artifact includes an
  image for each, and `artifact.sh` picks the right one.
- No network access (only needed to rebuild the image with `./build_image.sh`).

## 4. How to run

1. Install Docker. On Linux, add your user to the `docker` group
   (`sudo usermod -aG docker $USER`, then log in again) or prefix the commands with `sudo`.
2. Unzip the artifact and enter its folder.
3. Check that everything works:
   ```bash
   ./artifact.sh check
   ```
   The first run loads the Docker image from `image/` (about a minute, only once).
   Then continue with the smoke test (Section 5) and the experiments (Section 6).

## 5. Smoke test

```bash
./artifact.sh check
```
Expected output: `[OK]` lines for Java, the jars and each of the 23 cases in
`artifact/cases/smoke/` solved by each of the six configurations.

```bash
./artifact.sh smoke
```
Runs one small instance of each of the 8 benchmark families with the 6 configurations
(48 executions, < 10 minutes). It ends with a summary like:

```
Done: {'ok': 48}. Results in results/smoke_<date>_<time>/results.csv
# Results: `smoke_<date>_<time>`
8 instances x 6 configurations, timeout 120 s.

## RQ1: instances solved per configuration
| config | label | instances | ok | timeout | memout | skipped | error | ...
| mono-explicit | Monolithic (explicit) | 8 | 8 | 0 | 0 | 0 | 0 | ...
...
## Sanity check: results across configurations
All configurations that solved an instance report the same realizability result.
```

Success = every row shows `ok = 8` and the sanity check reports no disagreement.

## 6. Reproducing the paper

### 6.1 What to compare

| Paper | Claim | Command | Output (in `results/<run>/summary/`) |
|---|---|---|---|
| RQ1, Fig. 4 (survival plot) | The full compositional configuration (reach + win + SOE) solves the most instances in the least total time; each technique adds to the margin | `subset` or `full` | `rq1_survival.pdf`, `rq1_table.csv` |
| RQ2, Fig. 5 (Largest instances solved per family) | Per family, the compositional approach solves much larger instances than the monolithic baseline | `subset` or `full` | `rq2_table.csv` |
| Abstract / RQ2 | Up to 19 orders of magnitude larger state spaces | `full` | `rq2_table.csv`, column `..._max_log10_states` |
| (sanity) | All configurations agree on realizability | any | `disagreements.csv` (empty) |

### 6.2 Representative subset (Functional badge)

```bash
./artifact.sh subset
```

- **Instances:** The instances of the 8 families (list in
  `artifact/configs/subset.toml`), chosen so that every family includes the largest
  instances the monolithic baselines solve, instances where they fail and the
  compositional approach does not, and the largest the full configuration solves.
- **Timeout:** 300 s (the paper uses 900 s); once a configuration times out on
  `X-n-k`, the larger instances `X-n'-k'` (n' >= n, k' >= k) are skipped for it.

If interrupted (Ctrl-C, closed terminal), continue where it stopped with:
```bash
./artifact.sh resume results/subset_<date>_<time>
```

### 6.3 Full benchmark

```bash
./artifact.sh full
```
Every instance of the paper 1217 instances x 6 configurations, 900 s timeout).
Estimated time: it could be very slow, so we suggest running
only parts of it:

```bash
# one family, all configurations
./artifact.sh full --cases 'cases/AT/*.lts'
# one family, the two configurations compared in RQ2
./artifact.sh full --cases 'cases/DP/*.lts' --configs mono-symbolic comp-RWS
# one instance
./artifact.sh full --cases cases/TL/TL-7-7.lts
# a family with a shorter timeout
./artifact.sh full --cases 'cases/CM/*.lts' --timeout 300
```

`--no-skip-dominated` runs literally every instance (it changes no result: a larger
instance of a family is never solved after a smaller one timed out).

### 6.4 Expected deviations

- **Absolute times** depend on the machine. What should hold is the shape: instances
  solved per configuration, their ranking and the size of the largest instance solved
  per family.
- **Instances near the timeout** may flip between solved and timeout on another
  machine.
- **Memory:** with less than 8 GB, the monolithic baselines run out of memory
  (`memout`) earlier than in the paper. The compositional configurations should not be heavily
  affected on the subset.

## 7. Outputs

Each run creates `results/<level>_<date>_<time>/`:

| File | Contents |
|---|---|
| `results.csv` | one row per execution: `case, config, rep, status, wall_time_s, time_s, result` + one column per metric printed by MTSA (`METRIC_<NAME>` lines) |
| `results.jsonl` | the same, written as executions finish (used by `resume`) |
| `logs/<id>.log` | exact command and full output of MTSA for each execution |
| `summary/` | figure and tables (Section 6.1) |
| `settings.json`, `config.toml` | effective configuration of the run |
| `env.txt`, `VERSION` | machine, CPU, memory, Java version, Docker image; commit of the jar |

`status`: `ok` (solved: realizable or unrealizable), `timeout`, `memout` (Java ran out
of heap), `skipped` (a smaller instance of the same family failed), `error` (see the log).
`time_s` is the synthesis time reported by MTSA (`METRIC_<time_metric>`), without JVM
start-up and parsing.

To rebuild the tables of a run:
```bash
./artifact.sh results results/subset_<date>_<time>
```

## 8. Reusing the artifact

### 8.1 Configurations and techniques

A configuration is an *engine* (`monolithic-explicit`, `monolithic-symbolic`,
`compositional`) plus a set of compositional *techniques* described in Section 4:

| Technique | Name | Alias | Paper |
|---|---|---|---|
| Reachable-state filtering of sub-plants | `reachable` | `r` |
| Winning filter (warm start of the outer fixed point) | `winning` | `w` | 
| Strong Synthesis observational equivalence (SOE) | `soe` | `s` | 

The six configurations of the paper are named in `artifact/configs/base.toml`
(`mono-explicit`, `mono-symbolic`, `comp`, `comp-R`, `comp-RW`, `comp-RWS`). Any other
combination is run by name:

```bash
./artifact.sh configs                                         # list them
./artifact.sh subset --configs comp+soe comp+r+s comp+winning # ablations
```

Each technique maps to Java system properties of MTSA (`[techniques.*]` in
`base.toml`). Every compositional run passes every technique explicitly on or off.
To add a technique implemented in MTSA, add a `[techniques.<name>]` table with its
`on`/`off` options.

### 8.2 Adding benchmarks

Put `.lts` files under `artifact/cases/<FAMILY>/` named `<FAMILY>-<n>[-<k>].lts`
(see `artifact/cases/smoke/R01_base.lts` for a minimal GR(1) control problem in MTSA;
the synthesis line must be `symbolicCompositional ||Controller = <Plant>~{<Goal>}.`).
The cases are inside the image, so rebuild it (needs network for the base image) and run:

```bash
./build_image.sh
./artifact.sh full --cases 'cases/MYFAM/*.lts'
```

Or mount your folder without rebuilding:
`docker run --rm -v "$PWD/results:/artifact/results" -v "$PWD/mycases:/artifact/cases/MYFAM" tacas27-gr1:1.0 full --cases 'cases/MYFAM/*.lts'`.

The naming `<FAMILY>-<n>-<k>` is what lets the runner skip dominated instances and
lets `make_results.py` group results by family. Any other name works too (no
skipping, family = folder name).

### 8.3 Code of the scripts

`run.py` (runner) and `make_results.py` (tables, figure) use only the
Python standard library (matplotlib only for the plot) and are documented in their
headers (`./artifact.sh --help` lists the commands and `./artifact.sh full --help` the
options of the runner). The runner works with any MTSA batch
command: the command line, the metrics read from MTSA's output and the engines are all
in `configs/base.toml`.

## 9. License

See `LICENSE`. 