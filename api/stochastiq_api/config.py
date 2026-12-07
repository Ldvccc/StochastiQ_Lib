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
    # Export de la grille importé dans la base de benchmarks au démarrage si elle n'a aucune ligne de grille
    # (chemin relatif au dossier api/, comme MODELS_DIR ; vide : pas d'import).
    benchmarks_seed_csv: str = "../data/results_grid.csv"
    # Synthèse de la validation du recommandeur (scripts/validate_recommender.py evaluate).
    validation_summary: str = "../data/validation/summary.json"

    def check(self) -> None:
        """Lève ``RuntimeError`` si la configuration n'est pas sûre hors développement."""
        if self.env != "dev" and self.secret_key == DEFAULT_SECRET_KEY:
            raise RuntimeError(
                "SECRET_KEY doit être définie (valeur par défaut interdite quand ENV n'est pas « dev »)."
            )
        if self.env != "dev" and len(self.secret_key) < 32:
            raise RuntimeError("SECRET_KEY doit compter au moins 32 caractères hors développement.")
        if self.env != "dev" and self.local_mode:
            raise RuntimeError("LOCAL_MODE n'est permis qu'avec ENV=dev (accès sans mot de passe) ; mettez LOCAL_MODE=false.")

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origin.split(",") if origin.strip()]
