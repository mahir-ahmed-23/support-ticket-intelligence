"""API request contracts and input validation."""

from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator

Status = Literal["New", "Triaged", "In Progress", "Waiting for Requester", "Resolved", "Closed"]
Priority = Literal["Low", "Normal", "High"]
SQLITE_MAX_INT = 2**63 - 1


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Login(StrictRequest):
    # Credentials are exact secrets: whitespace can be part of a password.
    model_config = ConfigDict(str_strip_whitespace=False)
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value):
        return value.strip() if isinstance(value, str) else value


class TicketCreate(StrictRequest):
    title: str = Field(min_length=5, max_length=180)
    description: str = Field(min_length=20, max_length=10000)
    priority: Priority = "Normal"
    request_id: UUID

    @field_validator("title", "description")
    @classmethod
    def meaningful_text(cls, value):
        if "\x00" in value or len([c for c in value if c.isalnum()]) < 5:
            raise ValueError("Enter meaningful text without null characters.")
        return value


class TicketPatch(StrictRequest):
    expected_version: int = Field(ge=1, le=SQLITE_MAX_INT)
    status: Status | None = None
    category: str | None = Field(default=None, min_length=1, max_length=120)
    team: str | None = Field(default=None, min_length=1, max_length=120)
    assignee_id: int | None = Field(default=None, ge=1, le=SQLITE_MAX_INT)
    priority: Priority | None = None
    reason: str | None = Field(default=None, max_length=2000)


class CommentCreate(StrictRequest):
    message: str = Field(min_length=1, max_length=5000)

    @field_validator("message")
    @classmethod
    def no_null(cls, value):
        if "\x00" in value:
            raise ValueError("Null characters are not allowed.")
        return value
