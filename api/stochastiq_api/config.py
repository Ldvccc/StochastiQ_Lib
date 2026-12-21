from pydantic_settings import BaseSettings, SettingsConfigDict

# Secret utilisable uniquement en développement : l'API refuse de démarrer
# avec cette valeur si ENV n'est pas « dev ».
DEFAULT_SECRET_KEY = "dev-secret-a-remplacer-hors-developpement"


class Settings(BaseSettings):
    """Configuration lue dans les variables d'environnement (ou un fichier ``.env``)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "dev"
    secret_key: str = DEFAULT_SECRET_KEY
    database_url: str = "sqlite:///./stochastiq.db"
    # Origine(s) autorisée(s), séparées par des virgules ; la première est l'adresse du front (liens d'invitation).
    cors_origin: str = "http://localhost:5173"
    jwt_expire_hours: int = 12
    # Durée maximale d'un run, en secondes (10 minutes).
    run_timeout_seconds: float = 600
    # Dossier du modèle de prédiction (scripts/train_predictor.py) ; /data/models sous Docker.
    models_dir: str = "./models"
    # Mode local : prototype mono-utilisateur, sans compte ni équipe (ENV=dev seulement).
    # LOCAL_MODE=false rétablit les comptes, les projets, les rôles et les invitations.
    local_mode: bool = True
    # Démo publique assumée (deploy/) : autorise le mode local hors développement, pour un espace de
    # démonstration partagé et sans compte. Exige quand même un SECRET_KEY fort. Faux par défaut.
    public_demo: bool = False
    # Export de la grille importé dans la base de benchmarks au démarrage si elle n'a aucune ligne de grille
    # (chemin relatif au dossier api/, comme MODELS_DIR ; vide : pas d'import).
    benchmarks_seed_csv: str = "../data/results_grid.csv"
    # Synthèse de la validation du recommandeur (scripts/validate_recommender.py evaluate).
    validation_summary: str = "../data/validation/summary.json"
    # Données de contexte du rapport d'étude (validation, régimes de 6 à 12 qubits) ; absentes : passages omis.
    study_data_dir: str = "../data"
    # Licence (fichier signé Ed25519, vérifié hors ligne) : obligatoire pour lancer des calculs.
    # None : obligatoire pour l'application installée (ENV=desktop) et en production (ENV=prod ou production),
    # sauf démo publique ; facultative en développement et dans les tests.
    licence_required: bool | None = None
    # Clé publique de vérification (Ed25519 brute, base64) ; vide : la clé de StochastiQ (licensing.py).
    licence_public_key: str = ""

    def check(self) -> None:
        """Lève ``RuntimeError`` si la configuration n'est pas sûre hors développement."""
        if self.env != "dev" and self.secret_key == DEFAULT_SECRET_KEY:
            raise RuntimeError(
                "SECRET_KEY must be set (the default value is forbidden when ENV is not \"dev\")."
            )
        if self.env != "dev" and len(self.secret_key) < 32:
            raise RuntimeError("SECRET_KEY must be at least 32 characters long outside development.")
        # ENV=desktop : application installée sur un poste (stochastiq_api.desktop), qui n'écoute que sur
        # 127.0.0.1 ; le mode local y est permis, avec une clé secrète propre au poste.
        if self.env not in ("dev", "desktop") and self.local_mode and not self.public_demo:
            raise RuntimeError(
                "LOCAL_MODE is only allowed with ENV=dev or ENV=desktop (password-free access); set LOCAL_MODE=false, "
                "or PUBLIC_DEMO=true for a deliberately public, shared demo workspace."
            )

    @property
    def licence_enforced(self) -> bool:
        if self.licence_required is not None:
            return self.licence_required
        return self.env in ("desktop", "prod", "production") and not self.public_demo

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origin.split(",") if origin.strip()]
