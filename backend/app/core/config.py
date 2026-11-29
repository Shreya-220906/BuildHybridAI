from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    DATABASE_URL: str = "sqlite:///./screen2care.db"
    JWT_SECRET: str = "dev-only-secret-change-me-0123456789"
    JWT_EXPIRE_MINUTES: int = 720
    CORS_ORIGINS: str = "http://localhost:5173"
    CORS_ORIGIN_REGEX: str = ""          # e.g. https://.*\.vercel\.app
    DEMO_MODE: bool = True
    LLM_PROVIDER: str = "none"           # none|anthropic|openai|gemini
    LLM_API_KEY: str = ""
    SLA_SWEEP_SECONDS: int = 60
    AUTO_SEED: bool = True               # seed demo data on boot if DB empty
    SCHEDULER_ENABLED: bool = True
    AUTO_REMATCH: bool = False
    SEED_PERSONA_CASES: bool = True   # give demo patients Ravi / Lakshmi / Farid a starter case so their dashboards are not empty


@lru_cache
def get_settings() -> Settings:
    return Settings()
