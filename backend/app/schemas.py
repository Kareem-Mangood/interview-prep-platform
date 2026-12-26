from datetime import datetime
from typing import Annotated, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

QuestionType = Literal["technical", "behavioral"]
DifficultyLevel = Literal["easy", "medium", "hard"]
JobTitleStr = Annotated[str, Field(..., min_length=2, max_length=150)]
QuestionTextStr = Annotated[str, Field(..., min_length=5)]


def _strip_if_str(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class GenerateRequest(BaseModel):
    job_title: JobTitleStr
    count: int = Field(default=6, ge=4, le=10)

    @field_validator("job_title", mode="before")
    @classmethod
    def strip_job_title(cls, value: object) -> object:
        return _strip_if_str(value)


class GeneratedQuestionItem(BaseModel):
    type: QuestionType
    question: str


class GenerateResponse(BaseModel):
    questions: list[GeneratedQuestionItem]


class QuestionCreate(BaseModel):
    job_title: JobTitleStr
    type: QuestionType
    question: QuestionTextStr
    answer: Optional[str] = None
    difficulty: Optional[DifficultyLevel] = None
    is_flagged: bool = False

    @field_validator("job_title", "question", mode="before")
    @classmethod
    def strip_text_fields(cls, value: object) -> object:
        return _strip_if_str(value)


class QuestionUpdate(BaseModel):
    answer: Optional[str] = None
    difficulty: Optional[DifficultyLevel] = None
    is_flagged: Optional[bool] = None


class QuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_title: str
    type: str
    question: str
    answer: Optional[str] = None
    difficulty: Optional[str] = None
    is_flagged: bool
    created_at: datetime


class PaginatedQuestionsResponse(BaseModel):
    items: list[QuestionResponse]
    total: int
    page: int
    page_size: int


class StatsResponse(BaseModel):
    total_questions: int
    flagged_questions: int
    by_type: dict[str, int]
    by_difficulty: dict[str, int]
    by_job_title: dict[str, int]