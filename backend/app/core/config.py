"""AlumniConnect Core Configuration
Loads environment settings, security keys, database parameters, recommendation defaults,
and Redis namespace policies according to authoritative project specifications.
"""

import logging
import os
import secrets
from typing import Optional
from urllib.parse import quote_plus
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


logger = logging.getLogger("alumniconnect.config")

# Anything not listed here (production, staging, a typo) gets the strict checks.
LOCAL_ENVIRONMENTS = {"dev", "development", "local", "test", "testing"}
MIN_SECRET_LENGTH = 32
# Values that have been published in this repository and are therefore not secret.
PUBLISHED_SECRETS = {
    "alumniconnect-secret-key-production-grade-random-string-2026",
    "replace-with-a-random-local-secret-key-before-starting",
}


class Settings(BaseSettings):
    PROJECT_NAME: str = "AlumniConnect"
    VERSION: str = "1.1.0"  # x-release-please-version
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "dev"
    BUILD_SHA: str = "unknown"  # commit the image was built from; set by the Dockerfile

    # Connections per API process, and so also the number of requests it works on at once.
    # Keep it at 40 or less, the size of the thread pool that runs the endpoints.
    DB_POOL_SIZE: int = Field(default=20, ge=2, le=40)

    # Browser origins allowed to call the API directly, comma separated
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Security & JWT. There is no default secret: see validate_secret_key.
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Failed sign-ins allowed per account and client address before a temporary block
    LOGIN_MAX_FAILURES: int = 10
    LOGIN_FAILURE_WINDOW_SECONDS: int = 300

    @property
    def is_local(self) -> bool:
        return self.ENVIRONMENT.strip().lower() in LOCAL_ENVIRONMENTS

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_secret_key(self) -> "Settings":
        if not self.is_local:
            if len(self.SECRET_KEY) < MIN_SECRET_LENGTH or self.SECRET_KEY in PUBLISHED_SECRETS:
                raise ValueError(
                    f"SECRET_KEY must be a private random value of at least {MIN_SECRET_LENGTH} "
                    f"characters when ENVIRONMENT is '{self.ENVIRONMENT}'. Generate one with: "
                    'python -c "import secrets; print(secrets.token_urlsafe(48))"'
                )
            if "*" in self.cors_origins:
                raise ValueError("CORS_ORIGINS must list exact origins outside local development")
        elif not self.SECRET_KEY:
            logger.warning("SECRET_KEY is not set; using a random one until this process restarts")
            self.SECRET_KEY = secrets.token_urlsafe(48)
        return self

    # Authoritative MySQL Relational Database
    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "alumni_app"
    MYSQL_PASSWORD: str = ""
    MYSQL_DATABASE: str = "alumniconnect"

    # Database connection URL (MySQL only)
    DATABASE_URL: Optional[str] = os.getenv("DATABASE_URL")

    @model_validator(mode="after")
    def validate_mysql_database_url(self) -> "Settings":
        if not self.DATABASE_URL:
            if not (self.MYSQL_HOST and self.MYSQL_USER and self.MYSQL_DATABASE):
                raise ValueError(
                    "DATABASE_URL must be set to a MySQL connection URL "
                    "(e.g. mysql+pymysql://user:password@localhost:3306/alumniconnect?charset=utf8mb4)."
                )
            user = quote_plus(self.MYSQL_USER)
            auth = f"{user}:{quote_plus(self.MYSQL_PASSWORD)}" if self.MYSQL_PASSWORD else user
            self.DATABASE_URL = (
                f"mysql+pymysql://{auth}@{self.MYSQL_HOST}:{self.MYSQL_PORT}"
                f"/{self.MYSQL_DATABASE}?charset=utf8mb4"
            )

        if not (self.DATABASE_URL.startswith("mysql://") or self.DATABASE_URL.startswith("mysql+")):
            raise ValueError(
                "Unsupported database dialect in DATABASE_URL. "
                "AlumniConnect requires MySQL (e.g. mysql+pymysql://...)."
            )
        return self

    # Supporting Redis Store
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str | None = None
    REDIS_KEY_PREFIX: str = "ac:dev:v1:"

    # Supporting Neo4j Graph Store. When disabled, each process uses an in-memory graph.
    NEO4J_ENABLED: bool = True
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "alumniconnect"

    # Recommendation Engine Configurable Defaults (Recommendation Design §7)
    WEIGHT_SKILL: float = 0.30
    WEIGHT_DOMAIN: float = 0.20
    WEIGHT_EXPERIENCE: float = 0.15
    WEIGHT_CAREER: float = 0.20
    WEIGHT_QUALITY: float = 0.15
    TARGET_EXPERIENCE_YEARS: float = 5.0
    BAYESIAN_PRIOR_M: float = 5.0
    PLATFORM_AVERAGE_RATING: float = 4.0
    GATE_CAPACITY: bool = True

    # Booking & Scheduling Policies (Business Rules Catalogue BR-T16, SP02)
    BOOKING_CANCELLATION_CUTOFF_HOURS: int = 2
    DEFAULT_MAX_ACTIVE_MENTEES: int = 2
    REOPEN_SLOT_ON_CANCELLATION: bool = True

    # Outbox & Notification Policies
    OUTBOX_BATCH_SIZE: int = 20
    OUTBOX_MAX_RETRIES: int = 5
    OUTBOX_POLL_INTERVAL_SECONDS: int = 5
    OUTBOX_RETRY_BASE_SECONDS: int = 30  # doubles with each failed attempt
    OUTBOX_LEASE_SECONDS: int = 300  # a crashed worker's events are reclaimed after this
    OUTBOX_DELAY_ALERT_SECONDS: int = 120  # older undelivered events report as "delayed"

    # .env is shared with Compose and the frontend, so unknown names are normal
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")


settings = Settings()
