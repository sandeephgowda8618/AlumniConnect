"""AlumniConnect Core Configuration
Loads environment settings, security keys, database parameters, recommendation defaults,
and Redis namespace policies according to authoritative project specifications.
"""

import os
from typing import Optional
from urllib.parse import quote_plus
from pydantic import model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "AlumniConnect"
    VERSION: str = "1.0.0"  # x-release-please-version
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "dev"

    # Security & JWT
    SECRET_KEY: str = "alumniconnect-secret-key-production-grade-random-string-2026"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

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
                f"Unsupported database dialect in DATABASE_URL: '{self.DATABASE_URL}'. "
                "AlumniConnect requires MySQL (e.g. mysql+pymysql://...)."
            )
        return self

    # Supporting Redis Store
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str | None = None
    REDIS_KEY_PREFIX: str = "ac:dev:v1:"

    # Supporting Neo4j Graph Store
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

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
