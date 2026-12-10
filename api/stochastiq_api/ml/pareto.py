"""Compromis performance / coût : front de Pareto, curseur de préférence et tolérance.

Front de Pareto (``pareto_front``) : un point est dominé si un autre est au
moins aussi bon sur tous les objectifs et strictement meilleur sur l'un
d'eux. Objectifs par défaut : TVD (à minimiser), fidélité (à maximiser),
temps machine, coût monétaire, tirages et évaluations de circuits (à minimiser). Les objectifs
absents d'un point (fidélité non prédite, par exemple) sont ignorés pour ce
point.

Curseur (``choose``) : préférence p entre 0 (performance) et 1 (économie).
La TVD et le coût (en euros si au moins un point coûte quelque chose, sinon
temps machine, sinon tirages, sinon évaluations de circuits) sont ramenés entre 0 et 1 sur le front
(min-max) ; le point retenu minimise (1 - p) · TVD normalisée + p · coût
normalisé, à égalité la TVD la plus basse. *Choix de modélisation (somme
pondérée), à valider.*

Tolérance (``tolerance_decision``) : gain relatif = (TVD de la référence -
TVD du candidat) / max(TVD de la référence, 0,001).

1. Modèle : si le gain du QCBM simulé (TVD idéale) sur la meilleure
   référence classique est inférieur à la tolérance, la recommandation est
   la méthode classique.
2. Matériel : sinon, si le point retenu est une machine quantique et que son
   gain sur le simulateur (même configuration en simulation idéale) est
   inférieur à la tolérance, la recommandation est le simulateur. À 3-8
   qubits, c'est presque toujours le cas : la simulation exacte est plus
   fidèle qu'une machine bruitée et ne coûte pas de temps machine.
3. Sinon, le point retenu.
"""

import math

import numpy as np

OBJECTIVES = {"tvd": "min", "fidelity": "max", "qpu_s": "min", "money": "min", "shots": "min", "evaluations": "min"}
GAIN_FLOOR = 1e-3


def _value(item: dict, key: str):
    if key in item and item[key] is not None:
        return item[key]
    return (item.get("cost") or {}).get(key)


def dominates(a: dict, b: dict, objectives: dict[str, str]) -> bool:
    """Vrai si ``a`` domine ``b`` sur les objectifs renseignés pour les deux."""
    better = False
    for key, sense in objectives.items():
        va, vb = _value(a, key), _value(b, key)
        if va is None or vb is None or (isinstance(va, float) and math.isnan(va)) or (isinstance(vb, float) and math.isnan(vb)):
            continue
        if sense == "max":
            va, vb = -va, -vb
        if va > vb:
            return False
        if va < vb:
            better = True
    return better


def pareto_front(items: list[dict], objectives: dict[str, str] | None = None) -> list[dict]:
    """Points non dominés, dans l'ordre d'entrée (les points identiques ne se dominent pas)."""
    objectives = objectives or OBJECTIVES
    return [item for i, item in enumerate(items) if not any(dominates(other, item, objectives) for j, other in enumerate(items) if j != i)]


def cost_key(front: list[dict]) -> str:
    """Grandeur de coût du curseur : euros si un point coûte, sinon temps machine, sinon tirages, sinon évaluations."""
    for key in ("money", "qpu_s", "shots", "evaluations"):
        values = [_value(item, key) for item in front]
        if any(v not in (None, 0) for v in values):
            return key
    return "money"


def _normalized(values: list[float]) -> list[float]:
    low, high = min(values), max(values)
    if high - low < 1e-15:
        return [0.0 for _ in values]
    return [(v - low) / (high - low) for v in values]


def choose(front: list[dict], preference: float) -> dict:
    """Point du front retenu pour une préférence entre 0 (performance) et 1 (économie)."""
    if not front:
        raise ValueError("Empty front.")
    if not 0 <= preference <= 1:
        raise ValueError("The preference must be between 0 and 1.")
    key = cost_key(front)
    quality = _normalized([float(item["tvd"]) for item in front])
    cost = _normalized([float(_value(item, key) or 0.0) for item in front])
    scores = [(1 - preference) * q + preference * c for q, c in zip(quality, cost)]
    best = min(range(len(front)), key=lambda i: (round(scores[i], 12), front[i]["tvd"]))
    return {**front[best], "score": scores[best], "cost_key": key}


# TVD sous laquelle une référence classique est tenue pour exacte (table complète, MPS ou RBM assez grands).
EXACT_TVD = 1e-4


def relative_gain(reference: float, candidate: float) -> float:
    return (reference - candidate) / max(reference, GAIN_FLOOR)


def pct(value: float) -> str:
    return f"{100 * value:.1f}%"


def tolerance_decision(chosen: dict, simulator_tvd: float, classical_tvd: float, classical_name: str, tolerance: float) -> dict:
    """Décision finale : « classical », « simulator » ou « quantum_hardware » / « simulator » retenu sur le front.

    ``chosen`` : point retenu (``backend``, ``tvd``) ; ``simulator_tvd`` : TVD de
    la même configuration en simulation idéale ; ``classical_tvd`` : TVD de la
    meilleure référence classique. Retourne ``choice``, ``gain_vs_classical``,
    ``gain_vs_simulator`` (ou None) et ``explanation``.
    """
    gain_classical = relative_gain(classical_tvd, simulator_tvd)
    on_hardware = chosen["config"]["backend"] != "simulateur_ideal"
    machine = chosen.get("backend_label") or chosen["config"]["backend"]
    gain_simulator = relative_gain(simulator_tvd, chosen["tvd"]) if on_hardware else None
    if gain_classical < tolerance and classical_tvd <= EXACT_TVD:
        explanation = (
            f"Recommendation: the classical method ({classical_name}). It reproduces the distribution exactly "
            f"(TVD {chosen_tvd(classical_tvd)}), while the best QCBM, even simulated without noise, reaches TVD {chosen_tvd(simulator_tvd)}: "
            "quantum is not worth it here. A QCBM only makes sense with far fewer parameters than the classical models that fit the data."
        )
        choice = "classical"
    elif gain_classical < tolerance:
        explanation = (
            f"Recommendation: the classical method ({classical_name}). The best QCBM, even simulated without noise "
            f"(TVD {chosen_tvd(simulator_tvd)}), is "
            + (f"only {pct(gain_classical)} better than" if gain_classical >= 0 else f"{pct(-gain_classical)} worse than")
            + f" {classical_name} "
            f"(TVD {chosen_tvd(classical_tvd)}), below your tolerance of {pct(tolerance)}: quantum is not worth it here."
        )
        choice = "classical"
    elif on_hardware and gain_simulator < tolerance:
        explanation = (
            f"Recommendation: the QCBM on a simulator. It is {pct(gain_classical)} better than {classical_name}, "
            f"but the machine \"{machine}\" (TVD {chosen_tvd(chosen['tvd'])}) does not improve on the simulator "
            f"(TVD {chosen_tvd(simulator_tvd)}) by at least {pct(tolerance)}: at this number of qubits, exact simulation is more faithful "
            "and costs no machine time."
        )
        choice = "simulator"
    else:
        where = f"on \"{machine}\"" if on_hardware else "on a simulator"
        explanation = (
            f"Recommendation: the QCBM {where} (TVD {chosen_tvd(chosen['tvd'])}), {pct(gain_classical)} better than "
            f"{classical_name} in ideal simulation, above your tolerance of {pct(tolerance)}."
        )
        choice = "quantum_hardware" if on_hardware else "simulator"
    return {
        "choice": choice,
        "gain_vs_classical": gain_classical,
        "gain_vs_simulator": gain_simulator,
        "tolerance": tolerance,
        "classical": {"name": classical_name, "tvd": classical_tvd},
        "simulator_tvd": simulator_tvd,
        "explanation": explanation,
    }


def chosen_tvd(value: float) -> str:
    return f"{value:.4f}"


def front_mask(points: np.ndarray, senses: list[str]) -> np.ndarray:
    """Masque du front pour un tableau n × d (utilitaire vectorisé pour la validation)."""
    signed = points * np.array([-1 if s == "max" else 1 for s in senses])
    n = len(signed)
    mask = np.ones(n, dtype=bool)
    for i in range(n):
        if not mask[i]:
            continue
        dominated = np.all(signed <= signed[i], axis=1) & np.any(signed < signed[i], axis=1)
        if dominated.any():
            mask[i] = False
    return mask
