# MindBridge

**AI-Assisted Student Well-Being, Support Navigation, and Campus Ecosystem for Higher Education**

> **Disclaimer:** MindBridge is a non-diagnostic academic support-navigation platform. It does **not** diagnose mental-health conditions or replace qualified counsellors or emergency services. If you or someone you know is in immediate danger, contact **112** (India Emergency), **Tele-MANAS** at **14416** / **1-800-891-4416**, or **988** (International Crisis Lifeline).

---

## Overview

MindBridge connects four role-isolated portals with strict privacy boundaries and role-based access control (RBAC):

1. **Student Portal (`/dashboard`, `/chat`, `/checkin`, `/express`, `/analysis`, `/support`, `/vibes`, `/campus-connect`, `/appointments`, `/progress`, `/profile`)**
   - Guided daily/weekly well-being check-ins, private reflections (text & browser voice input), TF-IDF + keyword concern categorization, and explainable support recommendations.
   - **MindBridge AI Chat (`/chat`)**: Conversational student companion powered by Google Gemini (official `google-genai` SDK) with optional OpenAI fallback, persistent per-student conversation history, and server-side crisis safety cards.
   - **Campus Connect & Peer Circles**: Club discovery, smart interest-based event recommendations (strictly isolated from mental-health data), RSVPs, and counsellor-moderated peer circles.
   - **MindBridge Vibes**: Mood-matched multilingual music recommendations and guided mindfulness/focus logging.
   - **Counselling Appointments & Progress**: Slot-aware booking, rescheduling, mood calendar, goals, follow-up reminders, and Support Journey timeline.
2. **Counsellor Portal (`/counsellor/*`)**
   - Case management for consented students, appointment queue & availability calendar, confidential clinical notes (never visible to students or admins), shared support plans, follow-up scheduling, and peer-circle moderation.
3. **Club Coordinator Portal (`/coordinator/*`)**
   - Club profile management & admin approval submission, event CRUD with image uploads, membership approvals, attendance tracking & CSV export, and targeted club/event announcements. Strictly isolated from student well-being and clinical records.
4. **Admin & Super Admin Portal (`/admin/login`, `/institution`)**
   - Aggregated, anonymized institutional analytics with k-anonymity small-group suppression (`MIN_ANALYTICS_GROUP_SIZE`), counsellor/coordinator/club approvals, event moderation, support resource CRUD, platform settings, audit logs, CSV/PDF institutional reports, and Super Admin invitation onboarding.

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 5, Tailwind CSS 3, React Router 6, Lucide React, Recharts |
| **Backend** | Python, FastAPI, Uvicorn, SQLAlchemy, Pydantic, `httpx`, `python-dotenv` |
| **AI Chat** | Google Gemini (`google-genai` SDK, primary), OpenAI (`openai` SDK, optional fallback) |
| **NLP & ML** | `scikit-learn` (TF-IDF concern categorization, Logistic Regression & Random Forest on Student Depression Dataset), `pandas`, `numpy`, `joblib` |
| **Database** | SQLite (local development default) / PostgreSQL (`psycopg` via `DATABASE_URL`) |
| **Testing** | `pytest`, FastAPI `TestClient` |

---

## Project Structure

```text
MindBridge2026/
├── backend/
│   ├── app/
│   │   ├── api/                 # Route modules (auth, student, counsellor, campus, admin, chat, notifications)
│   │   ├── core/config.py       # Environment & settings loader (backend/.env + repo .env)
│   │   ├── models/              # SQLAlchemy models (users, wellbeing, counselling, campus, system)
│   │   ├── notifications/       # Optional SMTP email notification service
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   ├── services/            # AI Chat, audit logging, notifications, recommendations
│   │   ├── auth.py              # Password scrypt hashing, HMAC bearer tokens, RBAC dependencies
│   │   ├── database.py          # Engine setup, session lifecycle, schema initialization
│   │   ├── db_seed.py           # Idempotent demo & default data seeder
│   │   ├── main.py              # FastAPI app, CORS, static uploads, lifespan
│   │   ├── ml_model.py          # Non-diagnostic check-in scoring & ML predictor bridge
│   │   ├── music.py             # Multilingual music recommendation engine
│   │   └── nlp.py               # TF-IDF + keyword concern classifier & crisis detection
│   ├── tests/                   # Pytest suite (auth/RBAC, ML/NLP, AI chat, cross-portal workflows)
│   ├── .env                     # Local backend secrets (gitignored — do not commit)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/          # Portal layouts (App, Counsellor, Coordinator, Admin), NotificationBell, Toast
│   │   ├── context/             # AppContext session, state, and unauthorized event handling
│   │   ├── lib/api.js           # Backend HTTP client & file download helpers
│   │   ├── pages/               # Portal pages, AI Chat, Check-in, Express, Support, Campus Connect, etc.
│   │   └── App.jsx              # Protected route definitions for all 4 portals
│   ├── package.json
│   ├── vercel.json
│   └── vite.config.js
├── ml/
│   ├── evaluation/              # metrics.json & evaluation plots (confusion matrices, ROC/F1 comparison, feature importances)
│   ├── inference/predictor.py   # Trained pipeline loader & non-diagnostic survey estimator
│   ├── preprocessing/           # Dataset cleaning & sklearn ColumnTransformer pipeline
│   ├── saved_models/            # Serialized Logistic Regression, Random Forest, and primary model artifacts
│   └── training/train_models.py # Model training & evaluation script
├── .env.example                 # Environment variable template (no secrets)
├── docker-compose.yml           # PostgreSQL + FastAPI + Vite dev stack
├── render.yaml                  # Render backend deployment blueprint
└── README.md
```

---

## Local Development Setup

### 1. Environment Configuration

Copy `.env.example` to `backend/.env` (note that `.env` is gitignored):

```bash
cp .env.example backend/.env
```

Key environment variables:

| Variable | Purpose | Default / Example |
|---|---|---|
| `DATABASE_URL` | SQLite or PostgreSQL connection URL | `sqlite:///./mindbridge.sqlite3` |
| `MINDBRIDGE_DB_PATH` | Optional SQLite file path override when `DATABASE_URL` is unset | `./mindbridge.sqlite3` |
| `MINDBRIDGE_ADMIN_EMAIL` | Admin login email (optional if using `/admin/login` one-time setup) | `admin@mindbridge.edu` |
| `MINDBRIDGE_ADMIN_PASSWORD` | Admin login password | `ChangeMeAdmin123!` |
| `MINDBRIDGE_TOKEN_SECRET` | HMAC token signing secret (auto-generated in DB if omitted) | — |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `MIN_ANALYTICS_GROUP_SIZE` | Minimum cohort size before showing disaggregated admin analytics (min `3`) | `5` |
| `GEMINI_API_KEY` | **Backend-only** Google Gemini API key for AI Chat | — |
| `GEMINI_MODEL` | Configurable Gemini model | `gemini-2.5-flash` |
| `OPENAI_API_KEY` | Optional **backend-only** OpenAI fallback key for AI Chat | — |
| `OPENAI_MODEL` | Configurable OpenAI fallback model | `gpt-4o-mini` |
| `AI_PROVIDER` | Provider mode: `auto` (Gemini primary -> OpenAI fallback), `gemini`, `openai`, or `openai_compatible` | `auto` |
| `AI_TIMEOUT_SECONDS` | External AI API request timeout in seconds | `25` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS` | Optional SMTP settings for email notifications | Disabled when blank |
| `VITE_API_URL` | Frontend build-time backend base URL (e.g. Render URL in production) | `http://localhost:8000` |

> **Security note:** Never place `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `VITE_*` secrets in frontend code. All AI provider calls are executed exclusively by the FastAPI backend.

### 2. AI Chat Setup (Google Gemini + OpenAI Fallback)

1. Generate a Gemini API key from Google AI Studio.
2. Add `GEMINI_API_KEY=your-key-here` in `backend/.env` (or in your hosting provider's backend environment variables).
3. Optionally add `OPENAI_API_KEY=your-openai-key` as a fallback when `AI_PROVIDER=auto`.
4. Restart the backend server. `GET /api/chat/status` will report `"configured": true` and `"provider": "gemini"`.

### 3. Start Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

- Backend API: `http://localhost:8000`
- Interactive OpenAPI docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

### 4. Start Frontend

```bash
cd frontend
npm install
npm run dev
```

- Frontend dev server: `http://localhost:5173`
- Vite automatically proxies `/api`, `/health`, and `/uploads` to `http://localhost:8000`.

### 5. Docker Compose (PostgreSQL + Backend + Frontend)

```bash
docker compose up --build
```

---

## Seeded Demo Accounts (Local Development)

When the backend initializes an empty database, it seeds sample accounts for testing all four portals:

| Portal | Login Route | Credentials |
|---|---|---|
| **Student** | `/login` | `student@mindbridge.edu` (or USN `1MB23CS042`) / `Student@123` |
| **Counsellor** | `/login?portal=counsellor` | `dr.meera@mindbridge.edu` / `Counsellor@123` (or `arjun.rao@mindbridge.edu` / `Counsellor@123`) |
| **Club Coordinator** | `/login?portal=coordinator` | `coordinator@mindbridge.edu` / `Coordinator@123` |
| **Admin / Super Admin** | `/admin/login` | Configured via `MINDBRIDGE_ADMIN_EMAIL` & `MINDBRIDGE_ADMIN_PASSWORD` (or one-time Super Admin setup if no admin exists) |

---

## ML Pipeline & Evaluation

The experimental research pipeline in `ml/` evaluates **Logistic Regression (Baseline)** and **Random Forest Classifier** on the Student Depression Dataset (`27,901` rows, stratified 80/20 split).

- Pre-trained artifacts live in `ml/saved_models/` and evaluation metrics in `ml/evaluation/metrics.json`.
- To retrain locally (requires placing `Student Depression Dataset.csv` in `ml/dataset/`):
  ```bash
  python ml/training/train_models.py
  ```
- **Strict Separation:** Check-in well-being scoring (`checkin_heuristic`), TF-IDF concern categorization (`nlp_tfidf`), and dataset ML research estimates (`dataset_ml`) are stored and displayed separately, always framed as non-diagnostic support indicators.

---

## Testing & Production Build

### Backend Tests (`pytest`)

```bash
python -m pytest backend/tests -v
```

Covers authentication, 4-portal RBAC and approvals, counsellor/coordinator/admin workflows, slot conflict checks, support plans, privacy suppression, ML/NLP endpoints, and AI Chat lifecycle (including Gemini SDK integration, OpenAI fallback, timeouts, crisis safety cards, and cross-student privacy blocking).

### Frontend Production Build

```bash
npm --prefix frontend run build
```

Outputs the optimized static bundle to `frontend/dist/`.

---

## Deployment (Render + Vercel)

### Backend on Render (`render.yaml`)

1. Connect your repository on [render.com](https://render.com) (Render auto-detects `render.yaml` with `rootDir: backend`).
   - **Build Command:** `python3 -m venv venv && ./venv/bin/pip install -r requirements.txt`
   - **Start Command:** `./venv/bin/uvicorn app.main:app --host 0.0.0.0 --port $PORT`
2. Configure environment variables in Render Dashboard:
   - `DATABASE_URL` (Render PostgreSQL URL, or persistent SQLite disk path via `MINDBRIDGE_DB_PATH`)
   - `MINDBRIDGE_ADMIN_EMAIL` and `MINDBRIDGE_ADMIN_PASSWORD`
   - `MINDBRIDGE_TOKEN_SECRET` (long random secret)
   - `CORS_ORIGINS` (your Vercel frontend URL, e.g. `https://your-app.vercel.app`)
   - `GEMINI_API_KEY` (and optional `OPENAI_API_KEY`)
3. Verify `https://<your-render-url>/health` returns `{"status": "ok"}`.

### Frontend on Vercel (`frontend/vercel.json`)

1. Import the repository on [vercel.com](https://vercel.com) with **Root Directory** set to `frontend`.
2. Add environment variable `VITE_API_URL=https://<your-render-url>`.
3. Deploy — `frontend/vercel.json` handles SPA client-side route rewrites (`/(.*) -> /index.html`).
