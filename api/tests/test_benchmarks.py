"""Base de benchmarks : enregistrement des runs, écriture et lecture, conversion et import idempotents."""

import importlib.util
import time
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import func, select

from conftest import GRID, create_project, register
from stochastiq_api.db import make_engine, make_sessionmaker, upgrade_database
from stochastiq_api.ml.benchmarks import (
    benchmark_key,
    benchmarks_frame,
    convert_flat_rows,
    save_benchmarks,
)
from stochastiq_api.ml.results import flatten
from stochastiq_api.models import BenchmarkRun, Result
from test_runs import launch, wait_run
from test_training import PROBLEM

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "import_benchmarks.py"


@pytest.fixture(scope="module")
def importer():
    spec = importlib.util.spec_from_file_location("import_benchmarks", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def sessions(tmp_path):
    url = f"sqlite:///{tmp_path / 'bench.db'}"
    upgrade_database(url)
    engine = make_engine(url)
    yield make_sessionmaker(engine)
    engine.dispose()


def _row(**change) -> dict:
    row = {
        "source": "import", "ansatz": "hardware_efficient", "ansatz_fingerprint": "cat:hardware_efficient",
        "loss": "kl", "optimizer": "adam", "layers": 2, "n_qubits": 3, "shots": None, "seed": 0,
        "hyperparams": {"learning_rate": 0.1, "max_iter": 200}, "problem_family": "gaussian",
        "problem_entropy": 0.8, "problem_mean_mi": 0.1, "problem_max_mi": 0.3, "problem_support": 1.0,
        "problem_max_probability": 0.3, "mode": "ideal", "backend": "simulateur_ideal", "tvd": 0.05, "kl": 0.01,
        "hellinger": 0.1, "fidelity": 0.98, "library_version": "0.2.0",
    }
    return {**row, **change}


def test_ecriture_lecture_et_idempotence(sessions):
    rows = [_row(), _row(seed=1, tvd=0.06), _row(mode="noisy", backend="aer:moyen:line", calibration={"p1": 1e-3})]
    with sessions() as db:
        assert save_benchmarks(db, rows) == (3, 0)
        db.commit()
        assert save_benchmarks(db, rows) == (0, 3)
        db.commit()
        frame = benchmarks_frame(db)
    assert len(frame) == 3
    first = frame.iloc[0]
    assert first["ansatz"] == "hardware_efficient" and first["tvd"] == pytest.approx(0.05)
    assert first["hyperparams"] == {"learning_rate": 0.1, "max_iter": 200}
    assert set(frame["mode"]) == {"ideal", "noisy"}
    assert frame.iloc[2]["calibration"] == {"p1": 1e-3}


def test_cle_d_un_run_independante_des_mesures():
    assert benchmark_key({"run_id": 7, "mode": "noisy", "backend": "aer:fort:ring", "tvd": 0.1}) == "run:7:noisy:aer:fort:ring"
    assert benchmark_key(_row()) != benchmark_key(_row(seed=1))
    assert benchmark_key(_row()) == benchmark_key(_row())


def test_conversion_de_la_grille():
    frame = pd.read_csv(GRID, nrows=8)
    rows = convert_flat_rows(frame.to_dict(orient="records"))
    assert [r["mode"] for r in rows] == ["ideal", "noisy", "noisy", "noisy"] * 2
    ideal, noisy = rows[0], rows[1]
    assert ideal["source"] == "grid" and ideal["loss"] == "kl" and ideal["optimizer"] == "adam"
    assert ideal["hyperparams"]["max_iter"] == 200 and ideal["shots"] is None
    assert ideal["fidelity"] == pytest.approx((1 - ideal["hellinger"] ** 2) ** 2)
    assert ideal["problem_max_mi"] is not None and ideal["problem_max_mi"] >= ideal["problem_mean_mi"] - 1e-12
    # La ligne bruitée reprend la configuration de son entraînement et porte la calibration du profil.
    assert noisy["loss"] == "kl" and noisy["best_classical_tvd"] == ideal["best_classical_tvd"]
    assert noisy["backend"] == "aer:faible:line" and noisy["calibration"]["p2"] == pytest.approx(5e-4)
    assert noisy["calibration_source"] == "profil" and noisy["n2q_transpiled"] is not None
    assert noisy["tvd"] >= 0


def test_import_csv_idempotent(importer, sessions, tmp_path):
    path = tmp_path / "extrait.csv"
    pd.read_csv(GRID, nrows=12).to_csv(path, index=False)
    with sessions() as db:
        first = save_benchmarks(db, importer.rows_from_csv(path))
        db.commit()
        second = save_benchmarks(db, importer.rows_from_csv(path))
        db.commit()
        count = db.scalar(select(func.count()).select_from(BenchmarkRun))
    assert first == (12, 0) and second == (0, 12) and count == 12


def test_import_csv_refuse_un_autre_format(importer, tmp_path):
    path = tmp_path / "autre.csv"
    path.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="colonnes manquantes"):
        importer.rows_from_csv(path)


def _benchmarks_of_run(client, run_id, expected):
    deadline = time.monotonic() + 15
    while True:
        with client.app.state.sessionmaker() as db:
            rows = db.scalars(select(BenchmarkRun).where(BenchmarkRun.run_id == run_id).order_by(BenchmarkRun.id)).all()
        if len(rows) >= expected or time.monotonic() > deadline:
            return rows
        time.sleep(0.2)


def test_entrainement_enregistre_ideal_et_bruite(client, importer):
    owner = register(client)
    project_id = create_project(client, owner)
    problem = client.post(f"/projects/{project_id}/problems/csv", json=PROBLEM, headers=owner).json()
    params = {
        "problem_id": problem["id"], "ansatz": "hardware_efficient", "layers": 2, "max_iter": 20, "seed": 3,
        "evaluate_noise": {"profile": "moyen", "topology": "ring"},
    }
    run = wait_run(client, owner, project_id, launch(client, owner, project_id, "training", params).json()["id"])
    assert run["status"] == "done", run["error"]
    assert run["result"]["timing"]["training_s"] > 0 and run["result"]["timing"]["noise_s"] > 0
    ideal, noisy = _benchmarks_of_run(client, run["id"], 2)
    assert (ideal.mode, ideal.backend, ideal.source) == ("ideal", "simulateur_ideal", "run")
    assert ideal.project_id == project_id and ideal.seed == 3 and ideal.loss == "kl" and ideal.optimizer == "adam"
    assert ideal.tvd == pytest.approx(run["result"]["metrics"]["tvd"])
    assert 0 <= ideal.fidelity <= 1 and ideal.wall_time_s > 0
    assert ideal.problem_family == "csv" and ideal.problem_max_mi is not None and ideal.problem_entropy is not None
    assert ideal.best_classical_tvd is not None and ideal.n2q_transpiled >= 1 and ideal.depth_transpiled >= 1
    assert noisy.backend == "aer:moyen:ring" and noisy.calibration == {"p1": 1e-3, "p2": 5e-3, "readout": 1e-2, "topology": "ring"}
    assert noisy.calibration_source == "profil" and noisy.created_at is not None
    assert noisy.tvd == pytest.approx(run["result"]["noise"]["metrics"]["tvd"])

    # Lecture par l'API.
    listed = client.get(f"/projects/{project_id}/benchmarks", headers=owner).json()
    assert listed["total"] == 2 and {r["mode"] for r in listed["items"]} == {"ideal", "noisy"}
    summary = client.get(f"/projects/{project_id}/benchmarks/summary", headers=owner).json()
    assert summary["total"] == 0  # projet non partagé : rien d'utilisable par la recommandation

    # Réimporter la base de résultats ne duplique pas les lignes déjà enregistrées par le run.
    with client.app.state.sessionmaker() as db:
        assert db.scalar(select(func.count()).select_from(Result).where(Result.run_id == run["id"])) == 2
        added, skipped = save_benchmarks(db, importer.rows_from_results(db))
        db.commit()
    assert (added, skipped) == (0, 2)


def test_benchmarks_d_un_autre_projet_invisibles(client):
    owner, other = register(client), register(client)
    project_id = create_project(client, owner)
    assert client.get(f"/projects/{project_id}/benchmarks", headers=other).status_code == 404


def test_flatten_compatible(sessions):
    """Les lignes plates de la table results (et non du CSV) se convertissent aussi."""
    frame = pd.read_csv(GRID, nrows=4)
    with sessions() as db:
        for record in frame.to_dict(orient="records"):
            quantities = {k[2:]: v for k, v in record.items() if k.startswith("q_") and pd.notna(v)}
            db.add(
                Result(
                    source="grid", type=record["type"], ansatz=record["ansatz"], ansatz_fingerprint=record["ansatz_fingerprint"],
                    n_qubits=int(record["n_qubits"]), layers=int(record["layers"]),
                    circuit_features={k[8:]: v for k, v in record.items() if k.startswith("circuit_") and pd.notna(v)},
                    problem_family=record["problem_family"],
                    problem_features={k[8:]: v for k, v in record.items() if k.startswith("problem_") and k != "problem_family" and pd.notna(v)},
                    noise_profile={k[6:]: v for k, v in record.items() if k.startswith("noise_") and k != "noise_topology" and pd.notna(v)} or None,
                    noise_topology=record["noise_topology"] if pd.notna(record["noise_topology"]) else None,
                    quantities=quantities, library_version="0.1.0",
                )
            )
        db.commit()
        rows = convert_flat_rows(flatten(r) for r in db.scalars(select(Result).order_by(Result.id)))
    assert [r["mode"] for r in rows] == ["ideal", "noisy", "noisy", "noisy"]
    assert rows[1]["optimizer"] == "adam"
