"""Recommandation par la base de benchmarks (moteurs V0 et V1, voir ``ml/recommender.py``).

Synchrone : V0 lit la base de benchmarks (quelques dixièmes de seconde),
V1 interroge le modèle de prédiction pour chaque ansatz du catalogue et
chaque nombre de couches (quelques secondes au plus).
"""

import json
import re
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field, field_validator
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import ProjectAccess, require_role
from ..ml.benchmarks import IDEAL_BACKEND, benchmarks_frame
from ..ml.predictor import load_bundle
from ..ml.recommender import Constraints, describe, make_recommender
from ..ml.tradeoff import tradeoff
from ..ml.service import NO_MODEL
from ..licensing import require_active
from ..models import Problem
from ..roles import MIN_ROLE
from ..runner import to_json
from ..run_schemas import AnsatzName
from ..schemas import Input

router = APIRouter(tags=["recommendation"])

_AER = re.compile(r"^aer:(faible|moyen|fort):(line|ring|full)$")


def check_backend(value: str) -> str:
    """Backend accepté : simulateur idéal, profil de bruit (aer:<profil>:<topologie>) ou fiche (fiche:<id>)."""
    from stochastiq.backends import list_profiles

    if value == IDEAL_BACKEND or _AER.match(value):
        return value
    if value.startswith("fiche:") and value.split(":", 1)[1] in list_profiles():
        return value
    raise ValueError(
        f"Unknown backend: {value!r}. Expected: {IDEAL_BACKEND}, aer:<faible|moyen|fort>:<line|ring|full> "
        f"or fiche:<{'|'.join(list_profiles())}>."
    )


class RecommendIn(Input):
    problem_id: Annotated[int, Field(ge=1)]
    engine: Literal["v0", "v1"] = "v0"
    backend: str = IDEAL_BACKEND
    ansatz: Annotated[list[AnsatzName], Field(min_length=1, max_length=7)] | None = None
    max_layers: Annotated[int, Field(ge=1, le=8)] | None = None
    k: Annotated[int, Field(ge=1, le=30)] = 5
    max_distance: Annotated[float, Field(gt=0, le=20)] = 2.0
    uncertainty_threshold: Annotated[float, Field(gt=0, le=1)] = 0.05
    n_proposals: Annotated[int, Field(ge=0, le=10)] = 3
    # Compromis performance / coût (ml/tradeoff.py) : matériels comparés (le simulateur idéal est toujours compris),
    # préférence 0 (performance) à 1 (économie), tolérance de gain relatif, tirages par circuit.
    compare_backends: Annotated[list[str], Field(max_length=6)] = []
    preference: Annotated[float, Field(ge=0, le=1)] = 0.0
    tolerance: Annotated[float, Field(ge=0, le=1)] = 0.1
    shots: Annotated[int, Field(ge=100, le=100_000)] = 1000

    @field_validator("backend")
    @classmethod
    def _backend(cls, value: str) -> str:
        return check_backend(value)

    @field_validator("compare_backends")
    @classmethod
    def _backends(cls, values: list[str]) -> list[str]:
        return [check_backend(v) for v in values]


def problem_family(problem: Problem) -> str:
    return problem.source_params.get("distribution") if problem.origin == "reference" else "csv"


def build_recommender(engine: str, request: Request, db: Session):
    if engine == "v1":
        bundle = load_bundle(request.app.state.settings.models_dir)
        if bundle is None:
            raise HTTPException(409, NO_MODEL)
        return make_recommender("v1", bundle=bundle), None
    frame = benchmarks_frame(db)
    return make_recommender("v0", frame=frame), len(frame)


@router.post("/projects/{project_id}/recommend")
def recommend(
    data: RecommendIn,
    request: Request,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["read"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Configuration conseillée, incertitude, justification et prochaines configurations à exécuter."""
    problem = db.get(Problem, data.problem_id)
    if problem is None or problem.project_id != access.project.id:
        raise HTTPException(422, f"Problem #{data.problem_id} not found in this project.")
    require_active(db, request.app.state.settings, problem)
    recommender, n_rows = build_recommender(data.engine, request, db)
    constraints = Constraints(
        backend=data.backend,
        ansatz=data.ansatz,
        max_layers=data.max_layers,
        k=data.k,
        max_distance=data.max_distance,
        uncertainty_threshold=data.uncertainty_threshold,
        family=problem_family(problem),
    )
    recommendation = recommender.recommend(problem.probabilities, constraints)
    proposals = recommender.propose_next(problem.probabilities, constraints, n=data.n_proposals) if data.n_proposals else []
    compromise = tradeoff(
        recommender,
        problem.probabilities,
        describe(problem.probabilities),
        constraints,
        [data.backend, *data.compare_backends],
        data.preference,
        data.tolerance,
        data.shots,
    )
    return to_json({
        "problem": {"id": problem.id, "name": problem.name, "n_qubits": problem.n_qubits, "family": problem_family(problem)},
        "recommendation": recommendation.as_dict(),
        "proposals": proposals,
        "tradeoff": compromise,
        "base_rows": n_rows,
    })


@router.get("/projects/{project_id}/recommend/validation")
def validation_summary(request: Request, access: ProjectAccess = Depends(require_role(MIN_ROLE["read"]))) -> dict[str, Any]:
    """Synthèse de la validation leave-one-out du recommandeur V0 (scripts/validate_recommender.py)."""
    path = Path(request.app.state.settings.validation_summary)
    if not path.is_file():
        raise HTTPException(404, "Validation not computed: run scripts/validate_recommender.py (build then evaluate).")
    summary = json.loads(path.read_text(encoding="utf-8"))
    summary.pop("per_problem", None)
    return summary
