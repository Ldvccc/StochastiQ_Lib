"""Run « hardware_compare » : comparaison inter-matériels, répétitions, instabilité, base de benchmarks."""

import time

import pytest
from sqlalchemy import select

from conftest import create_project, register
from stochastiq_api.models import BenchmarkRun
from test_runs import launch, wait_run
from test_training import PROBLEM


@pytest.fixture
def setup(client):
    owner = register(client)
    project_id = create_project(client, owner)
    problem = client.post(f"/projects/{project_id}/problems/csv", json=PROBLEM, headers=owner).json()
    return owner, project_id, problem


def _params(problem_id, **change):
    return {
        "problem_id": problem_id, "ansatz": "hardware_efficient", "layers": 1, "max_iter": 20, "seed": 0,
        "profiles": ["ibm_heron_like", "ionq_aria_like"], "eval_shots": 500, "repetitions": 3, "drift": 0.3,
        "instability_threshold": 0.001, **change,
    }


def test_fiches_listees(client):
    profiles = client.get("/hardware-profiles").json()
    assert {p["id"] for p in profiles} >= {"ibm_heron_like", "ionq_aria_like", "iqm_garnet_like", "rigetti_ankaa_like"}
    assert all("indicative" in p["warning"] for p in profiles)


def test_comparaison_inter_materiels(client, setup):
    owner, project_id, problem = setup
    run = wait_run(client, owner, project_id, launch(client, owner, project_id, "hardware_compare", _params(problem["id"])).json()["id"])
    assert run["status"] == "done", run["error"]
    result = run["result"]
    assert "indicative" in result["warning"]
    assert [m["id"] for m in result["machines"]] == ["ibm_heron_like", "ionq_aria_like"]
    for machine in result["machines"]:
        assert set(machine["compile"]["gate_counts"]) <= set(machine["basis_gates"])
        assert len(machine["repetitions"]) == 3
        assert machine["summary"]["n_repetitions"] == 3 and machine["summary"]["tvd_std"] >= 0
        assert machine["cost"]["evaluation_qpu_s"] > 0 and machine["cost"]["training_cost"] > 0
        # Calibrations différentes d'une répétition à l'autre (dérive simulée).
        assert machine["repetitions"][0]["calibration"] != machine["repetitions"][1]["calibration"]
    # Mêmes graines pour toutes les machines : la dérive tire les mêmes facteurs.
    ibm, ionq = result["machines"]
    ratio = [r["calibration"]["error_2q"] for r in ibm["repetitions"]]
    ratio_ionq = [r["calibration"]["error_2q"] for r in ionq["repetitions"]]
    assert [a / 3e-3 for a in ratio] == pytest.approx([b / 6e-3 for b in ratio_ionq])
    # Seuil très bas : au moins une machine instable.
    assert any(m["summary"]["unstable"] for m in result["machines"])

    deadline = time.monotonic() + 15
    while True:
        with client.app.state.sessionmaker() as db:
            rows = db.scalars(select(BenchmarkRun).where(BenchmarkRun.run_id == run["id"]).order_by(BenchmarkRun.id)).all()
        if len(rows) >= 7 or time.monotonic() > deadline:
            break
        time.sleep(0.2)
    assert len(rows) == 1 + 2 * 3
    assert rows[0].mode == "ideal"
    machine_rows = rows[1:]
    assert {r.backend for r in machine_rows} == {"fiche:ibm_heron_like", "fiche:ionq_aria_like"}
    assert {r.repetition_group for r in machine_rows} == {f"run:{run['id']}:ibm_heron_like", f"run:{run['id']}:ionq_aria_like"}
    assert all(r.calibration_source == "fiche" and r.calibration["t1_us"] > 0 for r in machine_rows)
    assert all(r.shots == 500 and r.qpu_time_s > 0 for r in machine_rows)


@pytest.mark.parametrize(
    "change, message",
    [
        ({"profiles": ["machine_inconnue"]}, "Unknown hardware sheet"),
        ({"profiles": ["ibm_heron_like", "ibm_heron_like"]}, "only once"),
        ({"profiles": []}, "at least 1"),
        ({"repetitions": 11}, "less than or equal to 10"),
        ({"drift": 0.9}, "less than or equal to 0.5"),
        ({"loss": "tvd", "optimizer": "adam"}, "not differentiable"),
    ],
)
def test_parametres_refuses(client, setup, change, message):
    owner, project_id, problem = setup
    response = launch(client, owner, project_id, "hardware_compare", _params(problem["id"], **change))
    assert response.status_code == 422
    assert message in response.text
