"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """FormulaLab runtime settings."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "FormulaLab"
    app_env: str = "development"
    database_url: str = "postgresql+asyncpg://formulalab:formulalab@localhost:5432/formulalab"
    database_url_sync: str = "postgresql+psycopg://formulalab:formulalab@localhost:5432/formulalab"
    redis_url: str = "redis://localhost:6379/0"

    openfda_api_key: str | None = None
    ncbi_api_key: str | None = None
    crossref_mailto: str = "research@formulalab.local"

    source_cache_ttl_seconds: int = 604800  # 7 days
    jwt_secret: str = "CHANGE_ME_IN_PRODUCTION"
    jwt_algorithm: str = "HS256"

    research_disclaimer: str = (
        "Research support only. Predictions do not replace physical stability testing, "
        "preservative challenge testing, qualified toxicological safety assessment, or "
        "formal regulatory compliance review."
    )


settings = Settings()
