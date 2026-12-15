"""Étude « Go / No-Go quantique » dans l'application : les mêmes documents que ``scripts/build_study.py``.

Le front lance l'entraînement de la configuration conseillée (run ``training``),
puis demande l'étude ici. Le serveur recalcule la recommandation V0 sur
simulateur idéal et sur les machines demandées (déterministe, moins d'une
seconde), vérifie que le run d'entraînement porte sur ce problème et cette
configuration, et renvoie la synthèse d'une page et le rapport complet en HTML
(prêts pour l'impression A4 en PDF), le modèle classique livré et les sorties
brutes (``study.json``, que ``build_study.py --from-json`` sait relire).
"""

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field, field_validator
from sqlalchemy.orm import Session

from stochastiq import __version__ as LIB_VERSION
from stochastiq.backends import list_profiles

from ..db import get_db
from ..deps import ProjectAccess, require_role
from ..ml.benchmarks import IDEAL_BACKEND
from ..models import Problem, Run
from ..roles import MIN_ROLE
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
        "study_id": f"SQ-{now:%Y%m%d}-{problem.id}",
        "date": f"{now:%d %B %Y}",
        "timestamp": now.isoformat(timespec="seconds"),
        # Durée de l'étude : l'entraînement (file d'attente comprise) puis les recommandations.
        "elapsed_s": max(training_s + time.perf_counter() - start, 1.0),
        "command": _command(problem, data),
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
    data_dir = Path(request.app.state.settings.study_data_dir)
    docs = render_study(engine, settings, meta, data_dir)
    study = {"meta": meta, "library_version": LIB_VERSION, "settings": settings, "verdict": docs["verdict"], "engine": engine}
    return {
        "verdict": docs["verdict"],
        "summary_html": docs["summary_html"],
        "report_html": docs["report_html"],
        "model": docs["model"],
        "study": to_jsonable(study),
    }
