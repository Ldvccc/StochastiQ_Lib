from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, utcnow


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    # Si vrai, les résultats du projet servent à entraîner l'IA de prédiction (choix du propriétaire).
    share_results: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    memberships: Mapped[list["Membership"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", passive_deletes=True
    )


class Membership(Base):
    __tablename__ = "memberships"

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role: Mapped[str] = mapped_column(String(20))
    # Étiquette libre (CEO, CTO...), sans effet sur les droits.
    title: Mapped[str] = mapped_column(String(50), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    project: Mapped[Project] = relationship(back_populates="memberships")
    user: Mapped[User] = relationship()


class Invitation(Base):
    __tablename__ = "invitations"
    __table_args__ = (UniqueConstraint("token"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(254))
    role: Mapped[str] = mapped_column(String(20))
    token: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    project: Mapped[Project] = relationship()


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(20))
    params: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User | None] = relationship()


class ActivityEvent(Base):
    __tablename__ = "activity_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    type: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User | None] = relationship()


class PinnedCircuit(Base):
    __tablename__ = "pinned_circuits"
    __table_args__ = (UniqueConstraint("project_id", "ansatz", "n_qubits", "layers"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    ansatz: Mapped[str] = mapped_column(String(40))
    n_qubits: Mapped[int] = mapped_column(Integer)
    layers: Mapped[int] = mapped_column(Integer)
    pinned_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Machine(Base):
    """Entrée « fournisseur + libellé ». Aucune clé ni secret n'est stocké (hors périmètre)."""

    __tablename__ = "machines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(50))
    label: Mapped[str] = mapped_column(String(100))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Problem(Base):
    """Distribution cible d'un client. Le contenu d'un CSV importé n'est pas conservé, seulement le vecteur."""

    __tablename__ = "problems"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    n_qubits: Mapped[int] = mapped_column(Integer)
    origin: Mapped[str] = mapped_column(String(20))  # "reference", "csv" ou "formula"
    probabilities: Mapped[list] = mapped_column(JSON)
    # Échantillons avec une partie de test : ``probabilities`` est la partie d'entraînement, celle-ci la partie
    # mise de côté (jamais montrée aux modèles, elle mesure leur généralisation). None sinon.
    holdout_probabilities: Mapped[list | None] = mapped_column(JSON, nullable=True)
    source_params: Mapped[dict] = mapped_column(JSON, default=dict)
    features: Mapped[dict] = mapped_column(JSON, default=dict)
    # Question métier (jeu de données) dont ce problème est une variante (taille en qubits, encodage…).
    question_id: Mapped[int | None] = mapped_column(ForeignKey("questions.id", ondelete="SET NULL"), nullable=True, index=True)
    # Empreinte (SHA-256) du fichier importé, normalisé : reconnaît les mêmes données importées sous un autre nom
    # ou à une autre taille. None pour les distributions de référence. Le contenu lui-même n'est pas gardé.
    data_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    # Exemple livré avec l'application (installé au premier lancement) : toujours ouvert, jamais compté par la
    # licence. Toute distribution créée par le client (CSV, forme de référence, formule) est une question métier.
    example: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    question: Mapped["Question | None"] = relationship(lazy="joined")


class Question(Base):
    """Question métier : un jeu de données du client et ce qu'il veut en modéliser, toutes tailles en qubits
    comprises. C'est l'unité de la licence (5 000 € par question et par an)."""

    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Licence(Base):
    """Fichier de licence installé (signé par StochastiQ, vérifié hors ligne). Le plus récent fait foi."""

    __tablename__ = "licences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    licence_id: Mapped[str] = mapped_column(String(64), unique=True)
    customer: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(20))  # "licence" ou "trial"
    questions: Mapped[int | None] = mapped_column(Integer, nullable=True)  # None : illimité
    issued: Mapped[date] = mapped_column(Date)
    expires: Mapped[date] = mapped_column(Date)
    raw: Mapped[str] = mapped_column(Text)
    installed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    installed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class QuestionUse(Base):
    """Question activée par le client sous une licence : comptée pour toute la durée de la licence.
    Activée, elle ouvre la recommandation, l'entraînement et l'étude sur ses données, sans limite.
    Supprimer la question ou ses problèmes ne libère pas la place (nom gardé)."""

    __tablename__ = "question_uses"
    __table_args__ = (UniqueConstraint("licence_id", "question_id", name="uq_question_use"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    licence_id: Mapped[str] = mapped_column(String(64), index=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    question_id: Mapped[int | None] = mapped_column(ForeignKey("questions.id", ondelete="SET NULL"), nullable=True)
    question_name: Mapped[str] = mapped_column(String(100))
    activated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CustomAnsatz(Base):
    """Ansatz du client : spec JSON normalisée ou texte OpenQASM, validés à l'enregistrement."""

    __tablename__ = "custom_ansatz"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    format: Mapped[str] = mapped_column(String(10))  # "spec" ou "qasm"
    content: Mapped[str] = mapped_column(Text)
    n_qubits: Mapped[int | None] = mapped_column(Integer, nullable=True)  # fixé (QASM, spec « custom »), sinon None
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Result(Base):
    """Ligne de la base de résultats : caractéristiques et grandeurs mesurées, jamais de probabilités brutes.

    ``source`` vaut « grid » (grille de référence, scripts/build_results.py)
    ou « run » (run réussi d'un projet). ``config_key`` identifie une
    configuration de la grille (doublons ignorés), None pour un run.
    """

    __tablename__ = "results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(10), index=True)
    type: Mapped[str] = mapped_column(String(20), index=True)
    config_key: Mapped[str | None] = mapped_column(String(200), unique=True, nullable=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("runs.id", ondelete="SET NULL"), nullable=True, index=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True
    )
    ansatz: Mapped[str] = mapped_column(String(120))
    ansatz_fingerprint: Mapped[str] = mapped_column(String(80), index=True)
    n_qubits: Mapped[int] = mapped_column(Integer)
    layers: Mapped[int] = mapped_column(Integer)
    circuit_features: Mapped[dict] = mapped_column(JSON)
    problem_family: Mapped[str | None] = mapped_column(String(40), nullable=True)
    problem_features: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    noise_profile: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    noise_topology: Mapped[str | None] = mapped_column(String(10), nullable=True)
    quantities: Mapped[dict] = mapped_column(JSON)
    library_version: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class BenchmarkRun(Base):
    """Base de benchmarks : une exécution d'une configuration, en colonnes typées.

    Une ligne par entraînement et par mode d'évaluation : ``ideal``
    (simulateur exact ou par tirages), ``noisy`` (paramètres appris évalués
    sous un bruit simulé) ou ``qpu`` (machine réelle, pas encore utilisée).
    ``source`` : « run » (run d'un projet), « grid » (grille de référence) ou
    « import » (``scripts/import_benchmarks.py``). ``key`` rend l'écriture
    idempotente (voir ``ml/benchmarks.benchmark_key``). Jamais de
    probabilités brutes, seulement des descripteurs de la distribution.
    """

    __tablename__ = "benchmark_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(120), unique=True)
    source: Mapped[str] = mapped_column(String(10), index=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("runs.id", ondelete="SET NULL"), nullable=True, index=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True
    )
    # Horodatage de l'exécution (UTC, sans fuseau).
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # Configuration
    ansatz: Mapped[str] = mapped_column(String(120))
    ansatz_fingerprint: Mapped[str] = mapped_column(String(80), index=True)
    loss: Mapped[str | None] = mapped_column(String(10), nullable=True)
    optimizer: Mapped[str | None] = mapped_column(String(10), nullable=True)
    layers: Mapped[int] = mapped_column(Integer)
    n_qubits: Mapped[int] = mapped_column(Integer, index=True)
    shots: Mapped[int | None] = mapped_column(Integer, nullable=True)  # None : probabilités exactes
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hyperparams: Mapped[dict] = mapped_column(JSON, default=dict)
    # Distribution cible (descripteurs seulement)
    problem_family: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    problem_entropy: Mapped[float | None] = mapped_column(Float, nullable=True)
    problem_mean_mi: Mapped[float | None] = mapped_column(Float, nullable=True)
    problem_max_mi: Mapped[float | None] = mapped_column(Float, nullable=True)
    problem_support: Mapped[float | None] = mapped_column(Float, nullable=True)
    problem_max_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Exécution
    mode: Mapped[str] = mapped_column(String(10), index=True)
    backend: Mapped[str] = mapped_column(String(80), index=True)
    calibration: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    calibration_source: Mapped[str | None] = mapped_column(String(10), nullable=True)
    repetition_group: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    # Mesures
    fidelity: Mapped[float | None] = mapped_column(Float, nullable=True)
    tvd: Mapped[float] = mapped_column(Float)
    kl: Mapped[float | None] = mapped_column(Float, nullable=True)
    hellinger: Mapped[float | None] = mapped_column(Float, nullable=True)
    best_classical_tvd: Mapped[float | None] = mapped_column(Float, nullable=True)
    wall_time_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    qpu_time_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    n1q_transpiled: Mapped[int | None] = mapped_column(Integer, nullable=True)
    n2q_transpiled: Mapped[int | None] = mapped_column(Integer, nullable=True)
    depth_transpiled: Mapped[int | None] = mapped_column(Integer, nullable=True)
    library_version: Mapped[str] = mapped_column(String(20))


class Study(Base):
    """Étude « Go / No-Go » produite dans l'application, gardée avec ses documents : l'historique d'un problème
    (une étude par trimestre, typiquement) se relit sans rien recalculer. Le problème peut être supprimé ensuite :
    l'étude garde son nom et sa taille."""

    __tablename__ = "studies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    problem_id: Mapped[int | None] = mapped_column(ForeignKey("problems.id", ondelete="SET NULL"), nullable=True, index=True)
    problem_name: Mapped[str] = mapped_column(String(100))
    n_qubits: Mapped[int] = mapped_column(Integer)
    study_id: Mapped[str] = mapped_column(String(40))
    verdict: Mapped[str] = mapped_column(String(20))  # GO, NOT YET, NO DATA
    verdict_text: Mapped[str] = mapped_column(String(200))
    client: Mapped[str | None] = mapped_column(String(80), nullable=True)
    machines: Mapped[list] = mapped_column(JSON, default=list)
    base_rows: Mapped[int | None] = mapped_column(Integer, nullable=True)  # taille de la base de benchmarks ce jour-là
    # Édition trimestrielle du moteur (data/edition.json) avec laquelle l'étude a été faite, ex. « 2026-Q4 ».
    edition: Mapped[str | None] = mapped_column(String(20), nullable=True)
    question_id: Mapped[int | None] = mapped_column(ForeignKey("questions.id", ondelete="SET NULL"), nullable=True, index=True)
    question_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    summary_html: Mapped[str] = mapped_column(Text)
    report_html: Mapped[str] = mapped_column(Text)
    model: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    study: Mapped[dict] = mapped_column(JSON)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
