"""Comparaison inter-matériels et répétitions (run ``hardware_compare``, processus de calcul, sans base).

Protocole (voir ``stochastiq.backends``) :

1. l'ansatz est entraîné une fois en simulation idéale (même graine pour tous) ;
2. les paramètres appris sont évalués sur chaque fiche matériel : compilation
   vers ses portes natives et sa connectivité (même graine de transpilation),
   simulation bruitée commune paramétrée par la fiche, mêmes tirages et mêmes
   graines d'échantillonnage pour toutes les machines ;
3. chaque évaluation est répétée ``repetitions`` fois ; avec ``drift`` > 0,
   chaque répétition utilise une fiche perturbée (dérive simulée). La
   répétition r utilise la graine ``seed + r`` pour les tirages et
   ``seed · 1000 + r`` pour la dérive, identiques pour toutes les machines ;
4. moyenne ± écart-type de la TVD et de la fidélité ; une machine est
   « instable » si l'écart-type de la TVD dépasse ``instability_threshold``.

Coûts estimés par machine : temps machine et coût de l'évaluation (``eval_shots``
tirages, 1000 si l'évaluation est exacte), et d'un entraînement complet sur la
machine (circuits de l'optimiseur × tirages).
"""

import time

import numpy as np
from stochastiq import (
    classical_baselines,
    classical_fidelity,
    distribution_descriptors,
    distribution_metrics,
    train_qcbm,
)
from stochastiq.backends import (
    COMPARABILITY_WARNING,
    drift_profile,
    hardware_probabilities,
    load_profile,
    monetary_cost,
    qpu_seconds,
    training_circuits,
)

# Tirages de référence pour le coût quand l'évaluation est exacte.
COST_SHOTS = 1000


def _metrics(target, probs) -> dict:
    return {**distribution_metrics(target, probs), "fidelity": classical_fidelity(target, probs)}


def _mean_std(values: list[float]) -> tuple[float, float]:
    mean = float(np.mean(values))
    std = float(np.std(values, ddof=1)) if len(values) > 1 else 0.0
    return mean, std


def summarize(values_tvd: list[float], values_fidelity: list[float], threshold: float) -> dict:
    """Moyenne ± écart-type et instabilité (écart-type de la TVD au-dessus du seuil)."""
    tvd_mean, tvd_std = _mean_std(values_tvd)
    fid_mean, fid_std = _mean_std(values_fidelity)
    return {
        "n_repetitions": len(values_tvd),
        "tvd_mean": tvd_mean,
        "tvd_std": tvd_std,
        "fidelity_mean": fid_mean,
        "fidelity_std": fid_std,
        "unstable": len(values_tvd) > 1 and tvd_std > threshold,
    }


def evaluate_profile(circuit, learned, target, profile_id, p: dict) -> dict:
    """Évaluations répétées des paramètres appris sur une fiche, résumé et coûts."""
    base = load_profile(profile_id)
    repetitions = []
    stats = None
    first = p.get("first_repetition", 0)
    for r in range(first, first + p["repetitions"]):
        profile = drift_profile(base, p["drift"], p["seed"] * 1000 + r)
        start = time.perf_counter()
        probs, stats = hardware_probabilities(circuit, learned, profile, seed=p["seed"] + r, shots=p["eval_shots"])
        repetitions.append(
            {
                "index": r,
                "calibration": {**profile.calibration(), "connectivity": profile.connectivity},
                "metrics": _metrics(target, probs),
                "time_s": time.perf_counter() - start,
            }
        )
    summary = summarize(
        [rep["metrics"]["tvd"] for rep in repetitions],
        [rep["metrics"]["fidelity"] for rep in repetitions],
        p["instability_threshold"],
    )
    shots = p["eval_shots"] or COST_SHOTS
    eval_seconds = qpu_seconds(base, stats["duration_us"], shots)
    n_circuits = training_circuits(p["optimizer"], circuit.num_parameters, p["n_iterations"])
    train_seconds = qpu_seconds(base, stats["duration_us"], shots, n_circuits)
    return {
        "id": base.id,
        "label": base.label,
        "vendor": base.vendor,
        "technology": base.technology,
        "connectivity": base.connectivity,
        "basis_gates": list(base.basis_gates),
        "source": base.source,
        "compile": {k: stats[k] for k in ("n1q", "n2q", "depth", "duration_us", "gate_counts")},
        "repetitions": repetitions,
        "summary": summary,
        "cost": {
            "shots": shots,
            "currency": base.currency,
            "evaluation_qpu_s": eval_seconds,
            "evaluation_cost": monetary_cost(base, eval_seconds, shots),
            "training_circuits": n_circuits,
            "training_qpu_s": train_seconds,
            "training_cost": monetary_cost(base, train_seconds, shots * n_circuits, n_circuits),
        },
    }


def run_hardware_compare(p: dict) -> dict:
    from .runner import make_circuit

    circuit = make_circuit(p["ansatz"], p["n_qubits"], p["layers"])
    start = time.perf_counter()
    trained = train_qcbm(
        circuit,
        p["target"],
        loss=p["loss"],
        optimizer=p["optimizer"],
        max_iter=p["max_iter"],
        learning_rate=p["learning_rate"],
        shots=p["shots"],
        seed=p["seed"],
    )
    training_s = time.perf_counter() - start
    learned = trained["params"]
    settings = {**p, "n_iterations": trained["n_iterations"]}
    machines = [evaluate_profile(circuit, learned, p["target"], profile_id, settings) for profile_id in p["profiles"]]
    baselines = classical_baselines(p["target"], max_parameters=circuit.num_parameters)
    return {
        "ideal": {
            "metrics": {**trained["metrics"], "fidelity": classical_fidelity(p["target"], trained["probabilities"])},
            "loss": trained["loss"],
            "optimizer": trained["optimizer"],
            "n_iterations": trained["n_iterations"],
            "time_s": training_s,
        },
        "params": learned,
        "baselines": {name: {"metrics": b["metrics"], "n_parameters": b["n_parameters"]} for name, b in baselines.items()},
        "problem_features": distribution_descriptors(p["target"]),
        "machines": machines,
        "protocol": {
            "eval_shots": p["eval_shots"],
            "repetitions": p["repetitions"],
            "drift": p["drift"],
            "instability_threshold": p["instability_threshold"],
            "seed": p["seed"],
        },
        "warning": COMPARABILITY_WARNING,
    }
