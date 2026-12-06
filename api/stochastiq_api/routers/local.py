"""Mode local (``LOCAL_MODE``) : prototype mono-utilisateur, sans compte ni équipe.

Au démarrage, l'API crée (une seule fois) un utilisateur local et un projet
unique dont il est propriétaire. ``POST /local/session`` donne un jeton pour
cet utilisateur, sans mot de passe ; l'application web l'appelle au démarrage
et masque alors les écrans d'équipe. Hors mode local, la route répond 404 et
l'application revient à la connexion classique.

Le mode local n'est permis qu'avec ``ENV=dev`` (voir ``Settings.check``) : il
donne accès à l'API sans authentification réelle, pour un usage sur un poste.

Le projet local partage ses résultats avec l'IA (``share_results`` vrai) :
tout reste sur le poste, et la base de benchmarks s'enrichit à chaque run.
"""

import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from ..db import get_db
from ..models import Membership, Project, User
from ..schemas import LocalSessionOut
from ..security import create_token, hash_password

router = APIRouter(tags=["mode local"])

LOCAL_EMAIL = "local@stochastiq.invalid"
LOCAL_NAME = "Utilisateur local"
LOCAL_PROJECT_SLUG = "espace-local"
LOCAL_PROJECT_NAME = "Mon espace"


def ensure_local_workspace(sessions: sessionmaker[Session]) -> tuple[int, int]:
    """Crée l'utilisateur et le projet locaux s'ils manquent ; retourne (id utilisateur, id projet)."""
    with sessions() as db:
        user = db.scalar(select(User).where(User.email == LOCAL_EMAIL))
        if user is None:
            # Mot de passe aléatoire jamais communiqué : le compte ne sert qu'au mode local.
            user = User(email=LOCAL_EMAIL, name=LOCAL_NAME, password_hash=hash_password(secrets.token_urlsafe(32)))
            db.add(user)
            db.flush()
        project = db.scalar(select(Project).where(Project.slug == LOCAL_PROJECT_SLUG))
        if project is None:
            project = Project(
                name=LOCAL_PROJECT_NAME,
                slug=LOCAL_PROJECT_SLUG,
                description="Espace de travail du prototype local.",
                share_results=True,
                created_by=user.id,
            )
            db.add(project)
            db.flush()
        if db.get(Membership, (project.id, user.id)) is None:
            db.add(Membership(project_id=project.id, user_id=user.id, role="owner"))
        db.commit()
        return user.id, project.id


@router.post("/local/session", response_model=LocalSessionOut)
def local_session(request: Request, db: Session = Depends(get_db)) -> LocalSessionOut:
    """Jeton de l'utilisateur local et identifiant du projet unique (404 hors mode local)."""
    settings = request.app.state.settings
    workspace = getattr(request.app.state, "local_workspace", None)
    if not settings.local_mode or workspace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mode local désactivé.")
    user_id, project_id = workspace
    user = db.get(User, user_id)
    token = create_token(user_id, settings.secret_key, settings.jwt_expire_hours)
    return LocalSessionOut(access_token=token, project_id=project_id, user=user)
