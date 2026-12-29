# Artifact: Accelerated Symbolic Synthesis for Compositional GR(1) DES Control

Artifact of the TACAS 2027 paper **"Accelerated Symbolic Synthesis for Compositional
GR(1) DES Control"** (EasyChair submission #TODO(author)).

- **Archive (DOI):** https://doi.org/10.5281/zenodo.TODO(author)
- **Contents:** the MTSA controller synthesis tool (jar + full source code) with the
  compositional GR(1) algorithm of the paper, every benchmark instance, the scripts
  that run the experiments and build the paper's figure and tables, and the raw
  results reported in the paper.

```bash
./artifact.sh check      # 1 min:   is everything in place?
./artifact.sh smoke      # < 10 min: smoke test, all configurations on small instances
./artifact.sh subset     # ~TODO(author) h: reproduces RQ1 and RQ2 on a representative subset
```

---

## 1. Badges

We apply for all three badges: **Available**, **Functional** and **Reusable**.

- *Available:* the artifact is archived on Zenodo with the DOI above, under the
  licenses in `LICENSE`.
- *Functional:* `subset` reproduces the paper's claims (RQ1 and RQ2) in a few hours.
  `full` reproduces every number of the paper, and any family or single instance can
  be run on its own (Section 6).
- *Reusable:* the source of MTSA is included and can be rebuilt. Configurations are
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
  artifact.py          entry point: check / smoke / subset / full / results / estimate
  run.py               experiment runner (cases x configurations x repetitions)
  make_results.py      figure and tables of the paper from a results folder
  estimate.py          estimated running time of a level
  configs/             base.toml (tool, engines, techniques, configurations)
                       smoke.toml, subset.toml, full.toml (what each level runs)
  cases/               benchmark instances, one folder per family (see cases/README.md)
  jar/                 mtsa.jar, javabdd.jar, VERSION (commit they were built from)
  paper-results/full/  raw results of the paper: results.csv, logs, figure and tables
source/              MTSA source code at the commit of jar/VERSION
results/             created on first run: your results (one folder per run)
```

## 3. Requirements and tested platforms

| | |
|---|---|
| Software | **Docker** (any recent version), *or* Java >= 21 and Python >= 3.11 without Docker |
| Architecture | x86-64 (amd64) or ARM64 (e.g. Apple Silicon); a native image is included for both |
| Memory | 8 GB available to Docker / the VM (the Java heap is 6 GB by default) |
| Disk | ~TODO(author) GB (image ~TODO(author) MB; results of `full` ~TODO(author) MB) |
| Network | not needed (only to rebuild the image from the Dockerfile) |
| Special hardware / proprietary software | none |

Tested on:

| Host | Architecture | OS | Setup |
|---|---|---|---|
| TODO(author) Intel i7-7700, 8 GB (machine of the paper) | amd64 | Ubuntu TODO | Docker TODO |
| TODO(author) MacBook M_, 16 GB | arm64 | macOS TODO | Docker Desktop TODO |
| TODO(author) TACAS 2027 VM (VirtualBox) | amd64 | Ubuntu 26.04 | without Docker (Section 4.2) |

## 4. Setup

### 4.1 With Docker (recommended)

1. Install Docker: https://docs.docker.com/get-docker/ (Linux: `sudo apt install docker.io`
   and add your user to the `docker` group, or prefix the commands below with `sudo`).
   On macOS/Windows, give Docker Desktop **at least 8 GB of memory**
   (Settings > Resources).
2. Unzip the artifact and enter its folder:
   ```bash
   unzip tacas27-artifact.zip && cd tacas27-artifact
   ```
3. That's it. The first `./artifact.sh ...` loads the image for your architecture from
   `image/` (about a minute, only once). To load it explicitly:
   `docker load -i image/tacas27-gr1-amd64.tar.gz` (or `-arm64`).

### 4.2 Without Docker (e.g. inside the TACAS 2027 VM)

The VM already has Java and Python. Check the versions and run any command with
`ARTIFACT_NATIVE=1`:

```bash
java -version            # must be >= 21
python3 --version        # must be >= 3.11
sudo apt install python3-matplotlib    # only needed for the plot (tables work without it)
ARTIFACT_NATIVE=1 ./artifact.sh check
```

Everything below works the same way with `ARTIFACT_NATIVE=1` in front.

### 4.3 Resources

All commands accept these environment variables:

| Variable | Effect | Default |
|---|---|---|
| `ARTIFACT_XMX=10g` | Java heap of each synthesis run | `6g` |
| `ARTIFACT_MEMORY=12g` | memory limit of the container | none |
| `ARTIFACT_CPUS=2` | CPU limit of the container | none |

Keep `ARTIFACT_XMX` about 2 GB below the memory available to Docker or the VM. The
paper's experiments ran on an Intel i7-7700 @ 3.60 GHz with 8 GB of RAM, 15-minute
timeout, one instance at a time. Runs are sequential, so more cores do not make the
experiments faster.

## 5. Smoke test

```bash
./artifact.sh check
```
Expected output (1 minute): `[OK]` lines for Java, the jars and one small instance
solved by each of the six configurations.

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
All configurations that solved an instance report the same result.
```

Success = every row shows `ok = 8` and the sanity check reports no disagreement.

## 6. Reproducing the paper

### 6.1 What to compare

| Paper | Claim | Command | Output (in `results/<run>/summary/`) |
|---|---|---|---|
| RQ1, Fig. TODO(author) (survival plot) | The full compositional configuration (reach + win + SOE) solves the most instances in the least total time; each technique adds to the margin | `subset` or `full` | `rq1_survival.pdf`, `rq1_table.csv` |
| RQ1, text | The compositional approach solves the instances it shares with the monolithic baseline faster | `subset` or `full` | `rq1_speedup.csv`, `summary.md` |
| RQ2, Table TODO(author) | Per family, the compositional approach solves much larger instances than the monolithic baseline | `subset` or `full` | `rq2_table.csv` |
| Abstract / RQ2 | Up to 19 orders of magnitude larger state spaces | `full` (families TODO(author)) | `rq2_table.csv`, column `..._max_log10_states` |
| (sanity) | All configurations agree on realizability | any | `disagreements.csv` (empty) |

Every run also compares itself with the paper's raw results on the same instances
(`comparison.csv`, last section of `summary.md`): for each configuration, how many
instances you solved, how many the paper solved, and how many the paper solved
*within your timeout*.

### 6.2 Representative subset (Functional badge)

```bash
./artifact.sh subset
```

- **Instances:** TODO(author) instances of the 8 families (list in
  `artifact/configs/subset.toml`), chosen so that every family includes the largest
  instances the monolithic baselines solve, instances where they fail and the
  compositional approach does not, and the largest the full configuration solves.
- **Timeout:** 300 s (the paper uses 900 s); once a configuration times out on
  `X-n-k`, the larger instances `X-n'-k'` (n' >= n, k' >= k) are skipped for it.
- **Expected time:** ~TODO(author) h on the paper's machine
  (`./artifact.sh estimate subset` prints the estimate per configuration;
  `--slowdown 1.5` for a slower machine).
- **Expected result:** the same ranking of configurations as in the paper's figure and
  the same per-family trend as in the RQ2 table.

If interrupted (Ctrl-C, closed terminal), continue where it stopped with:
```bash
./artifact.sh resume results/subset_<date>_<time>
```
To keep it running after logging out: `nohup ./artifact.sh subset > subset.log 2>&1 &`

### 6.3 Full benchmark

```bash
./artifact.sh full
```
Every instance of the paper (TODO(author) instances x 6 configurations, 900 s timeout).
Estimated time: **~TODO(author) days** on the paper's machine, so we suggest running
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

`./artifact.sh estimate full` prints the time per configuration. `--no-skip-dominated`
runs literally every instance (it changes no result: a larger instance of a family is
never solved after a smaller one timed out, see `paper-results/`).

### 6.4 Expected deviations

- **Absolute times** depend on the machine. What should hold is the shape: instances
  solved per configuration, their ranking and the size of the largest instance solved
  per family.
- **Instances near the timeout** may flip between solved and timeout on another
  machine. `comparison.csv` counts them (`only_here`, `only_paper`).
- **Memory:** with less than 8 GB, the monolithic baselines run out of memory
  (`memout`) earlier than in the paper. The compositional configurations are not
  affected on the subset.
- **Emulation:** running the amd64 image on an ARM machine (or vice versa) works but is
  several times slower. `artifact.sh` always picks the native image.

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

To rebuild the tables of any run, or of the paper's results:
```bash
./artifact.sh results results/subset_<date>_<time>
./artifact.sh results paper-results/full
```

## 8. Reusing the artifact

### 8.1 Configurations and techniques

A configuration is an *engine* (`monolithic-explicit`, `monolithic-symbolic`,
`compositional`) plus a set of compositional *techniques*:

| Technique | Name | Alias | Paper |
|---|---|---|---|
| Reachable-state filtering of sub-plants | `reachable` | `r` | Sec. TODO(author) |
| Winning filter (warm start of the outer fixed point) | `winning` | `w` | Sec. TODO(author) |
| Synthesis observational equivalence (SOE) | `soe` | `s` | Sec. TODO(author) |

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
(see `artifact/cases/README.md` for the format of a GR(1) control problem in MTSA).
Then:

```bash
ARTIFACT_NATIVE=1 ./artifact.sh full --cases 'cases/MYFAM/*.lts'
```

With Docker, the cases are inside the image: rebuild it with `./build_image.sh`
(needs network for the base image) and run the same command without
`ARTIFACT_NATIVE=1`, or mount your folder without rebuilding:
`docker run --rm -v "$PWD/results:/artifact/results" -v "$PWD/mycases:/artifact/cases/MYFAM" tacas27-gr1:1.0 full --cases 'cases/MYFAM/*.lts'`.

The naming `<FAMILY>-<n>-<k>` is what lets the runner skip dominated instances and
lets `make_results.py` group results by family. Any other name works too (no
skipping, family = folder name).

### 8.3 Using MTSA directly

```bash
./artifact.sh shell
java -Xmx6g -cp jar/mtsa.jar:jar/javabdd.jar ltsa.ui.LTSABatch -i cases/DP/DP-3.lts -c DirectedController
```
TODO(author): one sentence on the options of LTSABatch and the GUI (`java -jar jar/mtsa.jar`).

### 8.4 Rebuilding MTSA from source

```bash
tar xzf source/mtsa-*.tar.gz && cd mtsa
mvn -q package -DskipTests          # Java 21 + Maven 3.9
cp target/mtsa-*-all.jar ../artifact/jar/mtsa.jar
cp lib/javabdd-*.jar ../artifact/jar/javabdd.jar
```
TODO(author): check paths and say where the compositional GR(1) algorithm lives in the source
(package/classes), so it can be read alongside Section TODO(author) of the paper.

### 8.5 Code of the scripts

`run.py` (runner), `make_results.py` (tables, figure) and `estimate.py` use only the
Python standard library (matplotlib only for the plot) and are documented in their
headers (`python3 artifact/run.py --help`). The runner works with any MTSA batch
command: the command line, the metrics read from MTSA's output and the engines are all
in `configs/base.toml`.

## 9. License

See `LICENSE`. MTSA: TODO(author). Scripts of this artifact: MIT.
