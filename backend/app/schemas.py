from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    workspace_name: str = Field(default="My workspace", min_length=1, max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class NoteIn(BaseModel):
    title: str = Field(default="Untitled note", max_length=240)
    content: dict[str, Any] = Field(default_factory=lambda: {"type": "doc", "content": [{"type": "paragraph"}]})
    plain_text_content: str = ""
    collection_id: str | None = None
    tags: list[str] = Field(default_factory=list)
    owner_id: str | None = None
    next_review_at: datetime | None = None
    related_note_ids: list[str] = Field(default_factory=list)
    status: Literal["draft", "published", "archived"] = "draft"


class CollectionIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)


class WorkspaceInvitationIn(BaseModel):
    email: EmailStr
    role: Literal["admin", "editor", "viewer"] = "editor"


class NoteOut(BaseModel):
    model_config = ConfigDict(extra="allow")

