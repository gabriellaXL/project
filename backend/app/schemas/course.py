from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class CourseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str | None = Field(default=None, max_length=64)
    semester: str = Field(default="默认学期", min_length=1, max_length=64)
    instructor: str | None = Field(default=None, max_length=64)
    description: str = Field(default="", max_length=4000)


class CourseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    code: str | None = Field(default=None, max_length=64)
    semester: str | None = Field(default=None, min_length=1, max_length=64)
    instructor: str | None = Field(default=None, max_length=64)
    description: str | None = Field(default=None, max_length=4000)


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str | None
    semester: str
    instructor: str | None
    description: str
    knowledge_point_count: int = 0
    material_count: int = 0
    conversation_count: int = 0
    created_at: datetime
    updated_at: datetime
