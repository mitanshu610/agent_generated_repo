from __future__ import annotations

from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from config.config_parser import load_config


class Settings(BaseSettings):
    """Application settings.

    Order of precedence (highest first):
      1) Environment variables
      2) YAML config file (default: config/default.yaml)
      3) Defaults in this class
    """

    model_config = SettingsConfigDict(extra="ignore", env_prefix="", case_sensitive=False)

    # App
    app_name: str = "hello_world"
    env: str = "local"
    debug: bool = True

    host: str = "0.0.0.0"
    port: int = 8000

    root_path: str = "/"
    docs_url: Optional[str] = "/docs"
    openapi_url: Optional[str] = "/openapi.json"

    # CORS
    cors_allow_origins: List[str] = Field(default_factory=list)
    cors_allow_credentials: bool = False
    cors_allow_methods: List[str] = Field(default_factory=lambda: ["*"])
    cors_allow_headers: List[str] = Field(default_factory=lambda: ["*"])

    # Middleware toggles
    add_security_headers: bool = True

    # Sentry
    sentry_dsn: Optional[str] = None
    sentry_environment: Optional[str] = None


# Build settings once at import time.
# YAML load is protected with try/except inside load_config.
_yaml = load_config()
settings = Settings(**_yaml)
