from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func
from .database import Base


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    job_title = Column(String(150), index=True, nullable=False)
    type = Column(String(50), index=True, nullable=False)  # "technical" or "behavioral"
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=True)  # User's saved notes / answer
    difficulty = Column(String(20), nullable=True)  # "easy", "medium", "hard"
    is_flagged = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())