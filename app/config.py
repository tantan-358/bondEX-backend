from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    SHIPANDCO_API_TOKEN: str = ""
    SHIPANDCO_BASE_URL: str = "https://api.shipandco.com"
    # Deprecated: SQLite was replaced by PostgreSQL. Kept for backward-compatible .env files.
    DATABASE_PATH: str = "data/bondex.db"

    # PostgreSQL (database name default: travelbag). Prefer DATABASE_URL when set.
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "travelbag"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = ""
    DATABASE_URL: str = ""

    SHIPANDCO_TEST: bool = True  # use Ship&co test mode (dummy labels, no charge)
    STRIPE_SECRET_KEY: str = ""
    # Comma-separated list of allowed frontend origins for CORS.
    # Example: "http://localhost:3000,https://your-app.vercel.app"
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173,http://localhost:4173"
    # Optional regex to allow wildcard subdomains (e.g. all Vercel preview URLs).
    # Example: r"^https://.*\.vercel\.app$"
    CORS_ORIGIN_REGEX: str = r"^https://.*\.vercel\.app$"

    @property
    def postgres_dsn(self) -> str:
        """Async connection string for asyncpg."""
        if self.DATABASE_URL and self.DATABASE_URL.strip():
            return self.DATABASE_URL.strip()
        user = quote_plus(self.POSTGRES_USER)
        pwd = quote_plus(self.POSTGRES_PASSWORD) if self.POSTGRES_PASSWORD else ""
        auth = f"{user}:{pwd}" if pwd else user
        return (
            f"postgresql://{auth}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


def get_settings() -> Settings:
    return Settings()
