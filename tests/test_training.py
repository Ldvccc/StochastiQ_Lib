import numpy as np
import pytest
from qiskit.quantum_info import Statevector

from stochastiq import build_ansatz, uniform
from stochastiq.baselines import (
    autoregressive_baseline,
    autoregressive_parameters,
    best_baseline,
    chow_liu_baseline,
    chow_liu_tree,
    classical_baselines,
    exact_table_baseline,
    independent_baseline,
    mps_baseline,
    mps_parameters,
    rbm_baseline,
    rbm_parameters,
)
from stochastiq.gradients import batched_probabilities
from stochastiq.training import distribution_metrics, hellinger, loss_and_gradient, loss_value, mmd_kernel, train_qcbm

TARGET_2Q = np.array([0.4, 0.1, 0.1, 0.4])


def test_probabilites_en_lot_identiques_a_statevector():
    qc = build_ansatz("strongly_entangling", 3, 2)
    thetas = np.random.default_rng(1).uniform(0, 2 * np.pi, (5, qc.num_parameters))
    expected = [Statevector(qc.assign_parameters(t)).probabilities() for t in thetas]
    np.testing.assert_allclose(batched_probabilities(qc, thetas), expected, atol=1e-12)


@pytest.mark.parametrize("loss", ["kl", "mmd"])
def test_gradient_identique_aux_differences_finies(loss):
    qc = build_ansatz("hardware_efficient", 3, 1)
    target = np.random.default_rng(2).dirichlet(np.ones(8))
    theta = np.random.default_rng(3).uniform(0, 2 * np.pi, qc.num_parameters)
    kernel = mmd_kernel(3) if loss == "mmd" else None
    _, gradient = loss_and_gradient(qc, target, theta, loss, kernel)

    def f(x):
        return loss_value(loss, batched_probabilities(qc, x)[0], target, kernel)

    step = 1e-6
    finite = [(f(theta + step * e) - f(theta - step * e)) / (2 * step) for e in np.eye(theta.size)]
    np.testing.assert_allclose(gradient, finite, atol=1e-6)


@pytest.mark.parametrize(
    "loss, optimizer, learning_rate, max_iter",
    [("kl", "adam", 0.1, 200), ("mmd", "adam", 0.1, 200), ("tvd", "spsa", 0.5, 300), ("tvd", "cobyla", 0.5, 200)],
)
def test_apprentissage_d_une_cible_a_2_qubits(loss, optimizer, learning_rate, max_iter):
    result = train_qcbm(
        build_ansatz("hardware_efficient", 2, 2), TARGET_2Q, loss=loss, optimizer=optimizer,
        learning_rate=learning_rate, max_iter=max_iter, seed=0,
    )
    assert result["metrics"]["tvd"] < 0.05
    assert sum(result["probabilities"]) == pytest.approx(1)
    assert 1 <= result["n_iterations"] <= max_iter
    assert len(result["history"]) == result["n_iterations"]
    assert result["n_parameters"] == 8


def test_la_perte_diminue_avec_adam():
    history = train_qcbm(build_ansatz("hardware_efficient", 2, 2), TARGET_2Q, max_iter=100, seed=0)["history"]
    assert history[-1] < history[0]


@pytest.mark.parametrize("shots", [None, 500])
def test_reproductible_avec_la_graine(shots):
    qc = build_ansatz("hardware_efficient", 2, 2)
    a = train_qcbm(qc, TARGET_2Q, max_iter=30, seed=4, shots=shots)
    b = train_qcbm(qc, TARGET_2Q, max_iter=30, seed=4, shots=shots)
    assert a["history"] == b["history"]
    assert a["params"] == b["params"]
    c = train_qcbm(qc, TARGET_2Q, max_iter=30, seed=5, shots=shots)
    assert c["params"] != a["params"]


def test_tirages_metriques_finales_exactes():
    qc = build_ansatz("hardware_efficient", 2, 2)
    result = train_qcbm(qc, TARGET_2Q, max_iter=50, seed=0, shots=200)
    exact = batched_probabilities(qc, np.array(result["params"]))[0]
    assert result["probabilities"] == pytest.approx(exact.tolist())
    assert result["metrics"] == pytest.approx(distribution_metrics(TARGET_2Q, exact))


def test_refus():
    qc = build_ansatz("hardware_efficient", 2, 1)
    with pytest.raises(ValueError, match="SPSA or COBYLA"):
        train_qcbm(qc, TARGET_2Q, loss="tvd", optimizer="adam")
    with pytest.raises(ValueError, match="Unknown loss"):
        train_qcbm(qc, TARGET_2Q, loss="js")
    with pytest.raises(ValueError, match="Unknown optimiser"):
        train_qcbm(qc, TARGET_2Q, optimizer="lbfgs")
    with pytest.raises(ValueError, match="8 states"):
        train_qcbm(qc, uniform(3))
    with pytest.raises(ValueError, match="sum to"):
        train_qcbm(qc, [0.5, 0.5, 0.5, 0.5])


def test_metriques():
    p, q = np.array([0.5, 0.5, 0, 0]), np.array([0.25, 0.25, 0.25, 0.25])
    metrics = distribution_metrics(p, q)
    assert metrics["tvd"] == pytest.approx(0.5)
    assert metrics["kl"] == pytest.approx(np.log(2))
    assert metrics["hellinger"] == pytest.approx(np.sqrt(1 - np.sqrt(0.5)))
    assert hellinger(p, p) == pytest.approx(0, abs=1e-7)


def test_references_exactes_sur_une_distribution_produit():
    marginals = [0.2, 0.7, 0.5]  # P(bit q = 1)
    states = np.arange(8)
    bits = (states[:, None] >> np.arange(3)) & 1
    product = np.prod(np.where(bits == 1, marginals, 1 - np.array(marginals)), axis=1)
    for result in classical_baselines(product, strong=False).values():
        assert result["metrics"]["tvd"] == pytest.approx(0, abs=1e-12)
        assert result["probabilities"] == pytest.approx(product.tolist())
    assert independent_baseline(product)["n_parameters"] == 3
    assert chow_liu_baseline(product)["n_parameters"] == 5


def test_chow_liu_exact_sur_un_arbre_mais_pas_les_marginales():
    # Chaîne de Markov x0 -> x1 -> x2 (copie bruitée), structure d'arbre.
    probs = np.zeros(8)
    for x0 in (0, 1):
        for x1 in (0, 1):
            for x2 in (0, 1):
                p1 = 0.9 if x1 == x0 else 0.1
                p2 = 0.8 if x2 == x1 else 0.2
                probs[x0 | (x1 << 1) | (x2 << 2)] = 0.5 * p1 * p2
    assert chow_liu_tree(probs) == [(0, 1), (1, 2)]
    assert chow_liu_baseline(probs)["metrics"]["tvd"] == pytest.approx(0, abs=1e-12)
    assert independent_baseline(probs)["metrics"]["tvd"] > 0.1


# ---- Références classiques fortes ----


def _random_target(n_qubits: int, seed: int = 0) -> np.ndarray:
    probs = np.random.default_rng(seed).dirichlet(np.ones(2**n_qubits))
    return probs / probs.sum()


def test_nombre_de_parametres_des_references_fortes():
    assert autoregressive_parameters(4) == 10
    # Liaisons bornées par 2^k et 2^(n-k) : [1, 2, 2, 2, 1] pour n = 4, liaison 2.
    assert mps_parameters(4, 2) == 2 * (1 * 2 + 2 * 2 + 2 * 2 + 2 * 1)
    assert mps_parameters(4, 8) == mps_parameters(4, 4)  # au-delà de 2^⌊n/2⌋, rien ne change
    assert rbm_parameters(4, 3) == 4 * 3 + 4 + 3
    assert exact_table_baseline(_random_target(3))["n_parameters"] == 7


def test_modele_autoregressif_exact_sur_une_chaine():
    # Chaîne x0 -> x1 -> x2 : chaque bit ne dépend que du précédent, sans interaction.
    probs = np.zeros(8)
    for x0 in (0, 1):
        for x1 in (0, 1):
            for x2 in (0, 1):
                probs[x0 | (x1 << 1) | (x2 << 2)] = 0.5 * (0.9 if x1 == x0 else 0.1) * (0.8 if x2 == x1 else 0.2)
    result = autoregressive_baseline(probs)
    assert result["metrics"]["tvd"] < 1e-4
    assert sum(result["probabilities"]) == pytest.approx(1)


def test_mps_et_rbm_assez_grands_reproduisent_toute_cible():
    target = _random_target(4, seed=3)
    mps = mps_baseline(target, bond_dim=4)
    assert mps["bond_dim"] == 4 and mps["metrics"]["tvd"] < 5e-3
    rbm = rbm_baseline(target, n_hidden=16)
    assert rbm["n_hidden"] == 16 and rbm["metrics"]["tvd"] < 5e-3
    # Petits modèles : moins bons, mais toujours des distributions.
    small = mps_baseline(target, bond_dim=2)
    assert small["metrics"]["tvd"] > mps["metrics"]["tvd"]
    assert sum(small["probabilities"]) == pytest.approx(1)
    # Déterministes à graine fixée.
    assert mps_baseline(target, bond_dim=2, seed=1)["probabilities"] == pytest.approx(mps_baseline(target, bond_dim=2, seed=1)["probabilities"])


def test_poids_rbm_redonnent_ses_probabilites():
    target = _random_target(4, seed=2)
    rbm = rbm_baseline(target, n_hidden=3)
    w = rbm["weights"]
    a, c, weights = np.array(w["visible_bias"]), np.array(w["hidden_bias"]), np.array(w["w"])
    assert weights.shape == (3, 4) and rbm["n_parameters"] == a.size + c.size + weights.size
    v = ((np.arange(16)[:, None] >> np.arange(4)) & 1).astype(float)
    logu = v @ a + np.logaddexp(0.0, v @ weights.T + c).sum(axis=1)
    np.testing.assert_allclose(np.exp(logu - np.logaddexp.reduce(logu)), rbm["probabilities"], atol=1e-12)


def test_budget_de_parametres():
    target = _random_target(4, seed=1)
    # Sans budget : tailles par défaut, pas de table exacte.
    free = classical_baselines(target)
    assert set(free) == {"independent", "chow_liu", "autoregressive", "mps", "rbm"}
    assert free["mps"]["bond_dim"] == 2 and free["rbm"]["n_hidden"] == 4
    # Budget de 10 : autorégressif (10) et RBM à 1 unité cachée (9) ; ni MPS (24), ni table (15).
    small = classical_baselines(target, max_parameters=10)
    assert set(small) == {"independent", "chow_liu", "autoregressive", "rbm"}
    assert small["rbm"]["n_hidden"] == 1
    # Budget de 15 : la table exacte tient et reproduit la cible.
    table = classical_baselines(target, max_parameters=15)
    assert table["exact_table"]["metrics"]["tvd"] == 0
    assert best_baseline(table)[0] in {"exact_table", "rbm"} and best_baseline(table)[1]["metrics"]["tvd"] < 1e-3
    # Budget de 39 : MPS de la plus grande liaison qui tient (3 : 32 paramètres ; 4 en demanderait 40).
    large = classical_baselines(target, max_parameters=39)
    assert large["mps"]["bond_dim"] == 3 and large["mps"]["n_parameters"] == 32
    assert all(r["n_parameters"] <= 39 for name, r in large.items() if name not in ("independent", "chow_liu"))
