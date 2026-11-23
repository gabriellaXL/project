from datetime import datetime
from pydantic import BaseModel, Field

from app.schemas.chat import MessageKnowledgePointTagOut


class HistoryMessageBrief(BaseModel):
    id: int
    content: str
    is_bookmarked: bool = False
    created_at: datetime


class HistoryQAPairOut(BaseModel):
    conversation_id: int
    conversation_title: str
    course_id: int
    course_name: str
    question_message: HistoryMessageBrief | None
    answer_message: HistoryMessageBrief
    knowledge_points: list[MessageKnowledgePointTagOut] = Field(default_factory=list)


class KnowledgePointFacetOut(BaseModel):
    knowledge_point_id: int
    parent_id: int | None
    chapter_code: str
    name: str
    direct_qa_count: int
    subtree_qa_count: int


class HistoryFacetsOut(BaseModel):
    knowledge_point_counts: list[KnowledgePointFacetOut] = Field(default_factory=list)
