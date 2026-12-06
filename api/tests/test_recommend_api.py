"""Route POST /projects/{id}/recommend (moteurs V0 et V1) et amorçage de la base de benchmarks."""

import pandas as pd
import pytest

from conftest import GRID, create_project, register
from stochastiq_api.db import make_engine, make_sessionmaker, upgrade_database
from stochastiq_api.ml.benchmarks import convert_flat_rows, save_benchmarks, seed_benchmarks


def _grid_subset() -> list[dict]:
    frame = pd.read_csv(GRID)
    frame = frame[frame["n_qubits"].between(3, 5) & (frame["layers"] <= 2)]
    return convert_flat_rows(frame.to_dict(orient="records"))


def _fill(client) -> int:
    with client.app.state.sessionmaker() as db:
        added, _ = save_benchmarks(db, _grid_subset())
        db.commit()
    return added


def _setup(client):
    owner = register(client)
    project_id = create_project(client, owner)
    problem = client.post(
        f"/projects/{project_id}/problems", json={"name": "Gaussienne", "reference": {"distribution": "gaussian", "n_qubits": 4}}, headers=owner
    ).json()
    return owner, project_id, problem


def test_recommandation_v0(client):
    added = _fill(client)
    owner, project_id, problem = _setup(client)
    response = client.post(f"/projects/{project_id}/recommend", json={"problem_id": problem["id"], "uncertainty_threshold": 1.0}, headers=owner)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["base_rows"] == added
    recommendation = body["recommendation"]
    assert recommendation["engine"] == "v0" and recommendation["status"] == "ok"
    assert recommendation["config"]["backend"] == "simulateur_ideal" and recommendation["config"]["layers"] in (1, 2)
    # Le problème lui-même (gaussienne à 4 qubits de la grille) est son plus proche voisin.
    assert recommendation["details"]["neighbors"][0]["family"] == "gaussian"
    assert recommendation["details"]["neighbors"][0]["distance"] == pytest.approx(0.0, abs=1e-6)
    assert len(body["proposals"]) == 3 and all("reason" in p for p in body["proposals"])


def test_recommandation_v0_sous_bruit_et_base_vide(client):
    owner, project_id, problem = _setup(client)
    empty = client.post(f"/projects/{project_id}/recommend", json={"problem_id": problem["id"]}, headers=owner).json()
    assert empty["recommendation"]["status"] == "insufficient_data"
    assert empty["recommendation"]["message"] == "Données insuffisantes, lancez un benchmark sur vos données."
    _fill(client)
    noisy = client.post(
        f"/projects/{project_id}/recommend",
        json={"problem_id": problem["id"], "backend": "aer:moyen:line", "uncertainty_threshold": 1.0},
        headers=owner,
    ).json()
    assert noisy["recommendation"]["config"]["backend"] == "aer:moyen:line"


@pytest.mark.parametrize("backend", ["machine", "aer:extreme:line", "fiche:inconnue"])
def test_backend_refuse(client, backend):
    owner, project_id, problem = _setup(client)
    response = client.post(f"/projects/{project_id}/recommend", json={"problem_id": problem["id"], "backend": backend}, headers=owner)
    assert response.status_code == 422 and "Backend inconnu" in response.text


def test_v1_sans_modele(client):
    owner, project_id, problem = _setup(client)
    response = client.post(f"/projects/{project_id}/recommend", json={"problem_id": problem["id"], "engine": "v1"}, headers=owner)
    assert response.status_code == 409


def test_v1_avec_modele(model_client):
    owner, project_id, problem = _setup(model_client)
    response = model_client.post(
        f"/projects/{project_id}/recommend",
        json={"problem_id": problem["id"], "engine": "v1", "max_layers": 1, "uncertainty_threshold": 1.0, "backend": "fiche:ionq_aria_like"},
        headers=owner,
    )
    assert response.status_code == 200, response.text
    recommendation = response.json()["recommendation"]
    assert recommendation["engine"] == "v1" and recommendation["config"]["layers"] == 1
    assert any("approchée" in line for line in recommendation["justification"])


def test_probleme_d_un_autre_projet(client):
    owner, project_id, problem = _setup(client)
    other_project = create_project(client, owner, "Autre")
    response = client.post(f"/projects/{other_project}/recommend", json={"problem_id": problem["id"]}, headers=owner)
    assert response.status_code == 422


def test_amorcage_de_la_base(tmp_path):
    csv = tmp_path / "grille.csv"
    pd.read_csv(GRID, nrows=8).to_csv(csv, index=False)
    url = f"sqlite:///{tmp_path / 'amorce.db'}"
    upgrade_database(url)
    engine = make_engine(url)
    sessions = make_sessionmaker(engine)
    assert seed_benchmarks(sessions, csv) == 8
    assert seed_benchmarks(sessions, csv) == 0
    assert seed_benchmarks(sessions, tmp_path / "absent.csv") == 0
    engine.dispose()
