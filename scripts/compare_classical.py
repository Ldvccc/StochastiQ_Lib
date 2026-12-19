r"""QCBM contre références classiques fortes, à budget de paramètres égal, sur les 50 problèmes de validation.

Pour chaque problème de ``data/validation/grid.csv`` (126 configurations
entraînées) et chaque nombre de paramètres de circuit rencontré, les
références classiques sont ajustées avec ce budget
(``classical_baselines(target, max_parameters=…)``) : marginales, Chow-Liu,
modèle autorégressif, MPS, RBM et, si elle tient dans le budget, la table
exacte. On compare ensuite :

1. la meilleure configuration QCBM du problème à la meilleure référence
   d'au plus autant de paramètres qu'elle (règle des 10 % : le QCBM gagne si
   sa TVD est inférieure à 0,9 × la TVD classique, perd au-delà de 1,1 ×) ;
2. la même chose avec les seules références simples (marginales et
   Chow-Liu), c'est-à-dire l'ancien protocole ;
3. chaque configuration à la meilleure référence de son budget.

Sorties : ``data/validation/classical/per_problem.csv``, ``per_budget.csv``,
``summary.json`` et ``table.md``. Durée : quelques minutes avec 8 processus.

    .venv\Scripts\python -X utf8 scripts\compare_classical.py --workers 8
"""

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import os

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

# Expérience de recherche au-delà de 8 qubits (Ising 9-10, décembre 2026) : la variable relève la limite
# de la bibliothèque dans ce script et ses processus de calcul seulement, jamais dans le produit.
if os.environ.get("STOCHASTIQ_RESEARCH_MAX_QUBITS"):
    import stochastiq.distributions as _distributions

    _distributions.MAX_QUBITS = int(os.environ["STOCHASTIQ_RESEARCH_MAX_QUBITS"])
RELATIVE = 0.1


def fit(task) -> list[dict]:
    """Références d'un problème pour un budget : une ligne par référence."""
    from stochastiq import classical_baselines

    name, target, budget = task
    baselines = classical_baselines(target, max_parameters=budget)
    return [
        {"problem": name, "budget": budget, "baseline": b, "tvd": r["metrics"]["tvd"], "n_parameters": r["n_parameters"]}
        for b, r in baselines.items()
    ]


def outcome(qcbm: float, classical: float) -> str:
    if qcbm < (1 - RELATIVE) * classical:
        return "qcbm"
    if qcbm > (1 + RELATIVE) * classical:
        return "classical"
    return "equivalent"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--grid", default=str(ROOT / "data/validation/grid.csv"))
    parser.add_argument("--out", default=str(ROOT / "data/validation/classical"))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--suite", choices=["all", "applied"], default="all", help="jeu de problèmes (applied : campagne de janvier 2027)")
    parser.add_argument("--qubits", type=int, nargs="+", default=None, help="tailles à charger (par défaut : 4 à 8 pour applied, 3 à 6 sinon)")
    args = parser.parse_args(argv)

    from stochastiq_api.ml.validation import validation_problems
    from stochastiq_api.runner import make_circuit

    grid = pd.read_csv(args.grid)
    problems = {p["name"]: p for p in validation_problems(qubits=args.qubits or ((4, 5, 6, 7, 8) if args.suite == "applied" else (3, 4, 5, 6)), suite=args.suite)}
    grid = grid[grid["problem"].isin(problems)].copy()
    grid = grid.groupby(["problem", "problem_family", "n_qubits", "ansatz", "layers", "loss", "optimizer"], as_index=False)["tvd"].mean()
    sizes = {}
    for (ansatz, n, layers) in grid[["ansatz", "n_qubits", "layers"]].drop_duplicates().itertuples(index=False):
        sizes[(ansatz, n, layers)] = make_circuit(ansatz, int(n), int(layers)).num_parameters
    grid["n_parameters"] = [sizes[(a, n, l)] for a, n, l in grid[["ansatz", "n_qubits", "layers"]].itertuples(index=False)]

    tasks = sorted({(p, int(b)) for p, b in grid[["problem", "n_parameters"]].itertuples(index=False)})
    print(f"{len(problems)} problèmes, {len(tasks)} couples (problème, budget) à ajuster…", flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = [r for chunk in pool.map(fit, [(p, problems[p]["target"], b) for p, b in tasks]) for r in chunk]
    fits = pd.DataFrame(rows)
    best = fits.loc[fits.groupby(["problem", "budget"])["tvd"].idxmin()].set_index(["problem", "budget"])
    simple = fits[fits["baseline"].isin(["independent", "chow_liu"])]
    best_simple = simple.loc[simple.groupby(["problem", "budget"])["tvd"].idxmin()].set_index(["problem", "budget"])

    grid["classical_tvd"] = [best.loc[(p, b), "tvd"] for p, b in grid[["problem", "n_parameters"]].itertuples(index=False)]
    grid["classical"] = [best.loc[(p, b), "baseline"] for p, b in grid[["problem", "n_parameters"]].itertuples(index=False)]
    grid["outcome"] = [outcome(q, c) for q, c in grid[["tvd", "classical_tvd"]].itertuples(index=False)]

    records = []
    for name, part in grid.groupby("problem", sort=False):
        top = part.loc[part["tvd"].idxmin()]
        key = (name, int(top["n_parameters"]))
        n = int(top["n_qubits"])
        records.append(
            {
                "problem": name, "family": top["problem_family"], "n_qubits": n,
                "best_qcbm": f"{top['ansatz']}, {int(top['layers'])} layer(s), {str(top['loss']).upper()}/{top['optimizer']}",
                "qcbm_tvd": float(top["tvd"]), "qcbm_parameters": int(top["n_parameters"]), "table_parameters": 2**n - 1,
                "classical": best.loc[key, "baseline"], "classical_tvd": float(best.loc[key, "tvd"]),
                "classical_parameters": int(best.loc[key, "n_parameters"]),
                "outcome": outcome(float(top["tvd"]), float(best.loc[key, "tvd"])),
                "simple_classical": best_simple.loc[key, "baseline"], "simple_classical_tvd": float(best_simple.loc[key, "tvd"]),
                "outcome_simple": outcome(float(top["tvd"]), float(best_simple.loc[key, "tvd"])),
            }
        )
    per_problem = pd.DataFrame(records)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    per_problem.to_csv(out / "per_problem.csv", index=False)
    fits.to_csv(out / "per_budget.csv", index=False)

    def counts(series: pd.Series) -> dict:
        return {k: int((series == k).sum()) for k in ("qcbm", "equivalent", "classical")}

    below_table = per_problem[per_problem["qcbm_parameters"] < per_problem["table_parameters"]]
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "n_problems": int(len(per_problem)),
        "relative_margin": RELATIVE,
        "best_qcbm_vs_simple": counts(per_problem["outcome_simple"]),
        "best_qcbm_vs_strong": counts(per_problem["outcome"]),
        "best_qcbm_vs_strong_below_table": {"n_problems": int(len(below_table)), **counts(below_table["outcome"])},
        "best_qcbm_parameters_at_least_table": int((per_problem["qcbm_parameters"] >= per_problem["table_parameters"]).sum()),
        "winning_classical": per_problem["classical"].value_counts().to_dict(),
        "all_configurations_vs_strong": counts(grid["outcome"]),
        "by_qubits": {
            str(n): {"n_problems": int(len(part)), **counts(part["outcome"]), "simple": counts(part["outcome_simple"])}
            for n, part in per_problem.groupby("n_qubits")
        },
        "by_family": {str(f): {"n_problems": int(len(part)), **counts(part["outcome"])} for f, part in per_problem.groupby("family")},
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    s, f = summary["best_qcbm_vs_simple"], summary["best_qcbm_vs_strong"]
    lines = [
        "| Meilleure QCBM du problème, comparée à… | QCBM meilleure (> 10 %) | Équivalentes | Classique meilleur |",
        "|---|---|---|---|",
        f"| références simples (marginales, Chow-Liu) | {s['qcbm']} | {s['equivalent']} | {s['classical']} |",
        f"| références fortes, même budget de paramètres | {f['qcbm']} | {f['equivalent']} | {f['classical']} |",
        "",
        "| Qubits | Problèmes | QCBM meilleure | Équivalentes | Classique meilleur |",
        "|---|---|---|---|---|",
    ]
    lines += [f"| {n} | {b['n_problems']} | {b['qcbm']} | {b['equivalent']} | {b['classical']} |" for n, b in summary["by_qubits"].items()]
    (out / "table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(json.dumps({k: summary[k] for k in ("best_qcbm_parameters_at_least_table", "winning_classical", "all_configurations_vs_strong", "best_qcbm_vs_strong_below_table")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
