from app.llm.mock_provider import MockLLMProvider
from app.llm.openai_provider import OpenAIProvider
from app.llm.ollama_provider import OllamaProvider
from app.core.config import get_settings
from app.llm.base import LLMProvider


def get_provider(name: str = "mock", **kwargs):
    if name == "mock":
        return MockLLMProvider()
    if name == "openai":
        return OpenAIProvider(
            api_key=kwargs.get("api_key"),
            base_url=kwargs.get("base_url", "https://api.openai.com/v1"),
            timeout_seconds=float(kwargs.get("timeout_seconds", 60.0)),
        )
    if name == "ollama":
        return OllamaProvider(
            base_url=kwargs.get("base_url", "http://localhost:11434"),
            timeout_seconds=float(kwargs.get("timeout_seconds", 120.0)),
        )
    raise ValueError(f"Unknown provider: {name}")


def get_configured_provider() -> LLMProvider:
    settings = get_settings()
    return get_provider(
        settings.llm_provider,
        api_key=settings.openai_api_key,
        base_url=settings.ollama_base_url,
    )
