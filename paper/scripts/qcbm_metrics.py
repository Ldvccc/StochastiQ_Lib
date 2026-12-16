r"""Re-run every QCBM training of the grid and record all paper metrics.

The grid CSVs store TVD, KL and Hellinger but not the trained distributions,
which MMD and the pairwise-marginal error need. Training is deterministic
given (problem, configuration, seed), so re-running reproduces the grid
exactly; the script checks this on TVD for every run.

Outputs (resumable: finished runs are skipped):

- ``data/paper/qcbm_metrics.csv``: one row per run with all metrics;
- ``data/paper/qcbm_probs.csv.gz``: the trained probability vectors
  (float32, space separated), so that further metrics need no retraining.

    .venv\Scripts\python -X utf8 paper\scripts\qcbm_metrics.py --workers 10
"""

import argparse
import gzip
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "api"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from metrics import NAMES, all_metrics  # noqa: E402

KEY = ["problem", "ansatz", "layers", "loss", "optimizer", "seed"]
_PROBLEMS = None


def problems() -> dict:
    global _PROBLEMS
    if _PROBLEMS is None:
        from stochastiq_api.ml.validation import validation_problems

        _PROBLEMS = {p["name"]: p for p in validation_problems(suite="all")}
    return _PROBLEMS


def run(task) -> tuple[dict, str]:
    from stochastiq_api.ml.validation import TRAINING
    from stochastiq_api.runner import _training

    problem, ansatz, layers, loss, optimizer, seed, grid_tvd = task
    p = problems()[problem]
    params = {
        "ansatz": ansatz, "n_qubits": p["n_qubits"], "layers": int(layers), "problem_family": p["family"],
        "target": p["target"], "loss": loss, "optimizer": optimizer, "seed": int(seed), **TRAINING,
    }
    out = _training(params)
    probs = np.asarray(out["probabilities"], dtype=float)
    row = dict(zip(KEY, (problem, ansatz, int(layers), loss, optimizer, int(seed))))
    row.update(all_metrics(p["target"], probs))
    row["grid_tvd"] = float(grid_tvd)
    key = "|".join(str(row[k]) for k in KEY)
    return row, key + "," + " ".join(f"{x:.7g}" for x in probs.astype(np.float32))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--grids", nargs="+", default=[str(ROOT / "data/validation/grid.csv"), str(ROOT / "data/paper/grid_seeds.csv")])
    parser.add_argument("--out", default=str(ROOT / "data/paper/qcbm_metrics.csv"))
    parser.add_argument("--probs", default=str(ROOT / "data/paper/qcbm_probs.csv.gz"))
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)

    grid = pd.concat([pd.read_csv(g) for g in args.grids if Path(g).exists()], ignore_index=True)
    grid = grid.drop_duplicates(KEY)
    out = Path(args.out)
    done = set()
    if out.exists():
        prev = pd.read_csv(out)
        done = set(map(tuple, prev[KEY].astype(str).values))
    tasks = [
        (r.problem, r.ansatz, int(r.layers), r.loss, r.optimizer, int(r.seed), r.tvd)
        for r in grid.itertuples(index=False)
        if tuple(map(str, (r.problem, r.ansatz, int(r.layers), r.loss, r.optimizer, int(r.seed)))) not in done
    ]
    # Largest problems first, so that the end of the run is not one long task.
    sizes = {name: p["n_qubits"] for name, p in problems().items()}
    tasks.sort(key=lambda t: -sizes[t[0]])
    print(f"{len(grid)} runs in the grid, {len(done)} already done, {len(tasks)} to run", flush=True)

    start = time.time()
    buffer, lines, mismatches = [], [], 0
    header = not out.exists()

    def flush():
        nonlocal buffer, lines, header
        if buffer:
            pd.DataFrame(buffer).to_csv(out, mode="a", header=header, index=False)
            header = False
            with gzip.open(args.probs, "at", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            buffer, lines = [], []

    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(run, t) for t in tasks]
        for i, fut in enumerate(as_completed(futures), 1):
            row, line = fut.result()
            if abs(row["tvd"] - row["grid_tvd"]) > 1e-9:
                mismatches += 1
            buffer.append(row)
            lines.append(line)
            if i % 250 == 0 or i == len(tasks):
                flush()
                print(f"{i}/{len(tasks)} in {(time.time() - start) / 60:.1f} min, TVD mismatches: {mismatches}", flush=True)
    flush()
    print(f"done, TVD mismatches with the grid: {mismatches}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
