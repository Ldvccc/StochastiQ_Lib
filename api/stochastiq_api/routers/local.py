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

from stochastiq import problem_features, reference_distribution

from ..db import get_db
from ..events import record
from ..models import ActivityEvent, Membership, Problem, Project, Question, User
from ..schemas import LocalSessionOut
from ..security import create_token, hash_password

router = APIRouter(tags=["local mode"])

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
                description="Local prototype workspace.",
                share_results=True,
                created_by=user.id,
            )
            db.add(project)
            db.flush()
        if db.get(Membership, (project.id, user.id)) is None:
            db.add(Membership(project_id=project.id, user_id=user.id, role="owner"))
        db.commit()
        return user.id, project.id


# Exemples livrés avec l'application de bureau : toujours ouverts, jamais comptés par la licence. Le premier porte
# le préfixe « Case study: » que l'accueil reconnaît pour proposer la visite guidée.
EXAMPLES = (
    ("Case study: asset returns, log-normal (6 variables)", "lognormal", 6),
    ("Example: two populations, bimodal (4 variables)", "bimodal", 4),
)


def ensure_examples(sessions: sessionmaker[Session], user_id: int, project_id: int) -> None:
    """Installe les exemples livrés une seule fois (un événement le note : supprimés, ils ne reviennent pas)."""
    with sessions() as db:
        done = db.scalar(
            select(ActivityEvent.id).where(ActivityEvent.project_id == project_id, ActivityEvent.type == "examples_installed").limit(1)
        )
        if done is not None:
            return
        for name, distribution, n_qubits in EXAMPLES:
            question = Question(project_id=project_id, name=name)
            db.add(question)
            db.flush()
            probs = [float(p) for p in reference_distribution(distribution, n_qubits)]
            db.add(
                Problem(
                    project_id=project_id,
                    name=name,
                    n_qubits=n_qubits,
                    origin="reference",
                    example=True,
                    probabilities=probs,
                    source_params={"distribution": distribution, "n_qubits": n_qubits, "seed": None},
                    features=problem_features(probs),
                    question_id=question.id,
                    created_by=user_id,
                )
            )
        record(db, project_id, user_id, "examples_installed", {"examples": [e[0] for e in EXAMPLES]})
        db.commit()


@router.post("/local/session", response_model=LocalSessionOut)
def local_session(request: Request, db: Session = Depends(get_db)) -> LocalSessionOut:
    """Jeton de l'utilisateur local et identifiant du projet unique (404 hors mode local)."""
    settings = request.app.state.settings
    workspace = getattr(request.app.state, "local_workspace", None)
    if not settings.local_mode or workspace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Local mode disabled.")
    user_id, project_id = workspace
    user = db.get(User, user_id)
    token = create_token(user_id, settings.secret_key, settings.jwt_expire_hours)
    return LocalSessionOut(access_token=token, project_id=project_id, user=user)
