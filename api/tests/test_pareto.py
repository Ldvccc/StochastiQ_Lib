"""Front de Pareto qualité / coût, curseur de préférence et tolérance."""

import numpy as np
import pytest

from stochastiq_api.ml.pareto import choose, cost_key, dominates, front_mask, pareto_front, relative_gain, tolerance_decision


def point(name, tvd, money, fidelity=None, qpu_s=None, backend="fiche:x"):
    return {"name": name, "tvd": tvd, "fidelity": fidelity, "config": {"backend": backend},
            "cost": {"money": money, "qpu_s": qpu_s, "shots": 1000}}


def names(items):
    return [i["name"] for i in items]


def test_front_ecarte_les_points_domines():
    items = [point("a", 0.05, 10), point("b", 0.10, 1), point("c", 0.12, 5), point("d", 0.05, 12), point("e", 0.20, 0.5)]
    # c est dominé par b (pire TVD, plus cher) ; d par a (même TVD, plus cher).
    assert names(pareto_front(items)) == ["a", "b", "e"]


def test_points_identiques_ne_se_dominent_pas():
    items = [point("a", 0.05, 1), point("b", 0.05, 1)]
    assert names(pareto_front(items)) == ["a", "b"]


def test_objectif_manquant_ignore_et_fidelite_maximisee():
    a, b = point("a", 0.05, 1, fidelity=0.99), point("b", 0.05, 1, fidelity=0.90)
    assert dominates(a, b, {"tvd": "min", "fidelity": "max", "money": "min"})
    c = point("c", 0.05, 1, fidelity=None)
    assert not dominates(a, c, {"tvd": "min", "fidelity": "max", "money": "min"})


def test_curseur_va_de_la_performance_a_l_economie():
    front = [point("precis", 0.02, 100), point("milieu", 0.05, 10), point("econome", 0.15, 1)]
    assert choose(front, 0.0)["name"] == "precis"
    assert choose(front, 1.0)["name"] == "econome"
    assert choose(front, 0.5)["name"] == "milieu"
    assert choose(front, 0.5)["cost_key"] == "money"
    with pytest.raises(ValueError):
        choose(front, 1.5)
    with pytest.raises(ValueError):
        choose([], 0.5)


def test_cle_de_cout_par_defaut():
    free = [point("a", 0.1, 0, qpu_s=0), point("b", 0.2, 0, qpu_s=0)]
    assert cost_key(free) == "shots"
    simulated = [{"tvd": 0.1, "cost": {"money": 0, "qpu_s": 0, "shots": 0, "evaluations": 900}}, {"tvd": 0.2, "cost": {"money": 0, "qpu_s": 0, "shots": 0, "evaluations": 300}}]
    assert cost_key(simulated) == "evaluations"
    timed = [point("a", 0.1, 0, qpu_s=3.0), point("b", 0.2, 0, qpu_s=1.0)]
    assert cost_key(timed) == "qpu_s"


def test_tolerance_recommande_le_classique():
    chosen = point("q", 0.095, 5)
    decision = tolerance_decision(chosen, simulator_tvd=0.095, classical_tvd=0.10, classical_name="arbre de Chow-Liu", tolerance=0.10)
    assert decision["choice"] == "classical"
    assert decision["gain_vs_classical"] == pytest.approx(0.05)
    assert "méthode classique (arbre de Chow-Liu)" in decision["explanation"]
    assert "ne vaut pas le coup" in decision["explanation"]


def test_tolerance_recommande_le_simulateur_plutot_que_la_machine():
    chosen = point("q", 0.06, 5)
    decision = tolerance_decision(chosen, simulator_tvd=0.03, classical_tvd=0.10, classical_name="marginales", tolerance=0.10)
    assert decision["choice"] == "simulator"
    assert decision["gain_vs_simulator"] < 0
    assert "QCBM sur simulateur" in decision["explanation"]


def test_tolerance_garde_le_point_retenu():
    on_simulator = tolerance_decision(point("s", 0.03, 0, backend="simulateur_ideal"), 0.03, 0.10, "marginales", 0.10)
    assert on_simulator["choice"] == "simulator" and on_simulator["gain_vs_simulator"] is None
    hardware = tolerance_decision(point("q", 0.02, 5), simulator_tvd=0.03, classical_tvd=0.10, classical_name="marginales", tolerance=0.10)
    assert hardware["choice"] == "quantum_hardware"


def test_gain_relatif_borne_pres_de_zero():
    assert relative_gain(0.0, 0.0) == 0.0
    assert relative_gain(0.1, 0.05) == pytest.approx(0.5)


def test_masque_vectorise_coherent():
    rng = np.random.default_rng(0)
    points = rng.uniform(size=(30, 2))
    mask = front_mask(points, ["min", "min"])
    items = [{"tvd": float(x), "cost": {"money": float(y)}} for x, y in points]
    expected = [i for i, item in enumerate(items) if item in pareto_front(items, {"tvd": "min", "money": "min"})]
    assert list(np.flatnonzero(mask)) == expected
