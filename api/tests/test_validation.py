"""Validation du recommandeur : jeu de problèmes, espace de recherche, leave-one-out et indicateurs."""

import math

import numpy as np
import pandas as pd
import pytest

from stochastiq_api.ml.recommender import problem_key
from stochastiq_api.ml.validation import config_space, fixed_rule, leave_one_out, summarize, truth_table, validation_problems

# TVD de chaque configuration (ansatz « a », « b », « c », 1 couche, KL/Adam) par problème.
TVDS = {
    "p1": (1.00, {"a": 0.01, "b": 0.20, "c": 0.10}),
    "p2": (1.10, {"a": 0.01, "b": 0.20, "c": 0.10}),
    "p3": (3.00, {"a": 0.20, "b": 0.01, "c": 0.10}),
    "p4": (3.10, {"a": 0.20, "b": 0.01, "c": 0.10}),
    # Voisin de p1 et p2 par ses descripteurs, mais « b » y est meilleur : le recommandeur se trompe.
    "p5": (1.06, {"a": 0.05, "b": 0.01, "c": 0.10}),
}


def frame() -> pd.DataFrame:
    rows = []
    for problem, (entropy, tvds) in TVDS.items():
        for ansatz, tvd in tvds.items():
            rows.append(
                {
                    "problem": problem, "problem_family": "gaussian", "n_qubits": 4,
                    "problem_entropy": entropy, "problem_mean_mi": 0.1, "problem_max_mi": 0.2,
                    "problem_support": 1.0, "problem_max_probability": 0.2,
                    "ansatz": ansatz, "layers": 1, "loss": "kl", "optimizer": "adam" if ansatz != "c" else "cobyla",
                    "tvd": tvd, "fidelity": 1 - tvd, "backend": "simulateur_ideal", "mode": "ideal",
                    "qpu_time_s": None, "n2q_transpiled": 3,
                }
            )
    return pd.DataFrame(rows)


def test_jeu_de_validation():
    problems = validation_problems()
    assert len(problems) == 24
    assert {p["n_qubits"] for p in problems} == {3, 4, 5, 6}
    assert {p["family"] for p in problems} == {"gaussian", "gaussian_mixture"}
    assert all(abs(sum(p["target"]) - 1) < 1e-9 for p in problems)
    from stochastiq import distribution_descriptors

    keys = {(p["family"], p["n_qubits"], round(distribution_descriptors(p["target"])["entropy"], 6)) for p in problems}
    assert len(keys) == 24, "deux problèmes de validation ont les mêmes descripteurs"


def test_espace_de_recherche():
    space = config_space()
    assert len(space) == 7 * 3 * 2 * 3
    assert len({tuple(c.values()) for c in space}) == len(space)
    with_tvd = config_space(ansatz=["hardware_efficient"], layers=[1], losses=["tvd", "kl"])
    assert {"ansatz": "hardware_efficient", "layers": 1, "loss": "tvd", "optimizer": "adam"} not in with_tvd
    assert len(with_tvd) == 5


def test_leave_one_out_erreur_mesuree():
    records = leave_one_out(frame(), top_k=2, neighbors=2, ranking="knn", circuits_of=lambda c, n: 10 if c[3] == "adam" else 1).set_index("problem")
    p5 = records.loc["p5"]
    assert p5["recommended"].startswith("a,") and p5["best"].startswith("b,")
    assert p5["top1_hit"] == 0 and p5["near_optimal"] == 0
    assert p5["regret_tvd"] == pytest.approx(0.04)
    assert p5["regret_fidelity"] == pytest.approx(0.04)
    assert p5["rank"] == 2
    # Les 2 premières recommandées (a puis c) n'incluent pas b.
    assert p5["topk_hit"] == 0 and p5["regret_tvd_topk"] == pytest.approx(0.04)
    assert p5["avoided"] == 1 and p5["avoided_fraction"] == pytest.approx(1 / 3)
    # Circuits : exhaustif 10 + 10 + 1, recommandé a (10) + c (1).
    assert p5["circuits_exhaustive"] == 21 and p5["circuits_recommended"] == 11
    assert not p5["insufficient"] and p5["uncertainty"] == pytest.approx(0.0)
    # Références : hasard (moyenne - meilleure) et règle fixe calculée sans p5.
    assert p5["random_regret_tvd"] == pytest.approx((0.05 + 0.01 + 0.10) / 3 - 0.01)
    assert p5["random_top1"] == pytest.approx(1 / 3)
    assert not math.isnan(p5["rule_regret_tvd"])
    with_three = leave_one_out(frame(), top_k=3, neighbors=2, ranking="knn").set_index("problem")
    assert with_three.loc["p5", "topk_hit"] == 1 and with_three.loc["p5", "regret_tvd_topk"] == pytest.approx(0.0)
    assert with_three.loc["p5", "avoided"] == 0


def test_leave_one_out_exclut_le_probleme():
    records = leave_one_out(frame(), top_k=1, neighbors=2, ranking="knn").set_index("problem")
    # p3 et p4 se recommandent l'un l'autre : configuration b, la bonne.
    assert records.loc["p3", "top1_hit"] == 1 and records.loc["p4", "top1_hit"] == 1
    assert records.loc["p3", "regret_tvd"] == pytest.approx(0.0)
    # Sans l'exclusion, chaque problème serait son propre voisin à distance nulle.
    assert (records["nearest_distance"] > 0).all()
    with pytest.raises(ValueError):
        leave_one_out(frame(), top_k=0)


def test_un_seul_voisin_donne_une_incertitude_infinie():
    records = leave_one_out(frame(), top_k=1, neighbors=1)
    assert records["insufficient"].all()


def test_leave_one_out_hybride_et_regle_en_top_k():
    records = leave_one_out(frame(), top_k=2, neighbors=2).set_index("problem")
    # p3 sans lui-même : rangs moyens a 1,75 ; b 2 ; c 2,25. La règle et l'ordre hybride mettent « a » en tête.
    assert records.loc["p3", "recommended"].startswith("a,") and records.loc["p3", "rule"].startswith("a,")
    assert records.loc["p3", "top1_hit"] == 0 and records.loc["p3", "rule_top1"] == 0
    # En top-2, la règle suit son classement (a puis b) et trouve l'optimum de p3.
    assert records.loc["p3", "rule_topk_hit"] == 1 and records.loc["p3", "rule_regret_tvd_topk"] == pytest.approx(0.0)
    summary = summarize(leave_one_out(frame(), top_k=2, neighbors=2), top_k=2)["overall"]
    assert summary["rule_top1_accuracy"] <= summary["rule_topk_accuracy"] <= 1


def test_regle_fixe_et_verite_terrain():
    truth = truth_table(pd.concat([frame(), frame().assign(tvd=lambda f: f["tvd"] + 0.02)]))
    assert truth["n_seeds"].eq(2).all()
    assert truth.loc[(truth["problem"] == "p1") & (truth["ansatz"] == "a"), "tvd"].item() == pytest.approx(0.02)
    # Sans p5 : rangs moyens a = b = c = 2 ; à égalité, ordre alphabétique.
    assert fixed_rule(truth, "p5") == ("a", 1, "kl", "adam")
    assert fixed_rule(truth[truth["problem"] == "p1"], "p1") is None


def test_synthese():
    records = leave_one_out(frame(), top_k=2, neighbors=2)
    summary = summarize(records, top_k=2)
    overall = summary["overall"]
    assert overall["n_problems"] == 5
    assert 0 <= overall["top1_accuracy"] <= overall["topk_accuracy"] <= 1
    assert overall["mean_regret_tvd_topk"] <= overall["mean_regret_tvd"] + 1e-12
    assert overall["avoided_fraction"] == pytest.approx(1 / 3)
    assert summary["trainings"] == {"exhaustive": 15, "recommender": 10}
    assert set(summary["by_qubits"]) == {"4"} and set(summary["by_family"]) == {"gaussian"}
    assert summary["confident"]["share"] == pytest.approx(float((~records["insufficient"]).mean()))
    assert overall["random_top1_accuracy"] == pytest.approx(1 / 3)
    assert np.isfinite(overall["rule_mean_regret_tvd"])


def test_cle_de_probleme_distincte():
    assert problem_key(frame()).nunique() == 5


def test_tolerance_d_ex_aequo():
    strict = leave_one_out(frame(), top_k=1, neighbors=2).set_index("problem").loc["p5"]
    assert strict["top1_hit"] == 0 and strict["n_optimal"] == 1
    # Avec une tolérance de 0,05, « a » (0,05) est ex aequo avec « b » (0,01) sur p5.
    loose = leave_one_out(frame(), top_k=1, neighbors=2, tie=0.05).set_index("problem").loc["p5"]
    assert loose["top1_hit"] == 1 and loose["rank"] == 1
    assert loose["random_top1"] == pytest.approx(2 / 3) and loose["n_optimal"] == 2
    assert summarize(leave_one_out(frame(), top_k=1, neighbors=2), top_k=1)["tie"] == 1e-3


def test_jeux_varies():
    from stochastiq import distribution_descriptors

    from stochastiq_api.ml.validation import independent_bits, sparse_random

    diverse = validation_problems(suite="diverse")
    assert len(diverse) == 26
    assert {p["family"] for p in diverse} == {"lognormal", "ising_boltzmann", "independent_bits", "sparse_random", "bars_and_stripes"}
    every = validation_problems(suite="all")
    assert len(every) == 50 and len({p["name"] for p in every}) == 50
    keys = {(p["family"], p["n_qubits"], round(distribution_descriptors(p["target"])["entropy"], 6)) for p in every}
    assert len(keys) == 50
    # Bits indépendants : information mutuelle nulle ; creuse : quelques états dominent.
    assert distribution_descriptors(independent_bits(4, seed=1))["max_mutual_information"] < 1e-9
    assert np.sort(sparse_random(5, seed=2))[-4:].sum() > 0.5
    with pytest.raises(ValueError):
        validation_problems(suite="autre")
