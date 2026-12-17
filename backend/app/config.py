from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    APP_NAME: str = "Nectar AssetGuard"
    APP_TITLE: str = "AI Asset Health Prediction"
    TAGLINE: str = "Monitor. Predict. Prevent."
    ENVIRONMENT: str = "development"

    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'assetguard.db').as_posix()}"

    JWT_SECRET_KEY: str = "nectar-assetguard-dev-secret-key-change-in-prod"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720

    STALE_INTERVAL_MINUTES: int = 60
    PREDICTION_HORIZON_HOURS: int = 24
    MIN_HISTORY_READINGS: int = 3
    HIGH_RISK_THRESHOLD: float = 0.65

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    MODEL_ARTIFACTS_DIR: str = str(BASE_DIR / "app" / "ml" / "artifacts")

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
