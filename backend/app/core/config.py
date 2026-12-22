"""Settings from environment variables. Deployment stops on empty or example secrets (NFR-SEC-13)."""
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

EXAMPLE_MARKERS = ("change-me", "changeme", "example", "password", "secret-here")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ENVIRONMENT: str = "production"
    TZ: str = "Asia/Phnom_Penh"

    DATABASE_URL: str = ""
    RETENTION_DATABASE_URL: str = ""
    REDIS_URL: str = "redis://redis:6379/0"

    JWT_SECRET: str = ""
    ACCESS_TOKEN_MINUTES: int = 15
    REFRESH_TOKEN_DAYS: int = 7
    ALLOWED_ORIGINS: List[str] = []

    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = ""

    MQTT_HOST: str = "mosquitto"
    MQTT_PORT: int = 1883
    MQTT_USERNAME: str = "shf-backend"
    MQTT_PASSWORD: str = ""

    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_BOT_NAME: str = ""
    TELEGRAM_GROUP_CHAT_IDS: List[str] = []
    TELEGRAM_WEBHOOK_URL: str = ""
    TELEGRAM_WEBHOOK_SECRET: str = ""

    FACEBOOK_PAGE_ACCESS_TOKEN: str = ""
    FACEBOOK_APP_SECRET: str = ""
    FACEBOOK_VERIFY_TOKEN: str = ""
    FACEBOOK_PAGE_ID: str = ""
    FACEBOOK_RECIPIENT_IDS: List[str] = []
    FACEBOOK_GRAPH_VERSION: str = "v21.0"
    # Off-site monitor (NFR-REL-09): the worker calls this address every minute, for example a healthchecks.io check
    HEARTBEAT_URL: str = ""

    # Cameras (SRS section 3.10). The key encrypts the camera passwords in the database; scripts/setup.sh creates it
    CAMERA_KEY: str = ""
    CAMERA_SERVICE_URL: str = "http://camera-service:1984"
    CAMERA_SIMULATOR: str = ""  # host:port of the simulated camera, for tests only
    PHOTO_DIR: str = "/photos"

    COMMAND_TIMEOUT_SEC: float = 5.0
    HTTP_PORT: int = 80  # published by nginx; nodes load new firmware from it
    CLOCK_TRUSTED: bool = False  # true on a Pi with a battery-backed clock (NFR-REL-06)

    def check(self) -> None:
        """Raise when a required secret is missing, short or still the example value."""
        bad = []
        for name, length in (("JWT_SECRET", 32), ("ADMIN_PASSWORD", 12), ("MQTT_PASSWORD", 12), ("DATABASE_URL", 1)):
            value = getattr(self, name)
            if len(value) < length or any(m in value.lower() for m in EXAMPLE_MARKERS):
                bad.append(name)
        if self.CAMERA_KEY and (len(self.CAMERA_KEY) < 32 or any(m in self.CAMERA_KEY.lower() for m in EXAMPLE_MARKERS)):
            bad.append("CAMERA_KEY")
        if bad:
            raise RuntimeError(f"Unsafe or missing settings: {', '.join(bad)}. Set them in .env (see .env.example).")
        if any("*" in o for o in self.ALLOWED_ORIGINS) or not self.ALLOWED_ORIGINS:
            raise RuntimeError("ALLOWED_ORIGINS must list exact origins; wildcards are refused.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
