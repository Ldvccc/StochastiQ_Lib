"""Licence signée (Ed25519, vérifiée hors ligne), questions métier comptées et édition trimestrielle."""

import base64
import json
from datetime import date, timedelta

import pytest
import sqlalchemy as sa
from alembic import command
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient

from stochastiq_api.config import Settings
from stochastiq_api.db import alembic_config, make_engine
from stochastiq_api.licensing import FORMAT, LicenceError, canonical, verify
from stochastiq_api.main import create_app
from stochastiq_api.routers.local import EXAMPLES, ensure_examples

from conftest import create_project, register
from test_recommend_api import _fill

KEY = Ed25519PrivateKey.generate()
PUBLIC = base64.b64encode(KEY.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()
TODAY = date.today()


def licence(licence_id="SQ-L-T-001", questions=1, expires=None, kind="licence", key=KEY) -> str:
    payload = {
        "licence_id": licence_id,
        "customer": "ACME Bank",
        "kind": kind,
        "questions": questions,
        "issued": (TODAY - timedelta(days=10)).isoformat(),
        "expires": (expires or TODAY + timedelta(days=355)).isoformat(),
    }
    return json.dumps({"format": FORMAT, "payload": payload, "signature": base64.b64encode(key.sign(canonical(payload))).decode()})


def _edition(folder, released):
    folder.mkdir(exist_ok=True)
    (folder / "edition.json").write_text(json.dumps({"edition": "2027-Q1", "released": released.isoformat(), "notes": ["n"]}), encoding="utf-8")


@pytest.fixture
def enforced(settings, tmp_path):
    data = tmp_path / "data"
    _edition(data, TODAY - timedelta(days=5))
    licensed = Settings(**{**settings.model_dump(), "licence_required": True, "licence_public_key": PUBLIC, "study_data_dir": str(data)})
    with TestClient(create_app(licensed)) as client:
        yield client


CSV = "bits,p\n00,0.4\n01,0.1\n10,0.1\n11,0.4\n"


def _csv_problem(client, owner, project_id, name, question_id=None):
    body = {"name": name, "format": "probabilities", "content": CSV, **({"question_id": question_id} if question_id else {})}
    response = client.post(f"/projects/{project_id}/problems/csv", json=body, headers=owner)
    assert response.status_code == 201, response.text
    return response.json()


def _study(client, owner, project_id, problem_id):
    return client.post(f"/projects/{project_id}/study", json={"problem_id": problem_id}, headers=owner)


def test_signature_verifiee_hors_ligne():
    info = verify(licence(questions=3), PUBLIC)
    assert (info.customer, info.questions, info.kind) == ("ACME Bank", 3, "licence")
    assert verify(licence(questions=None), PUBLIC).questions is None
    tampered = json.loads(licence(questions=1))
    tampered["payload"]["questions"] = 50
    with pytest.raises(LicenceError, match="signature"):
        verify(json.dumps(tampered), PUBLIC)
    with pytest.raises(LicenceError, match="signature"):
        verify(licence(key=Ed25519PrivateKey.generate()), PUBLIC)
    with pytest.raises(LicenceError, match="not a StochastiQ licence"):
        verify("{}", PUBLIC)
    with pytest.raises(LicenceError, match="not a StochastiQ licence"):
        verify("pas du json", PUBLIC)


def test_sans_obligation_en_developpement(client):
    owner = register(client)
    state = client.get("/licence", headers=owner).json()
    assert state["state"] == "not_required" and state["can_compute"] and not state["enforced"]
    assert client.get("/health").json()["edition"] == "2026-Q4"  # data/edition.json du dépôt


def test_sans_licence_lecture_seule(enforced):
    owner = register(enforced)
    project_id = create_project(enforced, owner)
    problem = _csv_problem(enforced, owner, project_id, "Défauts")
    assert enforced.get("/licence", headers=owner).json()["state"] == "none"
    response = enforced.post(f"/projects/{project_id}/runs", json={"kind": "diagnostic", "params": {"ansatz": "hardware_efficient", "n_qubits": 2, "layers": 1}}, headers=owner)
    assert response.status_code == 403 and "No StochastiQ licence" in response.json()["detail"]
    assert enforced.post(f"/projects/{project_id}/recommend", json={"problem_id": problem["id"]}, headers=owner).status_code == 403
    assert _study(enforced, owner, project_id, problem["id"]).status_code == 403
    assert enforced.get(f"/projects/{project_id}/studies", headers=owner).status_code == 200


def test_installation_reservee_aux_proprietaires(enforced):
    owner = register(enforced)
    create_project(enforced, owner)
    stranger = register(enforced)
    assert enforced.post("/licence", json={"content": licence()}, headers=stranger).status_code == 403
    bad = json.loads(licence())
    bad["payload"]["customer"] = "Autre"
    assert enforced.post("/licence", json={"content": json.dumps(bad)}, headers=owner).status_code == 422
    state = enforced.post("/licence", json={"content": licence()}, headers=owner).json()
    assert state["state"] == "active" and state["licence"]["customer"] == "ACME Bank" and state["licence"]["questions"] == 1
    assert state["edition"]["edition"] == "2027-Q1"


CSV_OTHER = "bits,p\n00,0.7\n01,0.1\n10,0.1\n11,0.1\n"


def _activate(client, owner, project_id, question_id):
    return client.post(f"/projects/{project_id}/questions/{question_id}/activate", headers=owner)


def test_questions_activees_puis_illimitees(enforced):
    _fill(enforced)
    owner = register(enforced)
    project_id = create_project(enforced, owner)
    assert enforced.post("/licence", json={"content": licence(questions=1)}, headers=owner).status_code == 200
    first = _csv_problem(enforced, owner, project_id, "Défauts de crédit")
    variant = _csv_problem(enforced, owner, project_id, "Défauts de crédit, 8 qubits", question_id=first["question_id"])
    body = {"name": "Charge électrique", "format": "probabilities", "content": CSV_OTHER}
    other = enforced.post(f"/projects/{project_id}/problems/csv", json=body, headers=owner).json()
    # Une forme de référence créée par le client compte comme ses données : sinon, décrire ses données par une
    # forme toute faite donnerait verdict et rapport sans licence. Seuls les exemples livrés sont ouverts.
    shape = enforced.post(f"/projects/{project_id}/problems", json={"name": "Forme", "reference": {"distribution": "gaussian", "n_qubits": 3}}, headers=owner).json()
    ensure_examples(enforced.app.state.sessionmaker, None, project_id)
    ensure_examples(enforced.app.state.sessionmaker, None, project_id)  # une seule fois
    shipped = [p for p in enforced.get(f"/projects/{project_id}/problems", headers=owner).json() if p["example"]]
    assert sorted(p["name"] for p in shipped) == sorted(name for name, _, _ in EXAMPLES)
    example = shipped[0]
    assert variant["question_id"] == first["question_id"] and variant["question_name"] == "Défauts de crédit"
    assert not first["active"] and not shape["active"] and not shape["example"] and example["active"]

    # Avant activation : pré-diagnostic ouvert, aucun calcul sur les données ; les exemples restent ouverts.
    pre = enforced.get(f"/projects/{project_id}/problems/{first['id']}/precheck", headers=owner)
    assert pre.status_code == 200, pre.text
    pre = pre.json()
    assert pre["neighbours"] and pre["coverage"] in ("close", "partial", "far") and "config" not in str(pre) and "tvd" not in str(pre)
    refused = enforced.post(f"/projects/{project_id}/recommend", json={"problem_id": first["id"]}, headers=owner)
    assert refused.status_code == 403 and "is not activated" in refused.json()["detail"] and "1 of 1 left" in refused.json()["detail"]
    params = {"problem_id": first["id"], "ansatz": "hardware_efficient", "layers": 1, "loss": "kl", "optimizer": "adam", "max_iter": 20, "seed": 0}
    assert enforced.post(f"/projects/{project_id}/runs", json={"kind": "training", "params": params}, headers=owner).status_code == 403
    assert _study(enforced, owner, project_id, first["id"]).status_code == 403
    assert enforced.post(f"/projects/{project_id}/recommend", json={"problem_id": example["id"]}, headers=owner).status_code == 200
    assert enforced.post(f"/projects/{project_id}/recommend", json={"problem_id": shape["id"]}, headers=owner).status_code == 403
    assert _activate(enforced, owner, project_id, example["question_id"]).status_code == 422

    # Activation : comptée une fois, puis tout est illimité, toutes tailles comprises.
    activated = _activate(enforced, owner, project_id, first["question_id"])
    assert activated.status_code == 200 and activated.json()["counted"] and activated.json()["active"]
    assert _activate(enforced, owner, project_id, first["question_id"]).status_code == 200  # déjà active : rien de plus
    for _ in range(2):
        assert enforced.post(f"/projects/{project_id}/recommend", json={"problem_id": first["id"]}, headers=owner).status_code == 200
    assert _study(enforced, owner, project_id, first["id"]).status_code == 200
    assert _study(enforced, owner, project_id, variant["id"]).status_code == 200
    full = _activate(enforced, owner, project_id, other["question_id"])
    assert full.status_code == 403 and "covers 1 business question" in full.json()["detail"] and "Défauts de crédit" in full.json()["detail"]

    state = enforced.get("/licence", headers=owner).json()
    assert [q["name"] for q in state["questions_used"]] == ["Défauts de crédit"] and state["questions_used"][0]["activated_at"]
    questions = {q["name"]: q for q in enforced.get(f"/projects/{project_id}/questions", headers=owner).json()}
    assert questions["Défauts de crédit"]["counted"] and len(questions["Défauts de crédit"]["problems"]) == 2
    assert not questions["Charge électrique"]["active"] and questions[example["name"]]["examples_only"]
    assert not questions["Forme"]["examples_only"] and not questions["Forme"]["active"]
    listed = {p["name"]: p["active"] for p in enforced.get(f"/projects/{project_id}/problems", headers=owner).json()}
    assert listed == {
        "Défauts de crédit": True,
        "Défauts de crédit, 8 qubits": True,
        "Charge électrique": False,
        "Forme": False,
        **{name: True for name, _, _ in EXAMPLES},
    }
    studies = enforced.get(f"/projects/{project_id}/studies", headers=owner).json()
    assert studies[0]["edition"] == "2027-Q1" and studies[-1]["question_name"] == "Défauts de crédit"

    # Les mêmes données importées sous un autre nom, comme une nouvelle question : signalées.
    copy = _csv_problem(enforced, owner, project_id, "Copie des défauts")
    assert {d["problem_id"] for d in copy["same_data_as"]} == {first["id"], variant["id"]}
    assert copy["same_data_as"][0]["question_name"] == "Défauts de crédit"
    moved = enforced.patch(f"/projects/{project_id}/problems/{copy['id']}", json={"question_id": first["question_id"]}, headers=owner).json()
    assert moved["question_name"] == "Défauts de crédit" and moved["active"]

    # Supprimer les problèmes ne libère pas la place ; le renouvellement (nouvelle licence) remet le compteur à zéro.
    for problem in (first, variant, copy):
        assert enforced.delete(f"/projects/{project_id}/problems/{problem['id']}", headers=owner).status_code == 204
    assert _activate(enforced, owner, project_id, other["question_id"]).status_code == 403
    assert enforced.post("/licence", json={"content": licence("SQ-L-T-002", questions=1)}, headers=owner).status_code == 200
    assert _activate(enforced, owner, project_id, other["question_id"]).status_code == 200
    assert _study(enforced, owner, project_id, other["id"]).status_code == 200

    # Renommer une question ; rattacher un problème à une autre question.
    renamed = enforced.patch(f"/projects/{project_id}/questions/{other['question_id']}", json={"name": "Charge horaire"}, headers=owner)
    assert renamed.json()["name"] == "Charge horaire"
    moved = enforced.patch(f"/projects/{project_id}/problems/{shape['id']}", json={"question_id": other["question_id"]}, headers=owner)
    assert moved.json()["question_name"] == "Charge horaire" and moved.json()["active"]


def test_activation_sans_objet_en_developpement(client):
    owner = register(client)
    project_id = create_project(client, owner)
    problem = _csv_problem(client, owner, project_id, "Défauts")
    assert problem["active"]
    assert _activate(client, owner, project_id, problem["question_id"]).status_code == 409
    assert client.get(f"/projects/{project_id}/questions", headers=owner).json()[0]["active"]


def test_licence_terminee_et_edition_trop_recente(enforced, tmp_path):
    owner = register(enforced)
    project_id = create_project(enforced, owner)
    problem = _csv_problem(enforced, owner, project_id, "Défauts")
    enforced.post("/licence", json={"content": licence("SQ-L-T-OLD", expires=TODAY - timedelta(days=1))}, headers=owner)
    state = enforced.get("/licence", headers=owner).json()
    assert state["state"] == "expired" and not state["can_compute"] and state["licence"]["days_left"] == -1
    response = _study(enforced, owner, project_id, problem["id"])
    assert response.status_code == 403 and "has ended" in response.json()["detail"]

    # Licence encore valide aujourd'hui, mais l'édition installée est sortie après sa fin.
    enforced.post("/licence", json={"content": licence("SQ-L-T-NEW", expires=TODAY + timedelta(days=30))}, headers=owner)
    _edition(tmp_path / "data", TODAY + timedelta(days=60))
    state = enforced.get("/licence", headers=owner).json()
    assert state["state"] == "edition_too_new" and not state["can_compute"]


def test_reprise_une_question_par_probleme_existant(tmp_path):
    url = f"sqlite:///{tmp_path / 'reprise.db'}"
    command.upgrade(alembic_config(url), "0008")
    engine = make_engine(url)
    with engine.begin() as db:
        db.execute(sa.text("INSERT INTO users (id, email, name, password_hash, created_at) VALUES (1, 'a@b.c', 'A', 'x', '2026-12-01')"))
        db.execute(sa.text("INSERT INTO projects (id, name, slug, description, created_by, created_at) VALUES (1, 'P', 'p', '', 1, '2026-12-01')"))
        for pid, name in ((1, "Crédit"), (2, "Énergie")):
            db.execute(sa.text("INSERT INTO problems (id, project_id, name, n_qubits, origin, probabilities, source_params, features, created_at) "
                               "VALUES (:id, 1, :n, 2, 'csv', '[0.25,0.25,0.25,0.25]', '{}', '{}', '2026-12-01')"), {"id": pid, "n": name})
        db.execute(sa.text("INSERT INTO studies (project_id, problem_id, problem_name, n_qubits, study_id, verdict, verdict_text, machines, "
                           "summary_html, report_html, study, created_at) VALUES (1, 2, 'Énergie', 2, 'SQ-1', 'NOT YET', 't', '[]', 's', 'r', '{}', '2026-12-02')"))
    engine.dispose()
    command.upgrade(alembic_config(url), "head")
    engine = make_engine(url)
    with engine.connect() as db:
        rows = db.execute(sa.text("SELECT p.name, q.name FROM problems p JOIN questions q ON q.id = p.question_id ORDER BY p.id")).fetchall()
        study = db.execute(sa.text("SELECT problem_id, question_name FROM studies")).one()
    engine.dispose()
    assert [tuple(r) for r in rows] == [("Crédit", "Crédit"), ("Énergie", "Énergie")]
    # La reconstruction de la table problems ne doit pas couper le lien des études gardées.
    assert tuple(study) == (2, "Énergie")


def test_formule_densite_et_loi_discrete(enforced):
    owner = register(enforced)
    project_id = create_project(enforced, owner)
    url = f"/projects/{project_id}/problems/formula"
    body = {"name": "Rendements", "kind": "density", "expression": "exp(-(x-mu)^2/(2*s^2))", "n_qubits": 4, "ranges": [[-3, 3]], "parameters": {"mu": 0, "s": 1}}
    created = enforced.post(url, json=body, headers=owner)
    assert created.status_code == 201, created.text
    density = created.json()
    probs = density["probabilities"]
    assert density["origin"] == "formula" and len(probs) == 16 and abs(sum(probs) - 1) < 1e-9
    assert probs[7] == max(probs) and abs(probs[7] - probs[8]) < 1e-12  # symétrique, centrée
    assert density["source_params"]["expression"] == "exp(-(x-mu)^2/(2*s^2))" and not density["example"]
    # Comptée comme toute donnée du client : à activer avant le verdict.
    assert not density["active"]
    assert enforced.post("/licence", json={"content": licence(questions=1)}, headers=owner).status_code == 200
    assert enforced.post(f"/projects/{project_id}/recommend", json={"problem_id": density["id"]}, headers=owner).status_code == 403

    # La même loi à une autre taille, tapée avec d'autres espaces : reconnue.
    again = enforced.post(url, json={**body, "name": "Rendements 6 qubits", "n_qubits": 6, "expression": "exp( -(x-mu)^2 / (2*s^2) )"}, headers=owner).json()
    assert [d["problem_id"] for d in again["same_data_as"]] == [density["id"]]

    # Deux variables, encodage de Gray ; loi discrète binomiale.
    two = enforced.post(url, json={"name": "Couple", "kind": "density", "expression": "exp(-(x^2+y^2)/2)", "n_qubits": 4, "ranges": [[-2, 2], [-2, 2]], "encoding": "gray"}, headers=owner)
    assert two.status_code == 201 and len(two.json()["probabilities"]) == 16
    law = enforced.post(url, json={"name": "Défauts", "kind": "discrete", "expression": "comb(15, k) * q^k * (1-q)^(15-k)", "n_qubits": 4, "parameters": {"q": 0.3}}, headers=owner)
    assert law.status_code == 201 and abs(sum(law.json()["probabilities"]) - 1) < 1e-9

    # Refus explicites : code, fonction inconnue, valeurs négatives ou infinies, domaine absent.
    for expression, message in (
        ('__import__("os")', "Unknown function"),
        ("x.real", "something other than"),
        ("-x", "negative values"),
        ("1/(x - x)", "infinite or undefined"),
        ("9**9**9", "infinite or undefined"),
        ("foo + x", "Unknown name"),
    ):
        refused = enforced.post(url, json={**body, "expression": expression, "ranges": [[-1, 1]], "parameters": {}}, headers=owner)
        assert refused.status_code == 422 and message in refused.json()["detail"], (expression, refused.text)
    assert enforced.post(url, json={**body, "ranges": None}, headers=owner).status_code == 422
    assert enforced.post(url, json={**body, "parameters": {"exp": 1}}, headers=owner).status_code == 422
    assert enforced.post(url, json={**body, "ranges": [[-1, 1], [0, 1]], "n_qubits": 5}, headers=owner).status_code == 422


def test_reprise_exemples_livres(tmp_path):
    url = f"sqlite:///{tmp_path / 'exemples.db'}"
    command.upgrade(alembic_config(url), "0010")
    engine = make_engine(url)
    with engine.begin() as db:
        db.execute(sa.text("INSERT INTO users (id, email, name, password_hash, created_at) VALUES (1, 'a@b.c', 'A', 'x', '2026-12-01')"))
        db.execute(sa.text("INSERT INTO projects (id, name, slug, description, created_by, created_at) VALUES (1, 'P', 'p', '', 1, '2026-12-01')"))
        for pid, name in ((1, "Case study: asset returns, log-normal (6 variables)"), (2, "test")):
            db.execute(sa.text("INSERT INTO problems (id, project_id, name, n_qubits, origin, probabilities, source_params, features, created_at) "
                               "VALUES (:id, 1, :n, 2, 'reference', '[0.25,0.25,0.25,0.25]', '{}', '{}', '2026-12-01')"), {"id": pid, "n": name})
        db.execute(sa.text("INSERT INTO studies (project_id, problem_id, problem_name, n_qubits, study_id, verdict, verdict_text, machines, "
                           "summary_html, report_html, study, created_at) VALUES (1, 2, 'test', 2, 'SQ-1', 'NOT YET', 't', '[]', 's', 'r', '{}', '2026-12-02')"))
    engine.dispose()
    command.upgrade(alembic_config(url), "head")
    engine = make_engine(url)
    with engine.connect() as db:
        flags = db.execute(sa.text("SELECT name, example FROM problems ORDER BY id")).fetchall()
        study = db.execute(sa.text("SELECT problem_id FROM studies")).scalar_one()
    engine.dispose()
    # L'étude de cas de la démonstration reste un exemple ; une forme de référence créée par le client compte.
    assert [(n, bool(e)) for n, e in flags] == [("Case study: asset returns, log-normal (6 variables)", True), ("test", False)]
    assert study == 2
