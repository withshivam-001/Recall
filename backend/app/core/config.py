from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_ENV, extra="ignore")
    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_database: str = "recall"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "development-only-change-me-please-32chars"
    access_token_expire_minutes: int = 20
    refresh_token_expire_days: int = 14
    clerk_secret_key: str = ""
    clerk_authorized_parties: str = "http://localhost:3000"
    frontend_url: str = "http://localhost:3000"
    backend_url: str = "http://localhost:8000"
    cookie_secure: bool = False
    atlas_search_enabled: bool = False

    @property
    def clerk_authorized_party_list(self) -> list[str]:
        return [origin.strip() for origin in self.clerk_authorized_parties.split(",") if origin.strip()]


settings = Settings()
