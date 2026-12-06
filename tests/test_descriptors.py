"""Descripteurs de distribution et fidélité classique (base de benchmarks)."""

import numpy as np
import pytest

from stochastiq import (
    classical_fidelity,
    distribution_descriptors,
    distribution_metrics,
    fidelity_from_hellinger,
    problem_features,
    reference_distribution,
)


def test_descripteurs_prolongent_problem_features():
    probs = reference_distribution("gaussian", 4)
    descriptors = distribution_descriptors(probs)
    assert {k: descriptors[k] for k in problem_features(probs)} == problem_features(probs)
    assert descriptors["max_mutual_information"] >= descriptors["mean_mutual_information"]


def test_information_mutuelle_maximale_d_une_seule_paire_correlee():
    # Bits 0 et 1 identiques, bit 2 indépendant : une seule paire à 1 bit d'information.
    probs = np.zeros(8)
    for b2 in (0, 1):
        for b in (0, 1):
            probs[b | (b << 1) | (b2 << 2)] = 0.25
    descriptors = distribution_descriptors(probs)
    assert descriptors["max_mutual_information"] == pytest.approx(1.0)
    assert descriptors["mean_mutual_information"] == pytest.approx(1 / 3)


def test_uniforme_sans_correlation():
    descriptors = distribution_descriptors(reference_distribution("uniform", 3))
    assert descriptors["max_mutual_information"] == pytest.approx(0.0, abs=1e-12)
    assert descriptors["entropy"] == pytest.approx(1.0)


def test_fidelite_classique():
    p = np.array([0.5, 0.5, 0.0, 0.0])
    assert classical_fidelity(p, p) == pytest.approx(1.0)
    assert classical_fidelity(p, np.array([0.0, 0.0, 0.5, 0.5])) == pytest.approx(0.0)
    q = np.array([0.25, 0.25, 0.25, 0.25])
    assert classical_fidelity(p, q) == pytest.approx(0.5)
    # Cohérence avec la distance de Hellinger de distribution_metrics.
    h = distribution_metrics(p, q)["hellinger"]
    assert fidelity_from_hellinger(h) == pytest.approx(classical_fidelity(p, q))
