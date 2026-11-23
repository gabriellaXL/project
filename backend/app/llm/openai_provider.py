from collections.abc import AsyncIterator
from openai import AsyncOpenAI

from app.errors import llm_upstream_error


class OpenAICompatibleProvider:
    def __init__(self, base_url: str, api_key: str, model: str, timeout_sec: int = 60) -> None:
        self._base_url = base_url
        self._api_key = api_key
        self._model = model
        self._timeout_sec = timeout_sec

    @property
    def provider_name(self) -> str:
        return "openai"

    @property
    def model_name(self) -> str:
        return self._model

    def _client(self) -> AsyncOpenAI:
        if not self._api_key:
            raise llm_upstream_error("后端未配置 LLM_API_KEY，请在 .env 中配置或切换 LLM_PROVIDER=mock")
        return AsyncOpenAI(
            base_url=self._base_url,
            api_key=self._api_key,
            timeout=self._timeout_sec,
        )

    async def chat_stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        client = self._client()
        try:
            stream = await client.chat.completions.create(
                model=self._model,
                messages=messages,  # type: ignore[arg-type]
                stream=True,
            )
            async for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta and delta.content:
                    yield delta.content
        except Exception as exc:
            raise llm_upstream_error(f"上游模型调用失败: {exc}") from exc

    async def health_check(self) -> tuple[bool, str]:
        if not self._api_key:
            return False, "未配置 LLM_API_KEY"
        client = self._client()
        try:
            resp = await client.chat.completions.create(
                model=self._model,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=5,
            )
            if resp.choices:
                return True, "连接成功"
            return False, "模型未返回有效响应"
        except Exception as exc:
            return False, f"连接失败: {exc}"
