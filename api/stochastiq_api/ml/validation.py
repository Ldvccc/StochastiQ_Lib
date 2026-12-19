"""Validation du recommandeur V0 : vérité terrain par recherche exhaustive et leave-one-out.

Jeux de validation (``validation_problems``), de 3 à 6 qubits :

- « gaussian » : 6 distributions par nombre de qubits, trois gaussiennes
  (centrée, étroite décentrée, large) et trois mélanges de gaussiennes
  (2 composantes, 3 composantes, 2 composantes asymétriques) ;
- « diverse » : log-normales (deux asymétries), Ising (faiblement et
  fortement corrélé), bits indépendants, distribution creuse aléatoire
  (Dirichlet), et Bars-and-Stripes à 4 et 6 qubits ; des formes où la
  meilleure configuration n'est pas forcément la même ;
- « all » : les deux.

Vérité terrain : pour chaque problème, toutes les configurations de
l'espace de recherche (``config_space`` : ansatz × couches × perte ×
optimiseur) sont entraînées en simulation exacte ; la meilleure est celle de
TVD la plus basse (moyenne sur les graines s'il y en a plusieurs).

Leave-one-out (``leave_one_out``) : pour chaque problème, le recommandeur V0
ne voit que les autres problèmes (``exclude``) ; son classement est comparé
à la vérité terrain du problème :

- top-1 : la configuration recommandée est la meilleure, à ``tie`` près
  (0,001 en TVD par défaut : en dessous, deux configurations sont tenues pour
  ex aequo ; à 3 qubits, des dizaines de configurations atteignent une TVD
  de l'ordre de 1e-6 et le « meilleur » strict ne serait que du bruit
  numérique. *Choix de modélisation.*) ;
- top-k : une configuration ex aequo avec la meilleure est parmi les k
  premières recommandées ;
- quasi optimal : regret de la première au plus ``near`` (TVD absolue) ;
- regret : TVD de la recommandée - meilleure TVD (et regret en fidélité :
  meilleure fidélité - fidélité de la recommandée) ; regret top-k : en
  entraînant les k premières et en gardant la meilleure ;
- évaluations évitées : la recherche exhaustive entraîne toutes les
  configurations, le recommandeur les k premières ; en entraînements et,
  si ``circuits_of`` est fourni, en circuits évalués.

Deux références situent ces chiffres : une règle fixe (la configuration de
meilleur rang moyen sur les autres problèmes, toujours la même) et le choix
au hasard (espérance).
"""

import math
from collections.abc import Callable, Iterable

import numpy as np
import pandas as pd
from stochastiq import bars_and_stripes, gaussian, gaussian_mixture, ising_boltzmann, list_ansatz, lognormal

from .recommender import CONFIG, DESCRIPTORS, Constraints, KnnRecommender, problem_key, sort_key

VALIDATION_QUBITS = (3, 4, 5, 6)
LAYERS = (1, 2, 3)
LOSSES = ("kl", "mmd")
OPTIMIZERS = ("adam", "spsa", "cobyla")
TRAINING = {"max_iter": 200, "learning_rate": 0.1, "shots": None}
TIE = 1e-3


SUITES = ("gaussian", "diverse", "all", "applied")


def independent_bits(n_qubits: int, seed: int) -> np.ndarray:
    """Bits indépendants de probabilités tirées entre 0,1 et 0,9 (distribution produit, sans corrélation)."""
    p = np.random.default_rng(seed).uniform(0.1, 0.9, n_qubits)
    probs = np.ones(1)
    for q in p:  # qubit 0 = bit de poids fort, comme dans distributions.py
        probs = np.kron(probs, [1 - q, q])
    return probs / probs.sum()


def sparse_random(n_qubits: int, seed: int, alpha: float = 0.3) -> np.ndarray:
    """Distribution aléatoire creuse : tirage de Dirichlet de paramètre ``alpha`` (quelques états dominent)."""
    probs = np.random.default_rng(seed).dirichlet(np.full(2**n_qubits, alpha))
    return probs / probs.sum()


def _diverse(n: int) -> list[tuple[str, str, np.ndarray]]:
    specs = [
        ("log-normale", "lognormal", lognormal(n, sigma=0.5)),
        ("log-normale très asymétrique", "lognormal", lognormal(n, sigma=1.0)),
        ("Ising faiblement corrélé", "ising_boltzmann", ising_boltzmann(n, beta=0.5, seed=n)),
        ("Ising fortement corrélé", "ising_boltzmann", ising_boltzmann(n, beta=2.0, seed=n + 10)),
        ("bits indépendants", "independent_bits", independent_bits(n, seed=n)),
        ("distribution creuse aléatoire", "sparse_random", sparse_random(n, seed=n)),
    ]
    if n in (4, 6):
        specs.append(("Bars-and-Stripes", "bars_and_stripes", bars_and_stripes(n)))
    return specs


def validation_problems(qubits: Iterable[int] = VALIDATION_QUBITS, suite: str = "gaussian") -> list[dict]:
    """Problèmes de validation : nom, famille, qubits et distribution cible.

    ``suite`` : « gaussian » (24 gaussiennes et mélanges), « diverse » (26
    distributions d'autres formes : log-normales, Ising, bits indépendants,
    creuses aléatoires, Bars-and-Stripes), « all » (les 50) ou « applied »
    (problèmes métier de la campagne de janvier 2027, ``applied.py``, de 4 à
    8 qubits).
    """
    if suite not in SUITES:
        raise ValueError(f"Unknown suite: {suite!r} ({', '.join(SUITES)}).")
    if suite == "applied":
        from .applied import applied_problems

        return applied_problems(qubits)
    problems = []
    for n in qubits:
        size = 2**n
        specs = [
            ("gaussienne centrée", "gaussian", gaussian(n)),
            ("gaussienne étroite décentrée", "gaussian", gaussian(n, mean=size / 3, std=size / 12)),
            ("gaussienne large", "gaussian", gaussian(n, std=size / 3)),
            ("mélange à 2 composantes", "gaussian_mixture", gaussian_mixture(n, k=2)),
            ("mélange à 3 composantes", "gaussian_mixture", gaussian_mixture(n, k=3)),
            (
                "mélange asymétrique",
                "gaussian_mixture",
                gaussian_mixture(n, k=2, means=[size / 4, 2 * size / 3], stds=[size / 12, size / 6], weights=[0.7, 0.3]),
            ),
        ]
        if suite == "diverse":
            specs = []
        if suite in ("diverse", "all"):
            specs = specs + _diverse(n)
        problems += [{"name": f"{label} ({n} qubits)", "family": family, "n_qubits": n, "target": probs.tolist()} for label, family, probs in specs]
    return problems


def config_space(
    ansatz: Iterable[str] | None = None,
    layers: Iterable[int] = LAYERS,
    losses: Iterable[str] = LOSSES,
    optimizers: Iterable[str] = OPTIMIZERS,
) -> list[dict]:
    """Espace de recherche exhaustive (la perte TVD avec Adam est exclue : TVD non dérivable)."""
    return [
        {"ansatz": a, "layers": int(l), "loss": loss, "optimizer": opt}
        for a in (list(ansatz) if ansatz else list_ansatz())
        for l in layers
        for loss in losses
        for opt in optimizers
        if not (loss == "tvd" and opt == "adam")
    ]


def run_config(problem: dict, config: dict, seed: int = 0) -> dict:
    """Entraîne une configuration sur un problème ; ligne au format de la base de benchmarks."""
    from ..runner import _training
    from .benchmarks import training_benchmarks

    params = {
        "ansatz": config["ansatz"], "n_qubits": problem["n_qubits"], "layers": config["layers"],
        "problem_family": problem["family"], "target": problem["target"],
        "loss": config["loss"], "optimizer": config["optimizer"], "seed": seed, **TRAINING,
    }
    row = training_benchmarks(params, _training(params))[0]
    return {**row, "problem": problem["name"], "source": "validation"}


def config_tuple(config) -> tuple:
    return (config["ansatz"], int(config["layers"]), config["loss"], config["optimizer"])


def label(config: tuple) -> str:
    ansatz, layers, loss, optimizer = config
    return f"{ansatz}, {layers} layer(s), {str(loss).upper()}/{optimizer}"


def truth_table(frame: pd.DataFrame) -> pd.DataFrame:
    """TVD et fidélité moyennes (sur les graines) de chaque configuration de chaque problème."""
    return (
        frame.groupby(["problem", *CONFIG], dropna=False)
        .agg(tvd=("tvd", "mean"), fidelity=("fidelity", "mean"), n_seeds=("tvd", "size"))
        .reset_index()
    )


def _ranks(truth: pd.DataFrame) -> pd.DataFrame:
    truth = truth.copy()
    truth["rank"] = truth.groupby("problem")["tvd"].rank(method="min")
    return truth


def rule_ranking(truth: pd.DataFrame, excluded: str) -> list[tuple]:
    """Configurations par rang moyen croissant sur les problèmes autres que ``excluded`` (mesurées sur tous)."""
    others = _ranks(truth[truth["problem"] != excluded])
    if others.empty:
        return []
    n_problems = others["problem"].nunique()
    stats = others.groupby(CONFIG).agg(rank=("rank", "mean"), n=("rank", "size")).reset_index()
    stats = stats[stats["n"] == n_problems] if (stats["n"] == n_problems).any() else stats
    return [config_tuple(row) for _, row in stats.sort_values(["rank", *CONFIG]).iterrows()]


def fixed_rule(truth: pd.DataFrame, excluded: str) -> tuple | None:
    """Configuration de meilleur rang moyen sur les problèmes autres que ``excluded`` (mesurée sur tous)."""
    ranking = rule_ranking(truth, excluded)
    return ranking[0] if ranking else None


def leave_one_out(
    frame: pd.DataFrame,
    top_k: int = 3,
    neighbors: int = 5,
    near: float = 0.01,
    uncertainty_threshold: float = 0.05,
    max_distance: float = 2.0,
    circuits_of: Callable[[tuple, int], int] | None = None,
    tie: float = TIE,
    ranking: str = "hybrid",
    only: set[str] | None = None,
) -> pd.DataFrame:
    """Une ligne par problème : recommandation V0 sans ce problème, comparée à sa vérité terrain.

    ``ranking`` : ordre des propositions de V0 (« hybrid » ou « knn », voir ``recommender``). La règle
    fixe est aussi évaluée en top-k, en suivant son classement complet par rang moyen.
    ``only`` : si donné, seuls ces problèmes sont testés (les autres servent quand même de base).
    """
    if top_k < 1:
        raise ValueError("top_k must be at least 1.")
    frame = frame[frame["tvd"].notna()].copy()
    frame["problem_key"] = problem_key(frame)
    recommender = KnnRecommender(frame, ranking=ranking)
    truth = truth_table(frame)
    constraints = Constraints(k=neighbors, uncertainty_threshold=uncertainty_threshold, max_distance=max_distance)
    records = []
    for problem, rows in truth.groupby("problem", sort=False):
        if only is not None and problem not in only:
            continue
        first = frame[frame["problem"] == problem].iloc[0]
        descriptors = {col: float(first[col]) for col in DESCRIPTORS}
        items, details = recommender.candidates(descriptors, constraints, exclude=first["problem_key"])
        measured = {config_tuple(r): (float(r["tvd"]), float(r["fidelity"]) if pd.notna(r["fidelity"]) else math.nan) for _, r in rows.iterrows()}
        order = [config_tuple(i["config"]) for i in sorted(items, key=sort_key)]
        order = [c for c in order if c in measured]
        tvds = np.array([v[0] for v in measured.values()])
        best_tvd = float(tvds.min())
        best = min(measured, key=lambda c: (measured[c][0], c))
        best_fidelity = float(np.nanmax([v[1] for v in measured.values()])) if any(not math.isnan(v[1]) for v in measured.values()) else math.nan
        record = {
            "problem": problem,
            "family": first["problem_family"],
            "n_qubits": int(first["n_qubits"]),
            "n_configs": len(measured),
            "best": label(best),
            "best_tvd": best_tvd,
            "random_regret_tvd": float(tvds.mean() - best_tvd),
            "random_top1": float((tvds <= best_tvd + tie).mean()),
            "n_optimal": int((tvds <= best_tvd + tie).sum()),
            "nearest_distance": details.get("nearest_distance", math.nan),
        }
        rule_order = [c for c in rule_ranking(truth, problem) if c in measured]
        rule = rule_order[0] if rule_order else None
        record["rule"] = label(rule) if rule else None
        record["rule_regret_tvd"] = measured[rule][0] - best_tvd if rule in measured else math.nan
        record["rule_top1"] = float(rule in measured and measured[rule][0] <= best_tvd + tie)
        record["rule_topk_hit"] = float(bool(rule_order) and min(measured[c][0] for c in rule_order[:top_k]) <= best_tvd + tie)
        record["rule_regret_tvd_topk"] = min(measured[c][0] for c in rule_order[:top_k]) - best_tvd if rule_order else math.nan
        if not order:
            records.append({**record, "recommended": None, "top1_hit": math.nan, "topk_hit": math.nan, "near_optimal": math.nan,
                            "regret_tvd": math.nan, "regret_tvd_topk": math.nan, "regret_fidelity": math.nan, "rank": math.nan,
                            "uncertainty": math.nan, "insufficient": True, "trainings": 0, "avoided": len(measured), "avoided_fraction": 1.0})
            continue
        top1, top = order[0], order[:top_k]
        uncertainty = next(i["uncertainty"] for i in items if config_tuple(i["config"]) == top1)
        regret = measured[top1][0] - best_tvd
        record.update(
            {
                "recommended": label(top1),
                "recommended_tvd": measured[top1][0],
                "top1_hit": float(regret <= tie),
                "topk_hit": float(min(measured[c][0] for c in top) <= best_tvd + tie),
                "near_optimal": float(regret <= near),
                "regret_tvd": regret,
                "regret_tvd_topk": min(measured[c][0] for c in top) - best_tvd,
                "regret_fidelity": best_fidelity - measured[top1][1],
                "rank": int(1 + (tvds < measured[top1][0] - tie).sum()),
                "uncertainty": float(uncertainty),
                "insufficient": bool(not math.isfinite(uncertainty) or uncertainty > uncertainty_threshold or details.get("nearest_distance", 0.0) > max_distance),
                "trainings": len(top),
                "avoided": len(measured) - len(top),
                "avoided_fraction": (len(measured) - len(top)) / len(measured),
            }
        )
        if circuits_of is not None:
            n = int(first["n_qubits"])
            exhaustive = sum(circuits_of(c, n) for c in measured)
            used = sum(circuits_of(c, n) for c in top)
            record.update({"circuits_exhaustive": exhaustive, "circuits_recommended": used, "circuits_avoided_fraction": 1 - used / exhaustive})
            record["recommended_circuits"] = circuits_of(top1, n)
            if rule in measured:
                record["rule_circuits_avoided_fraction"] = 1 - circuits_of(rule, n) / exhaustive
                record["rule_circuits"] = circuits_of(rule, n)
        records.append(record)
    return pd.DataFrame(records)


def _mean(series: pd.Series) -> float | None:
    values = pd.to_numeric(series, errors="coerce").dropna()
    return float(values.mean()) if len(values) else None


def summarize(records: pd.DataFrame, top_k: int, near: float = 0.01, tie: float = TIE) -> dict:
    """Indicateurs agrégés du leave-one-out, par famille, par nombre de qubits et sur les recommandations jugées fiables."""

    def block(part: pd.DataFrame) -> dict:
        return {
            "n_problems": int(len(part)),
            "top1_accuracy": _mean(part["top1_hit"]),
            "topk_accuracy": _mean(part["topk_hit"]),
            "near_optimal_rate": _mean(part["near_optimal"]),
            "mean_regret_tvd": _mean(part["regret_tvd"]),
            "median_regret_tvd": float(part["regret_tvd"].median()) if part["regret_tvd"].notna().any() else None,
            "max_regret_tvd": float(part["regret_tvd"].max()) if part["regret_tvd"].notna().any() else None,
            "mean_regret_tvd_topk": _mean(part["regret_tvd_topk"]),
            "mean_regret_fidelity": _mean(part["regret_fidelity"]),
            "mean_rank": _mean(part["rank"]),
            "avoided_fraction": _mean(part["avoided_fraction"]),
            "circuits_avoided_fraction": _mean(part["circuits_avoided_fraction"]) if "circuits_avoided_fraction" in part else None,
            "mean_circuits_recommended": _mean(part["recommended_circuits"]) if "recommended_circuits" in part else None,
            "mean_circuits_rule": _mean(part["rule_circuits"]) if "rule_circuits" in part else None,
            "rule_top1_accuracy": _mean(part["rule_top1"]),
            "rule_topk_accuracy": _mean(part["rule_topk_hit"]),
            "rule_mean_regret_tvd_topk": _mean(part["rule_regret_tvd_topk"]),
            "rule_mean_regret_tvd": _mean(part["rule_regret_tvd"]),
            "random_top1_accuracy": _mean(part["random_top1"]),
            "random_mean_regret_tvd": _mean(part["random_regret_tvd"]),
        }

    confident = records[~records["insufficient"].astype(bool)]
    return {
        "top_k": top_k,
        "near": near,
        "tie": tie,
        "overall": block(records),
        "confident": {**block(confident), "share": float(len(confident) / len(records)) if len(records) else None},
        "by_family": {str(f): block(part) for f, part in records.groupby("family")},
        "by_qubits": {str(n): block(part) for n, part in records.groupby("n_qubits")},
        "trainings": {
            "exhaustive": int(records["n_configs"].sum()),
            "recommender": int(records["trainings"].sum()),
        },
    }
