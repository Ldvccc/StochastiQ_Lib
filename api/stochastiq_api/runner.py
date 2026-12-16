"""Calculs exécutés dans un processus séparé (aucun accès à la base ici).

Chaque fonction n'appelle que la bibliothèque ``stochastiq`` et retourne un
résultat sérialisable en JSON standard (les ``NaN`` deviennent ``None``).
"""

import json
import math
import time

import numpy as np

from stochastiq import (
    build_ansatz,
    classical_baselines,
    distribution_metrics,
    noisy_probabilities,
    noisy_tvd,
    problem_features,
    resplit_binned,
    train_qcbm,
    build_from_spec,
    load_qasm,
    validate_ansatz,
    circuit_stats,
    compare,
    entangling_capability,
    expressibility,
    fidelity_histogram,
    fit_decay,
    gradient_scaling,
    gradient_variance_details,
    hardware_cost,
    pareto_front,
)


def to_json(value):
    """Convertit récursivement les types numpy en types JSON ; ``NaN`` et infinis en ``None``."""
    if isinstance(value, dict):
        return {str(key): to_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_json(item) for item in value]
    if isinstance(value, np.ndarray):
        return to_json(value.tolist())
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return None if not math.isfinite(value) else float(value)
    return value


def make_circuit(ref, n_qubits: int, layers: int):
    """Circuit d'un ansatz du catalogue (nom) ou personnalisé (``{"custom": {...}}``, résolu par l'API)."""
    if isinstance(ref, str):
        return build_ansatz(ref, n_qubits, layers)
    custom = ref["custom"]
    if custom["format"] == "spec":
        return validate_ansatz(build_from_spec(json.loads(custom["content"]), n_qubits, layers))
    return validate_ansatz(load_qasm(custom["content"]))


def ansatz_key(ref) -> str:
    """Nom affiché d'un ansatz dans les résultats (nom du catalogue ou nom donné par le client)."""
    return ref if isinstance(ref, str) else ref["custom"]["name"]


# Tirages de la carte « Dégradation sous bruit » du diagnostic (topologie en ligne).
DIAGNOSTIC_NOISE_SAMPLES = 20


def _diagnostic(p: dict) -> dict:
    ansatz = make_circuit(p["ansatz"], p["n_qubits"], p["layers"])
    gradient = gradient_variance_details(
        ansatz, n_samples=p["n_samples"], observable=p["observable"], seed=p["seed"]
    )
    return {
        "expressibility": expressibility(ansatz, n_samples=p["n_samples"], seed=p["seed"]),
        "entangling_capability": entangling_capability(ansatz, n_samples=p["n_samples"], seed=p["seed"]),
        "gradient": {
            "mean_variance": gradient["mean_variance"],
            "active_mean_variance": gradient["active_mean_variance"],
            "inactive_fraction": gradient["inactive_fraction"],
            "n_inactive_parameters": gradient["n_inactive_parameters"],
            "n_parameters": len(gradient["variance_per_parameter"]),
        },
        "stats": circuit_stats(ansatz),
        "histogram": fidelity_histogram(ansatz, n_samples=p["n_samples"], seed=p["seed"]),
        "noise": (
            noisy_tvd(ansatz, p["noise_profile"], "line", n_samples=DIAGNOSTIC_NOISE_SAMPLES, seed=p["seed"])
            if p.get("noise_profile") is not None
            else None
        ),
    }


def _compare(p: dict) -> dict:
    circuits = {}
    for ref in p["ansatz"]:
        key = ansatz_key(ref)
        while key in circuits:  # un nom personnalisé peut répéter un nom du catalogue
            key += " (custom)"
        circuits[key] = make_circuit(ref, p["n_qubits"], p["layers"])
    df = compare(circuits, n_samples=p["n_samples"], seed=p["seed"], n_seeds=p["n_seeds"])
    front = pareto_front(list(zip(df["expressibility"], df["gradient_variance_active"])))
    rows = [
        {"ansatz": name, **row, "pareto": on_front}
        for (name, row), on_front in zip(df.to_dict(orient="index").items(), front)
    ]
    return {"rows": rows}


def _scaling(p: dict) -> dict:
    observables = ["Z0", "Zall"] if p["compare_observables"] else [p["observable"]]
    series = []
    for observable in observables:
        for ref in p["ansatz"]:
            df = gradient_scaling(
                ref if isinstance(ref, str) else (lambda n, layers, ref=ref: make_circuit(ref, n, layers)),
                range(p["qubit_min"], p["qubit_max"] + 1),
                layers=p["layers"],
                layers_mode=p["layers_mode"],
                n_samples=p["n_samples"],
                observable=observable,
                seed=p["seed"],
            )
            series.append(
                {
                    "ansatz": ansatz_key(ref),
                    "observable": observable,
                    "rows": df.to_dict(orient="records"),
                    "fit_active": fit_decay(df["n_qubits"], df["active_mean_variance"]),
                    "fit_all": fit_decay(df["n_qubits"], df["mean_variance"]),
                }
            )
    return {"series": series}


def _hardware(p: dict) -> dict:
    ansatz = make_circuit(p["ansatz"], p["n_qubits"], p["layers"])
    return hardware_cost(ansatz, topology=p["topology"], seed=p["seed"])


def evaluate_under_noise(ansatz, learned, target, evaluation: dict, seed: int) -> dict:
    """Métriques de la distribution bruitée obtenue avec les paramètres appris ``learned``."""
    noisy = noisy_probabilities(ansatz, learned, evaluation["profile"], evaluation["topology"], seed)
    return {**evaluation, "probabilities": noisy, "metrics": distribution_metrics(target, noisy)}


def _fit(ansatz, p: dict, target, seed: int) -> dict:
    return train_qcbm(ansatz, target, loss=p["loss"], optimizer=p["optimizer"], max_iter=p["max_iter"],
                      learning_rate=p["learning_rate"], shots=p["shots"], seed=seed)


def _training(p: dict) -> dict:
    ansatz = make_circuit(p["ansatz"], p["n_qubits"], p["layers"])
    start = time.perf_counter()
    result = _fit(ansatz, p, p["target"], p["seed"])
    # Durées réelles (secondes), pour la base de benchmarks.
    timing = {"training_s": time.perf_counter() - start, "noise_s": None}
    resplits = None
    if p.get("resplits"):
        start = time.perf_counter()
        resplits = _resplits(ansatz, p)
        result = _restart_outliers(ansatz, p, result, resplits)
        timing["resplits_s"] = time.perf_counter() - start
    noise = None
    if p.get("evaluate_noise") is not None:
        start = time.perf_counter()
        noise = evaluate_under_noise(ansatz, result["params"], p["target"], p["evaluate_noise"], p["seed"])
        timing["noise_s"] = time.perf_counter() - start
    out = {
        **result,
        # Références classiques à budget de paramètres égal (au plus autant que le circuit entraîné).
        "baselines": classical_baselines(p["target"], max_parameters=ansatz.num_parameters),
        "problem_features": problem_features(p["target"]),
        "noise": noise,
        "timing": timing,
    }
    if resplits is not None:
        out["resplits"] = [{k: v for k, v in r.items() if not k.startswith("_")} for r in resplits]
    return out


def _tvd(a, b) -> float:
    return float(0.5 * np.abs(np.asarray(a, dtype=float) - np.asarray(b, dtype=float)).sum())


def _resplits(ansatz, p: dict) -> list[dict]:
    """Partages aléatoires supplémentaires (graines 1 à N) : chaque modèle réentraîné, erreurs sur sa partie de test."""
    held = p["holdout"]
    out = []
    for seed in range(1, p["resplits"] + 1):
        train, test = resplit_binned(p["target"], held["test"], held["train_rows"], held["test_rows"], seed=seed)
        trained = _fit(ansatz, p, train, p["seed"] + seed)
        models = {"qcbm": trained["probabilities"]}
        models.update({k: v["probabilities"] for k, v in classical_baselines(train, max_parameters=ansatz.num_parameters).items()})
        out.append({"seed": seed, "models": {k: {"tvd": _tvd(q, test), "fit_tvd": _tvd(q, train)} for k, q in models.items()},
                    "_train": train, "_test": test})
    return out


# Départ aberrant : erreur d'entraînement au-dessus de 2 fois la médiane des partages et de la médiane + 2 points.
EXTRA_STARTS = 2


def _outlier(fit: float, median: float) -> bool:
    return fit > 2 * median and fit > median + 0.02


def _restart_outliers(ansatz, p: dict, main: dict, resplits: list[dict]) -> dict:
    """Relance le QCBM d'un partage dont l'entraînement a échoué (départ bloqué) : au plus EXTRA_STARTS
    nouveaux départs (graines + 100·k), on garde le meilleur sur l'entraînement. La partie de test n'intervient pas.

    Retourne le résultat du premier partage (remplacé s'il a été relancé) ; ``restarts`` y note les relances.
    """
    fits = [main["metrics"]["tvd"]] + [r["models"]["qcbm"]["fit_tvd"] for r in resplits]
    median = float(np.median(fits))
    restarts = []
    for split, fit in enumerate(fits):
        if not _outlier(fit, median):
            continue
        target = p["target"] if split == 0 else resplits[split - 1]["_train"]
        base_seed = p["seed"] + split
        best, best_fit, tried = None, fit, 1
        for k in range(1, EXTRA_STARTS + 1):
            trained = _fit(ansatz, p, target, base_seed + 100 * k)
            tried += 1
            new_fit = _tvd(trained["probabilities"], target)
            if new_fit < best_fit:
                best, best_fit = (trained, base_seed + 100 * k), new_fit
            if not _outlier(best_fit, median):
                break
        restarts.append({"split": split + 1, "starts": tried, "fit_before": fit, "fit_after": best_fit,
                         "seed": best[1] if best else base_seed})
        if best is None:
            continue
        if split == 0:
            main = {**best[0], "start_seed": best[1]}
        else:
            r = resplits[split - 1]
            r["models"]["qcbm"] = {"tvd": _tvd(best[0]["probabilities"], r["_test"]), "fit_tvd": best_fit}
    return {**main, "restarts": restarts}


def _noise(p: dict) -> dict:
    ansatz = make_circuit(p["ansatz"], p["n_qubits"], p["layers"])
    return noisy_tvd(ansatz, p["profile"], p["topology"], n_samples=p["n_samples"], seed=p["seed"])


KINDS = {
    "diagnostic": _diagnostic,
    "compare": _compare,
    "scaling": _scaling,
    "hardware": _hardware,
    "training": _training,
    "noise": _noise,
}


def execute(kind: str, params: dict, models_dir: str | None = None) -> dict:
    """Exécute un run et retourne son résultat sérialisable (``models_dir`` : modèle de prédiction)."""
    if kind == "recommendation":
        from .ml.recommendation import run_recommendation

        return to_json(run_recommendation(params, models_dir))
    if kind == "hardware_compare":
        from .hardware_compare import run_hardware_compare

        return to_json(run_hardware_compare(params))
    return to_json(KINDS[kind](params))
