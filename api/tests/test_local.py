"""Mode local : utilisateur et projet uniques, session sans mot de passe, ENV=dev seulement."""

import pytest
from fastapi.testclient import TestClient

from stochastiq_api.config import Settings
from stochastiq_api.main import create_app


@pytest.fixture
def local_settings(settings) -> Settings:
    return Settings(**{**settings.model_dump(), "env": "dev", "local_mode": True})


def test_session_locale_donne_projet_et_droits(local_settings):
    with TestClient(create_app(local_settings)) as client:
        session = client.post("/local/session")
        assert session.status_code == 200, session.text
        body = session.json()
        headers = {"Authorization": f"Bearer {body['access_token']}"}
        project = client.get(f"/projects/{body['project_id']}", headers=headers).json()
        assert project["role"] == "owner"
        assert project["share_results"] is True
        assert client.get("/me", headers=headers).json()["id"] == body["user"]["id"]
        # Le projet local accepte un problème comme un projet ordinaire.
        created = client.post(
            f"/projects/{body['project_id']}/problems",
            json={"name": "Gaussienne", "reference": {"distribution": "gaussian", "n_qubits": 3}},
            headers=headers,
        )
        assert created.status_code == 201, created.text


def test_espace_local_cree_une_seule_fois(local_settings):
    with TestClient(create_app(local_settings)) as client:
        first = client.post("/local/session").json()
    with TestClient(create_app(local_settings)) as client:
        second = client.post("/local/session").json()
        headers = {"Authorization": f"Bearer {second['access_token']}"}
        assert len(client.get("/projects", headers=headers).json()) == 1
    assert (first["project_id"], first["user"]["id"]) == (second["project_id"], second["user"]["id"])


def test_session_locale_absente_en_mode_equipe(client):
    assert client.post("/local/session").status_code == 404


def test_mode_local_refuse_hors_dev(settings):
    with pytest.raises(RuntimeError, match="LOCAL_MODE"):
        create_app(Settings(**{**settings.model_dump(), "local_mode": True}))


def test_demo_publique_autorise_le_mode_local_hors_dev(settings):
    # PUBLIC_DEMO=true : démo partagée assumée, mais le secret fort reste exigé.
    public = Settings(**{**settings.model_dump(), "local_mode": True, "public_demo": True})
    with TestClient(create_app(public)) as client:
        assert client.post("/local/session").status_code == 200
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(Settings(**{**settings.model_dump(), "local_mode": True, "public_demo": True, "secret_key": "court"}))


def test_application_de_bureau_autorise_le_mode_local(settings):
    # ENV=desktop : application installée (stochastiq_api.desktop), qui n'écoute que sur 127.0.0.1.
    desktop = Settings(**{**settings.model_dump(), "env": "desktop", "local_mode": True})
    with TestClient(create_app(desktop)) as client:
        assert client.post("/local/session").status_code == 200
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(Settings(**{**settings.model_dump(), "env": "desktop", "local_mode": True, "secret_key": "court"}))
