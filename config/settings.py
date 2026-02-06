# =============================================================================
# config/settings.py
# =============================================================================
"""
Application configuration using Pydantic Settings.

All configuration is loaded from environment variables with sensible defaults.
"""
from typing import Literal, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    Use loaded_config to access the singleton instance.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # =========================================================================
    # Application Settings
    # =========================================================================
    env: Literal["local", "staging", "prod"] = Field(
        default="local",
        description="Environment name"
    )
    debug: bool = Field(default=True, description="Debug mode")
    mode: str = Field(
        default="server",
        description="Run mode: server or worker name"
    )
    server_type: Literal["public", "internal"] = Field(
        default="public",
        description="Server type for routing"
    )
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8000, description="Server port")
    workers_count: int = Field(default=1, description="Uvicorn workers")

    # =========================================================================
    # Database Settings
    # =========================================================================
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/market_analyst",
        description="PostgreSQL connection URL"
    )

    # =========================================================================
    # Redis Settings
    # =========================================================================
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL"
    )

    # =========================================================================
    # Temporal Settings
    # =========================================================================
    temporal_host: str = Field(
        default="localhost:7233",
        description="Temporal server host"
    )
    temporal_namespace: str = Field(
        default="default",
        description="Temporal namespace"
    )

    # =========================================================================
    # LLM Provider Settings
    # =========================================================================
    openai_api_key: Optional[str] = Field(
        default=None,
        description="OpenAI API key"
    )
    anthropic_api_key: Optional[str] = Field(
        default=None,
        description="Anthropic API key"
    )
    default_llm_provider: Literal["openai", "anthropic"] = Field(
        default="openai",
        description="Default LLM provider"
    )
    default_llm_model: str = Field(
        default="gpt-4o",
        description="Default LLM model"
    )

    # =========================================================================
    # Data Source Settings
    # =========================================================================
    reddit_client_id: Optional[str] = Field(
        default=None,
        description="Reddit OAuth client ID"
    )
    reddit_client_secret: Optional[str] = Field(
        default=None,
        description="Reddit OAuth client secret"
    )
    reddit_user_agent: str = Field(
        default="MarketAnalyst/1.0",
        description="Reddit API user agent"
    )
    tavily_api_key: Optional[str] = Field(
        default=None,
        description="Tavily API key for web search"
    )

    # =========================================================================
    # Observability Settings
    # =========================================================================
    sentry_dsn: Optional[str] = Field(
        default=None,
        description="Sentry DSN for error tracking"
    )
    sentry_traces_sample_rate: float = Field(
        default=0.1,
        ge=0.0,
        le=1.0,
        description="Sentry traces sample rate"
    )
    log_level: str = Field(
        default="INFO",
        description="Log level"
    )

    # =========================================================================
    # LangChain Tracing (optional)
    # =========================================================================
    langchain_tracing_v2: bool = Field(
        default=False,
        description="Enable LangChain tracing"
    )
    langchain_api_key: Optional[str] = Field(
        default=None,
        description="LangChain API key"
    )
    langchain_project: str = Field(
        default="market_analyst",
        description="LangChain project name"
    )

    @property
    def is_production(self) -> bool:
        """Check if running in production."""
        return self.env == "prod"

    @property
    def is_local(self) -> bool:
        """Check if running locally."""
        return self.env == "local"


# Singleton instance
loaded_config = Settings()
