from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str
    major: str
    persona_prompt: str
    updated_at: datetime


class ProfileUpdate(BaseModel):
    display_name: str = Field(min_length=1, max_length=64)
    major: str = Field(min_length=1, max_length=128)
    persona_prompt: str = Field(default="", max_length=4000)
