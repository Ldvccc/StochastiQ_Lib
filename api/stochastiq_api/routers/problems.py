"""Problèmes du client : distributions cibles créées depuis une référence, un CSV ou une formule."""

import hashlib
from collections import Counter
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from stochastiq import from_probabilities, from_samples, list_distributions, problem_features, reference_distribution, split_samples

from ..db import get_db
from ..deps import ProjectAccess, require_role
from .. import formula as formulas
from ..events import record
from ..licensing import active_question_ids, counts_against_licence
from ..ml.benchmarks import benchmarks_frame
from ..ml.recommender import Constraints, KnnRecommender, describe, problem_key
from ..models import Problem, Question
from ..problem_import import MAX_CSV_BYTES, parse_probabilities, parse_samples
from ..roles import MIN_ROLE
from ..schemas import Input, Name

router = APIRouter(tags=["problems"])

DistributionName = Literal[tuple(list_distributions())]
Qubits = Annotated[int, Field(ge=2, le=8)]


class ReferenceIn(Input):
    distribution: DistributionName
    n_qubits: Qubits
    seed: Annotated[int, Field(ge=0, le=1_000_000)] | None = None


# Question métier (jeu de données) : un problème qui n'en donne pas en crée une à son nom ; une variante
# du même jeu de données (autre taille, autre encodage) se rattache à la question existante.
QuestionRef = Annotated[int, Field(ge=1)] | None


class ProblemReferenceIn(Input):
    name: Name
    reference: ReferenceIn
    question_id: QuestionRef = None


# Graine du partage entraînement / test : fixe, pour qu'un même fichier donne toujours le même partage.
HOLDOUT_SEED = 0


class ProblemCsvIn(Input):
    name: Name
    question_id: QuestionRef = None
    format: Literal["probabilities", "samples"]
    content: Annotated[str, Field(min_length=1, max_length=MAX_CSV_BYTES)]
    # Format « samples » seulement : qubits, un intervalle [min, max] par variable, encodage.
    n_qubits: Qubits | None = None
    ranges: Annotated[list[tuple[float, float]], Field(min_length=1, max_length=8)] | None = None
    encoding: Literal["binary", "gray"] = "binary"
    # Format « samples » : part des échantillons mise de côté pour le test (tirage reproductible, graine fixe) ;
    # les modèles n'apprennent que sur le reste. None : tous les échantillons servent à l'apprentissage.
    holdout: Annotated[float, Field(ge=0.1, le=0.5)] | None = None

    @model_validator(mode="after")
    def _samples_options(self) -> "ProblemCsvIn":
        if self.format == "samples" and (self.n_qubits is None or self.ranges is None):
            raise ValueError("The \"samples\" format needs n_qubits and one interval per variable (ranges).")
        if self.format != "samples" and self.holdout is not None:
            raise ValueError("A test part can only be set aside from raw samples (format \"samples\").")
        return self


class ProblemFormulaIn(Input):
    """Distribution définie par une formule (voir ``formula.py``) : densité f(x, y, z) ou loi discrète p(k)."""

    name: Name
    question_id: QuestionRef = None
    kind: Literal["density", "discrete"]
    expression: Annotated[str, Field(min_length=1, max_length=formulas.MAX_LENGTH)]
    n_qubits: Qubits
    # Densité seulement : un intervalle [min, max] par variable (x, puis y, puis z).
    ranges: Annotated[list[tuple[float, float]], Field(min_length=1, max_length=3)] | None = None
    parameters: Annotated[dict[str, float], Field(max_length=formulas.MAX_PARAMETERS)] = {}
    encoding: Literal["binary", "gray"] = "binary"

    @model_validator(mode="after")
    def _domain(self) -> "ProblemFormulaIn":
        if self.kind == "density" and self.ranges is None:
            raise ValueError("A density needs one interval per variable (ranges).")
        if self.kind == "discrete" and self.ranges is not None:
            raise ValueError("A discrete law is defined on k = 0 … 2^n − 1: no interval.")
        return self


class ProblemPatch(Input):
    name: Name | None = None
    # Rattacher le problème à une autre question métier du projet.
    question_id: Annotated[int, Field(ge=1)] | None = None


class ProblemSummary(BaseModel):
    id: int
    name: str
    n_qubits: int
    origin: Literal["reference", "csv", "formula"]
    # Exemple livré avec l'application : toujours ouvert, jamais compté par la licence.
    example: bool = False
    source_params: dict[str, Any]
    features: dict[str, Any]
    question_id: int | None = None
    question_name: str | None = None
    # Calculs ouverts sur ses données (question activée, exemple livré, ou licence non exigée).
    active: bool = True
    created_by: int | None
    created_at: datetime


class SameData(BaseModel):
    problem_id: int
    name: str
    question_id: int | None
    question_name: str | None


class ProblemOut(ProblemSummary):
    probabilities: list[float]
    holdout_probabilities: list[float] | None = None
    # À l'import : problèmes du projet tirés du même fichier mais rangés sous une autre question métier.
    same_data_as: list[SameData] = []


def _is_active(problem: Problem, active: set[int] | None) -> bool:
    return active is None or not counts_against_licence(problem) or problem.question_id in active


def data_hash(content: str) -> str:
    """Empreinte du fichier importé, insensible aux fins de ligne et aux espaces en bout de ligne."""
    lines = [line.strip() for line in content.strip().splitlines() if line.strip()]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def _summary(problem: Problem, active: set[int] | None = None) -> dict:
    return {
        "id": problem.id,
        "name": problem.name,
        "n_qubits": problem.n_qubits,
        "origin": problem.origin,
        "example": problem.example,
        "source_params": problem.source_params,
        "features": problem.features,
        "question_id": problem.question_id,
        "question_name": problem.question.name if problem.question is not None else None,
        "active": _is_active(problem, active),
        "created_by": problem.created_by,
        "created_at": problem.created_at,
    }


def _question(db: Session, project_id: int, question_id: int) -> Question:
    question = db.get(Question, question_id)
    if question is None or question.project_id != project_id:
        raise HTTPException(422, f"Business question #{question_id} not found in this project.")
    return question


def _create(db: Session, access: ProjectAccess, name: str, origin: str, probs, source_params: dict, holdout=None,
            question_id: int | None = None, fingerprint: str | None = None, active: set[int] | None = None) -> ProblemOut:
    if question_id is not None:
        question = _question(db, access.project.id, question_id)
    else:
        question = Question(project_id=access.project.id, name=name)
        db.add(question)
        db.flush()
    vector = [float(p) for p in probs]
    held = [float(p) for p in holdout] if holdout is not None else None
    n_qubits = len(vector).bit_length() - 1
    problem = Problem(
        project_id=access.project.id,
        name=name,
        n_qubits=n_qubits,
        origin=origin,
        probabilities=vector,
        holdout_probabilities=held,
        source_params=source_params,
        features=problem_features(vector),
        question_id=question.id,
        data_hash=fingerprint,
        created_by=access.user.id,
    )
    db.add(problem)
    db.flush()
    record(
        db,
        access.project.id,
        access.user.id,
        "problem_added",
        {"problem_id": problem.id, "name": name, "n_qubits": n_qubits, "origin": origin},
    )
    db.commit()
    same = []
    if fingerprint is not None:
        twins = db.scalars(
            select(Problem).where(Problem.project_id == access.project.id, Problem.data_hash == fingerprint, Problem.id != problem.id)
        ).all()
        same = [
            SameData(problem_id=t.id, name=t.name, question_id=t.question_id, question_name=t.question.name if t.question else None)
            for t in twins
            if t.question_id != problem.question_id
        ]
    return ProblemOut(**_summary(problem, active), probabilities=vector, holdout_probabilities=held, same_data_as=same)


def _invalid(error: ValueError) -> HTTPException:
    return HTTPException(422, str(error))


@router.get("/distributions")
def distributions() -> list[dict]:
    """Distributions de référence proposées pour créer un problème (route publique)."""
    labels = {
        "gaussian": "Discretised Gaussian",
        "bimodal": "Bimodal mixture",
        "lognormal": "Log-normal (finance)",
        "uniform": "Uniform",
        "bars_and_stripes": "Bars-and-Stripes (4 or 6 qubits)",
        "ising_boltzmann": "Boltzmann distribution of a random Ising model",
    }
    return [
        {
            "name": name,
            "label": labels[name],
            "random": name == "ising_boltzmann",
            "qubits": [4, 6] if name == "bars_and_stripes" else list(range(2, 9)),
        }
        for name in list_distributions()
    ]


@router.get("/projects/{project_id}/problems", response_model=list[ProblemSummary])
def list_problems(
    request: Request, access: ProjectAccess = Depends(require_role(MIN_ROLE["read"])), db: Session = Depends(get_db)
) -> list[ProblemSummary]:
    problems = db.scalars(
        select(Problem).where(Problem.project_id == access.project.id).order_by(Problem.id.desc())
    ).all()
    active = active_question_ids(db, request.app.state.settings)
    return [ProblemSummary(**_summary(p, active)) for p in problems]


@router.post("/projects/{project_id}/problems", response_model=ProblemOut, status_code=status.HTTP_201_CREATED)
def create_from_reference(
    data: ProblemReferenceIn,
    request: Request,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["problems"])),
    db: Session = Depends(get_db),
) -> ProblemOut:
    """Crée un problème à partir d'une distribution de référence."""
    ref = data.reference
    try:
        probs = reference_distribution(ref.distribution, ref.n_qubits, seed=ref.seed)
    except ValueError as error:
        raise _invalid(error) from error
    active = active_question_ids(db, request.app.state.settings)
    return _create(db, access, data.name, "reference", probs, ref.model_dump(), question_id=data.question_id, active=active)


@router.post("/projects/{project_id}/problems/csv", response_model=ProblemOut, status_code=status.HTTP_201_CREATED)
def create_from_csv(
    data: ProblemCsvIn,
    request: Request,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["problems"])),
    db: Session = Depends(get_db),
) -> ProblemOut:
    """Crée un problème à partir d'un CSV (au plus 1 Mo et 100 000 lignes). Le contenu n'est pas conservé."""
    holdout = None
    try:
        if data.format == "probabilities":
            mapping = parse_probabilities(data.content)
            probs = from_probabilities(mapping)
            params = {"format": "probabilities", "rows": len(mapping)}
        else:
            samples = parse_samples(data.content)
            params = {
                "format": "samples",
                "rows": len(samples),
                "n_qubits": data.n_qubits,
                "ranges": [list(r) for r in data.ranges],
                "encoding": data.encoding,
            }
            if data.holdout is not None:
                train, test = split_samples(samples, data.holdout, seed=HOLDOUT_SEED)
                probs = from_samples(train, data.n_qubits, data.ranges, encoding=data.encoding)
                holdout = from_samples(test, data.n_qubits, data.ranges, encoding=data.encoding)
                params["holdout"] = {"fraction": data.holdout, "seed": HOLDOUT_SEED, "train_rows": len(train), "test_rows": len(test)}
            else:
                probs = from_samples(samples, data.n_qubits, data.ranges, encoding=data.encoding)
    except ValueError as error:
        raise _invalid(error) from error
    active = active_question_ids(db, request.app.state.settings)
    return _create(db, access, data.name, "csv", probs, params, holdout, question_id=data.question_id,
                   fingerprint=data_hash(data.content), active=active)


@router.post("/projects/{project_id}/problems/formula", response_model=ProblemOut, status_code=status.HTTP_201_CREATED)
def create_from_formula(
    data: ProblemFormulaIn,
    request: Request,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["problems"])),
    db: Session = Depends(get_db),
) -> ProblemOut:
    """Crée un problème à partir d'une formule mathématique (évaluateur restreint, jamais ``eval``)."""
    try:
        if data.kind == "density":
            probs = formulas.density(data.expression, data.n_qubits, [tuple(r) for r in data.ranges], data.parameters, data.encoding)
        else:
            probs = formulas.discrete(data.expression, data.n_qubits, data.parameters)
    except ValueError as error:
        raise _invalid(error) from error
    params = {
        "format": "formula",
        "kind": data.kind,
        "expression": data.expression.strip(),
        "n_qubits": data.n_qubits,
        "parameters": data.parameters,
    }
    if data.kind == "density":
        params["ranges"] = [list(r) for r in data.ranges]
        params["encoding"] = data.encoding
    # Sans la taille : la même loi à un autre nombre de qubits est reconnue, comme un même fichier CSV.
    definition = {k: v for k, v in params.items() if k not in ("format", "n_qubits")}
    active = active_question_ids(db, request.app.state.settings)
    return _create(db, access, data.name, "formula", probs, params, question_id=data.question_id,
                   fingerprint=formulas.fingerprint(definition), active=active)


def _get(db: Session, project_id: int, problem_id: int) -> Problem:
    problem = db.get(Problem, problem_id)
    if problem is None or problem.project_id != project_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Problem not found.")
    return problem


@router.get("/projects/{project_id}/problems/{problem_id}", response_model=ProblemOut)
def get_problem(
    problem_id: int,
    request: Request,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["read"])),
    db: Session = Depends(get_db),
) -> ProblemOut:
    problem = _get(db, access.project.id, problem_id)
    active = active_question_ids(db, request.app.state.settings)
    return ProblemOut(**_summary(problem, active), probabilities=problem.probabilities, holdout_probabilities=problem.holdout_probabilities)


@router.get("/projects/{project_id}/problems/{problem_id}/precheck")
def precheck(
    problem_id: int,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["read"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Pré-diagnostic, ouvert sans activation : la question vaut-elle d'être posée ? Cas proches dans la base
    (famille, taille, distance), couverture, taille et quantité de données. Ni configuration, ni erreur, ni verdict."""
    problem = _get(db, access.project.id, problem_id)
    frame = benchmarks_frame(db)
    out: dict[str, Any] = {"n_qubits": problem.n_qubits, "levels": 2**problem.n_qubits, "neighbours": [], "coverage": "none"}
    if len(frame):
        _, details = KnnRecommender(frame).candidates(describe(problem.probabilities), Constraints())
        neighbours = details.get("neighbors", [])
        out["neighbours"] = [{"family": n["family"], "n_qubits": n["n_qubits"], "distance": round(n["distance"], 2)} for n in neighbours]
        nearest = details.get("nearest_distance")
        limit = Constraints().max_distance
        out["coverage"] = "none" if nearest is None else "close" if nearest <= limit / 2 else "partial" if nearest <= limit else "far"
        out["families"] = [{"family": f, "count": c} for f, c in Counter(n["family"] for n in neighbours).most_common()]
        sizes = frame["n_qubits"].astype(int)
        out["database"] = {"problems": int(problem_key(frame).nunique()), "min_qubits": int(sizes.min()), "max_qubits": int(sizes.max())}
        out["within_database_sizes"] = int(sizes.min()) <= problem.n_qubits <= int(sizes.max())
    params = problem.source_params or {}
    if params.get("format") == "samples":
        rows = (params.get("holdout") or {}).get("train_rows") or params.get("rows")
        if rows:
            out["samples"] = {"training_rows": int(rows), "per_level": round(int(rows) / 2**problem.n_qubits, 2)}
    return out


@router.patch("/projects/{project_id}/problems/{problem_id}", response_model=ProblemSummary)
def rename_problem(
    problem_id: int,
    data: ProblemPatch,
    request: Request,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["problems"])),
    db: Session = Depends(get_db),
) -> ProblemSummary:
    problem = _get(db, access.project.id, problem_id)
    if data.name is not None:
        problem.name = data.name
    if data.question_id is not None:
        problem.question_id = _question(db, access.project.id, data.question_id).id
    db.commit()
    db.refresh(problem)  # la question rattachée (relation) est relue
    return ProblemSummary(**_summary(problem, active_question_ids(db, request.app.state.settings)))


@router.delete("/projects/{project_id}/problems/{problem_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_problem(
    problem_id: int,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["problems"])),
    db: Session = Depends(get_db),
) -> Response:
    db.delete(_get(db, access.project.id, problem_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
