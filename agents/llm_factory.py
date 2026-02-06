# =============================================================================
# agents/llm_factory.py
# =============================================================================
"""
LLM provider factory for agents.

Creates LangChain LLM instances with circuit breaker protection.
"""
from enum import Enum
from typing import Optional

from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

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

# Models for fast/cheap operations
FAST_MODELS = {
    LLMProvider.OPENAI: "gpt-4o-mini",
    LLMProvider.ANTHROPIC: "claude-3-haiku-20240307",
}

# Models for deep thinking
DEEP_MODELS = {
    LLMProvider.OPENAI: "gpt-4o",
    LLMProvider.ANTHROPIC: "claude-3-5-sonnet-20241022",
}


# =============================================================================
# Circuit Breakers
# =============================================================================

_openai_breaker = get_circuit_breaker(
    "openai_agent",
    fail_max=5,
    reset_timeout=60.0,
)

_anthropic_breaker = get_circuit_breaker(
    "anthropic_agent",
    fail_max=5,
    reset_timeout=60.0,
)


# =============================================================================
# LLM Factory Functions
# =============================================================================

def create_llm(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: float = 0.0,
    max_tokens: Optional[int] = None,
    **kwargs,
) -> BaseChatModel:
    """
    Create an LLM instance for agent use.

    Args:
        provider: LLM provider ("openai" or "anthropic"). Defaults to config.
        model: Model name. Defaults to provider's default model.
        temperature: Sampling temperature. Default 0.0 for deterministic.
        max_tokens: Maximum tokens in response.
        **kwargs: Additional provider-specific arguments.

    Returns:
        LangChain chat model instance.

    Raises:
        ValueError: If provider is not supported or not configured.
    """
    # Use config defaults if not specified
    if provider is None:
        provider = loaded_config.default_llm_provider

    provider_enum = LLMProvider(provider.lower())

    if model is None:
        model = DEFAULT_MODELS.get(provider_enum, loaded_config.default_llm_model)

    logger.debug(
        "creating_agent_llm",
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
            max_tokens=max_tokens or 4096,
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
    Create a fast/cheap LLM for simple tasks.

    Uses GPT-4o-mini or Claude Haiku.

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


def create_llm_deep(
    provider: Optional[str] = None,
    temperature: float = 0.0,
    **kwargs,
) -> BaseChatModel:
    """
    Create an LLM for deep thinking/reasoning tasks.

    Uses the most capable model available.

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
    model = DEEP_MODELS.get(provider_enum)

    return create_llm(
        provider=provider,
        model=model,
        temperature=temperature,
        **kwargs,
    )


# =============================================================================
# LLM with Tools
# =============================================================================

def create_llm_with_tools(
    tools: list,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: float = 0.0,
    **kwargs,
) -> BaseChatModel:
    """
    Create an LLM with tools bound.

    Args:
        tools: List of LangChain tools to bind
        provider: LLM provider
        model: Model name
        temperature: Sampling temperature
        **kwargs: Additional arguments

    Returns:
        LLM with tools bound
    """
    llm = create_llm(
        provider=provider,
        model=model,
        temperature=temperature,
        **kwargs,
    )

    return llm.bind_tools(tools)


# =============================================================================
# Validation
# =============================================================================

def validate_provider_config() -> dict:
    """
    Validate LLM provider configuration.

    Returns:
        Dict with provider availability status
    """
    return {
        "openai": {
            "configured": bool(loaded_config.openai_api_key),
        },
        "anthropic": {
            "configured": bool(loaded_config.anthropic_api_key),
        },
        "default_provider": loaded_config.default_llm_provider,
        "default_model": loaded_config.default_llm_model,
    }
