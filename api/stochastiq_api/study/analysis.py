"""Chiffres de l'étude « Go / No-Go quantique », tirés des sorties brutes du moteur.

Les sorties (``engine``) sont celles de l'API : problème, recommandation V0 sur
simulateur idéal, recommandation sur les machines demandées, run d'entraînement
de la configuration conseillée.

Échantillons avec une partie de test (``holdout_probabilities`` du problème) :
les modèles ont appris sur la partie d'entraînement ; chaque erreur affichée est
alors mesurée sur la partie de test (l'erreur d'ajustement est gardée dans
``fit_tvd``), la table exacte devient l'histogramme empirique, un concurrent
comme les autres, et le verdict suit la comparaison sur la partie de test. Les données de contexte (validation du
recommandeur, validation contre les modèles classiques, régimes de 6 à 12
qubits) sont lues dans ``data_dir`` quand elles existent ; sinon le rapport
omet les passages correspondants.
"""

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pandas as pd

from stochastiq.distributions import bitstring, distribution_descriptors

from .report import MARGIN, metric_check, model_label, render_report, render_summary

VALIDATION = Path("validation") / "summary.json"
CLASSICAL = Path("validation") / "classical" / "summary.json"
SCALING = Path("exploration") / "regimes" / "scaling.csv"


def _read_json(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def analyse(engine: dict, data_dir: Path) -> dict:
    """Chiffres du rapport, tirés des sorties brutes du moteur."""
    problem = engine["problem"]
    target = np.array(problem["probabilities"])
    n = problem["n_qubits"]
    ideal = engine["ideal"]
    rec = ideal["recommendation"]
    a: dict = {"n": n, "target": target, "descriptors": distribution_descriptors(target), "rec": rec, "base_rows": ideal.get("base_rows")}
    a["family"] = ideal["problem"]["family"]
    source = problem.get("source_params") or {}
    if source.get("format") == "samples":
        a["n_vars"], a["rows"], a["encoding"] = len(source["ranges"]), source["rows"], source.get("encoding", "binary")
    a["decision"] = (ideal.get("tradeoff") or {}).get("decision")
    training = engine.get("training")
    if training:
        res = training["result"]
        a["qcbm"] = {"tvd": res["metrics"]["tvd"], "probs": np.array(res["probabilities"]), "n_parameters": res["n_parameters"], "seconds": res["timing"]["training_s"]}
        baselines = res["baselines"]
        a["baselines"] = baselines
        # Modèle livré : la meilleure référence classique qui apprend (la table exacte ne fait que recopier les données).
        learners = {k: v for k, v in baselines.items() if k != "exact_table"}
        name = min(learners, key=lambda k: learners[k]["metrics"]["tvd"])
        a["delivered_name"], a["delivered"] = name, learners[name]
        best_any = min(baselines, key=lambda k: baselines[k]["metrics"]["tvd"])
        a["best_classical_tvd"] = baselines[best_any]["metrics"]["tvd"]
        q, c = a["qcbm"]["tvd"], a["best_classical_tvd"]
        a["head_to_head"] = "quantum" if q < (1 - MARGIN) * c else "classical" if q > (1 + MARGIN) * c else "equivalent"
        a["weak"] = baselines["chow_liu"]
        a["history"] = res.get("history")
        a["metric_check"] = metric_check(target, a["qcbm"]["probs"], baselines)
        if problem.get("holdout_probabilities"):
            _holdout_view(a, problem, engine.get("tolerance", MARGIN), res.get("resplits") or [])
            a["holdout"]["restarts"] = res.get("restarts") or []
        elif (a["decision"] or {}).get("choice") in ("simulator", "quantum_hardware"):
            # Le recommandeur décide sur une erreur prédite ; l'entraînement réel tranche : si le meilleur modèle classique
            # de même taille fait au moins aussi bien, à la tolérance près, le verdict est classique.
            if q >= (1 - engine.get("tolerance", MARGIN)) * c:
                a["decision"] = {**a["decision"], "choice": "classical", "basis": "training"}
    hw = engine.get("hardware")
    if hw and hw["tradeoff"]["points"]:
        machines = {}
        for p in hw["tradeoff"]["points"]:
            m = machines.setdefault(p["backend_label"], {"tvd": [], "money": [], "qpu_s": []})
            m["tvd"].append(p["tvd"])
            if p["cost"]["money"] is not None:
                m["money"].append(p["cost"]["money"])
                m["qpu_s"].append(p["cost"]["qpu_s"])
        a["machines"] = machines
        a["hw_decision"] = hw["tradeoff"]["decision"]
        a["hw_warning"] = hw["tradeoff"].get("warning")
        a["best_machine_tvd"] = min(p["tvd"] for p in hw["tradeoff"]["points"])
        monies = [p["cost"]["money"] for p in hw["tradeoff"]["points"] if p["cost"]["money"] is not None]
        a["money_range"] = (min(monies), max(monies)) if monies else None
        qpus = [p["cost"]["qpu_s"] for p in hw["tradeoff"]["points"] if p["cost"]["qpu_s"] is not None]
        a["qpu_range"] = (min(qpus), max(qpus)) if qpus else None
    # Verdict global : non dès que le classique gagne sur simulateur idéal ; sinon simulateur ou machine.
    choice = (a["decision"] or {}).get("choice")
    if choice == "classical":
        a["verdict"] = ("NOT YET", "Classical today, quantum to watch")
    elif choice == "simulator" and (a.get("hw_decision") or {}).get("choice") == "quantum_hardware":
        a["verdict"] = ("GO", "Quantum, on hardware")
    elif choice == "simulator":
        a["verdict"] = ("GO", "Quantum, in simulation only")
    else:
        a["verdict"] = ("NO DATA", "Run a benchmark on your data")
    data_dir = Path(data_dir)
    a["validation"] = _read_json(data_dir / VALIDATION)
    a["classical_validation"] = _read_json(data_dir / CLASSICAL)
    a["scaling"] = scaling_table(data_dir / SCALING, a["family"]) if (data_dir / SCALING).is_file() else None
    return a


def _tvd(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    return 0.5 * np.abs(np.asarray(p) - np.asarray(q)).sum(axis=-1)


def _holdout_view(a: dict, problem: dict, tolerance: float, resplits: list[dict], draws: int = 1000) -> None:
    """Erreurs sur la partie de test, plancher de bruit d'échantillonnage et robustesse du verdict.

    Avec des partages supplémentaires (``resplits`` du run d'entraînement), chaque erreur est la moyenne
    sur tous les partages, et la robustesse est la part des partages où le même camp reste devant.
    """
    test = np.array(problem["holdout_probabilities"], dtype=float)
    info = problem["source_params"]["holdout"]
    n_train, n_test = int(info["train_rows"]), int(info["test_rows"])
    baselines = {}
    for name, model in a["baselines"].items():
        key = "histogram" if name == "exact_table" else name
        probs = np.array(model["probabilities"], dtype=float)
        baselines[key] = {**model, "metrics": {**model["metrics"], "tvd": float(_tvd(probs, test)), "fit_tvd": model["metrics"]["tvd"]}}
    qcbm = {**a["qcbm"], "fit_tvd": a["qcbm"]["tvd"], "tvd": float(_tvd(a["qcbm"]["probs"], test))}
    per_split = None
    if resplits:
        # Erreurs de chaque modèle sur chaque partage (le premier : celui du problème) ; moyenne et écart-type.
        first = {"qcbm": (qcbm["tvd"], qcbm["fit_tvd"]), **{k: (v["metrics"]["tvd"], v["metrics"]["fit_tvd"]) for k, v in baselines.items()}}
        runs = [first] + [{("histogram" if k == "exact_table" else k): (m["tvd"], m["fit_tvd"]) for k, m in r["models"].items()} for r in resplits]
        per_split = {k: [r[k][0] for r in runs] for k in first if all(k in r for r in runs)}
        fits = {k: [r[k][1] for r in runs] for k in per_split}
        baselines = {k: {**v, "metrics": {**v["metrics"], "tvd": float(np.mean(per_split[k])), "tvd_sd": float(np.std(per_split[k], ddof=1)),
                                          "fit_tvd": float(np.mean(fits[k]))}} for k, v in baselines.items() if k in per_split}
        qcbm.update(tvd=float(np.mean(per_split["qcbm"])), tvd_sd=float(np.std(per_split["qcbm"], ddof=1)), fit_tvd=float(np.mean(fits["qcbm"])))
    # Modèle livré : le meilleur sur la partie de test, histogramme compris (il ne peut plus recopier ces données).
    name = min(baselines, key=lambda k: baselines[k]["metrics"]["tvd"])
    q, c = qcbm["tvd"], baselines[name]["metrics"]["tvd"]
    a.update({
        "qcbm": qcbm,
        "baselines": baselines,
        "delivered_name": name,
        "delivered": baselines[name],
        "best_classical_tvd": c,
        "head_to_head": "quantum" if q < (1 - MARGIN) * c else "classical" if q > (1 + MARGIN) * c else "equivalent",
        "weak": baselines["chow_liu"],
        "eval_target": test,
        "metric_check": metric_check(test, qcbm["probs"], baselines),
    })
    rng = np.random.default_rng(0)
    # Plancher : erreur d'un modèle parfait (la distribution de tous les échantillons) mesurée sur n_test tirages.
    pooled = (n_train * a["target"] + n_test * test) / (n_train + n_test)
    floor = float(_tvd(rng.multinomial(n_test, pooled, size=draws) / n_test, pooled).mean())
    # Robustesse : la partie de test rééchantillonnée ; part des tirages où le même camp reste devant.
    resampled = rng.multinomial(n_test, test, size=draws) / n_test
    q_draws = _tvd(resampled, qcbm["probs"])
    c_draws = _tvd(resampled, np.array(baselines[name]["probabilities"], dtype=float))
    ahead = "quantum" if q < c else "classical"
    share = float(np.mean(q_draws < c_draws) if ahead == "quantum" else np.mean(c_draws <= q_draws))
    a["holdout"] = {"fraction": info["fraction"], "seed": info.get("seed", 0), "rows": n_train + n_test, "train_rows": n_train,
                    "test_rows": n_test, "floor": floor, "ahead": ahead, "confidence": share, "draws": draws, "splits": 1}
    if per_split:
        # Robustesse sur les partages : part de ceux où le camp en tête (en moyenne) reste devant.
        pairs = list(zip(per_split["qcbm"], per_split[name]))
        wins = sum(qs < cs for qs, cs in pairs) if ahead == "quantum" else sum(cs <= qs for qs, cs in pairs)
        a["holdout"].update(splits=len(pairs), wins=int(wins), confidence=wins / len(pairs), per_split=pairs)
    # Verdict : le quantique doit battre le meilleur modèle classique sur la partie de test d'au moins la tolérance.
    decision = dict(a.get("decision") or {})
    decision["choice"] = "simulator" if q < (1 - tolerance) * c else "classical"
    decision["basis"] = "holdout"
    a["decision"] = decision


def scaling_table(path: Path, family: str) -> dict:
    """Erreur du QCBM et de la meilleure référence (choisis sur l'ajustement) de 6 à 12 qubits, par famille."""
    frame = pd.read_csv(path)
    frame = frame[frame.n_qubits >= 6]
    out = {}
    for target in {family, "quantum_native"} & set(frame.target):
        rows = frame[frame.target == target]
        q = rows[rows.model == "qcbm"].sort_values("fit_tvd").groupby("n_qubits").first().tvd
        c = rows[rows.model != "qcbm"].sort_values("fit_tvd").groupby("n_qubits").first().tvd
        out[target] = {"n": [int(i) for i in q.index], "qcbm": q.tolist(), "classical": c.reindex(q.index).tolist()}
    return out


def model_file(a: dict) -> dict:
    """Le modèle classique livré (``model.json``) : probabilités, et poids pour une RBM."""
    deliv = a["delivered"]
    n = a["n"]
    out = {
        "model": a["delivered_name"],
        "label": model_label(a["delivered_name"]),
        "n_variables": n,
        "n_parameters": deliv["n_parameters"],
        "error_tvd": deliv["metrics"]["tvd"],
        # Échantillons avec partie de test : error_tvd est mesurée sur la partie de test, celle-ci sur l'entraînement.
        **({"error_measured_on": "held-out test samples", "error_tvd_training": deliv["metrics"]["fit_tvd"]} if "fit_tvd" in deliv["metrics"] else {}),
        "bit_order": "outcome index k: variable q is bit q of k (little-endian, Qiskit convention)",
        "probabilities": deliv["probabilities"],
        "outcomes": [bitstring(i, n) for i in range(2**n)],
    }
    if "weights" in deliv:
        out["weights"] = deliv["weights"]
        out["formula"] = "p(v) proportional to exp(visible_bias·v + sum_j log(1 + exp(hidden_bias_j + w_j·v)))"
    return out


def to_jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    return value


def render_study(engine: dict, settings: dict, meta: dict, data_dir: Path) -> dict:
    """Les deux documents de l'étude, le verdict et le modèle livré.

    ``settings`` porte les réglages lus par le rendu : ``client``, ``title``, ``csv``
    (vrai pour des données du client : sinon le rapport se dit « étude exemple »),
    ``tolerance``, ``preference``, ``max_iter``, ``seed``. ``meta`` : ``study_id``,
    ``date``, ``timestamp``, ``elapsed_s``, ``command``.
    """
    defaults = {"client": None, "title": None, "csv": None, "tolerance": 0.1, "preference": 0.5, "max_iter": 200, "seed": 0}
    args = SimpleNamespace(**{**defaults, **settings})
    a = analyse(engine, data_dir)
    return {
        "verdict": list(a["verdict"]),
        "summary_html": render_summary(a, args, meta),
        "report_html": render_report(a, args, meta),
        "model": model_file(a) if a.get("delivered") else None,
    }
