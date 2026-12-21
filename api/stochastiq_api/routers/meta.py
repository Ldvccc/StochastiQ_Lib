from fastapi import APIRouter, Request

from .. import __version__
from ..licensing import load_edition
from ..roles import PERMISSIONS, ROLE_LABELS, ROLES

router = APIRouter(tags=["meta"])


@router.get("/health")
def health(request: Request) -> dict:
    """Vérification de disponibilité (utilisée par le healthcheck Docker), version et édition trimestrielle du moteur."""
    edition = load_edition(request.app.state.settings)
    return {"status": "ok", "version": __version__, "edition": edition["edition"] if edition else None}


@router.get("/roles")
def roles() -> dict:
    """Rôles et matrice de droits (rôle minimal par action), pour l'interface."""
    return {
        "roles": [{"name": role, "label": ROLE_LABELS[role]} for role in ROLES],
        "permissions": PERMISSIONS,
    }
