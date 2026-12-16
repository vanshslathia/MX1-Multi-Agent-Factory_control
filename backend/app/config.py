from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MX1 Multi-Agent Factory Control Tower"
    app_env: str = "development"
    database_url: str = f"sqlite:///{(ROOT_DIR / 'mx1_factory.db').as_posix()}"

    jwt_secret_key: str = "mx1-local-dev-secret-change-in-production"
    jwt_expire_minutes: int = 720

    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-4-20250514"
    claude_enabled: bool = False

    simulation_horizon_hours: float = 48.0
    decision_tick_hours: float = 1.0
    benchmark_dir: Path | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
