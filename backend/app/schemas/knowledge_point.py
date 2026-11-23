from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class KnowledgePointCreate(BaseModel):
    parent_id: int | None = None
    name: str = Field(min_length=1, max_length=128)
    chapter_code: str = Field(default="", max_length=32)
    description: str = Field(default="", max_length=4000)
    importance_level: int = Field(default=3, ge=1, le=5)
    sort_order: int = Field(default=0)


class KnowledgePointUpdate(BaseModel):
    parent_id: int | None = None
    update_parent: bool = False
    name: str | None = Field(default=None, min_length=1, max_length=128)
    chapter_code: str | None = Field(default=None, max_length=32)
    description: str | None = Field(default=None, max_length=4000)
    importance_level: int | None = Field(default=None, ge=1, le=5)
    sort_order: int | None = None


class KnowledgePointOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    parent_id: int | None
    name: str
    chapter_code: str
    description: str
    importance_level: int
    sort_order: int
    created_at: datetime
    updated_at: datetime


class KnowledgePointTreeNode(KnowledgePointOut):
    children: list[KnowledgePointTreeNode] = Field(default_factory=list)


class KnowledgePointTreeResponse(BaseModel):
    course_id: int
    items: list[KnowledgePointTreeNode]
