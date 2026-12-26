import logging
import os
from typing import Optional
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .gemini_service import generate_interview_questions
from .models import Question
from .schemas import (
    DifficultyLevel,
    GenerateRequest,
    GenerateResponse,
    PaginatedQuestionsResponse,
    QuestionCreate,
    QuestionResponse,
    QuestionType,
    QuestionUpdate,
    StatsResponse,
)

logger = logging.getLogger(__name__)

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="LLM-Based Interview Prep Platform API",
    version="1.0.0",
)

_raw_cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000")
CORS_ORIGINS = [
    origin.strip() for origin in _raw_cors_origins.split(",") if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_question_or_404(db: Session, question_id: int) -> Question:
    db_question = db.query(Question).filter(Question.id == question_id).first()
    if not db_question:
        raise HTTPException(status_code=404, detail="Question not found")
    return db_question


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/questions/generate", response_model=GenerateResponse)
def generate_questions(payload: GenerateRequest):
    try:
        return generate_interview_questions(payload.job_title, payload.count)
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception:
        logger.exception("Gemini API generation failed")
        raise HTTPException(status_code=502, detail="Gemini API error")


@app.get("/api/questions", response_model=PaginatedQuestionsResponse)
def list_questions(
    job_title: Optional[str] = Query(
        default=None,
        max_length=150,
        description="Case-insensitive substring filter on job title",
    ),
    type: Optional[QuestionType] = Query(
        default=None,
        description="Filter by question type ('technical' or 'behavioral')",
    ),
    difficulty: Optional[DifficultyLevel] = Query(
        default=None,
        description="Filter by difficulty ('easy', 'medium', or 'hard')",
    ),
    flagged: Optional[bool] = Query(
        default=None,
        description="Filter by flagged status",
    ),
    page: int = Query(default=1, ge=1, description="1-indexed page number"),
    page_size: int = Query(
        default=20, ge=1, le=100, description="Number of items per page (1-100)"
    ),
    db: Session = Depends(get_db),
):
    query = db.query(Question)
    if job_title and job_title.strip():
        query = query.filter(Question.job_title.ilike(f"%{job_title.strip()}%"))
    if type:
        query = query.filter(Question.type == type)
    if difficulty:
        query = query.filter(Question.difficulty == difficulty)
    if flagged is not None:
        query = query.filter(Question.is_flagged == flagged)

    total = query.count()
    items = (
        query.order_by(Question.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedQuestionsResponse(
        items=items, total=total, page=page, page_size=page_size
    )


@app.post("/api/questions", response_model=QuestionResponse, status_code=201)
def create_question(payload: QuestionCreate, db: Session = Depends(get_db)):
    db_question = Question(**payload.model_dump())
    db.add(db_question)
    db.commit()
    db.refresh(db_question)
    return db_question


@app.patch("/api/questions/{question_id}", response_model=QuestionResponse)
def update_question(
    question_id: int, payload: QuestionUpdate, db: Session = Depends(get_db)
):
    db_question = _get_question_or_404(db, question_id)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_question, field, value)

    db.commit()
    db.refresh(db_question)
    return db_question


@app.delete("/api/questions/{question_id}", status_code=204)
def delete_question(question_id: int, db: Session = Depends(get_db)):
    db_question = _get_question_or_404(db, question_id)
    db.delete(db_question)
    db.commit()
    return None


@app.get("/api/stats", response_model=StatsResponse)
def get_stats(db: Session = Depends(get_db)):
    total = db.query(func.count(Question.id)).scalar() or 0
    flagged = (
        db.query(func.count(Question.id))
        .filter(Question.is_flagged.is_(True))
        .scalar()
        or 0
    )

    by_type = dict(
        db.query(Question.type, func.count(Question.id))
        .group_by(Question.type)
        .all()
    )
    by_difficulty = {
        (k or "unrated"): v
        for k, v in db.query(Question.difficulty, func.count(Question.id))
        .group_by(Question.difficulty)
        .all()
    }
    by_job_title = dict(
        db.query(Question.job_title, func.count(Question.id))
        .group_by(Question.job_title)
        .all()
    )

    return StatsResponse(
        total_questions=total,
        flagged_questions=flagged,
        by_type=by_type,
        by_difficulty=by_difficulty,
        by_job_title=by_job_title,
    )