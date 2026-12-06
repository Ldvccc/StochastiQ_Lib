"""Fiches matériel : compilation native, simulateur bruité commun, dérive et coût."""

import json

import numpy as np
import pytest

from stochastiq import build_ansatz
from stochastiq.backends import (
    COMPARABILITY_WARNING,
    PROFILES,
    compile_for,
    coupling_map,
    drift_profile,
    load_profile,
    monetary_cost,
    qpu_seconds,
    training_circuits,
)
from stochastiq.gradients import batched_probabilities

aer = pytest.importorskip("qiskit_aer")

from stochastiq.backends import hardware_probabilities  # noqa: E402


@pytest.fixture(scope="module")
def circuit():
    qc = build_ansatz("hardware_efficient", 3, 2)
    theta = np.random.default_rng(0).uniform(0, 2 * np.pi, qc.num_parameters)
    return qc, theta


@pytest.mark.parametrize("profile_id", list(PROFILES))
def test_compilation_vers_les_portes_natives(circuit, profile_id):
    qc, theta = circuit
    profile = PROFILES[profile_id]
    compiled, stats = compile_for(qc.assign_parameters(theta), profile)
    assert set(compiled.count_ops()) <= set(profile.basis_gates)
    assert stats["n2q"] >= 2 and stats["depth"] >= 1 and stats["duration_us"] > profile.readout_ns / 1000


@pytest.mark.parametrize("profile_id", list(PROFILES))
def test_simulation_bruitee_proche_de_l_ideal(circuit, profile_id):
    qc, theta = circuit
    ideal = batched_probabilities(qc, theta[None])[0]
    probs, _ = hardware_probabilities(qc, theta, profile_id, seed=0)
    assert probs.sum() == pytest.approx(1.0)
    tvd = 0.5 * np.abs(probs - ideal).sum()
    assert 0 < tvd < 0.3


def test_machine_sans_bruit_retrouve_l_ideal(circuit):
    qc, theta = circuit
    perfect = load_profile({**PROFILES["ibm_heron_like"].as_dict(), "id": "parfaite", "t1_us": 1e12, "t2_us": 1e12,
                            "error_1q": 0.0, "error_2q": 0.0, "readout_error": 0.0})
    probs, _ = hardware_probabilities(qc, theta, perfect, seed=0)
    ideal = batched_probabilities(qc, theta[None])[0]
    assert np.allclose(probs, ideal, atol=1e-6)


def test_tirages_reproductibles(circuit):
    qc, theta = circuit
    a, _ = hardware_probabilities(qc, theta, "iqm_garnet_like", seed=5, shots=500)
    b, _ = hardware_probabilities(qc, theta, "iqm_garnet_like", seed=5, shots=500)
    assert np.array_equal(a, b) and np.allclose(a * 500, np.round(a * 500))


def test_plus_d_erreur_plus_d_ecart(circuit):
    qc, theta = circuit
    ideal = batched_probabilities(qc, theta[None])[0]
    base = PROFILES["rigetti_ankaa_like"].as_dict()
    low = load_profile({**base, "error_2q": 1e-3, "error_1q": 1e-4, "readout_error": 1e-3})
    high = load_profile({**base, "error_2q": 1e-1, "error_1q": 1e-2, "readout_error": 1e-1})
    tvd_low = 0.5 * np.abs(hardware_probabilities(qc, theta, low)[0] - ideal).sum()
    tvd_high = 0.5 * np.abs(hardware_probabilities(qc, theta, high)[0] - ideal).sum()
    assert tvd_high > tvd_low


def test_fiche_json_et_validation(tmp_path):
    path = tmp_path / "fiche.json"
    path.write_text(json.dumps({**PROFILES["ionq_aria_like"].as_dict(), "id": "maison"}), encoding="utf-8")
    assert load_profile(str(path)).id == "maison"
    with pytest.raises(ValueError, match="Connectivité"):
        load_profile({**PROFILES["ionq_aria_like"].as_dict(), "connectivity": "hexagone"})
    with pytest.raises(ValueError, match="T2"):
        load_profile({**PROFILES["ionq_aria_like"].as_dict(), "t1_us": 1.0, "t2_us": 5.0})
    with pytest.raises(ValueError, match="inconnue"):
        load_profile("machine_absente")


def test_connectivite_carree():
    edges = {tuple(sorted(e)) for e in coupling_map("square", 4).get_edges()}
    assert edges == {(0, 1), (2, 3), (0, 2), (1, 3)}
    assert coupling_map("full", 4) is None


def test_derive_reproductible_et_bornee():
    a = drift_profile("ibm_heron_like", 0.3, seed=1)
    b = drift_profile("ibm_heron_like", 0.3, seed=1)
    assert a == b and a != PROFILES["ibm_heron_like"]
    assert a.t2_us <= 2 * a.t1_us
    assert drift_profile("ibm_heron_like", 0.0, seed=1) == PROFILES["ibm_heron_like"]


def test_cout():
    assert training_circuits("adam", 10, 100) == 2100
    assert training_circuits("spsa", 10, 100) == 300
    seconds = qpu_seconds("ibm_heron_like", duration_us=50.0, shots=1000, n_circuits=2)
    assert seconds == pytest.approx(2 * 1000 * 300e-6)
    assert monetary_cost("ibm_heron_like", seconds, shots=2000) == pytest.approx(1.6 * seconds)
    assert monetary_cost("rigetti_ankaa_like", 0.0, shots=1000, n_tasks=2) == pytest.approx(0.9 + 0.6)
    assert "indicative" in COMPARABILITY_WARNING
