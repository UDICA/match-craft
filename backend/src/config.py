from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = "sqlite+aiosqlite:///./matchcraft.db"

    # File uploads
    upload_dir: Path = Path("./uploads")
    max_rows: int = 5000
    max_file_size_mb: int = 50

    # CORS
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    # Fellegi-Sunter thresholds (percentile-based defaults)
    fs_upper_threshold: float = 0.85
    fs_lower_threshold: float = 0.30

    # Supervised model thresholds
    model_upper_threshold: float = 0.85
    model_lower_threshold: float = 0.30

    # Labeling
    default_labeling_set_size: int = 45
    min_labels_for_training: int = 20

    # Blocking
    max_candidate_pairs: int = 100_000

    # EM algorithm
    em_max_iterations: int = 100
    em_convergence_threshold: float = 1e-6


settings = Settings()
