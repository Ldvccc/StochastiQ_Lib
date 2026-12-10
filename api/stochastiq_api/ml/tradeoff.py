"""Compromis performance / coût d'une recommandation : candidats par matériel, coûts, front, choix, tolérance.

Pour chaque matériel visé (celui de la recommandation et ceux à comparer),
les ``TOP_PER_BACKEND`` meilleures configurations du moteur (V0 ou V1)
reçoivent un coût d'entraînement complet. Toutes portent ``evaluations``,
le nombre de circuits évalués pendant l'entraînement (coût de calcul, qui
départage aussi des configurations simulées) :

- simulateur idéal : aucun temps machine, aucun coût, aucun tirage (probabilités exactes) ;
- fiche matériel : circuit compilé vers les portes natives de la fiche,
  circuits de l'optimiseur sur ``max_iter`` itérations × ``shots`` tirages,
  temps machine et coût selon la fiche (``stochastiq.backends``) ;
- profil de bruit sans machine (``aer:...``) : tirages seulement, sans
  temps machine ni tarif (coût inconnu, signalé).

Le front de Pareto et le curseur portent sur les matériels visés. Quand une
machine est visée, le simulateur idéal n'entre pas dans le front (il ne
coûte rien et serait toujours retenu) : il sert de référence à la tolérance,
avec la même configuration en simulation idéale (``ml/pareto.py``).
"""

import math
from functools import lru_cache

from stochastiq import classical_baselines
from stochastiq.backends import COMPARABILITY_WARNING

from .benchmarks import IDEAL_BACKEND
from .pareto import choose, pareto_front, tolerance_decision
from .recommender import Constraints, Recommender, config_label, fmt

TOP_PER_BACKEND = 5
TRAINING_ITERATIONS = 200
BASELINE_NAMES = {
    "independent": "independent marginals",
    "chow_liu": "Chow-Liu tree",
    "autoregressive": "autoregressive model",
    "mps": "tensor network (MPS)",
    "rbm": "restricted Boltzmann machine",
    "exact_table": "exact probability table",
}


def training_cost(config: dict, n_qubits: int, shots: int, iterations: int = TRAINING_ITERATIONS) -> dict:
    """Coût estimé d'un entraînement complet de ``config`` sur son matériel."""
    backend = config["backend"]
    if backend == IDEAL_BACKEND:
        return {"qpu_s": 0.0, "money": 0.0, "shots": 0, "evaluations": _circuits(config, n_qubits, iterations), "currency": None, "known": True}
    if backend.startswith("aer:"):
        circuits = _circuits(config, n_qubits, iterations)
        return {"qpu_s": None, "money": None, "shots": circuits * shots, "evaluations": circuits, "currency": None, "known": False}
    from stochastiq.backends import compile_for, load_profile, monetary_cost, qpu_seconds

    from ..runner import make_circuit

    profile = load_profile(backend.split(":", 1)[1])
    circuit = make_circuit(config["ansatz"], n_qubits, config["layers"])
    _, stats = compile_for(circuit, profile, seed=0)
    circuits = _circuits(config, n_qubits, iterations, circuit.num_parameters)
    seconds = qpu_seconds(profile, stats["duration_us"], shots, circuits)
    return {
        "qpu_s": seconds,
        "money": monetary_cost(profile, seconds, shots * circuits, circuits),
        "shots": shots * circuits,
        "evaluations": circuits,
        "currency": profile.currency,
        "known": True,
        "n2q": stats["n2q"],
        "depth": stats["depth"],
    }


def _circuits(config: dict, n_qubits: int, iterations: int, n_parameters: int | None = None) -> int:
    from stochastiq.backends import training_circuits

    if n_parameters is None:
        from ..runner import make_circuit

        n_parameters = make_circuit(config["ansatz"], n_qubits, config["layers"]).num_parameters
    return training_circuits(config.get("optimizer") or "adam", n_parameters, iterations)


def backend_label(backend: str) -> str:
    """Nom lisible d'un matériel : simulateur, profil de bruit ou fiche."""
    if backend == IDEAL_BACKEND:
        return "ideal simulator"
    if backend.startswith("fiche:"):
        from stochastiq.backends import load_profile

        return load_profile(backend.split(":", 1)[1]).label
    _, profile, topology = backend.split(":")
    level = {"faible": "low", "moyen": "medium", "fort": "high"}.get(profile, profile)
    return f"{level} noise ({topology})"


@lru_cache(maxsize=256)
def _best_classical(probabilities: tuple, max_parameters: int | None) -> tuple[str, float]:
    baselines = classical_baselines(list(probabilities), max_parameters=max_parameters)
    name = min(baselines, key=lambda b: (baselines[b]["metrics"]["tvd"], b))
    return BASELINE_NAMES.get(name, name), float(baselines[name]["metrics"]["tvd"])


def best_classical(probabilities, max_parameters: int | None = None) -> tuple[str, float]:
    """Meilleure référence classique d'au plus ``max_parameters`` paramètres (mise en cache : quelques secondes de calcul)."""
    return _best_classical(tuple(round(float(x), 12) for x in probabilities), max_parameters)


def config_parameters(config: dict, n_qubits: int) -> int:
    from ..runner import make_circuit

    return make_circuit(config["ansatz"], n_qubits, config["layers"]).num_parameters


def tradeoff(
    recommender: Recommender,
    probabilities,
    descriptors: dict,
    base: Constraints,
    backends: list[str],
    preference: float,
    tolerance: float,
    shots: int,
) -> dict:
    """Points par matériel, front de Pareto, point retenu par le curseur et décision de tolérance."""
    n_qubits = int(descriptors["n_qubits"])
    targets = list(dict.fromkeys(backends))
    hardware = [b for b in targets if b != IDEAL_BACKEND]
    # Avec une machine visée, le simulateur idéal sert de référence (tolérance) et n'entre pas dans le front.
    targets = hardware or [IDEAL_BACKEND]
    points, notes = [], []
    ideal_items, _ = recommender.candidates(descriptors, Constraints(**{**base.__dict__, "backend": IDEAL_BACKEND}))
    ideal_by_config = {_config_id(c["config"]): c["tvd"] for c in ideal_items}
    for backend in targets:
        constraints = Constraints(**{**base.__dict__, "backend": backend})
        items, details = recommender.candidates(descriptors, constraints)
        notes += [f"{backend}: {note}" for note in details.get("notes", []) if "No benchmark" in note or "approximated" in note]
        items = sorted(items, key=lambda c: (c["tvd"], c["uncertainty"]))
        for item in items[:TOP_PER_BACKEND]:
            cost = training_cost(item["config"], n_qubits, shots)
            points.append(
                {
                    "config": item["config"],
                    "label": config_label(item["config"]),
                    "backend_label": backend_label(backend),
                    "tvd": item["tvd"],
                    "fidelity": item.get("fidelity"),
                    "uncertainty": item["uncertainty"] if math.isfinite(item["uncertainty"]) else None,
                    "cost": cost,
                }
            )
    if not points:
        return {"points": [], "front": [], "chosen": None, "decision": None, "notes": notes, "preference": preference, "tolerance": tolerance, "warning": None}
    front = pareto_front(points, {"tvd": "min", "fidelity": "max", "qpu_s": "min", "money": "min", "shots": "min", "evaluations": "min"})
    front_ids = {id(p) for p in front}
    for p in points:
        p["on_front"] = id(p) in front_ids
    chosen = choose(front, preference)
    simulator_tvd = ideal_by_config.get(_config_id(chosen["config"]), min(ideal_by_config.values(), default=chosen["tvd"]))
    # Le quantique est comparé au meilleur modèle classique d'au plus autant de paramètres que le circuit retenu.
    budget = config_parameters(chosen["config"], n_qubits)
    classical_name, classical_tvd = best_classical(probabilities, budget)
    classical_name = f"{classical_name}, at most {budget} parameters like the circuit"
    decision = tolerance_decision(chosen, simulator_tvd, classical_tvd, classical_name, tolerance)
    if any(not p["cost"]["known"] for p in front):
        notes.append("Noise profiles without a hardware sheet: machine time and cost unknown, only shots count.")
    summary = (
        f"Preference {fmt(preference, 2)} (0: performance, 1: cost): chosen point {chosen['label']} "
        f"on \"{chosen['backend_label']}\", TVD {fmt(chosen['tvd'])}, training cost "
        + (f"{fmt(chosen['cost']['money'], 2)} {chosen['cost']['currency'] or ''}".strip() if chosen["cost"]["money"] is not None else "unknown")
        + f", {chosen['cost']['evaluations']} circuit evaluations, among {len(front)} front point(s) out of {len(points)}."
    )
    return {
        "points": points,
        "front": [p for p in points if p["on_front"]],
        "chosen": {key: chosen[key] for key in ("config", "label", "backend_label", "tvd", "fidelity", "uncertainty", "cost", "score", "cost_key")},
        "decision": decision,
        "summary": summary,
        "notes": notes,
        "preference": preference,
        "tolerance": tolerance,
        "shots": shots,
        "simulator_reference": bool(hardware),
        "warning": COMPARABILITY_WARNING if any(b.startswith("fiche:") for b in hardware) else None,
    }


def _config_id(config: dict) -> tuple:
    return (config["ansatz"], config["layers"], config.get("loss"), config.get("optimizer"))
