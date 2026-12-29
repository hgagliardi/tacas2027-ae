# Results reported in the paper

`full/` is the run of `./artifact.sh full` whose numbers appear in the paper
(Intel i7-7700 @ 3.60 GHz, 8 GB RAM, 15-minute timeout):

- `results.csv`: one row per execution (same format as your runs)
- `logs/`: output of MTSA for each execution
- `summary/`: the figure and tables of the paper, built by `make_results.py`
- `env.txt`, `VERSION`: machine and jar of that run

Every run of the artifact compares itself with `full/results.csv` on the instances it
ran (`summary/comparison.csv`).
