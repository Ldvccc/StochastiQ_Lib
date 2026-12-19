"""Validation reproductible du recommandeur V0 (étape 5) : grille exhaustive puis leave-one-out.

1. ``build`` : vérité terrain. Chaque configuration de l'espace de recherche
   (7 ansatz × 1 à 3 couches × pertes KL et MMD × optimiseurs Adam, SPSA et
   COBYLA, soit 126 configurations) est entraînée en simulation exacte
   (200 itérations, pas 0,1) sur les problèmes de validation de 3 à 6 qubits
   (``--suite`` : « gaussian », 24 gaussiennes et mélanges ; « diverse », 26
   log-normales, Ising, bits indépendants, distributions creuses et
   Bars-and-Stripes ; « all », les 50, par défaut), pour chaque graine. Les lignes
   sont ajoutées au fil de l'eau à ``data/validation/grid.csv`` : on peut
   interrompre et relancer, les configurations faites sont sautées.
   Avant le calcul, la durée est estimée (quelques configurations par nombre
   de qubits, ou les durées déjà mesurées dans le CSV) ; au-delà de 2 h, le
   script s'arrête et demande l'accord de l'auteur (``--yes`` pour lancer).
2. ``evaluate`` : leave-one-out (``stochastiq_api.ml.validation``), puis
   ``per_problem.csv``, ``summary.json``, ``table.md`` et les figures
   ``figures/topk.png``, ``figures/regret.png`` et ``figures/compromis.png``
   dans ``data/validation``.

Utilisation, depuis la racine du dépôt (PowerShell) :

    .venv\\Scripts\\python scripts\\validate_recommender.py build --measure
    .venv\\Scripts\\python scripts\\validate_recommender.py build --workers 4
    .venv\\Scripts\\python scripts\\validate_recommender.py evaluate --k 3

Tout est déterministe (graines fixées, tirage de l'échantillon de mesure
avec une graine fixe) : relancer donne les mêmes chiffres.
"""

import os

# Un seul fil de calcul par processus : avec plusieurs processus (--workers), les bibliothèques
# d'algèbre linéaire lancent chacune leurs propres fils, ce qui fait planter des processus sous
# Windows (violation d'accès, « BrokenProcessPool » ; constaté le 18/12/2026 à 6 et 10 processus).
for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "RAYON_NUM_THREADS"):
    os.environ.setdefault(_var, "1")

import argparse
import json
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "validation"
LIMIT_SECONDS = 2 * 3600
MEASURE_PER_QUBITS = 3
CURVE_K = range(1, 11)
COLUMNS = [
    "problem", "problem_family", "n_qubits", "problem_entropy", "problem_mean_mi", "problem_max_mi", "problem_support",
    "problem_max_probability", "ansatz", "layers", "loss", "optimizer", "seed", "mode", "backend", "tvd", "kl",
    "hellinger", "fidelity", "best_classical_tvd", "wall_time_s", "n1q_transpiled", "n2q_transpiled", "depth_transpiled",
    "qpu_time_s", "library_version",
]


def task_key(problem: str, config: dict, seed: int) -> str:
    return f"{problem}|{config['ansatz']}|{int(config['layers'])}|{config['loss']}|{config['optimizer']}|{int(seed)}"


def compute(task) -> dict:
    """Entraîne une configuration (dans un processus séparé)."""
    from stochastiq_api.ml.validation import run_config

    problem, config, seed = task
    start = time.perf_counter()
    row = run_config(problem, config, seed)
    row["wall_time_s"] = row.get("wall_time_s") or time.perf_counter() - start
    return {col: row.get(col) for col in COLUMNS}


def append(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=COLUMNS).to_csv(path, mode="a", header=not path.exists(), index=False)


def estimate(tasks, done: pd.DataFrame, workers: int) -> tuple[float, dict]:
    """Durée estimée (s) : médiane mesurée par nombre de qubits (robuste aux mises en veille) × tâches restantes / processus."""
    per_qubits = done.groupby("n_qubits")["wall_time_s"].median().to_dict() if len(done) else {}
    counts: dict[int, int] = {}
    for problem, _, _ in tasks:
        counts[problem["n_qubits"]] = counts.get(problem["n_qubits"], 0) + 1
    missing = [n for n in counts if n not in per_qubits]
    if missing:
        raise RuntimeError(f"Pas de durée mesurée pour {missing} qubits : lancez d'abord « build --measure ».")
    total = sum(per_qubits[n] * c for n, c in counts.items()) / max(1, workers)
    return total, counts


def build(args) -> int:
    from stochastiq_api.ml.validation import config_space, validation_problems

    grid = Path(args.grid)
    done = pd.read_csv(grid) if grid.exists() else pd.DataFrame(columns=COLUMNS)
    finished = {task_key(r["problem"], r, r["seed"]) for _, r in done.iterrows()}
    problems = validation_problems(args.qubits, args.suite)
    if args.family:
        problems = [p for p in problems if p["family"] in args.family]
    space = config_space(layers=args.layers)
    tasks = [(p, c, s) for p in problems for c in space for s in args.seeds if task_key(p["name"], c, s) not in finished]
    print(f"{len(problems)} problèmes × {len(space)} configurations × {len(args.seeds)} graine(s) : {len(tasks)} entraînement(s) restant(s).")
    if not tasks:
        return 0
    if args.measure or not set(done["n_qubits"]) >= set(args.qubits):
        rng = random.Random(0)
        sample = []
        for n in args.qubits:
            pool = [t for t in tasks if t[0]["n_qubits"] == n]
            sample += rng.sample(pool, min(MEASURE_PER_QUBITS, len(pool)))
        print(f"Mesure sur {len(sample)} configuration(s)…")
        rows = [compute(t) for t in sample]
        append(grid, rows)
        done = pd.concat([done, pd.DataFrame(rows)], ignore_index=True)
        sampled = {id(t) for t in sample}
        tasks = [t for t in tasks if id(t) not in sampled]
    seconds, counts = estimate(tasks, done, args.workers)
    print(f"Estimation : {seconds / 60:.0f} min avec {args.workers} processus ({', '.join(f'{c} à {n} qubits' for n, c in sorted(counts.items()))}).")
    if args.measure:
        return 0
    if seconds > LIMIT_SECONDS and not args.yes:
        print("Plus de 2 h : demandez l'accord de l'auteur, puis relancez avec --yes (ou réduisez --qubits, --layers ou --seeds).")
        return 2
    if args.limit:
        tasks = tasks[: args.limit]
    start, completed = time.perf_counter(), 0
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(compute, t) for t in tasks]
        for future in as_completed(futures):
            append(grid, [future.result()])
            completed += 1
            if completed % 25 == 0 or completed == len(tasks):
                elapsed = time.perf_counter() - start
                print(f"{completed}/{len(tasks)} en {elapsed / 60:.1f} min", flush=True)
    return 0


@lru_cache(maxsize=None)
def circuits(config: tuple, n_qubits: int) -> int:
    from stochastiq.backends import training_circuits
    from stochastiq_api.runner import make_circuit

    ansatz, layers, _, optimizer = config
    return training_circuits(optimizer, make_circuit(ansatz, n_qubits, int(layers)).num_parameters, 200)


def evaluate(args) -> int:
    import stochastiq
    from stochastiq_api.ml.validation import leave_one_out, summarize

    grid = Path(args.grid)
    if not grid.exists():
        print(f"{grid} absent : lancez d'abord « build ».")
        return 1
    from stochastiq_api.ml.validation import validation_problems

    frame = pd.read_csv(grid)
    names = {p["name"] for p in validation_problems(suite=args.suite)}
    frame = frame[frame["problem"].isin(names)]
    if frame.empty:
        print(f"Aucune ligne du jeu « {args.suite} » dans {grid} : lancez « build --suite {args.suite} ».")
        return 1
    complete = frame.groupby("problem").size()
    out = Path(args.out)
    (out / "figures").mkdir(parents=True, exist_ok=True)
    options = {"neighbors": args.neighbors, "near": args.near, "uncertainty_threshold": args.uncertainty_threshold, "tie": args.tie, "ranking": args.ranking}
    records = leave_one_out(frame, top_k=args.k, circuits_of=circuits, **options)
    summary = summarize(records, args.k, args.near, args.tie)
    curve = []
    for k in CURVE_K:
        part = leave_one_out(frame, top_k=k, circuits_of=circuits, **options)
        curve.append(
            {
                "k": k,
                "topk_accuracy": float(part["topk_hit"].mean()),
                "mean_regret_tvd_topk": float(part["regret_tvd_topk"].mean()),
                "avoided_fraction": float(part["avoided_fraction"].mean()),
                "circuits_avoided_fraction": float(part["circuits_avoided_fraction"].mean()),
                "rule_topk_accuracy": float(part["rule_topk_hit"].mean()),
                "rule_mean_regret_tvd_topk": float(part["rule_regret_tvd_topk"].mean()),
            }
        )
    summary.update(
        {
            "curve": curve,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "library_version": stochastiq.__version__,
            "suite": args.suite,
            "grid": {
                "rows": int(len(frame)),
                "problems": int(frame["problem"].nunique()),
                "configs_per_problem": int(complete.median()),
                "seeds": sorted(int(s) for s in frame["seed"].dropna().unique()),
                "qubits": sorted(int(n) for n in frame["n_qubits"].unique()),
            },
            "options": options,
            "per_problem": records[
                ["problem", "family", "n_qubits", "n_optimal", "best", "best_tvd", "recommended", "regret_tvd", "rank", "top1_hit", "topk_hit", "rule_regret_tvd", "random_regret_tvd", "insufficient"]
            ].to_dict(orient="records"),
        }
    )
    records.to_csv(out / "per_problem.csv", index=False)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, allow_nan=False, default=str), encoding="utf-8")
    table = markdown_table(summary)
    (out / "table.md").write_text(table, encoding="utf-8")
    print(table)
    try:
        figures(records, summary, out / "figures")
    except ImportError:
        print("matplotlib absent : figures non produites (pip install matplotlib).")
    print(f"Résultats dans {out}.")
    return 0


def pct(value) -> str:
    return "n/a" if value is None else f"{100 * value:.0f} %"


def num(value, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}".replace(".", ",")


def markdown_table(summary: dict) -> str:
    k = summary["top_k"]
    lines = [
        f"| Indicateur | Recommandeur V0 (ordre « {summary['options']['ranking']} ») | Règle fixe | Hasard |",
        "|---|---|---|---|",
    ]
    o = summary["overall"]
    lines += [
        f"| Top-1 (configuration optimale, à {num(summary['tie'], 3)} près) | {pct(o['top1_accuracy'])} | {pct(o['rule_top1_accuracy'])} | {pct(o['random_top1_accuracy'])} |",
        f"| Top-{k} | {pct(o['topk_accuracy'])} | {pct(o['rule_topk_accuracy'])} | |",
        f"| Quasi optimal (regret ≤ {num(summary['near'], 2)}) | {pct(o['near_optimal_rate'])} | | |",
        f"| Regret moyen en TVD (top-1) | {num(o['mean_regret_tvd'])} | {num(o['rule_mean_regret_tvd'])} | {num(o['random_mean_regret_tvd'])} |",
        f"| Regret médian / maximal en TVD | {num(o['median_regret_tvd'])} / {num(o['max_regret_tvd'])} | | |",
        f"| Regret moyen en TVD (meilleure des {k}) | {num(o['mean_regret_tvd_topk'])} | {num(o['rule_mean_regret_tvd_topk'])} | |",
        f"| Regret moyen en fidélité | {num(o['mean_regret_fidelity'])} | | |",
        f"| Entraînements évités (top-{k} au lieu de l'exhaustif) | {pct(o['avoided_fraction'])} | | |",
        f"| Circuits évalués évités | {pct(o['circuits_avoided_fraction'])} | | |",
    ]
    c = summary["confident"]
    lines += [
        "",
        f"Recommandations jugées fiables (incertitude sous le seuil) : {pct(c['share'])} des problèmes ; "
        f"top-1 {pct(c['top1_accuracy'])}, regret moyen {num(c['mean_regret_tvd'])}.",
        "",
        "| Qubits | Problèmes | Top-1 | Top-" + str(k) + " | Regret moyen V0 | Regret moyen règle fixe |",
        "|---|---|---|---|---|---|",
    ]
    for n, b in summary["by_qubits"].items():
        lines.append(f"| {n} | {b['n_problems']} | {pct(b['top1_accuracy'])} | {pct(b['topk_accuracy'])} | {num(b['mean_regret_tvd'])} | {num(b['rule_mean_regret_tvd'])} |")
    lines += ["", "| Famille | Problèmes | Top-1 | Top-" + str(k) + " | Regret moyen V0 |", "|---|---|---|---|---|"]
    names = {
        "gaussian": "gaussiennes", "gaussian_mixture": "mélanges de gaussiennes", "lognormal": "log-normales",
        "ising_boltzmann": "Ising", "independent_bits": "bits indépendants", "sparse_random": "creuses aléatoires",
        "bars_and_stripes": "Bars-and-Stripes",
    }
    for f, b in summary["by_family"].items():
        lines.append(f"| {names.get(f, f)} | {b['n_problems']} | {pct(b['top1_accuracy'])} | {pct(b['topk_accuracy'])} | {num(b['mean_regret_tvd'])} |")
    return "\n".join(lines) + "\n"


# ---- Figures (matplotlib) : V0 en violet, règle fixe en corail, hasard en référence grise pointillée ----

VIOLET, CORAL, GREY, INK, MUTED, GRID = "#5b4bff", "#d42a45", "#8a8ca3", "#14163f", "#585b7a", "#e1dfee"


def _axes(ax, title: str, xlabel: str, ylabel: str | None):
    ax.set_title(title, loc="left", color=INK, fontsize=12)
    ax.set_xlabel(xlabel, color=MUTED)
    if ylabel:
        ax.set_ylabel(ylabel, color=MUTED)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED)


def figures(records: pd.DataFrame, summary: dict, folder: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    decimal = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))
    percent = matplotlib.ticker.FuncFormatter(lambda v, _: f"{100 * v:.0f} %")
    curve = pd.DataFrame(summary["curve"])
    n_configs = float(records["n_configs"].mean())

    # 1. Top-k : part des problèmes dont la meilleure configuration est dans les k premières recommandées.
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=150)
    ax.plot(curve["k"], curve["topk_accuracy"], color=VIOLET, linewidth=2, marker="o", markersize=7, label="Recommandeur V0")
    # Hasard : probabilité qu'au moins une des k configurations tirées sans remise soit optimale (à la tolérance près).
    from math import comb

    chance = [
        sum(1 - comb(int(n - m), k) / comb(int(n), k) for n, m in zip(records["n_configs"], records["n_optimal"])) / len(records)
        for k in curve["k"]
    ]
    ax.plot(curve["k"], chance, color=GREY, linewidth=1.5, linestyle="--", label="Hasard (espérance)")
    ax.plot(curve["k"], curve["rule_topk_accuracy"], color=CORAL, linewidth=1.5, marker="s", markersize=6, label="Règle fixe (classement par rang moyen)")
    last = curve.iloc[-1]
    ax.annotate(f"{100 * last['topk_accuracy']:.0f} %", (last["k"], last["topk_accuracy"]), textcoords="offset points", xytext=(6, 0), va="center", color=INK, fontsize=9)
    _axes(ax, "Meilleure configuration trouvée parmi les k premières (leave-one-out)", "k (configurations entraînées)", "Problèmes")
    ax.set_ylim(0, 1.05)
    ax.yaxis.set_major_formatter(percent)
    ax.set_xticks(list(curve["k"]))
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(folder / "topk.png")
    plt.close(fig)

    # 2. Regret par problème (top-1) : V0 et règle fixe (le hasard, de 0,1 à 0,4, est dans le tableau).
    ordered = records.sort_values(["n_qubits", "family", "problem"]).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(7.5, 0.32 * len(ordered) + 1.4), dpi=150)
    y = range(len(ordered))
    ax.scatter(ordered["rule_regret_tvd"], y, marker="s", s=36, color=CORAL, edgecolors="white", linewidths=1, label="Règle fixe", zorder=3)
    ax.scatter(ordered["regret_tvd"], y, marker="o", s=44, color=VIOLET, edgecolors="white", linewidths=1, label="Recommandeur V0", zorder=4)
    ax.set_yticks(list(y))
    ax.set_yticklabels(ordered["problem"], fontsize=8)
    ax.invert_yaxis()
    _axes(ax, "Regret en TVD par problème (top-1)", "TVD recommandée - meilleure TVD (0 : optimal)", None)
    ax.xaxis.set_major_formatter(decimal)
    ax.set_xlim(left=-0.005)
    ax.legend(frameon=False, loc="lower right", fontsize=8)
    fig.tight_layout()
    fig.savefig(folder / "regret.png")
    plt.close(fig)

    # 3. Compromis : regret de la meilleure des k recommandées contre la part de circuits évalués évités.
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=150)
    ax.plot(curve["circuits_avoided_fraction"], curve["mean_regret_tvd_topk"], color=VIOLET, linewidth=2, marker="o", markersize=7, label="Recommandeur V0 (k = 1 à 10)")
    for _, row in curve.iterrows():
        if row["k"] in (1, 3, 10):
            ax.annotate(f"k = {int(row['k'])}", (row["circuits_avoided_fraction"], row["mean_regret_tvd_topk"]), textcoords="offset points", xytext=(6, 6), color=INK, fontsize=9)
    ax.plot([records["rule_circuits_avoided_fraction"].mean()], [summary["overall"]["rule_mean_regret_tvd"]], color=CORAL, marker="s", markersize=8, linestyle="none", label="Règle fixe")
    _axes(ax, "Regret moyen contre calcul évité", "Circuits évalués évités (recherche exhaustive : 0 %, regret nul)", "Regret moyen en TVD")
    ax.xaxis.set_major_formatter(percent)
    ax.yaxis.set_major_formatter(decimal)
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(folder / "compromis.png")
    plt.close(fig)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="grille exhaustive (vérité terrain)")
    b.add_argument("--grid", default=str(OUT / "grid.csv"))
    b.add_argument("--suite", choices=["gaussian", "diverse", "all", "applied"], default="all")
    b.add_argument("--qubits", type=int, nargs="+", default=[3, 4, 5, 6])
    b.add_argument("--family", nargs="+", default=None, help="ne garde que ces familles (ex. quantum_ising_ground_state)")
    b.add_argument("--layers", type=int, nargs="+", default=[1, 2, 3])
    b.add_argument("--seeds", type=int, nargs="+", default=[0])
    b.add_argument("--workers", type=int, default=1)
    b.add_argument("--limit", type=int, default=0)
    b.add_argument("--measure", action="store_true", help="mesure et estimation seulement")
    b.add_argument("--yes", action="store_true", help="lancer même au-delà de 2 h (accord de l'auteur)")
    e = sub.add_parser("evaluate", help="leave-one-out, tableau et figures")
    e.add_argument("--grid", default=str(OUT / "grid.csv"))
    e.add_argument("--suite", choices=["gaussian", "diverse", "all", "applied"], default="all")
    e.add_argument("--out", default=str(OUT))
    e.add_argument("--k", type=int, default=3)
    e.add_argument("--neighbors", type=int, default=5)
    e.add_argument("--near", type=float, default=0.01)
    e.add_argument("--uncertainty-threshold", type=float, default=0.05)
    e.add_argument("--tie", type=float, default=1e-3, help="écart de TVD sous lequel deux configurations sont ex aequo")
    e.add_argument("--ranking", choices=["hybrid", "knn"], default="hybrid", help="ordre des propositions de V0 (knn : V0 d'origine)")
    args = parser.parse_args(argv)
    return build(args) if args.command == "build" else evaluate(args)


if __name__ == "__main__":
    sys.exit(main())
