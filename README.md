# LLM-Based Interview Prep Platform

An end-to-end, containerized web platform that helps candidates prepare for job interviews by generating tailored **technical** and **behavioral** questions using **Google Gemini**, saving and organizing Q&A sets in **PostgreSQL**, rating difficulty, flagging key questions, and tracking preparation statistics. Verified with GitHub Actions CI on `master_integration`.

---

## Architecture Overview

- **Frontend (React + Vite + Nginx):** Responsive Single Page Application (SPA) with segmented tabs, role presets, optional question count (`4–10` via API), `job_title` search filter, type/difficulty/flagged filtering, flagging, inline practice notes, pagination, stats dashboard, custom SVG select arrows, and mobile-responsive rules (`@media (max-width: 640px)`). Built via multi-stage Docker build and served via Nginx on container port `80` (mapped to host port `3000`) with SPA `try_files` fallback and basic security headers.
- **Backend (FastAPI + SQLAlchemy + Pydantic):** RESTful API with OpenAPI/Swagger docs (`/docs`), dependency-injected DB sessions, restricted CORS (`CORS_ORIGINS`, defaulting to `http://localhost:3000`), sanitized upstream errors, and structured LLM outputs. Runs on port `8000`.
- **Database (PostgreSQL 16):** Persistent storage via a named Docker volume (`postgres_data`) with health checks.
- **AI Integration (Google Gemini):** Config-driven client via `google-genai` (`GEMINI_API_KEY`, `GEMINI_MODEL`, defaulting to `gemini-3.5-flash-lite`) with Structured Outputs (`response_schema`), mocked in unit tests for offline/deterministic runs.
- **CI Pipeline:** GitHub Actions workflow on `master_integration` running `pytest` (with `DATABASE_URL=sqlite:///./test.db` in the runner) and `npm run build`.

---

## Diagrams

Source PlantUML definitions live under `docs/` alongside the rendered images:

### System Architecture

![System Architecture](./docs/architecture.png)

### Database Schema (ERD)

![Database Schema](./docs/db_schema.png)

### API & Data Schema

![API & Data Schema](./docs/data_schema.png)

### Generate & Persist Sequence

![Generate & Persist Sequence](./docs/sequence_generate.png)

---

## Repository & Project Structure

```text
interview-prep-platform/
├── .github/
│   └── workflows/               # CI Pipeline (backend-tests + frontend-build)
├── backend/
│   ├── app/
│   │   ├── __init__.py          # Python package marker
│   │   ├── database.py          # SQLAlchemy engine, session factory, get_db dependency
│   │   ├── main.py              # FastAPI app, CORS, routes, startup metadata
│   │   ├── models.py            # SQLAlchemy ORM models (MVP schema)
│   │   ├── schemas.py           # Pydantic request/response contracts
│   │   └── gemini_service.py    # Gemini client wrapper (cached client, config-driven model)
│   ├── tests/
│   │   └── test_api.py          # pytest suite (CRUD, stats, mock generate, 404, 422)
│   ├── Dockerfile
│   ├── pytest.ini
│   └── requirements.txt
├── docs/
│   ├── architecture.puml
│   ├── architecture.png
│   ├── db_schema.puml
│   ├── db_schema.png
│   ├── data_schema.puml
│   ├── data_schema.png
│   ├── sequence_generate.puml
│   └── sequence_generate.png
├── frontend/
│   ├── src/
│   │   ├── main.jsx             # React entrypoint
│   │   ├── App.jsx              # Tabs, presets, filters, notes/flagging, pagination
│   │   └── App.css              # Slate/charcoal UI, SVG dropdowns, responsive rules
│   ├── Dockerfile
│   ├── index.html
│   ├── nginx.conf               # SPA fallback & security headers
│   ├── package.json
│   └── vite.config.js
├── docker-compose.yml           # db (PostgreSQL), backend, frontend
├── .env.example                 # Environment variable template (no secrets)
├── .gitignore                   # Excludes .env, caches, and build artifacts
└── README.md
```

---

## Getting Started

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (with Docker Compose v2+)
- A free Gemini API key from [Google AI Studio](https://aistudio.google.com/)

### Setup & Run

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Kareem-Mangood/interview-prep-platform.git
   cd interview-prep-platform
   ```
2. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set `GEMINI_API_KEY` (and optionally `GEMINI_MODEL`).
3. **Start the entire stack:**
   ```bash
   docker compose up -d --build
   ```
4. **Access the application:**
   - **Frontend UI:** http://localhost:3000
   - **Backend Swagger Docs:** http://localhost:8000/docs

---

## API Routes & Usage

| Method   | Endpoint                  | Description                                                                                       |
| :------- | :------------------------ | :------------------------------------------------------------------------------------------------ |
| `GET`    | `/health`                 | Health check endpoint                                                                             |
| `POST`   | `/api/questions/generate` | Generate technical & behavioral questions via Gemini                                              |
| `GET`    | `/api/questions`          | List saved questions (supports `job_title`, `type`, `difficulty`, `flagged`, `page`, `page_size`) |
| `POST`   | `/api/questions`          | Save a question to the database                                                                   |
| `PATCH`  | `/api/questions/{id}`     | Update difficulty rating, flag status, or practice answer/notes                                   |
| `DELETE` | `/api/questions/{id}`     | Delete a saved question                                                                           |
| `GET`    | `/api/stats`              | Retrieve aggregated statistics (total, flagged, by type, difficulty, and job title)               |

### Example Request (`POST /api/questions/generate`)

```json
{
  "job_title": "Backend Developer",
  "count": 6
}
```

---

## Data Schema (`questions` Table)

| Column       | Type           | Constraints / Notes                           |
| :----------- | :------------- | :-------------------------------------------- |
| `id`         | `Integer`      | Primary Key, indexed                          |
| `job_title`  | `String(150)`  | Not null, indexed                             |
| `type`       | `String(50)`   | `"technical"` or `"behavioral"`, indexed      |
| `question`   | `Text`         | Not null                                      |
| `answer`     | `Text`         | Nullable (user's saved practice answer/notes) |
| `difficulty` | `String(20)`   | Nullable (`"easy"`, `"medium"`, `"hard"`)     |
| `is_flagged` | `Boolean`      | Default `False`, not null                     |
| `created_at` | `DateTime(tz)` | Server default `now()`                        |

---

## Running Tests & CI Checks

- **Inside Docker Compose (mocked Gemini + in-memory SQLite):**
  ```bash
  docker compose exec backend pytest
  ```
- **Local / CI runner parity:**
  ```bash
  cd backend && DATABASE_URL=sqlite:///./test.db pytest
  cd frontend && npm install --no-audit --no-fund && npm run build
  ```

---

## Limitations & Known Issues

- **Single-User Scope:** No authentication or multi-user accounts in v1.0; all saved Q&A sets share a single workspace.
- **Database Migrations:** Tables are auto-created via SQLAlchemy `Base.metadata.create_all()` for the MVP; **Alembic** is recommended for production schema evolution.
- **LLM Rate Limits & CD:** Free-tier Gemini API keys have RPM quotas, and the CD stage is intentionally left for a future cloud/registry target once deployment secrets and hosting infrastructure are defined.
- **Count Bounds & Persistence:** `count` accepts `4–10` via the API (default `6`); the UI dropdown offers `4, 6, 8, 10`. `POST /api/questions/generate` returns generated questions without persisting them; persistence happens when the user saves a question via `POST /api/questions`.

## Submission Note & Repository Link

- **GitHub Repository:** [https://github.com/Kareem-Mangood/interview-prep-platform](https://github.com/Kareem-Mangood/interview-prep-platform) (active integration branch: `master_integration`)
- **Included `.env` file:** I included a working `.env` with a Gemini API key in this zip archive on purpose so you can run `docker compose up -d --build` right away without setting up your own key. (It is still ignored in Git via `.gitignore`.)