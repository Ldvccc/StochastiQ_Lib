r"""Does the verdict depend on the metric? QCBM vs classical baselines for every paper metric.

Step 1 (``fit``): refit the classical baselines of every (problem, parameter
budget) pair met in the grid, exactly as ``scripts/compare_classical.py``
does, and evaluate each fitted model with every metric of ``metrics.py``.
Output: ``data/paper/metrics/classical_fits.csv``.

Step 2 (``analyse``): with ``data/paper/qcbm_metrics.csv`` (from
``qcbm_metrics.py``), for every metric m:

- the best QCBM of each problem is the configuration with the lowest
  seed-averaged m, and it is compared with the best classical model (lowest
  m) having at most as many parameters, with the same 10% rule as for TVD;
- the same against the simple baselines only;
- every configuration against the best strong baseline of its budget.

It also measures how much the design conclusions depend on the metric: the
Spearman correlation between the rankings of the 126 configurations under TVD
and under m, and the share of problems whose best configuration uses Adam,
three layers, or the KL loss under m.
Output: ``data/paper/metrics/per_problem.csv`` and ``summary.json``.

    .venv\Scripts\python -X utf8 paper\scripts\metric_robustness.py fit --workers 4
    .venv\Scripts\python -X utf8 paper\scripts\metric_robustness.py analyse
"""

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "api"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from metrics import NAMES, all_metrics  # noqa: E402

OUT = ROOT / "data/paper/metrics"
CONFIG = ["ansatz", "layers", "loss", "optimizer"]
RELATIVE = 0.1
SIMPLE = ("independent", "chow_liu")


def outcome(qcbm: float, classical: float) -> str:
    if qcbm < (1 - RELATIVE) * classical:
        return "qcbm"
    if qcbm > (1 + RELATIVE) * classical:
        return "classical"
    return "equivalent"


def fit_one(task) -> list[dict]:
    from stochastiq import classical_baselines

    name, target, budget = task
    return [
        {"problem": name, "budget": budget, "baseline": b, "n_parameters": r["n_parameters"], **all_metrics(target, r["probabilities"])}
        for b, r in classical_baselines(target, max_parameters=budget).items()
    ]


def parameter_counts(frame: pd.DataFrame) -> dict:
    from stochastiq_api.runner import make_circuit

    keys = frame[["ansatz", "n_qubits", "layers"]].drop_duplicates()
    return {(a, int(n), int(l)): make_circuit(a, int(n), int(l)).num_parameters for a, n, l in keys.itertuples(index=False)}


def fit(args) -> int:
    from stochastiq_api.ml.validation import validation_problems

    problems = {p["name"]: p for p in validation_problems(suite="all")}
    grid = pd.read_csv(ROOT / "data/validation/grid.csv")
    grid = grid[grid["problem"].isin(problems)]
    sizes = parameter_counts(grid)
    tasks = sorted({(p, sizes[(a, int(n), int(l))]) for p, a, n, l in grid[["problem", "ansatz", "n_qubits", "layers"]].itertuples(index=False)})
    print(f"{len(tasks)} (problem, budget) pairs to fit", flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = [r for chunk in pool.map(fit_one, [(p, problems[p]["target"], b) for p, b in tasks]) for r in chunk]
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / "classical_fits.csv", index=False)
    print(f"written {OUT / 'classical_fits.csv'}")
    return 0


def counts(series: pd.Series) -> dict:
    return {k: int((series == k).sum()) for k in ("qcbm", "equivalent", "classical")}


def analyse(args) -> int:
    from scipy.stats import spearmanr

    runs = pd.read_csv(ROOT / "data/paper/qcbm_metrics.csv")
    grid = pd.read_csv(ROOT / "data/validation/grid.csv")[["problem", "problem_family", "n_qubits"]].drop_duplicates()
    seeds_per_config = runs.groupby(["problem", *CONFIG])["seed"].nunique()
    n_seeds = int(seeds_per_config.max())
    if (seeds_per_config < n_seeds).any():
        print(f"warning: {int((seeds_per_config < n_seeds).sum())} configurations have fewer than {n_seeds} seeds", file=sys.stderr)
    mean = runs.groupby(["problem", *CONFIG], as_index=False)[list(NAMES)].mean().merge(grid, on="problem")
    sizes = parameter_counts(mean)
    mean["n_parameters"] = [sizes[(a, int(n), int(l))] for a, n, l in mean[["ansatz", "n_qubits", "layers"]].itertuples(index=False)]
    fits = pd.read_csv(OUT / "classical_fits.csv")

    records, summary = [], {"n_seeds": n_seeds, "relative_margin": RELATIVE, "metrics": {}}
    for m in NAMES:
        best = fits.loc[fits.groupby(["problem", "budget"])[m].idxmin()].set_index(["problem", "budget"])
        simple = fits[fits["baseline"].isin(SIMPLE)]
        best_simple = simple.loc[simple.groupby(["problem", "budget"])[m].idxmin()].set_index(["problem", "budget"])
        every = [outcome(q, best.loc[(p, b), m]) for p, b, q in mean[["problem", "n_parameters", m]].itertuples(index=False)]
        rows = []
        for name, part in mean.groupby("problem", sort=False):
            top = part.loc[part[m].idxmin()]
            key = (name, int(top["n_parameters"]))
            rows.append({
                "metric": m, "problem": name, "family": top["problem_family"], "n_qubits": int(top["n_qubits"]),
                "best_qcbm": f"{top['ansatz']}, {int(top['layers'])} layer(s), {str(top['loss']).upper()}/{top['optimizer']}",
                "ansatz": top["ansatz"], "layers": int(top["layers"]), "loss": top["loss"], "optimizer": top["optimizer"],
                "qcbm": float(top[m]), "qcbm_parameters": int(top["n_parameters"]), "table_parameters": 2 ** int(top["n_qubits"]) - 1,
                "classical": best.loc[key, "baseline"], "classical_value": float(best.loc[key, m]),
                "outcome": outcome(float(top[m]), float(best.loc[key, m])),
                "simple_classical": best_simple.loc[key, "baseline"], "simple_value": float(best_simple.loc[key, m]),
                "outcome_simple": outcome(float(top[m]), float(best_simple.loc[key, m])),
            })
        per = pd.DataFrame(rows)
        records.append(per)
        rho = [
            spearmanr(part["tvd"], part[m]).statistic
            for _, part in mean.groupby("problem")
        ]
        below = per[per["qcbm_parameters"] < per["table_parameters"]]
        summary["metrics"][m] = {
            "vs_simple": counts(per["outcome_simple"]),
            "vs_strong": counts(per["outcome"]),
            "vs_strong_below_table": {"n_problems": int(len(below)), **counts(below["outcome"])},
            "all_configurations_vs_strong": counts(pd.Series(every)),
            "qcbm_win_problems": per.loc[per["outcome"] == "qcbm", "problem"].tolist(),
            "winning_classical": per["classical"].value_counts().to_dict(),
            "spearman_with_tvd_median": float(np.median(rho)),
            "spearman_with_tvd_min": float(np.min(rho)),
            "best_adam": float((per["optimizer"] == "adam").mean()),
            "best_three_layers": float((per["layers"] == 3).mean()),
            "best_kl": float((per["loss"] == "kl").mean()),
            "best_ansatz": per["ansatz"].value_counts(normalize=True).round(3).to_dict(),
        }
    per_problem = pd.concat(records, ignore_index=True)
    # Same best configuration as under TVD?
    ref = per_problem[per_problem["metric"] == "tvd"].set_index("problem")["best_qcbm"]
    for m in NAMES:
        part = per_problem[per_problem["metric"] == m].set_index("problem")["best_qcbm"]
        summary["metrics"][m]["same_best_as_tvd"] = float((part == ref.loc[part.index]).mean())
    per_problem.to_csv(OUT / "per_problem.csv", index=False)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    for m, s in summary["metrics"].items():
        print(f"{m:10s} simple {s['vs_simple']}  strong {s['vs_strong']}  rho {s['spearman_with_tvd_median']:.2f}  "
              f"adam {s['best_adam']:.0%} L3 {s['best_three_layers']:.0%} KL {s['best_kl']:.0%} same-best {s['same_best_as_tvd']:.0%}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="step", required=True)
    f = sub.add_parser("fit")
    f.add_argument("--workers", type=int, default=4)
    sub.add_parser("analyse")
    args = parser.parse_args(argv)
    return fit(args) if args.step == "fit" else analyse(args)


if __name__ == "__main__":
    sys.exit(main())
