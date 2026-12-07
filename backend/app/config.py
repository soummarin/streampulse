from functools import lru_cache

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_user: str = "streampulse"
    postgres_password: str = ""
    postgres_db: str = "streampulse"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    database_url_override: str | None = None  # full URL, used by tests
    db_pool_size: int = 5
    db_max_overflow: int = 5
    api_cors_origins: str = "http://localhost:5173,http://localhost:3000"
    max_range_days: int = 366

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_url(self) -> str:
        if self.database_url_override:
            return self.database_url_override
        return (f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
                f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}")

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.api_cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
