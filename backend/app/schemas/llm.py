from pydantic import BaseModel


class LLMStatusOut(BaseModel):
    provider: str
    model: str
    base_url: str
    api_key_configured: bool
    api_key_masked: str | None


class LLMTestOut(BaseModel):
    ok: bool
    provider: str
    model: str
    latency_ms: int
    message: str
