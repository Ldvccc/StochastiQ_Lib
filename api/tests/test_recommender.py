"""Moteur de recommandation : V0 (plus proches voisins), V1 (modèle de substitution), apprentissage actif."""

import math

import numpy as np
import pandas as pd
import pytest

from conftest import GRID
from stochastiq import distribution_descriptors, reference_distribution
from stochastiq_api.ml.benchmarks import COLUMNS, convert_flat_rows
from stochastiq_api.ml.recommender import (
    INSUFFICIENT_MESSAGE,
    Constraints,
    KnnRecommender,
    backend_noise,
    make_recommender,
    problem_key,
)


def synthetic_base() -> pd.DataFrame:
    """Base synthétique : deux familles de problèmes, la meilleure configuration diffère selon la famille.

    Famille « lisse » (entropie élevée) : hardware_efficient à 2 couches gagne ;
    famille « piquée » (entropie basse) : all_to_all à 3 couches gagne.
    """
    rows = []
    rng = np.random.default_rng(0)
    for family, entropy, mi, best in (("lisse", 0.9, 0.05, ("hardware_efficient", 2)), ("piquee", 0.3, 0.6, ("all_to_all", 3))):
        for n in (3, 4, 5):
            for i in range(3):
                e = entropy + 0.01 * i
                for ansatz, layers in (("hardware_efficient", 2), ("all_to_all", 3), ("rotation_only", 1)):
                    tvd = 0.02 if (ansatz, layers) == best else 0.10 if ansatz != "rotation_only" else 0.30
                    rows.append(
                        {
                            "ansatz": ansatz, "layers": layers, "loss": "kl", "optimizer": "adam", "n_qubits": n,
                            "problem_family": family, "problem_entropy": e, "problem_mean_mi": mi, "problem_max_mi": mi * 2,
                            "problem_support": 1.0, "problem_max_probability": 0.2 if family == "lisse" else 0.6,
                            "mode": "ideal", "backend": "simulateur_ideal", "tvd": tvd + rng.normal(0, 0.002),
                            "fidelity": 1 - tvd, "qpu_time_s": None, "n2q_transpiled": 4 * layers,
                        }
                    )
    return pd.DataFrame(rows).reindex(columns=COLUMNS)


def query(family: str, n: int = 4) -> dict:
    entropy, mi, top = (0.905, 0.05, 0.2) if family == "lisse" else (0.305, 0.6, 0.6)
    return {"n_qubits": n, "entropy": entropy, "mean_mutual_information": mi, "max_mutual_information": 2 * mi,
            "support_fraction": 1.0, "max_probability": top}


@pytest.mark.parametrize("family, expected", [("lisse", ("hardware_efficient", 2)), ("piquee", ("all_to_all", 3))])
def test_v0_retrouve_la_meilleure_configuration_des_voisins(family, expected):
    recommendation = KnnRecommender(synthetic_base()).recommend(query(family), Constraints(k=4))
    assert recommendation.status == "ok", recommendation.justification
    assert (recommendation.config["ansatz"], recommendation.config["layers"]) == expected
    assert recommendation.predicted["tvd"] == pytest.approx(0.02, abs=0.005)
    assert recommendation.uncertainty < 0.01
    assert any("neighbouring" in line for line in recommendation.justification)
    assert recommendation.details["neighbors"][0]["family"] == family
    assert len(recommendation.alternatives) == 2


def test_v0_distribution_eloignee_donnees_insuffisantes():
    far = {**query("lisse"), "n_qubits": 8, "entropy": 0.05, "max_probability": 0.95, "mean_mutual_information": 2.0}
    recommendation = KnnRecommender(synthetic_base()).recommend(far, Constraints(k=3, max_distance=1.0))
    assert recommendation.status == "insufficient_data"
    assert recommendation.message == INSUFFICIENT_MESSAGE
    assert any("does not resemble any" in line for line in recommendation.justification)


def test_v0_incertitude_au_dessus_du_seuil():
    base = synthetic_base()
    # Résultats contradictoires entre voisins pour la meilleure configuration.
    noisy = base.copy()
    mask = (noisy["ansatz"] == "hardware_efficient") & (noisy["problem_family"] == "lisse")
    noisy.loc[mask, "tvd"] = np.where(noisy.loc[mask, "n_qubits"] % 2 == 0, 0.0, 0.2)
    recommendation = KnnRecommender(noisy).recommend(query("lisse"), Constraints(k=6, uncertainty_threshold=0.01))
    assert recommendation.status == "insufficient_data"
    assert any("Uncertainty" in line for line in recommendation.justification)


def test_v0_base_vide_ou_backend_absent():
    empty = KnnRecommender(synthetic_base().iloc[0:0]).recommend(query("lisse"))
    assert empty.status == "insufficient_data" and empty.config is None
    fallback = KnnRecommender(synthetic_base()).recommend(query("lisse"), Constraints(backend="simulateur_ideal_inconnu"))
    assert fallback.status == "insufficient_data"  # mode « noisy » absent de la base synthétique


def test_v0_contraintes_d_ansatz_et_de_couches():
    recommendation = KnnRecommender(synthetic_base()).recommend(query("piquee"), Constraints(max_layers=2))
    assert recommendation.config["ansatz"] == "hardware_efficient"


def test_v0_exclusion_d_un_probleme():
    base = synthetic_base()
    recommender = KnnRecommender(base)
    key = recommender.frame["problem_key"].iloc[0]
    items, details = recommender.candidates(query("lisse"), Constraints(k=50), exclude=key)
    assert key not in {n["problem"] for n in details["neighbors"]}


def test_apprentissage_actif_privilegie_l_incertitude_par_unite_de_cout():
    base = synthetic_base()
    # rotation_only : très dispersée entre voisins et peu coûteuse, donc proposée en premier.
    mask = base["ansatz"] == "rotation_only"
    base.loc[mask, "tvd"] = np.linspace(0.1, 0.5, mask.sum())
    proposals = KnnRecommender(base).propose_next(query("lisse"), Constraints(k=6), n=2)
    assert proposals[0]["config"]["ansatz"] == "rotation_only"
    assert proposals[0]["score"] >= proposals[1]["score"]
    assert "uncertainty" in proposals[0]["reason"]


def test_v0_sur_la_grille_reelle():
    frame = pd.DataFrame(convert_flat_rows(pd.read_csv(GRID).to_dict(orient="records"))).reindex(columns=COLUMNS)
    frame = frame[frame["mode"] == "ideal"]
    probs = reference_distribution("gaussian", 4)
    recommender = KnnRecommender(frame)
    key = problem_key(recommender.frame[(recommender.frame["problem_family"] == "gaussian") & (recommender.frame["n_qubits"] == 4)]).iloc[0]
    recommendation = recommender.recommend(probs, Constraints(k=5, uncertainty_threshold=1.0), exclude=key)
    assert recommendation.config is not None
    assert all(n["problem"] != key for n in recommendation.details["neighbors"])


def test_backend_noise():
    assert backend_noise("simulateur_ideal")[0] is None
    assert backend_noise("aer:moyen:ring")[:2] == ("moyen", "ring")
    rates, topology, note = backend_noise("fiche:iqm_garnet_like")
    assert topology == "ring" and rates["p2"] == pytest.approx(1e-2) and "approximated" in note
    with pytest.raises(ValueError):
        backend_noise("inconnu")


def test_make_recommender():
    with pytest.raises(ValueError):
        make_recommender("v1")
    with pytest.raises(ValueError):
        make_recommender("v9", frame=synthetic_base())
    assert make_recommender("v0", frame=synthetic_base()).engine == "v0"


def test_v1_classe_le_catalogue_avec_incertitude(bundle):
    probs = reference_distribution("bimodal", 3)
    recommender = make_recommender("v1", bundle=bundle)
    recommendation = recommender.recommend(probs, Constraints(max_layers=2, uncertainty_threshold=1.0, family="bimodal"))
    assert recommendation.engine == "v1" and recommendation.status == "ok"
    assert recommendation.config["loss"] == "kl" and recommendation.config["layers"] in (1, 2)
    assert math.isfinite(recommendation.uncertainty) and recommendation.uncertainty > 0
    strict = recommender.recommend(probs, Constraints(max_layers=2, uncertainty_threshold=1e-6, family="bimodal"))
    assert strict.status == "insufficient_data" and strict.message == INSUFFICIENT_MESSAGE
    noisy = recommender.recommend(distribution_descriptors(probs), Constraints(max_layers=1, backend="fiche:ibm_heron_like", uncertainty_threshold=1.0))
    assert any("approximated" in line for line in noisy.justification)
    proposals = recommender.propose_next(probs, Constraints(max_layers=2), n=3)
    assert len(proposals) == 3 and proposals[0]["score"] >= proposals[-1]["score"]
