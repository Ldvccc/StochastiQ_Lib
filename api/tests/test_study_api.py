"""Route POST /projects/{id}/study : les documents de l'étude « Go / No-Go » dans l'application."""

import numpy as np

from test_recommend_api import _fill, _setup
from conftest import add_member
from test_runs import launch, wait_run


def _train(client, owner, project_id, problem_id, config, **extra):
    params = {"problem_id": problem_id, **{k: config[k] for k in ("ansatz", "layers", "loss", "optimizer")}, "max_iter": 20, "seed": 0, **extra}
    run = wait_run(client, owner, project_id, launch(client, owner, project_id, "training", params).json()["id"])
    assert run["status"] == "done", run["error"]
    return run


def _config(client, owner, project_id, problem_id):
    body = {"problem_id": problem_id, "uncertainty_threshold": 0.1}
    return client.post(f"/projects/{project_id}/recommend", json=body, headers=owner).json()["recommendation"]["config"]


def test_etude_complete(client):
    _fill(client)
    owner, project_id, problem = _setup(client)
    config = _config(client, owner, project_id, problem["id"])
    run = _train(client, owner, project_id, problem["id"], config)
    body = {"problem_id": problem["id"], "machines": ["ibm_heron_like"], "training_run_id": run["id"], "client": "ACME"}
    response = client.post(f"/projects/{project_id}/study", json=body, headers=owner)
    assert response.status_code == 200, response.text
    out = response.json()
    assert out["verdict"][0] in ("NOT YET", "GO", "NO DATA")
    assert "QUANTUM BENCHMARK STUDY · SUMMARY" in out["summary_html"] and "ACME" in out["summary_html"]
    assert "Executive summary" in out["report_html"] and "<svg" in out["report_html"]
    # Distribution de référence : le rapport se présente comme une étude exemple.
    assert "Sample study" in out["summary_html"]
    assert out["model"]["n_variables"] == 4 and len(out["model"]["probabilities"]) == 16
    study = out["study"]
    assert study["engine"]["training"]["params"]["ansatz"] == config["ansatz"] and study["engine"]["hardware"]["tradeoff"]["points"]
    assert study["meta"]["command"].startswith("python scripts/build_study.py --distribution gaussian --qubits 4 --machines ibm_heron_like")


def test_etude_refuse_un_autre_entrainement(client):
    _fill(client)
    owner, project_id, problem = _setup(client)
    config = _config(client, owner, project_id, problem["id"])
    other = {**config, "layers": 1 if config["layers"] != 1 else 2}
    run = _train(client, owner, project_id, problem["id"], other)
    body = {"problem_id": problem["id"], "training_run_id": run["id"]}
    response = client.post(f"/projects/{project_id}/study", json=body, headers=owner)
    assert response.status_code == 422 and "recommended configuration" in response.text


def test_etude_machine_inconnue_et_probleme_absent(client):
    owner, project_id, problem = _setup(client)
    response = client.post(f"/projects/{project_id}/study", json={"problem_id": problem["id"], "machines": ["inconnue"]}, headers=owner)
    assert response.status_code == 422
    response = client.post(f"/projects/{project_id}/study", json={"problem_id": 999}, headers=owner)
    assert response.status_code == 422


def test_etude_sans_entrainement(client):
    _fill(client)
    owner, project_id, problem = _setup(client)
    response = client.post(f"/projects/{project_id}/study", json={"problem_id": problem["id"]}, headers=owner)
    assert response.status_code == 200, response.text
    assert response.json()["model"] is None


def test_etude_sur_echantillons_avec_partie_de_test(client):
    _fill(client)
    owner, project_id, _ = _setup(client)
    rows = np.random.default_rng(1).normal(0, 1, size=(400, 2)).clip(-2.99, 2.99)
    content = "a,b\n" + "\n".join(f"{x:.3f},{y:.3f}" for x, y in rows) + "\n"
    body = {"name": "Deux facteurs", "format": "samples", "content": content, "n_qubits": 4, "ranges": [[-3, 3], [-3, 3]], "holdout": 0.3}
    problem = client.post(f"/projects/{project_id}/problems/csv", json=body, headers=owner).json()
    config = _config(client, owner, project_id, problem["id"])
    run = _train(client, owner, project_id, problem["id"], config)
    response = client.post(f"/projects/{project_id}/study", json={"problem_id": problem["id"], "training_run_id": run["id"]}, headers=owner)
    assert response.status_code == 200, response.text
    out = response.json()
    assert out["verdict"][0] in ("NOT YET", "GO")
    # Données du client : pas de bandeau « étude exemple » ; tout est mesuré sur la partie de test.
    assert "Sample study" not in out["summary_html"] and "Tested on unseen data." in out["summary_html"]
    assert "split by split" not in out["report_html"]
    assert "120 of the 400 samples" in out["summary_html"] and "sampling noise" in out["summary_html"]
    assert "Deux facteurs" in out["summary_html"] and "2 variables, 4 levels each" in out["summary_html"]
    assert "Empirical histogram" in out["report_html"] and "Fitting is not generalising" in out["report_html"]
    assert out["model"]["error_measured_on"] == "held-out test samples" and "error_tvd_training" in out["model"]
    assert out["study"]["engine"]["problem"]["holdout_probabilities"]


def test_etude_sur_plusieurs_partages(client):
    _fill(client)
    owner, project_id, reference = _setup(client)
    rows = np.random.default_rng(1).normal(0, 1, size=(400, 2)).clip(-2.99, 2.99)
    content = "a,b\n" + "\n".join(f"{x:.3f},{y:.3f}" for x, y in rows) + "\n"
    body = {"name": "Deux facteurs", "format": "samples", "content": content, "n_qubits": 4, "ranges": [[-3, 3], [-3, 3]], "holdout": 0.3}
    problem = client.post(f"/projects/{project_id}/problems/csv", json=body, headers=owner).json()
    config = _config(client, owner, project_id, problem["id"])
    # Partages supplémentaires refusés sans partie de test.
    params = {"problem_id": reference["id"], **{k: config[k] for k in ("ansatz", "layers", "loss", "optimizer")}, "resplits": 2}
    assert launch(client, owner, project_id, "training", params).status_code == 422
    run = _train(client, owner, project_id, problem["id"], config, resplits=2)
    splits = run["result"]["resplits"]
    assert [r["seed"] for r in splits] == [1, 2] and {"qcbm", "exact_table", "rbm"} <= set(splits[0]["models"])
    response = client.post(f"/projects/{project_id}/study", json={"problem_id": problem["id"], "training_run_id": run["id"]}, headers=owner)
    assert response.status_code == 200, response.text
    out = response.json()
    assert "Tested on unseen data, 3 times." in out["summary_html"] and "over 3 splits" in out["summary_html"]
    assert "Test error, split by split" in out["report_html"] and "3 random splits" in out["report_html"]
    assert "--samples" in out["study"]["meta"]["command"] and out["study"]["engine"]["training"]["params"]["resplits"] == 2


def test_etudes_gardees_historique_par_probleme(client):
    """Chaque étude est gardée avec ses documents ; identifiant unique le même jour ; lecteur : rien n'est gardé."""
    _fill(client)
    owner, project_id, problem = _setup(client)
    first = client.post(f"/projects/{project_id}/study", json={"problem_id": problem["id"], "client": "ACME"}, headers=owner).json()
    second = client.post(f"/projects/{project_id}/study", json={"problem_id": problem["id"]}, headers=owner).json()
    assert first["id"] and second["id"] and first["id"] != second["id"]
    base = first["study"]["meta"]["study_id"]
    assert second["study"]["meta"]["study_id"] == f"{base}-2"

    listing = client.get(f"/projects/{project_id}/studies", headers=owner).json()
    assert [s["id"] for s in listing] == [second["id"], first["id"]]
    item = listing[1]
    assert item["problem_id"] == problem["id"] and item["problem_name"] == "Gaussienne" and item["n_qubits"] == 4
    assert item["verdict"] == first["verdict"] and item["client"] == "ACME" and item["base_rows"] > 0
    assert "summary_html" not in item
    assert client.get(f"/projects/{project_id}/studies?problem_id=999", headers=owner).json() == []

    full = client.get(f"/projects/{project_id}/studies/{first['id']}", headers=owner).json()
    assert full["summary_html"] == first["summary_html"] and full["report_html"] == first["report_html"]
    assert full["study"]["meta"]["study_id"] == base
    events = client.get(f"/projects/{project_id}/activity", headers=owner).json()["items"]
    assert any(e["type"] == "study_built" and e["payload"]["study_id"] == base for e in events)

    viewer, _ = add_member(client, owner, project_id, "viewer")
    out = client.post(f"/projects/{project_id}/study", json={"problem_id": problem["id"]}, headers=viewer).json()
    assert out["id"] is None and out["summary_html"]
    assert len(client.get(f"/projects/{project_id}/studies", headers=viewer).json()) == 2
    assert client.delete(f"/projects/{project_id}/studies/{first['id']}", headers=viewer).status_code == 403

    # Problème supprimé : l'étude reste, avec le nom du problème.
    assert client.delete(f"/projects/{project_id}/problems/{problem['id']}", headers=owner).status_code == 204
    kept = client.get(f"/projects/{project_id}/studies", headers=owner).json()
    assert len(kept) == 2 and kept[0]["problem_id"] is None and kept[0]["problem_name"] == "Gaussienne"
    assert client.delete(f"/projects/{project_id}/studies/{first['id']}", headers=owner).status_code == 204
    assert client.get(f"/projects/{project_id}/studies/{first['id']}", headers=owner).status_code == 404
