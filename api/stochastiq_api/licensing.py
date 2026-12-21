"""Licence installée chez le client : fichier signé par StochastiQ (Ed25519), vérifié hors ligne.

Le fichier est un JSON :

    {"format": "stochastiq-licence/1",
     "payload": {"licence_id": "SQ-L-2027-001", "customer": "ACME", "kind": "licence",
                 "questions": 5, "issued": "2027-01-01", "expires": "2027-12-31"},
     "signature": "<base64>"}

La signature porte sur le ``payload`` sérialisé de façon canonique (clés triées, sans espaces, UTF-8).
Seule la clé publique est ici : la clé privée et l'outil d'émission restent chez StochastiQ, hors du dépôt.

Règles (docs/LICENCE_INSTALLATION.md) :
- une **question métier** (un jeu de données, toutes tailles comprises) est comptée quand le client
  l'**active** ; elle garde sa place jusqu'au renouvellement (nouveau ``licence_id``), la supprimer ne la libère pas ;
- avant activation, le client importe et regarde ses données (profil, pré-diagnostic) sans limite ; la
  recommandation, l'entraînement, la comparaison des machines et l'étude sur ces données demandent une question
  activée, et sont ensuite illimités (données rafraîchies, autres tailles, scénarios, réétude trimestrielle) ;
- les problèmes de référence (distributions d'exemple) ne comptent jamais ;
- sans licence valide, ou si l'édition trimestrielle installée est sortie après la fin de la licence,
  on ne lance plus de calcul : tout le reste (problèmes, rapports gardés) reste consultable.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import Settings
from .models import Licence, Problem, Question, QuestionUse

FORMAT = "stochastiq-licence/1"
# Clé publique de StochastiQ (Ed25519, 32 octets en base64), générée le 19 décembre 2026.
PUBLIC_KEY = "L/WyZd0y3Ic9ETHT5fcU0vGYFM4T6dgPKGoTRXnQLJ4="
MAX_FILE_CHARS = 10_000
KINDS = ("licence", "trial")


class LicenceError(ValueError):
    """Fichier de licence illisible, mal formé ou mal signé."""


@dataclass(frozen=True)
class LicenceInfo:
    licence_id: str
    customer: str
    kind: str
    questions: int | None
    issued: date
    expires: date


def canonical(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _date(payload: dict, key: str) -> date:
    try:
        return date.fromisoformat(str(payload[key]))
    except (KeyError, ValueError) as error:
        raise LicenceError(f"The licence has no valid \"{key}\" date.") from error


def verify(text: str, public_key: str = "") -> LicenceInfo:
    """Vérifie la signature et la forme du fichier ; lève ``LicenceError`` avec un message lisible."""
    if len(text) > MAX_FILE_CHARS:
        raise LicenceError("This is not a StochastiQ licence file (too large).")
    try:
        document = json.loads(text)
    except json.JSONDecodeError as error:
        raise LicenceError("This is not a StochastiQ licence file (not JSON).") from error
    if not isinstance(document, dict) or document.get("format") != FORMAT:
        raise LicenceError("This is not a StochastiQ licence file (unknown format).")
    payload, signature = document.get("payload"), document.get("signature")
    if not isinstance(payload, dict) or not isinstance(signature, str):
        raise LicenceError("The licence file is incomplete.")
    try:
        key = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key or PUBLIC_KEY))
        key.verify(base64.b64decode(signature, validate=True), canonical(payload))
    except (InvalidSignature, ValueError) as error:
        raise LicenceError("The licence signature is not valid: the file was altered or not issued by StochastiQ.") from error
    questions = payload.get("questions")
    if questions is not None and (not isinstance(questions, int) or questions < 1):
        raise LicenceError("The licence has an invalid number of business questions.")
    kind = payload.get("kind")
    if kind not in KINDS:
        raise LicenceError("The licence has an unknown kind.")
    licence_id, customer = str(payload.get("licence_id", "")).strip(), str(payload.get("customer", "")).strip()
    if not licence_id or not customer:
        raise LicenceError("The licence has no identifier or no customer.")
    issued, expires = _date(payload, "issued"), _date(payload, "expires")
    if expires < issued:
        raise LicenceError("The licence ends before it starts.")
    return LicenceInfo(licence_id[:64], customer[:120], kind, questions, issued, expires)


def load_edition(settings: Settings) -> dict[str, Any] | None:
    """Édition trimestrielle du moteur livrée avec l'application (``edition.json`` du dossier de données)."""
    path = Path(settings.study_data_dir) / "edition.json"
    try:
        edition = json.loads(path.read_text(encoding="utf-8"))
        date.fromisoformat(edition["released"])
        return {"edition": str(edition["edition"]), "released": edition["released"], "notes": list(edition.get("notes", []))}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def current_licence(db: Session) -> Licence | None:
    return db.scalars(select(Licence).order_by(Licence.installed_at.desc(), Licence.id.desc()).limit(1)).first()


def _uses(db: Session, licence: Licence | None) -> list[QuestionUse]:
    if licence is None:
        return []
    return list(db.scalars(select(QuestionUse).where(QuestionUse.licence_id == licence.licence_id).order_by(QuestionUse.activated_at)))


def status_of(db: Session, settings: Settings, today: date | None = None) -> dict[str, Any]:
    """État de la licence, pour l'interface et pour décider si un calcul peut partir.

    ``state`` : ``active``, ``none`` (aucune licence installée), ``expired``, ``edition_too_new``
    (l'édition installée est sortie après la fin de la licence), ou ``not_required`` (développement).
    """
    today = today or date.today()
    licence = current_licence(db)
    edition = load_edition(settings)
    enforced = settings.licence_enforced
    if licence is None:
        state = "none" if enforced else "not_required"
    elif today > licence.expires:
        state = "expired"
    elif edition is not None and date.fromisoformat(edition["released"]) > licence.expires:
        state = "edition_too_new"
    else:
        state = "active"
    uses = _uses(db, licence)
    return {
        "state": state,
        "enforced": enforced,
        "can_compute": state == "active" or not enforced,
        "licence": None
        if licence is None
        else {
            "licence_id": licence.licence_id,
            "customer": licence.customer,
            "kind": licence.kind,
            "questions": licence.questions,
            "issued": licence.issued.isoformat(),
            "expires": licence.expires.isoformat(),
            "days_left": (licence.expires - today).days,
        },
        "questions_used": [
            {
                "question_id": use.question_id,
                "name": use.question_name,
                "project_id": use.project_id,
                "activated_at": use.activated_at.isoformat(),
            }
            for use in uses
        ],
        "edition": edition,
    }


MESSAGES = {
    "none": "No StochastiQ licence is installed: open Licence and load your licence file to run calculations.",
    "expired": "Your StochastiQ licence has ended: your reports stay available, but new calculations need a renewed licence.",
    "edition_too_new": "This quarterly edition was released after your licence ended: renew the licence to use it.",
}


def require_compute(db: Session, settings: Settings) -> dict[str, Any]:
    """Refuse (403) un calcul quand la licence ne le permet pas ; renvoie l'état sinon."""
    state = status_of(db, settings)
    if not state["can_compute"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, MESSAGES[state["state"]])
    return state


def counts_against_licence(problem: Problem) -> bool:
    """Seuls les exemples livrés avec l'application échappent à la licence ; tout ce que le client crée est compté."""
    return not problem.example


def active_question_ids(db: Session, settings: Settings) -> set[int] | None:
    """Questions activées sous la licence en cours ; None quand la licence n'est pas exigée (tout est ouvert)."""
    if not settings.licence_enforced:
        return None
    licence = current_licence(db)
    if licence is None:
        return set()
    return {u.question_id for u in _uses(db, licence) if u.question_id is not None}


def is_active(db: Session, settings: Settings, problem: Problem) -> bool:
    active = active_question_ids(db, settings)
    return active is None or not counts_against_licence(problem) or problem.question_id in active


def _left(state: dict[str, Any]) -> str:
    allowed = (state["licence"] or {}).get("questions")
    if allowed is None:
        return "unlimited"
    return f"{max(0, allowed - len(state['questions_used']))} of {allowed} left"


def require_active(db: Session, settings: Settings, problem: Problem) -> None:
    """Calcul sur les données d'un problème : licence valide et question métier activée (403 sinon)."""
    state = require_compute(db, settings)
    if is_active(db, settings, problem):
        return
    name = problem.question.name if problem.question is not None else problem.name
    raise HTTPException(
        status.HTTP_403_FORBIDDEN,
        f"The business question \"{name}\" is not activated. Activate it on the Problems screen ({_left(state)}) "
        "to run recommendations, trainings and studies on this data, without limit for the rest of the licence year.",
    )


def activate_question(db: Session, settings: Settings, question: Question) -> None:
    """Active une question métier sous la licence en cours (403 si la licence est pleine). Effectue le commit."""
    state = require_compute(db, settings)
    licence = current_licence(db)
    if licence is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "No licence is installed: in developer mode every question is already open.")
    already = db.scalar(
        select(func.count()).where(QuestionUse.licence_id == licence.licence_id, QuestionUse.question_id == question.id)
    )
    if already:
        return
    used = len(state["questions_used"])
    if licence.questions is not None and used >= licence.questions:
        names = ", ".join(f"\"{u['name']}\"" for u in state["questions_used"])
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"Your licence covers {licence.questions} business question(s), all activated until {licence.expires.isoformat()} "
            f"({names}). Import new data as a new size of one of them, or extend the licence.",
        )
    db.add(QuestionUse(licence_id=licence.licence_id, project_id=question.project_id, question_id=question.id, question_name=question.name))
    db.commit()
