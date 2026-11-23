import asyncio
from collections.abc import AsyncIterator


class MockLLMProvider:
    """Offline deterministic LLM provider for testing and keyless demos."""

    def __init__(self, model: str = "mock-study-assistant") -> None:
        self._model = model

    @property
    def provider_name(self) -> str:
        return "mock"

    @property
    def model_name(self) -> str:
        return self._model

    async def chat_stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        user_question = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                user_question = msg.get("content", "").strip()
                break

        reply = (
            f"### 问题解析\n\n"
            f"针对你提出的问题：**「{user_question[:80]}」**\n\n"
            f"1. **核心概念梳理**：请重点关注定义中的前提条件与边界约束，区分概念之间的包含与等价关系。\n"
            f"2. **典型示例分析**：\n\n"
            f"```sql\n"
            f"-- 示例：结合关系模式约束进行验证\n"
            f"SELECT * FROM knowledge_points WHERE name ILIKE '%范式%';\n"
            f"```\n\n"
            f"3. **复习建议**：建议在下方为本条答疑手动关联对应章节的知识点标签，并点亮收藏以便考前按知识点树集中复盘。"
        )

        chunk_size = 24
        for idx in range(0, len(reply), chunk_size):
            yield reply[idx : idx + chunk_size]
            await asyncio.sleep(0.01)

    async def health_check(self) -> tuple[bool, str]:
        return True, "Mock 模式运行正常（离线确定性回复）"
