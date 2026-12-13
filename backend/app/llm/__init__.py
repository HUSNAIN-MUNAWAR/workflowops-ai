from app.llm.mock_provider import MockLLMProvider
from app.llm.openai_provider import OpenAIProvider
from app.llm.ollama_provider import OllamaProvider
from app.core.config import get_settings
from app.llm.base import LLMProvider


def get_provider(name: str = "mock", **kwargs):
    provider_name = str(name).strip().lower()
    if provider_name == "mock":
        return MockLLMProvider()
    if provider_name == "openai":
        return OpenAIProvider(
            api_key=kwargs.get("api_key"),
            base_url=kwargs.get("base_url", "https://api.openai.com/v1"),
            timeout_seconds=float(kwargs.get("timeout_seconds", 60.0)),
            default_model=kwargs.get("model"),
        )
    if provider_name == "ollama":
        return OllamaProvider(
            base_url=kwargs.get("base_url", "http://localhost:11434"),
            timeout_seconds=float(kwargs.get("timeout_seconds", 120.0)),
            default_model=kwargs.get("model"),
        )
    raise ValueError(f"Unknown provider: {provider_name}")


def get_configured_provider() -> LLMProvider:
    settings = get_settings()
    provider_name = settings.llm_provider.strip().lower()
    if provider_name == "openai":
        return get_provider(
            provider_name,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            model=settings.llm_model,
        )
    if provider_name == "ollama":
        return get_provider(
            provider_name,
            base_url=settings.ollama_base_url,
            model=settings.llm_model,
        )
    return get_provider(provider_name)
