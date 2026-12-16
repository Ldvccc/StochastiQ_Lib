"""Moteur de recommandation : interface commune ``Recommender``, versions V0 et V1.

``recommend(distribution, contraintes)`` répond à « quelle configuration
(ansatz, couches, perte, optimiseur) pour cette distribution sur ce
matériel ? » et renvoie une ``Recommendation`` : configuration, qualité
prédite (TVD, fidélité), incertitude, justification, alternatives, et le
statut « ok » ou « insufficient_data ».

V0, plus proches voisins (``KnnRecommender``) :

- chaque problème de la base de benchmarks est décrit par ses descripteurs
  (qubits, entropie, information mutuelle moyenne et maximale, part du
  support, probabilité maximale), centrés-réduits sur la base ;
- les ``k`` problèmes les plus proches (distance euclidienne) sont retenus,
  parmi les lignes du matériel visé (``backend``) ; à défaut, du même mode
  (idéal ou bruité), ce que la justification signale ;
- pour chaque configuration, la TVD moyenne sur chaque voisin est pondérée
  par 1 / (distance + 0,05) ; seules les configurations mesurées sur au
  moins la moitié du poids des voisins sont classées ;
- incertitude : écart-type pondéré de la TVD de la configuration entre
  voisins (au moins deux voisins mesurés, sinon incertitude infinie).
  Données insuffisantes si le voisin le plus proche est à plus de
  ``max_distance`` (unités d'écart-type) ou si l'incertitude du premier
  dépasse ``uncertainty_threshold``.

Ordre des propositions de V0 (``ranking``, « hybrid » par défaut depuis la
validation de décembre 2026, voir docs/VALIDATION.md) :

- « hybrid » : en tête, la configuration de meilleur rang moyen sur tous les
  problèmes de la base (rang rapporté au nombre de configurations mesurées
  sur chaque problème ; configurations mesurées sur au moins la moitié des
  problèmes) ; ensuite, en alternance, la meilleure sur les problèmes de même
  taille (regret normalisé moyen : (TVD - meilleure) / (médiane - meilleure))
  et la suivante au rang moyen. En leave-one-out sur 50 problèmes, le rang
  moyen bat les plus proches voisins en premier choix (56 % contre 48 %) et
  l'alternance avec la taille réduit le regret de la meilleure des trois ;
- « knn » : ordre de la TVD moyenne pondérée des voisins (V0 d'origine).

Dans les deux cas, TVD prédite, incertitude et « données insuffisantes »
restent celles des plus proches voisins.

V1, modèle de substitution (``SurrogateRecommender``) : le modèle de
prédiction v0.3 (gradient boosting, intervalle conforme CQR) prédit la TVD
de chaque ansatz du catalogue pour 1 à ``max_layers`` couches, avec la perte
KL et l'optimiseur Adam (seule configuration de la grille d'entraînement du
modèle). Incertitude : demi-largeur de l'intervalle 10-90 % quand il est
fiable, sinon 2 × l'erreur absolue moyenne de validation du cas. Sous bruit,
la dégradation prédite s'ajoute ; une fiche matériel est approchée par un
profil de bruit (p1 = erreur à 1 qubit, p2 = erreur à 2 qubits, lecture) et
une topologie (grille carrée approchée par un anneau) : approximation
signalée dans la justification.

Apprentissage actif (``propose_next``) : les configurations à exécuter
d'abord sont celles dont l'incertitude par unité de coût est la plus grande
(coût : temps machine estimé d'un entraînement sur une fiche, sinon nombre
de portes à 2 qubits après transpilation + 1), afin de limiter les runs
coûteux. Pas d'apprentissage par renforcement.
"""

import math
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from functools import lru_cache

import numpy as np
import pandas as pd
from stochastiq import distribution_descriptors, list_ansatz

from .benchmarks import IDEAL_BACKEND

INSUFFICIENT_MESSAGE = "Insufficient data, run a benchmark on your data."
DESCRIPTORS = ["n_qubits", "problem_entropy", "problem_mean_mi", "problem_max_mi", "problem_support", "problem_max_probability"]
DESCRIPTOR_KEYS = {
    "n_qubits": "n_qubits",
    "problem_entropy": "entropy",
    "problem_mean_mi": "mean_mutual_information",
    "problem_max_mi": "max_mutual_information",
    "problem_support": "support_fraction",
    "problem_max_probability": "max_probability",
}
CONFIG = ["ansatz", "layers", "loss", "optimizer"]
WEIGHT_EPSILON = 0.05
MIN_COVERAGE = 0.5
MAE_MARGIN_FACTOR = 2.0
DEFAULT_MAX_LAYERS = 4


@dataclass
class Constraints:
    """Contraintes et réglages d'une recommandation."""

    backend: str = IDEAL_BACKEND
    ansatz: list[str] | None = None
    max_layers: int | None = None
    k: int = 5
    max_distance: float = 2.0
    uncertainty_threshold: float = 0.05
    shots: int = 1000
    family: str | None = None


@dataclass
class Recommendation:
    engine: str
    status: str  # « ok » ou « insufficient_data »
    config: dict | None
    predicted: dict
    uncertainty: float | None
    justification: list[str]
    alternatives: list[dict] = field(default_factory=list)
    message: str | None = None
    details: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        data = asdict(self)
        if data["uncertainty"] is not None and not math.isfinite(data["uncertainty"]):
            data["uncertainty"] = None
        return data


def describe(distribution) -> dict:
    """Descripteurs d'une distribution : vecteur de probabilités, ou dict déjà calculé."""
    if isinstance(distribution, Mapping):
        return dict(distribution)
    return distribution_descriptors(distribution)


def config_label(config: dict) -> str:
    loss = (config.get("loss") or "?").upper()
    optimizer = (config.get("optimizer") or "?").upper() if config.get("optimizer") != "adam" else "Adam"
    return f"{config['ansatz']}, {config['layers']} layer(s), {loss}/{optimizer}"


def fmt(value: float | None, digits: int = 4) -> str:
    if value is None or not math.isfinite(value):
        return "n/a"
    return f"{value:.{digits}f}"


class Recommender(ABC):
    """Interface commune : ``candidates`` classe les configurations, ``recommend`` décide."""

    engine = "abstract"

    @abstractmethod
    def candidates(self, descriptors: dict, constraints: Constraints, exclude=None) -> tuple[list[dict], dict]:
        """Configurations classables (``config``, ``tvd``, ``fidelity``, ``uncertainty``, ``cost``) et détails."""

    def recommend(self, distribution, constraints: Constraints | None = None, exclude=None) -> Recommendation:
        constraints = constraints or Constraints()
        descriptors = describe(distribution)
        items, details = self.candidates(descriptors, constraints, exclude)
        items = sorted(items, key=sort_key)
        justification = list(details.get("notes", []))
        if not items:
            return Recommendation(self.engine, "insufficient_data", None, {}, None, justification + ["No comparable configuration in the database."],
                                  message=INSUFFICIENT_MESSAGE, details=details)
        best = items[0]
        alternatives = [self._public(c) for c in items[1:4]]
        predicted = {"tvd": best["tvd"], "fidelity": best.get("fidelity")}
        justification.append(
            f"Chosen configuration: {config_label(best['config'])}, predicted TVD {fmt(best['tvd'])} ± {fmt(best['uncertainty'])}."
        )
        for alternative in items[1:3]:
            justification.append(f"Next: {config_label(alternative['config'])}, TVD {fmt(alternative['tvd'])} ± {fmt(alternative['uncertainty'])}.")
        reasons = self._insufficient(best, details, constraints)
        if reasons:
            return Recommendation(self.engine, "insufficient_data", self._public(best)["config"], predicted, best["uncertainty"],
                                  justification + reasons, alternatives, INSUFFICIENT_MESSAGE, details)
        return Recommendation(self.engine, "ok", self._public(best)["config"], predicted, best["uncertainty"], justification, alternatives, None, details)

    def _insufficient(self, best: dict, details: dict, constraints: Constraints) -> list[str]:
        reasons = []
        if not math.isfinite(best["uncertainty"]) or best["uncertainty"] > constraints.uncertainty_threshold:
            reasons.append(
                f"Uncertainty {fmt(best['uncertainty'])} above the threshold {fmt(constraints.uncertainty_threshold)}: no recommendation."
            )
        return reasons

    @staticmethod
    def _public(item: dict) -> dict:
        return {key: item.get(key) for key in ("config", "tvd", "fidelity", "uncertainty", "cost", "support")}

    def propose_next(self, distribution, constraints: Constraints | None = None, n: int = 3, cost_of=None) -> list[dict]:
        """Prochaines configurations à exécuter : incertitude par unité de coût décroissante.

        ``cost_of(config)`` : coût d'une exécution (par défaut ``item["cost"]``, sinon 1).
        """
        constraints = constraints or Constraints()
        items, _ = self.candidates(describe(distribution), constraints)
        scored = []
        for item in items:
            cost = cost_of(item["config"]) if cost_of else (item.get("cost") or 1.0)
            uncertainty = item["uncertainty"] if math.isfinite(item["uncertainty"]) else 1.0
            scored.append({**self._public(item), "score": uncertainty / max(cost, 1e-9), "run_cost": cost})
        scored.sort(key=lambda s: (-s["score"], s["tvd"]))
        for s in scored[:n]:
            s["reason"] = f"uncertainty {fmt(s['uncertainty'])} for a cost of {fmt(s['run_cost'], 2)}"
        return scored[:n]


# ---- V0 : plus proches voisins ----


def problem_key(frame: pd.DataFrame) -> pd.Series:
    """Identifiant d'un problème : famille, qubits, entropie et information mutuelle moyenne arrondies."""
    return (
        frame["problem_family"].fillna("?").astype(str)
        + "|" + frame["n_qubits"].astype(int).astype(str)
        + "|" + frame["problem_entropy"].round(6).astype(str)
        + "|" + frame["problem_mean_mi"].round(6).astype(str)
    )


def sort_key(item: dict) -> tuple:
    """Ordre des propositions : rang imposé (``order``) s'il existe, sinon TVD prédite puis incertitude."""
    return (item.get("order", 0), item["tvd"], item["uncertainty"])


def interleave(**orders: list) -> list[tuple]:
    """Alterne plusieurs classements sans doublon (a1, b1, a2, b2…) ; renvoie (élément, nom du classement)."""
    seen, out = set(), []
    for position in range(max((len(o) for o in orders.values()), default=0)):
        for name, order in orders.items():
            if position < len(order) and order[position] not in seen:
                seen.add(order[position])
                out.append((order[position], name))
    return out


def hybrid_order(rows: pd.DataFrame, n_qubits: int) -> tuple[list[tuple], dict]:
    """Classement hybride : rang moyen sur toute la base, en alternance avec le regret normalisé à même taille.

    Renvoie la liste des configurations (tuples ``CONFIG``) et, pour chacune, l'origine de sa place
    (« average rank » ou « same size »).
    """
    table = rows.groupby(["problem_key", *CONFIG], dropna=False)["tvd"].mean().unstack(CONFIG)
    if table.empty:
        return [], {}
    n_problems = len(table)
    # Rang rapporté au nombre de configurations mesurées sur chaque problème (0 = meilleure).
    ranks = table.rank(axis=1, method="min").sub(1).div(table.notna().sum(axis=1).clip(lower=1), axis=0)
    covered = table.notna().sum() >= MIN_COVERAGE * n_problems
    mean_rank = ranks.mean()[covered]
    global_order = sorted(mean_rank.index, key=lambda c: (mean_rank[c], tuple(str(v) for v in c)))
    sizes = rows.groupby("problem_key")["n_qubits"].first().astype(int)
    if len(sizes):
        nearest_size = sizes.iloc[(sizes - n_qubits).abs().argsort()].iloc[0]
        same = table.loc[sizes[sizes == nearest_size].index]
    else:
        same = table.iloc[0:0]
    best = same.min(axis=1)
    spread = (same.median(axis=1) - best).clip(lower=1e-9)
    regret = same.sub(best, axis=0).div(spread, axis=0).mean()
    regret = regret[regret.index.isin(mean_rank.index) & regret.notna()]
    size_order = sorted(regret.index, key=lambda c: (regret[c], mean_rank[c], tuple(str(v) for v in c)))
    merged = interleave(**{"average rank": global_order, "same size": size_order})
    return [config for config, _ in merged], {config: name for config, name in merged}


RANKINGS = ("hybrid", "knn")


# Fiche sans benchmark (voir KnnRecommender._sheet_candidates). Calibré sur 80 entraînements simulés (5 problèmes,
# 4 circuits, 4 fiches) : erreur sur la machine simulée ≈ erreur idéale + 0,5 × écart dû au bruit sur angles
# aléatoires ; coefficient de 0,47 à 0,58 en laissant chaque problème de côté, écart-type hors échantillon 2,8 points.
SHEET_NOISE_WEIGHT = 0.5
SHEET_RESIDUAL = 0.028
SHEET_DRAWS = 3
SHEET_TOP = 6


@lru_cache(maxsize=1024)
def sheet_noise(ansatz: str, layers: int, n_qubits: int, machine: str) -> float:
    """Écart moyen (TVD) entre la sortie idéale du circuit et sa sortie sur la machine de la fiche, angles aléatoires."""
    from qiskit.quantum_info import Statevector

    from stochastiq import build_ansatz
    from stochastiq.backends import hardware_probabilities

    circuit = build_ansatz(ansatz, n_qubits, layers)
    thetas = np.random.default_rng(1).uniform(0, 2 * np.pi, (SHEET_DRAWS, circuit.num_parameters))
    gaps = []
    for theta in thetas:
        noisy, _ = hardware_probabilities(circuit, theta, machine, seed=0)
        ideal = Statevector(circuit.assign_parameters(theta)).probabilities()
        gaps.append(0.5 * float(np.abs(noisy - ideal).sum()))
    return float(np.mean(gaps))


class KnnRecommender(Recommender):
    engine = "v0"

    def __init__(self, frame: pd.DataFrame, ranking: str = "hybrid"):
        if ranking not in RANKINGS:
            raise ValueError(f"Unknown ranking: {ranking!r} ({', '.join(RANKINGS)}).")
        frame = frame[frame["tvd"].notna() & frame["problem_entropy"].notna()].copy()
        frame["problem_max_mi"] = frame["problem_max_mi"].fillna(frame["problem_mean_mi"])
        frame["problem_key"] = problem_key(frame) if len(frame) else pd.Series(dtype=str)
        self.frame = frame
        self.ranking = ranking

    def _rows(self, constraints: Constraints) -> tuple[pd.DataFrame, list[str]]:
        rows = self.frame[self.frame["backend"] == constraints.backend]
        notes = []
        if rows.empty:
            mode = "ideal" if constraints.backend == IDEAL_BACKEND else "noisy"
            rows = self.frame[self.frame["mode"] == mode]
            if not rows.empty:
                notes.append(
                    f"No benchmark on \"{constraints.backend}\": neighbours searched among all benchmarks in {mode} mode."
                )
        if constraints.ansatz:
            rows = rows[rows["ansatz"].isin(constraints.ansatz)]
        if constraints.max_layers:
            rows = rows[rows["layers"] <= constraints.max_layers]
        return rows, notes

    def candidates(self, descriptors: dict, constraints: Constraints, exclude=None) -> tuple[list[dict], dict]:
        rows, notes = self._rows(constraints)
        if constraints.backend.startswith("fiche:") and any(note.startswith("No benchmark") for note in notes):
            return self._sheet_candidates(descriptors, constraints, exclude)
        if exclude is not None:
            rows = rows[rows["problem_key"] != exclude]
        if rows.empty:
            return [], {"notes": notes, "neighbors": []}
        problems = rows.groupby("problem_key")[DESCRIPTORS + ["problem_family"]].first()
        values = problems[DESCRIPTORS].astype(float)
        scale = values.std(ddof=0).replace(0, 1).fillna(1)
        query = pd.Series({col: float(descriptors.get(key, descriptors.get(col, np.nan)) or 0.0) for col, key in DESCRIPTOR_KEYS.items()})
        if not math.isfinite(query["problem_max_mi"]):
            query["problem_max_mi"] = query["problem_mean_mi"]
        distances = np.sqrt((((values - query) / scale) ** 2).sum(axis=1)).sort_values()
        nearest = distances.iloc[: max(1, constraints.k)]
        weights = 1.0 / (nearest + WEIGHT_EPSILON)
        neighbors = [
            {"problem": key, "family": problems.loc[key, "problem_family"], "n_qubits": int(problems.loc[key, "n_qubits"]), "distance": float(d)}
            for key, d in nearest.items()
        ]
        notes.append(
            f"{len(neighbors)} neighbouring problem(s): "
            + ", ".join(f"{n['family']} with {n['n_qubits']} qubits (distance {fmt(n['distance'], 2)})" for n in neighbors)
            + "."
        )
        near = rows[rows["problem_key"].isin(nearest.index)]
        per_problem = near.groupby(CONFIG + ["problem_key"], dropna=False).agg(
            tvd=("tvd", "mean"), fidelity=("fidelity", "mean"), n=("tvd", "size"),
            qpu=("qpu_time_s", "median"), n2q=("n2q_transpiled", "median"),
        ).reset_index()
        per_problem["weight"] = per_problem["problem_key"].map(weights)
        total = float(weights.sum())
        items = []
        for config, group in per_problem.groupby(CONFIG, dropna=False):
            w = group["weight"].to_numpy()
            coverage = float(w.sum() / total)
            if coverage < MIN_COVERAGE:
                continue
            tvd = float(np.average(group["tvd"], weights=w))
            uncertainty = float(np.sqrt(np.average((group["tvd"] - tvd) ** 2, weights=w))) if len(group) >= 2 else math.inf
            fidelity_values = group["fidelity"].to_numpy(dtype=float)
            mask = np.isfinite(fidelity_values)
            fidelity = float(np.average(fidelity_values[mask], weights=w[mask])) if mask.any() else None
            qpu = group["qpu"].median()
            n2q = group["n2q"].median()
            cost = float(qpu) if pd.notna(qpu) and qpu > 0 else float((n2q if pd.notna(n2q) else 0) + 1)
            cfg = dict(zip(CONFIG, config))
            cfg = {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in cfg.items()}
            cfg["layers"] = int(cfg["layers"])
            cfg["backend"] = constraints.backend
            items.append(
                {"config": cfg, "tvd": tvd, "fidelity": fidelity, "uncertainty": uncertainty, "cost": cost,
                 "support": {"neighbors": int(len(group)), "coverage": coverage, "runs": int(group["n"].sum())}}
            )
        details = {"notes": notes, "neighbors": neighbors, "nearest_distance": float(nearest.iloc[0]), "ranking": self.ranking}
        if self.ranking == "hybrid" and items:
            order, origin = hybrid_order(rows, int(query["n_qubits"]))
            position = {config: i for i, config in enumerate(order)}
            for item in items:
                key = tuple(item["config"][c] for c in CONFIG)
                item["order"] = position.get(key, len(order))
                item["support"]["source"] = origin.get(key, "nearest neighbours")
            notes.append(
                f"Order: first the configuration with the best average rank over the {rows['problem_key'].nunique()} problem(s) "
                "in the database, then alternately the best on problems of the same size and the next by average rank. "
                "Predicted TVD and uncertainty come from the nearest neighbours."
            )
        return items, details

    def _sheet_candidates(self, descriptors: dict, constraints: Constraints, exclude=None) -> tuple[list[dict], dict]:
        """Machine décrite par une fiche, sans benchmark : erreur idéale prévue + part du bruit de la fiche sur le circuit.

        Les erreurs bruitées des problèmes voisins (mesurées sur d'autres modèles de bruit) ne disent rien de cette
        machine-ci : on part de la prédiction en simulation idéale et on y ajoute ``SHEET_NOISE_WEIGHT`` fois l'écart
        que le modèle de bruit de la fiche (portes natives, connectivité, T1/T2, lecture) cause sur le circuit, en
        moyenne sur des angles aléatoires. Seules les ``SHEET_TOP`` meilleures configurations idéales sont simulées.
        """
        machine = constraints.backend.split(":", 1)[1]
        ideal_items, details = self.candidates(descriptors, Constraints(**{**asdict(constraints), "backend": IDEAL_BACKEND}), exclude)
        # Les premières dans l'ordre du recommandeur, puis les meilleures erreurs idéales, SHEET_TOP en tout.
        ranked = sorted(ideal_items, key=lambda c: (c.get("order", 0), c["tvd"]))[: SHEET_TOP // 2]
        ranked += [c for c in sorted(ideal_items, key=lambda c: c["tvd"]) if c not in ranked][: SHEET_TOP - len(ranked)]
        n_qubits = int(descriptors["n_qubits"])
        items = []
        for item in ranked:
            cfg = item["config"]
            if cfg["ansatz"] not in list_ansatz():  # ansatz personnalisé : pas de simulation ici
                continue
            noise = sheet_noise(cfg["ansatz"], int(cfg["layers"]), n_qubits, machine)
            unc = item["uncertainty"]
            items.append({
                **item,
                "config": {**cfg, "backend": constraints.backend},
                "tvd": item["tvd"] + SHEET_NOISE_WEIGHT * noise,
                "fidelity": None,
                "uncertainty": math.sqrt(unc**2 + SHEET_RESIDUAL**2) if math.isfinite(unc) else math.inf,
                "support": {**item["support"], "sheet_noise_tvd": noise},
            })
        notes = [
            f"No benchmark on \"{constraints.backend}\": predicted error = ideal prediction + {fmt(SHEET_NOISE_WEIGHT, 1)} × the error the "
            f"sheet's noise model adds to the circuit (random angles, {SHEET_DRAWS} draws). Checked on 80 simulated training runs: "
            f"{fmt(100 * SHEET_RESIDUAL, 1)} points of spread, to be confirmed on the real machine.",
            *details.get("notes", []),
        ]
        return items, {**details, "notes": notes}

    def _insufficient(self, best: dict, details: dict, constraints: Constraints) -> list[str]:
        reasons = super()._insufficient(best, details, constraints)
        if details.get("nearest_distance", 0.0) > constraints.max_distance:
            reasons.insert(
                0,
                f"Nearest neighbouring problem at {fmt(details['nearest_distance'], 2)} standard deviations, beyond {fmt(constraints.max_distance, 2)}: "
                "your distribution does not resemble any distribution in the database.",
            )
        return reasons


# ---- V1 : modèle de substitution ----


def backend_noise(backend: str) -> tuple[object | None, str, str | None]:
    """Profil de bruit et topologie approchant un backend, et note d'approximation éventuelle."""
    if backend == IDEAL_BACKEND:
        return None, "line", None
    if backend.startswith("aer:"):
        _, name, topology = backend.split(":", 2)
        return name, topology, None
    if backend.startswith("fiche:"):
        from stochastiq.backends import load_profile

        profile = load_profile(backend.split(":", 1)[1])
        topology = {"line": "line", "ring": "ring", "full": "full", "square": "ring"}[profile.connectivity]
        rates = {"p1": profile.error_1q, "p2": profile.error_2q, "readout": profile.readout_error}
        note = (
            f"Sheet \"{profile.label}\" approximated by depolarising noise (p1 {fmt(rates['p1'], 5)}, p2 {fmt(rates['p2'], 5)}, "
            f"readout {fmt(rates['readout'], 4)}) on a \"{topology}\" topology: T1, T2 and native gates are not taken into account by the V1 model."
        )
        return rates, topology, note
    raise ValueError(f"Unknown backend: {backend!r}.")


class SurrogateRecommender(Recommender):
    engine = "v1"

    def __init__(self, bundle: dict):
        self.bundle = bundle

    def candidates(self, descriptors: dict, constraints: Constraints, exclude=None) -> tuple[list[dict], dict]:
        from stochastiq import transpiled_gate_counts

        from ..runner import make_circuit
        from .service import prediction

        profile, topology, note = backend_noise(constraints.backend)
        notes = [
            "V1 model: TVD predicted by the prediction model (trained with the KL loss and the Adam optimiser, 200 iterations)."
        ]
        if note:
            notes.append(note)
        n_qubits = int(descriptors["n_qubits"])
        features = {key: descriptors[key] for key in ("n_qubits", "entropy", "support_fraction", "max_probability", "mean_mutual_information")}
        family = constraints.family or "csv"
        items = []
        for ansatz in constraints.ansatz or list_ansatz():
            for layers in range(1, (constraints.max_layers or DEFAULT_MAX_LAYERS) + 1):
                predicted = prediction(self.bundle, ansatz, n_qubits, layers, features, family, profile, topology)
                final = predicted["final_tvd"]
                if profile is None:
                    value = final["value"]
                    half = (final["high"] - final["low"]) / 2 if final["interval_reliable"] else MAE_MARGIN_FACTOR * final["mae"]
                else:
                    noisy, degradation = predicted["noisy_tvd"], predicted["degradation"]
                    value = noisy["value"]
                    half = (
                        (noisy["high"] - noisy["low"]) / 2
                        if noisy["interval_reliable"]
                        else MAE_MARGIN_FACTOR * (final["mae"] + degradation["mae"])
                    )
                n2q = transpiled_gate_counts(make_circuit(ansatz, n_qubits, layers), topology, seed=0)["n2"]
                items.append(
                    {
                        "config": {"ansatz": ansatz, "layers": layers, "loss": "kl", "optimizer": "adam", "backend": constraints.backend},
                        "tvd": max(0.0, float(value)),
                        "fidelity": None,
                        "uncertainty": float(half),
                        "cost": float(n2q + 1),
                        "support": {"source": final["source"], "validation": final["validation_label"], "interval_reliable": final["interval_reliable"]},
                    }
                )
        return items, {"notes": notes}


def make_recommender(engine: str, frame: pd.DataFrame | None = None, bundle: dict | None = None) -> Recommender:
    if engine == "v0":
        if frame is None:
            raise ValueError("V0 needs the benchmark database.")
        return KnnRecommender(frame)
    if engine == "v1":
        if bundle is None:
            raise ValueError("V1 needs a trained prediction model.")
        return SurrogateRecommender(bundle)
    raise ValueError(f"Unknown engine: {engine!r} (v0 or v1).")
