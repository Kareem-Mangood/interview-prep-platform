from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Question
from app.schemas import GeneratedQuestionItem, GenerateResponse

# Use an in-memory SQLite database for fast, isolated unit tests
SQLALCHEMY_TEST_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_TEST_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


Base.metadata.create_all(bind=engine)
app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_db():
    db = TestingSessionLocal()
    try:
        db.query(Question).delete()
        db.commit()
        yield
    finally:
        db.close()


def test_health_check():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_crud_and_stats_flow():
    # 1. Create a question
    create_res = client.post(
        "/api/questions",
        json={
            "job_title": "Data Scientist",
            "type": "technical",
            "question": "Explain L1 vs L2 regularization.",
        },
    )
    assert create_res.status_code == 201
    q_id = create_res.json()["id"]

    # 2. List questions
    list_res = client.get("/api/questions")
    assert list_res.status_code == 200
    assert list_res.json()["total"] >= 1

    # 3. Update difficulty, flag, and answer
    patch_res = client.patch(
        f"/api/questions/{q_id}",
        json={"difficulty": "hard", "is_flagged": True, "answer": "L1 causes sparsity."},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["difficulty"] == "hard"
    assert patch_res.json()["is_flagged"] is True

    # 4. Check stats
    stats_res = client.get("/api/stats")
    assert stats_res.status_code == 200
    assert stats_res.json()["flagged_questions"] >= 1

    # 5. Delete question and verify it is gone
    del_res = client.delete(f"/api/questions/{q_id}")
    assert del_res.status_code == 204

    after_list = client.get("/api/questions")
    assert after_list.status_code == 200
    assert all(item["id"] != q_id for item in after_list.json()["items"])

    after_patch = client.patch(f"/api/questions/{q_id}", json={"is_flagged": False})
    assert after_patch.status_code == 404


@patch("app.main.generate_interview_questions")
def test_generate_questions_mocked(mock_gen):
    mock_gen.return_value = GenerateResponse(
        questions=[
            GeneratedQuestionItem(
                type="technical",
                question="What is the GIL in Python?",
            ),
            GeneratedQuestionItem(
                type="behavioral",
                question="Tell me about a time you resolved a team conflict.",
            ),
            GeneratedQuestionItem(
                type="technical",
                question="Explain how database indexing improves query speed.",
            ),
            GeneratedQuestionItem(
                type="behavioral",
                question="Describe a situation where you met a tight deadline.",
            ),
        ]
    )
    res = client.post(
        "/api/questions/generate",
        json={"job_title": "Backend Developer", "count": 4},
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["questions"]) == 4
    assert data["questions"][0]["type"] == "technical"

def test_not_found_errors():
    patch_res = client.patch("/api/questions/99999", json={"is_flagged": True})
    assert patch_res.status_code == 404

    del_res = client.delete("/api/questions/99999")
    assert del_res.status_code == 404


def test_generate_validation_error():
    res = client.post(
        "/api/questions/generate",
        json={"job_title": "", "count": 0},
    )
    assert res.status_code == 422


def test_whitespace_validation_errors():
    gen_res = client.post(
        "/api/questions/generate",
        json={"job_title": "   ", "count": 4},
    )
    assert gen_res.status_code == 422

    title_res = client.post(
        "/api/questions",
        json={
            "job_title": "   ",
            "type": "technical",
            "question": "Valid interview question?",
        },
    )
    assert title_res.status_code == 422

    question_res = client.post(
        "/api/questions",
        json={
            "job_title": "Backend Developer",
            "type": "technical",
            "question": "     ",
        },
    )
    assert question_res.status_code == 422


def test_generate_missing_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    res = client.post(
        "/api/questions/generate",
        json={"job_title": "Backend Developer", "count": 4},
    )
    assert res.status_code == 500
    assert res.json() == {"detail": "GEMINI_API_KEY is not configured."}


@patch("app.main.generate_interview_questions")
def test_generate_upstream_error_sanitized(mock_gen):
    mock_gen.side_effect = RuntimeError("sensitive upstream trace")
    res = client.post(
        "/api/questions/generate",
        json={"job_title": "Backend Developer", "count": 4},
    )
    assert res.status_code == 502
    assert res.json() == {"detail": "Gemini API error"}


def test_filters_and_pagination():
    samples = [
        {
            "job_title": "Backend Developer",
            "type": "technical",
            "question": "How do database indexes work?",
            "difficulty": "hard",
            "is_flagged": True,
        },
        {
            "job_title": "Frontend Developer",
            "type": "behavioral",
            "question": "Describe a difficult UI review.",
            "difficulty": "easy",
            "is_flagged": False,
        },
        {
            "job_title": "Backend Engineer",
            "type": "technical",
            "question": "Explain REST idempotency rules.",
            "difficulty": "medium",
            "is_flagged": False,
        },
    ]
    for sample in samples:
        res = client.post("/api/questions", json=sample)
        assert res.status_code == 201

    by_title = client.get("/api/questions", params={"job_title": "backend"})
    assert by_title.status_code == 200
    assert by_title.json()["total"] == 2

    by_type = client.get("/api/questions", params={"type": "technical"})
    assert by_type.status_code == 200
    assert by_type.json()["total"] == 2

    by_diff = client.get("/api/questions", params={"difficulty": "hard"})
    assert by_diff.status_code == 200
    assert by_diff.json()["total"] == 1

    by_flagged = client.get("/api/questions", params={"flagged": "true"})
    assert by_flagged.status_code == 200
    assert by_flagged.json()["total"] == 1

    invalid_type = client.get("/api/questions", params={"type": "invalid"})
    assert invalid_type.status_code == 422

    invalid_diff = client.get("/api/questions", params={"difficulty": "extreme"})
    assert invalid_diff.status_code == 422

    page_1 = client.get("/api/questions", params={"page": 1, "page_size": 2})
    assert page_1.status_code == 200
    assert page_1.json()["total"] == 3
    assert len(page_1.json()["items"]) == 2

    page_2 = client.get("/api/questions", params={"page": 2, "page_size": 2})
    assert page_2.status_code == 200
    assert page_2.json()["total"] == 3
    assert len(page_2.json()["items"]) == 1