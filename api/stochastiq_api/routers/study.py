"""Étude « Go / No-Go quantique » dans l'application : les mêmes documents que ``scripts/build_study.py``.

Le front lance l'entraînement de la configuration conseillée (run ``training``),
puis demande l'étude ici. Le serveur recalcule la recommandation V0 sur
simulateur idéal et sur les machines demandées (déterministe, moins d'une
seconde), vérifie que le run d'entraînement porte sur ce problème et cette
configuration, et renvoie la synthèse d'une page et le rapport complet en HTML
(prêts pour l'impression A4 en PDF), le modèle classique livré et les sorties
brutes (``study.json``, que ``build_study.py --from-json`` sait relire).

Chaque étude construite par un membre qui peut lancer des runs est gardée
(table ``studies``) avec ses documents : l'écran « Reports » liste l'historique
par problème (une étude par trimestre, typiquement) et rouvre les anciens
rapports tels qu'ils ont été remis, sans rien recalculer.
"""

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from stochastiq import __version__ as LIB_VERSION
from stochastiq.backends import list_profiles

from ..db import get_db
from ..deps import ProjectAccess, require_role
from ..ml.benchmarks import IDEAL_BACKEND
from ..events import record
from ..licensing import load_edition, require_active
from ..models import Problem, Question, Run, Study
from ..roles import MIN_ROLE, has_role
from ..runner import to_json
from ..schemas import Input
from ..study import render_study, to_jsonable
from .problems import _summary
from .recommend import RecommendIn, recommend

router = APIRouter(tags=["study"])

CONFIG_KEYS = ("ansatz", "layers", "loss", "optimizer")


class StudyIn(Input):
    problem_id: Annotated[int, Field(ge=1)]
    # Fiches matériel comparées (identifiants de /hardware-profiles) ; aucune : simulateur seul.
    machines: Annotated[list[str], Field(max_length=4)] = []
    preference: Annotated[float, Field(ge=0, le=1)] = 0.5
    tolerance: Annotated[float, Field(ge=0, le=1)] = 0.1
    uncertainty_threshold: Annotated[float, Field(gt=0, le=1)] = 0.1
    # Run d'entraînement de la configuration conseillée (terminé) ; absent : étude sans vérification.
    training_run_id: Annotated[int, Field(ge=1)] | None = None
    client: Annotated[str, Field(max_length=80)] | None = None

    @field_validator("machines")
    @classmethod
    def _machines(cls, values: list[str]) -> list[str]:
        known = list_profiles()
        for value in values:
            if value not in known:
                raise ValueError(f"Unknown hardware profile: {value!r}. Expected one of: {', '.join(known)}.")
        return list(dict.fromkeys(values))


def _training(db: Session, project_id: int, run_id: int, problem_id: int, config: dict | None) -> tuple[dict, Run]:
    run = db.get(Run, run_id)
    if run is None or run.project_id != project_id:
        raise HTTPException(422, f"Run #{run_id} not found in this project.")
    if run.kind != "training" or run.status != "done" or not run.result:
        raise HTTPException(422, f"Run #{run_id} is not a finished training run.")
    params = run.params
    if params.get("problem_id") != problem_id:
        raise HTTPException(422, f"Run #{run_id} trains another problem.")
    if config is None or any(config.get(k) is not None and params.get(k) != config.get(k) for k in CONFIG_KEYS):
        raise HTTPException(422, f"Run #{run_id} does not train the recommended configuration.")
    kept = ("problem_id", *CONFIG_KEYS, "max_iter", "seed", "resplits")
    return {"params": {k: params.get(k) for k in kept}, "result": run.result}, run


def _command(problem: Problem, data: StudyIn) -> str:
    """Ligne de commande équivalente, pour refaire l'étude hors de l'application."""
    if problem.origin == "reference":
        parts = ["--distribution", str(problem.source_params.get("distribution")), "--qubits", str(problem.n_qubits)]
    elif problem.source_params.get("format") == "samples":
        src = problem.source_params
        ranges = ";".join(f"{lo:g}:{hi:g}" for lo, hi in src["ranges"])
        held = (src.get("holdout") or {}).get("fraction", 0)
        parts = ["--samples", "<your-samples>.csv", f'--ranges="{ranges}"', "--qubits", str(problem.n_qubits), "--holdout", f"{held:g}"]
    else:
        parts = ["--csv", "<your-probabilities>.csv"]
    parts += ["--machines", *data.machines, "--tolerance", f"{data.tolerance:g}", "--preference", f"{data.preference:g}"]
    return "python scripts/build_study.py " + " ".join(parts)


@router.post("/projects/{project_id}/study")
def build_study(
    data: StudyIn,
    request: Request,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["read"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Synthèse et rapport complet de l'étude (HTML), modèle livré et sorties brutes."""
    start = time.perf_counter()
    problem = db.get(Problem, data.problem_id)
    if problem is None or problem.project_id != access.project.id:
        raise HTTPException(422, f"Problem #{data.problem_id} not found in this project.")
    app_settings = request.app.state.settings
    # Licence : l'étude porte sur les données du client, sa question métier doit être activée (403 sinon).
    require_active(db, app_settings, problem)
    question = db.get(Question, problem.question_id) if problem.question_id is not None else None
    edition = load_edition(app_settings)
    common = {"problem_id": problem.id, "engine": "v0", "preference": data.preference, "tolerance": data.tolerance,
              "uncertainty_threshold": data.uncertainty_threshold, "n_proposals": 3}
    engine: dict[str, Any] = {"machines": data.machines, "tolerance": data.tolerance, "preference": data.preference, "seed": 0}
    summary = {**_summary(problem), "created_at": problem.created_at.isoformat() if problem.created_at else None}
    engine["problem"] = to_json({**summary, "probabilities": problem.probabilities, "holdout_probabilities": problem.holdout_probabilities})
    engine["ideal"] = recommend(RecommendIn(**common, backend=IDEAL_BACKEND), request, access, db)
    if data.machines:
        backends = [f"fiche:{m}" for m in data.machines]
        engine["hardware"] = recommend(RecommendIn(**common, backend=backends[0], compare_backends=backends[1:]), request, access, db)
    max_iter, seed, training_s = 200, 0, 0.0
    if data.training_run_id is not None:
        config = engine["ideal"]["recommendation"].get("config")
        engine["training"], run = _training(db, access.project.id, data.training_run_id, problem.id, config)
        max_iter, seed = run.params.get("max_iter", 200), run.params.get("seed", 0)
        engine["seed"] = seed
        if run.created_at is not None and run.finished_at is not None:
            training_s = (run.finished_at - run.created_at).total_seconds()
    now = datetime.now(timezone.utc).astimezone()
    meta = {
        "study_id": _study_id(db, access.project.id, f"SQ-{now:%Y%m%d}-{problem.id}"),
        "date": f"{now:%d %B %Y}",
        "timestamp": now.isoformat(timespec="seconds"),
        # Durée de l'étude : l'entraînement (file d'attente comprise) puis les recommandations.
        "elapsed_s": max(training_s + time.perf_counter() - start, 1.0),
        "command": _command(problem, data),
        "edition": edition["edition"] if edition else None,
        "question": question.name if question else None,
    }
    settings = {
        "client": data.client or None,
        # Données du client (import CSV) : le rapport ne se présente pas comme une étude exemple.
        "csv": "app" if problem.origin != "reference" else None,
        "title": problem.name if problem.origin != "reference" else None,
        "machines": data.machines,
        "tolerance": data.tolerance,
        "preference": data.preference,
        "max_iter": max_iter,
        "seed": seed,
    }
    data_dir = Path(app_settings.study_data_dir)
    docs = render_study(engine, settings, meta, data_dir)
    study = to_jsonable({"meta": meta, "library_version": LIB_VERSION, "settings": settings, "verdict": docs["verdict"], "engine": engine})
    saved = None
    if has_role(access.membership.role, MIN_ROLE["run"]):
        saved = Study(
            project_id=access.project.id,
            problem_id=problem.id,
            problem_name=problem.name,
            n_qubits=problem.n_qubits,
            study_id=meta["study_id"],
            verdict=docs["verdict"][0][:20],
            verdict_text=docs["verdict"][1][:200],
            client=data.client or None,
            machines=data.machines,
            base_rows=engine["ideal"].get("base_rows"),
            edition=meta["edition"],
            question_id=question.id if question else None,
            question_name=question.name if question else None,
            summary_html=docs["summary_html"],
            report_html=docs["report_html"],
            model=to_jsonable(docs["model"]) if docs["model"] is not None else None,
            study=study,
            created_by=access.user.id,
        )
        db.add(saved)
        db.flush()
        record(db, access.project.id, access.user.id, "study_built",
               {"study_id": meta["study_id"], "problem_name": problem.name, "verdict": docs["verdict"][0]})
        db.commit()
    return {
        "id": saved.id if saved else None,
        "verdict": docs["verdict"],
        "summary_html": docs["summary_html"],
        "report_html": docs["report_html"],
        "model": docs["model"],
        "study": study,
    }


def _study_id(db: Session, project_id: int, base: str) -> str:
    """Identifiant lisible et unique dans le projet : SQ-AAAAMMJJ-<problème>, puis -2, -3… le même jour."""
    taken = set(db.scalars(select(Study.study_id).where(Study.project_id == project_id, Study.study_id.startswith(base))))
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


def _listing(row: Study) -> dict[str, Any]:
    return {
        "id": row.id,
        "study_id": row.study_id,
        "problem_id": row.problem_id,
        "problem_name": row.problem_name,
        "n_qubits": row.n_qubits,
        "verdict": [row.verdict, row.verdict_text],
        "client": row.client,
        "machines": row.machines,
        "base_rows": row.base_rows,
        "edition": row.edition,
        "question_id": row.question_id,
        "question_name": row.question_name,
        # Réglages, pour refaire l'étude à l'identique avec une nouvelle édition (veille trimestrielle).
        "settings": {k: (row.study.get("settings") or {}).get(k) for k in ("preference", "tolerance")},
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _owned(db: Session, project_id: int, study_id: int) -> Study:
    row = db.get(Study, study_id)
    if row is None or row.project_id != project_id:
        raise HTTPException(404, "Study not found.")
    return row


@router.get("/projects/{project_id}/studies")
def list_studies(
    problem_id: int | None = None,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["read"])),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Études gardées du projet, les plus récentes d'abord (sans les documents)."""
    # Les documents (plusieurs centaines de Ko par étude) ne sont pas lus pour la liste.
    query = select(Study).options(defer(Study.summary_html), defer(Study.report_html), defer(Study.model)).where(Study.project_id == access.project.id)
    if problem_id is not None:
        query = query.where(Study.problem_id == problem_id)
    return [_listing(row) for row in db.scalars(query.order_by(Study.created_at.desc(), Study.id.desc()))]


@router.get("/projects/{project_id}/studies/{study_id}")
def get_study(
    study_id: int,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["read"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Une étude gardée avec ses documents, tels qu'ils ont été produits."""
    row = _owned(db, access.project.id, study_id)
    return {**_listing(row), "summary_html": row.summary_html, "report_html": row.report_html, "model": row.model, "study": row.study}


@router.delete("/projects/{project_id}/studies/{study_id}", status_code=204)
def delete_study(
    study_id: int,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["problems"])),
    db: Session = Depends(get_db),
) -> None:
    db.delete(_owned(db, access.project.id, study_id))
    db.commit()
