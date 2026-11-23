from app.config import settings
from app.llm.base import LLMProvider
from app.llm.mock_provider import MockLLMProvider
from app.llm.openai_provider import OpenAICompatibleProvider


def mask_api_key(api_key: str) -> str | None:
    key = api_key.strip()
    if not key:
        return None
    if len(key) <= 8:
        return "****"
    return f"{key[:3]}****{key[-4:]}"


def get_llm_provider() -> LLMProvider:
    if settings.llm_provider.lower() == "openai":
        return OpenAICompatibleProvider(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout_sec=settings.llm_timeout_sec,
        )
    return MockLLMProvider(model=settings.llm_model or "mock-study-assistant")
