import time
from fastapi import APIRouter

from app.config import settings
from app.llm.factory import get_llm_provider, mask_api_key
from app.schemas.llm import LLMStatusOut, LLMTestOut

router = APIRouter(prefix="/llm", tags=["llm"])


@router.get("/status", response_model=LLMStatusOut)
def get_llm_status() -> LLMStatusOut:
    provider = get_llm_provider()
    return LLMStatusOut(
        provider=provider.provider_name,
        model=provider.model_name,
        base_url=settings.llm_base_url,
        api_key_configured=bool(settings.llm_api_key.strip()),
        api_key_masked=mask_api_key(settings.llm_api_key),
    )


@router.post("/test", response_model=LLMTestOut)
async def test_llm_connection() -> LLMTestOut:
    provider = get_llm_provider()
    t0 = time.perf_counter()
    ok, msg = await provider.health_check()
    latency_ms = int((time.perf_counter() - t0) * 1000)
    return LLMTestOut(
        ok=ok,
        provider=provider.provider_name,
        model=provider.model_name,
        latency_ms=latency_ms,
        message=msg,
    )
