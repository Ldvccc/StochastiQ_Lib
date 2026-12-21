"""Licence de l'installation : état, installation d'un fichier signé, questions métier."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db, utcnow
from ..deps import ProjectAccess, get_current_user, require_role
from ..licensing import MAX_FILE_CHARS, LicenceError, activate_question, active_question_ids, current_licence, status_of, verify
from ..models import Licence, Membership, Problem, Question, QuestionUse, User
from ..roles import MIN_ROLE
from ..schemas import Input, Name

router = APIRouter(tags=["licence"])


class LicenceIn(Input):
    content: Annotated[str, Field(min_length=1, max_length=MAX_FILE_CHARS)]


class QuestionPatch(Input):
    name: Name


@router.get("/licence")
def get_licence(request: Request, _: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    """État de la licence de cette installation, questions comptées et édition du moteur."""
    return status_of(db, request.app.state.settings)


@router.post("/licence")
def install_licence(
    data: LicenceIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    """Installe un fichier de licence signé. En mode équipe, réservé aux propriétaires d'un projet."""
    settings = request.app.state.settings
    if not settings.local_mode:
        owner = db.scalar(select(func.count()).where(Membership.user_id == user.id, Membership.role == "owner"))
        if not owner:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only a project owner can install the licence.")
    try:
        info = verify(data.content, settings.licence_public_key)
    except LicenceError as error:
        raise HTTPException(422, str(error)) from error
    row = db.scalar(select(Licence).where(Licence.licence_id == info.licence_id))
    if row is None:
        row = Licence(licence_id=info.licence_id, customer=info.customer, kind=info.kind, questions=info.questions,
                      issued=info.issued, expires=info.expires, raw=data.content, installed_by=user.id)
        db.add(row)
    else:
        # Le même fichier réinstallé redevient la licence en cours.
        row.installed_at = utcnow()
        row.installed_by = user.id
    db.commit()
    return status_of(db, settings)


def _question_out(db: Session, question: Question, licence_id: str | None, active: set[int] | None) -> dict[str, Any]:
    problems = db.scalars(select(Problem).where(Problem.question_id == question.id).order_by(Problem.n_qubits, Problem.id)).all()
    counted = bool(
        licence_id
        and db.scalar(select(func.count()).where(QuestionUse.licence_id == licence_id, QuestionUse.question_id == question.id))
    )
    return {
        "id": question.id,
        "name": question.name,
        "created_at": question.created_at,
        # Activée (comptée) sous la licence en cours.
        "counted": counted,
        # Calculs ouverts sur ses données : activée, ou licence non exigée (développement).
        "active": active is None or question.id in active,
        "examples_only": bool(problems) and all(p.example for p in problems),
        "problems": [{"id": p.id, "name": p.name, "n_qubits": p.n_qubits, "origin": p.origin, "example": p.example} for p in problems],
    }


@router.get("/projects/{project_id}/questions")
def list_questions(request: Request, access: ProjectAccess = Depends(require_role(MIN_ROLE["read"])), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """Questions métier du projet avec leurs problèmes (variantes) et le fait qu'elles soient comptées."""
    licence = current_licence(db)
    active = active_question_ids(db, request.app.state.settings)
    questions = db.scalars(select(Question).where(Question.project_id == access.project.id).order_by(Question.id.desc())).all()
    return [_question_out(db, q, licence.licence_id if licence else None, active) for q in questions]


def _owned_question(db: Session, project_id: int, question_id: int) -> Question:
    question = db.get(Question, question_id)
    if question is None or question.project_id != project_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")
    return question


def _out(db: Session, request: Request, question: Question) -> dict[str, Any]:
    licence = current_licence(db)
    return _question_out(db, question, licence.licence_id if licence else None, active_question_ids(db, request.app.state.settings))


@router.patch("/projects/{project_id}/questions/{question_id}")
def rename_question(
    question_id: int,
    data: QuestionPatch,
    request: Request,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["problems"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    question = _owned_question(db, access.project.id, question_id)
    question.name = data.name
    db.commit()
    return _out(db, request, question)


@router.post("/projects/{project_id}/questions/{question_id}/activate")
def activate(
    question_id: int,
    request: Request,
    access: ProjectAccess = Depends(require_role(MIN_ROLE["run"])),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Active une question métier : comptée par la licence jusqu'au renouvellement, calculs illimités sur ses données."""
    question = _owned_question(db, access.project.id, question_id)
    problems = db.scalars(select(Problem).where(Problem.question_id == question.id)).all()
    if problems and all(p.example for p in problems):
        raise HTTPException(422, "The examples delivered with StochastiQ are always open: there is nothing to activate.")
    activate_question(db, request.app.state.settings, question)
    return _out(db, request, question)
