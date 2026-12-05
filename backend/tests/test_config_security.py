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
