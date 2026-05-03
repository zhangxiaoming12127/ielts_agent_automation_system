from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


Skill = Literal[
    "listening",
    "reading",
    "writing_task1",
    "writing_task2",
    "speaking",
    "vocabulary",
    "grammar",
]


class ProfileIn(BaseModel):
    target_band: float = Field(ge=4.0, le=9.0)
    exam_date: str | None = Field(default=None, description="YYYY-MM-DD")
    minutes_per_day: int = Field(ge=20, le=480)


class DiagnosticIn(BaseModel):
    listening_correct: int = Field(ge=0, le=40)
    reading_correct: int = Field(ge=0, le=40)
    writing_self_band: float = Field(ge=0, le=9)
    speaking_self_band: float = Field(ge=0, le=9)
    vocab_self_band: float = Field(ge=0, le=9)
    grammar_self_band: float = Field(ge=0, le=9)


class TaskOut(BaseModel):
    id: int
    date: str
    skill: str
    task_type: str
    title: str
    description: str
    duration_min: int
    priority: int
    status: str


class SubmissionIn(BaseModel):
    task_id: int | None = None
    prompt: str = Field(min_length=3)
    content: str = Field(min_length=20)


class VocabIn(BaseModel):
    word: str = Field(min_length=1)
    meaning: str = Field(min_length=1)
    example: str | None = None


class ReviewIn(BaseModel):
    quality: int = Field(ge=0, le=5, description="0=完全忘记，5=秒答且准确")
