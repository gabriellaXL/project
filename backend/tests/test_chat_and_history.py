import json
from collections.abc import AsyncIterator

from app.errors import llm_upstream_error
from app.llm.factory import get_llm_provider
from app.main import app


class FailingLLMProvider:
    @property
    def provider_name(self) -> str:
        return "mock-fail"

    @property
    def model_name(self) -> str:
        return "mock-fail"

    async def chat_stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        if False:
            yield ""
        raise llm_upstream_error("模拟上游超时")

    async def health_check(self) -> tuple[bool, str]:
        return False, "fail"


def test_chat_sync_sse_tags_bookmark_and_history_search(client):
    c_id = client.post("/api/v1/courses", json={"name": "数据库系统概论", "semester": "2026秋"}).json()["id"]
    kp_ch6 = client.post(
        f"/api/v1/courses/{c_id}/knowledge-points", json={"name": "第6章 关系数据理论", "chapter_code": "Ch6"}
    ).json()["id"]
    kp_bcnf = client.post(
        f"/api/v1/courses/{c_id}/knowledge-points",
        json={"parent_id": kp_ch6, "name": "BCNF", "chapter_code": "Ch6.3"},
    ).json()["id"]

    conv = client.post("/api/v1/conversations", json={"course_id": c_id}).json()
    conv_id = conv["id"]

    # 1. Sync message send + auto title
    sync_res = client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"content": "请解释 BCNF 与 3NF 的核心区别是什么？", "stream": False},
    )
    assert sync_res.status_code == 200
    body = sync_res.json()
    assert body["conversation_title"].startswith("请解释 BCNF")
    assistant_id = body["assistant_message"]["id"]
    assert body["assistant_message"]["reply_to_message_id"] == body["user_message"]["id"]

    # 2. Manual tag & bookmark
    tag_res = client.put(
        f"/api/v1/messages/{assistant_id}/knowledge-points",
        json={"knowledge_point_ids": [kp_bcnf]},
    )
    assert tag_res.status_code == 200
    assert [t["knowledge_point_id"] for t in tag_res.json()["knowledge_points"]] == [kp_bcnf]

    bm_res = client.patch(f"/api/v1/messages/{assistant_id}/bookmark", json={"is_bookmarked": True})
    assert bm_res.status_code == 200
    assert bm_res.json()["is_bookmarked"] is True

    # 3. SSE streaming send
    with client.stream(
        "POST",
        f"/api/v1/conversations/{conv_id}/messages",
        json={"content": "再举一个 STJ 反例", "stream": True},
    ) as resp:
        assert resp.status_code == 200
        raw = "".join(resp.iter_text())
        assert "event: user_message" in raw
        assert "event: delta" in raw
        assert "event: done" in raw

    # 4. History multi-dimensional search: parent kp (with include_children=true) + keyword + bookmarked_only
    hist = client.get(
        "/api/v1/history/qa-pairs",
        params={
            "course_id": c_id,
            "knowledge_point_id": kp_ch6,
            "include_children": "true",
            "keyword": "BCNF",
            "bookmarked_only": "true",
        },
    )
    assert hist.status_code == 200
    h_data = hist.json()
    assert h_data["total"] == 1
    assert h_data["items"][0]["answer_message"]["id"] == assistant_id

    # Facets check
    facets = client.get(f"/api/v1/history/facets?course_id={c_id}").json()
    counts = {item["knowledge_point_id"]: item for item in facets["knowledge_point_counts"]}
    assert counts[kp_ch6]["direct_qa_count"] == 0
    assert counts[kp_ch6]["subtree_qa_count"] == 1
    assert counts[kp_bcnf]["direct_qa_count"] == 1


def test_sse_upstream_failure_preserves_user_message(client):
    c_id = client.post("/api/v1/courses", json={"name": "操作系统", "semester": "2026秋"}).json()["id"]
    conv_id = client.post("/api/v1/conversations", json={"course_id": c_id}).json()["id"]

    app.dependency_overrides[get_llm_provider] = lambda: FailingLLMProvider()
    with client.stream(
        "POST",
        f"/api/v1/conversations/{conv_id}/messages",
        json={"content": "什么是死锁？", "stream": True},
    ) as resp:
        assert resp.status_code == 200
        raw = "".join(resp.iter_text())
        assert "event: user_message" in raw
        assert "event: error" in raw
        assert "LLM_UPSTREAM_ERROR" in raw

    detail = client.get(f"/api/v1/conversations/{conv_id}").json()
    assert len(detail["messages"]) == 1
    assert detail["messages"][0]["role"] == "user"
    assert detail["messages"][0]["content"] == "什么是死锁？"
