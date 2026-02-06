# =============================================================================
# utils/llm_client.py
# =============================================================================
"""
LLM provider abstraction layer.

Provides a unified interface for OpenAI and Anthropic models
with circuit breaker protection and token tracking.

Usage:
    from utils.llm_client import create_llm, LLMProvider

    # Create with defaults from config
    llm = create_llm()

    # Create specific provider/model
    llm = create_llm(provider="anthropic", model="claude-3-5-sonnet-20241022")
"""
from enum import Enum
from typing import Optional

from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel

from config.settings import loaded_config
from config.logging import get_logger
from utils.circuit_breaker import get_circuit_breaker


logger = get_logger(__name__)


# =============================================================================
# LLM Provider Enum
# =============================================================================

class LLMProvider(str, Enum):
    """Supported LLM providers."""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


# =============================================================================
# Default Models
# =============================================================================

DEFAULT_MODELS = {
    LLMProvider.OPENAI: "gpt-4o",
    LLMProvider.ANTHROPIC: "claude-3-5-sonnet-20241022",
}

# Models suitable for summarization/cheaper tasks
FAST_MODELS = {
    LLMProvider.OPENAI: "gpt-4o-mini",
    LLMProvider.ANTHROPIC: "claude-3-haiku-20240307",
}


# =============================================================================
# Circuit Breakers for LLM Providers
# =============================================================================

_openai_breaker = get_circuit_breaker(
    "openai_llm",
    fail_max=5,
    reset_timeout=60.0,
)

_anthropic_breaker = get_circuit_breaker(
    "anthropic_llm",
    fail_max=5,
    reset_timeout=60.0,
)


# =============================================================================
# LLM Factory
# =============================================================================

def create_llm(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: float = 0.0,
    max_tokens: Optional[int] = None,
    **kwargs,
) -> BaseChatModel:
    """
    Create an LLM instance for the specified provider.

    Args:
        provider: LLM provider ("openai" or "anthropic"). Defaults to config.
        model: Model name. Defaults to provider's default model.
        temperature: Sampling temperature. Default 0.0 for deterministic.
        max_tokens: Maximum tokens in response. Provider default if None.
        **kwargs: Additional provider-specific arguments.

    Returns:
        LangChain chat model instance.

    Raises:
        ValueError: If provider is not supported.

    Example:
        # Use defaults from config
        llm = create_llm()

        # Specify provider and model
        llm = create_llm(provider="anthropic", model="claude-3-opus-20240229")

        # Use fast model for summarization
        llm = create_llm_fast()
    """
    # Use config defaults if not specified
    if provider is None:
        provider = loaded_config.default_llm_provider

    provider_enum = LLMProvider(provider.lower())

    if model is None:
        model = DEFAULT_MODELS.get(provider_enum, loaded_config.default_llm_model)

    logger.debug(
        "creating_llm",
        provider=provider,
        model=model,
        temperature=temperature,
    )

    if provider_enum == LLMProvider.OPENAI:
        if not loaded_config.openai_api_key:
            raise ValueError("OPENAI_API_KEY not configured")

        return ChatOpenAI(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            api_key=loaded_config.openai_api_key,
            **kwargs,
        )

    elif provider_enum == LLMProvider.ANTHROPIC:
        if not loaded_config.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY not configured")

        return ChatAnthropic(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens or 4096,  # Anthropic requires explicit max_tokens
            api_key=loaded_config.anthropic_api_key,
            **kwargs,
        )

    else:
        raise ValueError(f"Unknown LLM provider: {provider}")


def create_llm_fast(
    provider: Optional[str] = None,
    temperature: float = 0.0,
    **kwargs,
) -> BaseChatModel:
    """
    Create a fast/cheap LLM for summarization and simple tasks.

    Uses GPT-4o-mini for OpenAI or Claude Haiku for Anthropic.

    Args:
        provider: LLM provider. Defaults to config.
        temperature: Sampling temperature.
        **kwargs: Additional arguments.

    Returns:
        LangChain chat model instance.
    """
    if provider is None:
        provider = loaded_config.default_llm_provider

    provider_enum = LLMProvider(provider.lower())
    model = FAST_MODELS.get(provider_enum)

    return create_llm(
        provider=provider,
        model=model,
        temperature=temperature,
        **kwargs,
    )


# =============================================================================
# Provider Validation
# =============================================================================

def validate_llm_config() -> dict:
    """
    Validate LLM configuration and return status.

    Returns:
        Dict with provider availability status.
    """
    status = {
        "openai": {
            "configured": bool(loaded_config.openai_api_key),
            "api_key_prefix": loaded_config.openai_api_key[:10] + "..."
            if loaded_config.openai_api_key else None,
        },
        "anthropic": {
            "configured": bool(loaded_config.anthropic_api_key),
            "api_key_prefix": loaded_config.anthropic_api_key[:10] + "..."
            if loaded_config.anthropic_api_key else None,
        },
        "default_provider": loaded_config.default_llm_provider,
        "default_model": loaded_config.default_llm_model,
    }

    return status


# =============================================================================
# Token Counting Helpers
# =============================================================================

def estimate_tokens(text: str, model: str = "gpt-4o") -> int:
    """
    Estimate token count for text.

    This is an approximation. For accurate counts, use tiktoken or
    the provider's tokenizer.

    Args:
        text: Input text
        model: Model name (for future model-specific counting)

    Returns:
        Estimated token count
    """
    # Rough approximation: 1 token ≈ 4 characters
    return len(text) // 4


def get_model_context_window(model: str) -> int:
    """
    Get the context window size for a model.

    Args:
        model: Model name

    Returns:
        Context window size in tokens
    """
    context_windows = {
        # OpenAI
        "gpt-4o": 128000,
        "gpt-4o-mini": 128000,
        "gpt-4-turbo": 128000,
        "gpt-4": 8192,
        "gpt-3.5-turbo": 16385,
        # Anthropic
        "claude-3-5-sonnet-20241022": 200000,
        "claude-3-opus-20240229": 200000,
        "claude-3-sonnet-20240229": 200000,
        "claude-3-haiku-20240307": 200000,
    }

    return context_windows.get(model, 128000)  # Default to 128K
