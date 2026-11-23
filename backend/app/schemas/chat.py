from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class MessageKnowledgePointTagOut(BaseModel):
    knowledge_point_id: int
    name: str
    chapter_code: str
    tag_source: str


class RelatedMaterialOut(BaseModel):
    material_id: int
    title: str
    material_type: str
    location_hint: str
    section_note: str


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: str
    content: str
    reply_to_message_id: int | None = None
    is_bookmarked: bool = False
    model_name: str | None = None
    knowledge_points: list[MessageKnowledgePointTagOut] = Field(default_factory=list)
    related_materials: list[RelatedMaterialOut] = Field(default_factory=list)
    created_at: datetime


class ConversationCreate(BaseModel):
    course_id: int
    title: str = Field(default="新答疑会话", min_length=1, max_length=256)


class ConversationUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=256)


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    course_name: str = ""
    title: str
    last_message_at: datetime
    created_at: datetime
    updated_at: datetime


class ConversationDetailOut(ConversationOut):
    messages: list[MessageOut] = Field(default_factory=list)


class MessageSendIn(BaseModel):
    content: str = Field(min_length=1, max_length=16000)
    stream: bool = True


class MessageSyncResponse(BaseModel):
    conversation_title: str
    user_message: MessageOut
    assistant_message: MessageOut


class MessageTagsUpdateIn(BaseModel):
    knowledge_point_ids: list[int] = Field(default_factory=list)


class MessageBookmarkUpdateIn(BaseModel):
    is_bookmarked: bool
