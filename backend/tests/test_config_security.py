import pytest

from app.core.config import Settings


def test_production_configuration_rejects_demo_defaults():
    settings = Settings(environment="production", jwt_secret="change-me-in-production")

    with pytest.raises(ValueError, match="production"):
        settings.validate_runtime_security()


def test_production_configuration_requires_non_mock_provider_and_short_tokens():
    settings = Settings(
        environment="production",
        jwt_secret="a" * 64,
        demo_mode=False,
        llm_provider="mock",
        jwt_expire_minutes=1440,
    )

    with pytest.raises(ValueError, match="llm_provider"):
        settings.validate_runtime_security()


def test_production_configuration_requires_openai_credentials():
    settings = Settings(
        environment="production",
        jwt_secret="a" * 64,
        demo_mode=False,
        llm_provider="openai",
        jwt_expire_minutes=30,
    )

    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        settings.validate_runtime_security()


def test_production_configuration_requires_ollama_model():
    settings = Settings(
        environment="production",
        jwt_secret="a" * 64,
        demo_mode=False,
        llm_provider="ollama",
        ollama_base_url="http://ollama.internal:11434",
        jwt_expire_minutes=30,
    )

    with pytest.raises(ValueError, match="LLM_MODEL"):
        settings.validate_runtime_security()


def test_production_configuration_rejects_unknown_provider():
    settings = Settings(
        environment="production",
        jwt_secret="a" * 64,
        demo_mode=False,
        llm_provider="provider-that-does-not-exist",
        jwt_expire_minutes=30,
    )

    with pytest.raises(ValueError, match="openai, ollama"):
        settings.validate_runtime_security()
