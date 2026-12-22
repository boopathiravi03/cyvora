import logging
import secrets
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)
_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(48)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "CYVORA API"
    app_version: str = "0.3.0-sprint3"
    app_env: str = "development"
    model_artifact: str = "cyvora_logreg_v1.joblib"
    expected_model_version: str = "cyvora-logreg-v1.0.0"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"

    database_url: str = ""
    test_database_url: str = ""

    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    auth_rate_limit: str = "10/minute"
    redis_url: str = ""
    redis_required_in_production: bool = True

    token_cleanup_enabled: bool = True
    token_cleanup_interval_minutes: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        # Never allow wildcard '*' when allow_credentials=True
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip() and origin.strip() != "*"
        ]

    @property
    def effective_redis_url(self) -> str:
        url = self.redis_url.strip()
        if not url or "YOUR_REDIS" in url:
            return ""
        if not url.startswith(("redis://", "rediss://")):
            raise RuntimeError("REDIS_URL must use the redis:// or rediss:// scheme.")
        return url

    def validate_rate_limit_config(self) -> str:
        """Validate rate-limit storage configuration without exposing credentials.

        Returns the storage backend identifier: 'redis' or 'memory'.
        """
        redis_url = self.effective_redis_url
        if redis_url:
            return "redis"
        if self.app_env.lower() == "production" and self.redis_required_in_production:
            raise RuntimeError(
                "REDIS_URL must be configured in production for distributed rate limiting. "
                "Refusing to fall back silently to in-memory storage."
            )
        return "memory"

    @property
    def effective_jwt_secret(self) -> str:
        secret = self.jwt_secret_key.strip()
        is_placeholder = not secret or secret == "REPLACE_WITH_A_RANDOM_SECRET_KEY"
        if is_placeholder:
            if self.app_env.lower() == "production":
                raise RuntimeError("JWT_SECRET_KEY must be set in production.")
            logger.warning(
                "JWT_SECRET_KEY is not configured; using an ephemeral process-local key for development."
            )
            return _EPHEMERAL_DEV_SECRET
        if len(secret) < 32:
            if self.app_env.lower() == "production":
                raise RuntimeError("JWT_SECRET_KEY must be at least 32 characters in production.")
            logger.warning("JWT_SECRET_KEY is shorter than 32 characters; use a stronger secret.")
        return secret


@lru_cache
def get_settings() -> Settings:
    return Settings()
