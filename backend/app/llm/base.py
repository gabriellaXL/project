from collections.abc import AsyncIterator
from typing import Protocol


class LLMProvider(Protocol):
    @property
    def provider_name(self) -> str: ...

    @property
    def model_name(self) -> str: ...

    async def chat_stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]: ...

    async def health_check(self) -> tuple[bool, str]: ...
