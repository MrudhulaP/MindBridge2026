[1mdiff --git a/README.md b/README.md[m
[1mindex 6c42b4c..9e21228 100644[m
[1m--- a/README.md[m
[1m+++ b/README.md[m
[36m@@ -1,114 +1,129 @@[m
 # MindBridge[m
 [m
[31m-**AI-Powered Mental Health Support Navigation and Early Intervention System for Higher Education Students**[m
[32m+[m[32m**AI-Assisted Student Well-Being, Support Navigation, and Campus Ecosystem for Higher Education**[m
 [m
[31m----[m
[31m-[m
[31m-## 🚀 Deployment (Vercel + Render)[m
[31m-[m
[31m-### Step 1 — Push to GitHub[m
[31m-[m
[31m-Make sure your code is pushed to a GitHub repository (e.g. `github.com/yourname/MindBridge`).[m
[31m-[m
[31m----[m
[31m-[m
[31m-### Step 2 — Deploy the Backend on Render[m
[31m-[m
[31m-1. Go to [render.com](https://render.com) and sign in[m
[31m-2. Click **New → Web Service**[m
[31m-3. Connect your GitHub repo[m
[31m-4. Set these fields:[m
[31m-   - **Root Directory:** `backend`[m
[31m-   - **Runtime:** `Python 3`[m
[31m-   - **Build Command:** `pip install -r requirements.txt`[m
[31m-   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`[m
[31m-5. Click **Create Web Service**[m
[31m-6. Wait for the deploy to finish — note your URL, e.g. `https://mindbridge-api.onrender.com`[m
[31m-[m
[31m-> A `render.yaml` is included at the repo root — Render will detect and use it automatically.[m
[31m-[m
[31m----[m
[31m-[m
[31m-### Step 3 — Deploy the Frontend on Vercel[m
[31m-[m
[31m-1. Go to [vercel.com](https://vercel.com) and sign in[m
[31m-2. Click **Add New → Project**[m
[31m-3. Import your GitHub repo[m
[31m-4. Set **Root Directory** to `frontend`[m
[31m-5. Under **Environment Variables**, add:[m
[31m-   - **Name:** `VITE_API_URL`[m
[31m-   - **Value:** your Render backend URL, e.g. `https://mindbridge-api.onrender.com`[m
[31m-6. Click **Deploy**[m
[31m-[m
[31m-> A `vercel.json` is included in `frontend/` — Vercel will detect and use it automatically.[m
[31m-[m
[31m----[m
[31m-[m
[31m-### Step 4 — Verify[m
[31m-[m
[31m-Once both are deployed:[m
[31m-[m
[31m-- Open your Vercel URL — the full app should load[m
[31m-- Visit `https://mindbridge-api.onrender.com/health` — should return `{"status":"ok"}`[m
[31m-- Visit `https://mindbridge-api.onrender.com/docs` — interactive API docs[m
[31m-[m
[31m----[m
[31m-[m
[31m-> **Note on Render free tier:** The free instance spins down after inactivity. The first request after a sleep may take ~30 seconds. The frontend handles this gracefully with a fallback demo result.[m
[31m-[m
[31m----[m
[31m-[m
[31m-> ⚠️ **Disclaimer:** MindBridge is an academic prototype and provides **support navigation only**. It does **not** diagnose mental-health conditions. If you are in crisis, please contact a professional or crisis helpline immediately.[m
[32m+[m[32m> **Disclaimer:** MindBridge is a non-diagnostic academic support-navigation platform. It does **not** diagnose mental-health conditions or replace qualified counsellors or emergency services. If you or someone you know is in immediate danger, contact **112** (India Emergency), **Tele-MANAS** at **14416** / **1-800-891-4416**, or **988** (International Crisis Lifeline).[m
 [m
 ---[m
 [m
 ## Overview[m
 [m
[31m-MindBridge is a full-stack web application that guides students through a well-being assessment, analyzes their text or voice input using lightweight NLP, and navigates them to appropriate support resources — all with a modern, student-friendly UI.[m
[32m+[m[32mMindBridge connects four role-isolated portals with strict privacy boundaries and role-based access control (RBAC):[m
 [m
[31m-**Core workflow:**[m
[31m-[m
[31m-```[m
[31m-Student → Well-being Assessment → Text / Voice Input → NLP Analysis[m
[31m-       → Concern Categorization → ML Support Level → Support Navigation → Well-being Tracking[m
[31m-```[m
[32m+[m[32m1. **Student Portal (`/dashboard`, `/chat`, `/checkin`, `/express`, `/analysis`, `/support`, `/vibes`, `/campus-connect`, `/appointments`, `/progress`, `/profile`)**[m
[32m+[m[32m   - Guided daily/weekly well-being check-ins, private reflections (text & browser voice input), TF-IDF + keyword concern categorization, and explainable support recommendations.[m
[32m+[m[32m   - **MindBridge AI Chat (`/chat`)**: Conversational student companion powered by Google Gemini (official `google-genai` SDK) with optional OpenAI fallback, persistent per-student conversation history, and server-side crisis safety cards.[m
[32m+[m[32m   - **Campus Connect & Peer Circles**: Club discovery, smart interest-based event recommendations (strictly isolated from mental-health data), RSVPs, and counsellor-moderated peer circles.[m
[32m+[m[32m   - **MindBridge Vibes**: Mood-matched multilingual music recommendations and guided mindfulness/focus logging.[m
[32m+[m[32m   - **Counselling Appointments & Progress**: Slot-aware booking, rescheduling, mood calendar, goals, follow-up reminders, and Support Journey timeline.[m
[32m+[m[32m2. **Counsellor Portal (`/counsellor/*`)**[m
[32m+[m[32m   - Case management for consented students, appointment queue & availability calendar, confidential clinical notes (never visible to students or admins), shared support plans, follow-up scheduling, and peer-circle moderation.[m
[32m+[m[32m3. **Club Coordinator Portal (`/coordinator/*`)**[m
[32m+[m[32m   - Club profile management & admin approval submission, event CRUD with image uploads, membership approvals, attendance tracking & CSV export, and targeted club/event announcements. Strictly isolated from student well-being and clinical records.[m
[32m+[m[32m4. **Admin & Super Admin Portal (`/admin/login`, `/institution`)**[m
[32m+[m[32m   - Aggregated, anonymized institutional analytics with k-anonymity small-group suppression (`MIN_ANALYTICS_GROUP_SIZE`), counsellor/coordinator/club approvals, event moderation, support resource CRUD, platform settings, audit logs, CSV/PDF institutional reports, and Super Admin invitation onboarding.[m
 [m
 ---[m
 [m
 ## Tech Stack[m
 [m
[31m-| Layer     | Technologies                                      |[m
[31m-|-----------|---------------------------------------------------|[m
[31m-| Frontend  | React 18, Vite, Tailwind CSS, Lucide React, Recharts, React Router |[m
[31m-| Backend   | Python, FastAPI, Pydantic, scikit-learn (TF-IDF NLP) |[m
[32m+[m[32m| Layer | Technologies |[m
[32m+[m[32m|---|---|[m
[32m+[m[32m| **Frontend** | React 18, Vite 5, Tailwind CSS 3, React Router 6, Lucide React, Recharts |[m
[32m+[m[32m| **Backend** | Python, FastAPI, Uvicorn, SQLAlchemy, Pydantic, `httpx`, `python-dotenv` |[m
[32m+[m[32m| **AI Chat** | Google Gemini (`google-genai` SDK, primary), OpenAI (`openai` SDK, optional fallback) |[m
[32m+[m[32m| **NLP & ML** | `scikit-learn` (TF-IDF concern categorization, Logistic Regression & Random Forest on Student Depression Dataset), `pandas`, `numpy`, `joblib` |[m
[32m+[m[32m| **Database** | SQLite (local development default) / PostgreSQL (`psycopg` via `DATABASE_URL`) |[m
[32m+[m[32m| **Testing** | `pytest`, FastAPI `TestClient` |[m
 [m
 ---[m
 [m
 ## Project Structure[m
 [m
[31m-```[m
[31m-MindBridge/[m
[31m-├── frontend/          # React + Vite application[m
[31m-│   ├── src/[m
[31m-│   │   ├── pages/     # All page components[m
[31m-│   │   ├── components/# Layout + shared components[m
[31m-│   │   ├── context/   # App state (React context)[m
[31m-│   │   └── lib/       # API client[m
[31m-│   └── package.json[m
[31m-├── backend/           # FastAPI application[m
[32m+[m[32m```text[m
[32m+[m[32mMindBridge2026/[m
[32m+[m[32m├── backend/[m
 │   ├── app/[m
[31m-│   │   ├── main.py    # FastAPI routes[m
[31m-│   │   ├── nlp.py     # TF-IDF concern categorization[m
[31m-│   │   └── ml_model.py# Support level classifier[m
[32m+[m[32m│   │   ├── api/                 # Route modules (auth, student, counsellor, campus, admin, chat, notifications)[m
[32m+[m[32m│   │   ├── core/config.py       # Environment & settings loader (backend/.env + repo .env)[m
[32m+[m[32m│   │   ├── models/              # SQLAlchemy models (users, wellbeing, counselling, campus, system)[m
[32m+[m[32m│   │   ├── notifications/       # Optional SMTP email notification service[m
[32m+[m[32m│   │   ├── schemas/             # Pydantic request/response schemas[m
[32m+[m[32m│   │   ├── services/            # AI Chat, audit logging, notifications, recommendations[m
[32m+[m[32m│   │   ├── auth.py              # Password scrypt hashing, HMAC bearer tokens, RBAC dependencies[m
[32m+[m[32m│   │   ├── database.py          # Engine setup, session lifecycle, schema initialization[m
[32m+[m[32m│   │   ├── db_seed.py           # Idempotent demo & default data seeder[m
[32m+[m[32m│   │   ├── main.py              # FastAPI app, CORS, static uploads, lifespan[m
[32m+[m[32m│   │   ├── ml_model.py          # Non-diagnostic check-in scoring & ML predictor bridge[m
[32m+[m[32m│   │   ├── music.py             # Multilingual music recommendation engine[m
[32m+[m[32m│   │   └── nlp.py               # TF-IDF + keyword concern classifier & crisis detection[m
[32m+[m[32m│   ├── tests/                   # Pytest suite (auth/RBAC, ML/NLP, AI chat, cross-portal workflows)[m
[32m+[m[32m│   ├── .env                     # Local backend secrets (gitignored — do not commit)[m
 │   └── requirements.txt[m
[32m+[m[32m├── frontend/[m
[32m+[m[32m│   ├── src/[m
[32m+[m[32m│   │   ├── components/          # Portal layouts (App, Counsellor, Coordinator, Admin), NotificationBell, Toast[m
[32m+[m[32m│   │   ├── context/             # AppContext session, state, and unauthorized event handling[m
[32m+[m[32m│   │   ├── lib/api.js           # Backend HTTP client & file download helpers[m
[32m+[m[32m│   │   ├── pages/               # Portal pages, AI Chat, Check-in, Express, Support, Campus Connect, etc.[m
[32m+[m[32m│   │   └── App.jsx              # Protected route definitions for all 4 portals[m
[32m+[m[32m│   ├── package.json[m
[32m+[m[32m│   ├── vercel.json[m
[32m+[m[32m│   └── vite.config.js[m
[32m+[m[32m├── ml/[m
[32m+[m[32m│   ├── evaluation/              # metrics.json & evaluation plots (confusion matrices, ROC/F1 comparison, feature importances)[m
[32m+[m[32m│   ├── inference/predictor.py   # Trained pipeline loader & non-diagnostic survey estimator[m
[32m+[m[32m│   ├── preprocessing/           # Dataset cleaning & sklearn ColumnTransformer pipeline[m
[32m+[m[32m│   ├── saved_models/            # Serialized Logistic Regression, Random Forest, and primary model artifacts[m
[32m+[m[32m│   └── training/train_models.py # Model training & evaluation script[m
[32m+[m[32m├── .env.example                 # Environment variable template (no secrets)[m
[32m+[m[32m├── docker-compose.yml           # PostgreSQL + FastAPI + Vite dev stack[m
[32m+[m[32m├── render.yaml                  # Render backend deployment blueprint[m
 └── README.md[m
 ```[m
 [m
 ---[m
 [m
[31m-## Quick Start[m
[32m+[m[32m## Local Development Setup[m
[32m+[m
[32m+[m[32m### 1. Environment Configuration[m
[32m+[m
[32m+[m[32mCopy `.env.example` to `backend/.env` (note that `.env` is gitignored):[m
[32m+[m
[32m+[m[32m```bash[m
[32m+[m[32mcp .env.example backend/.env[m
[32m+[m[32m```[m
 [m
[31m-### Backend[m
[32m+[m[32mKey environment variables:[m
[32m+[m
[32m+[m[32m| Variable | Purpose | Default / Example |[m
[32m+[m[32m|---|---|---|[m
[32m+[m[32m| `DATABASE_URL` | SQLite or PostgreSQL connection URL | `sqlite:///./mindbridge.sqlite3` |[m
[32m+[m[32m| `MINDBRIDGE_DB_PATH` | Optional SQLite file path override when `DATABASE_URL` is unset | `./mindbridge.sqlite3` |[m
[32m+[m[32m| `MINDBRIDGE_ADMIN_EMAIL` | Admin login email (optional if using `/admin/login` one-time setup) | `admin@mindbridge.edu` |[m
[32m+[m[32m| `MINDBRIDGE_ADMIN_PASSWORD` | Admin login password | `ChangeMeAdmin123!` |[m
[32m+[m[32m| `MINDBRIDGE_TOKEN_SECRET` | HMAC token signing secret (auto-generated in DB if omitted) | — |[m
[32m+[m[32m| `CORS_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:5173,http://127.0.0.1:5173` |[m
[32m+[m[32m| `MIN_ANALYTICS_GROUP_SIZE` | Minimum cohort size before showing disaggregated admin analytics (min `3`) | `5` |[m
[32m+[m[32m| `GEMINI_API_KEY` | **Backend-only** Google Gemini API key for AI Chat | — |[m
[32m+[m[32m| `GEMINI_MODEL` | Configurable Gemini model | `gemini-2.5-flash` |[m
[32m+[m[32m| `OPENAI_API_KEY` | Optional **backend-only** OpenAI fallback key for AI Chat | — |[m
[32m+[m[32m| `OPENAI_MODEL` | Configurable OpenAI fallback model | `gpt-4o-mini` |[m
[32m+[m[32m| `AI_PROVIDER` | Provider mode: `auto` (Gemini primary -> OpenAI fallback), `gemini`, `openai`, or `openai_compatible` | `auto` |[m
[32m+[m[32m| `AI_TIMEOUT_SECONDS` | External AI API request timeout in seconds | `25` |[m
[32m+[m[32m| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS` | Optional SMTP settings for email notifications | Disabled when blank |[m
[32m+[m[32m| `VITE_API_URL` | Frontend build-time backend base URL (e.g. Render URL in production) | `http://localhost:8000` |[m
[32m+[m
[32m+[m[32m> **Security note:** Never place `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `VITE_*` secrets in frontend code. All AI provider calls are executed exclusively by the FastAPI backend.[m
[32m+[m
[32m+[m[32m### 2. AI Chat Setup (Google Gemini + OpenAI Fallback)[m
[32m+[m
[32m+[m[32m1. Generate a Gemini API key from Google AI Studio.[m
[32m+[m[32m2. Add `GEMINI_API_KEY=your-key-here` in `backend/.env` (or in your hosting provider's backend environment variables).[m
[32m+[m[32m3. Optionally add `OPENAI_API_KEY=your-openai-key` as a fallback when `AI_PROVIDER=auto`.[m
[32m+[m[32m4. Restart the backend server. `GET /api/chat/status` will report `"configured": true` and `"provider": "gemini"`.[m
[32m+[m
[32m+[m[32m### 3. Start Backend[m
 [m
 ```bash[m
 cd backend[m
[36m@@ -116,13 +131,11 @@[m [mpip install -r requirements.txt[m
 uvicorn app.main:app --reload[m
 ```[m
 [m
[31m-Backend runs at: **http://localhost:8000**[m
[31m-[m
[31m-API docs available at: **http://localhost:8000/docs**[m
[32m+[m[32m- Backend API: `http://localhost:8000`[m
[32m+[m[32m- Interactive OpenAPI docs: `http://localhost:8000/docs`[m
[32m+[m[32m- Health check: `http://localhost:8000/health`[m
 [m
[31m-For local development, the backend loads `backend/.env` if present. Set `MINDBRIDGE_ADMIN_EMAIL` and `MINDBRIDGE_ADMIN_PASSWORD` there to configure the admin login; operating-system environment variables take precedence. In deployments, configure these variables in the hosting service (for example, Render's environment settings) rather than committing a `.env` file. Student accounts and appointment requests are stored in SQLite; set `MINDBRIDGE_DB_PATH` to a persistent disk path in deployments where data must survive service replacement (the default Render filesystem is ephemeral).[m
[31m-[m
[31m-### Frontend[m
[32m+[m[32m### 4. Start Frontend[m
 [m
 ```bash[m
 cd frontend[m
[36m@@ -130,108 +143,80 @@[m [mnpm install[m
 npm run dev[m
 ```[m
 [m
[31m-Frontend runs at: **http://localhost:5173**[m
[32m+[m[32m- Frontend dev server: `http://localhost:5173`[m
[32m+[m[32m- Vite automatically proxies `/api`, `/health`, and `/uploads` to `http://localhost:8000`.[m
 [m
[31m-> The frontend proxies `/api` and `/health` to the backend automatically via Vite config.[m
[32m+[m[32m### 5. Docker Compose (PostgreSQL + Backend + Frontend)[m
[32m+[m
[32m+[m[32m```bash[m
[32m+[m[32mdocker compose up --build[m
[32m+[m[32m```[m
 [m
 ---[m
 [m
[31m-## API Endpoints[m
[31m-[m
[31m-| Method | Path           | Description                        |[m
[31m-|--------|----------------|------------------------------------|[m
[31m-| GET    | `/health`      | Health check                       |[m
[31m-| POST   | `/api/checkin` | Submit well-being assessment       |[m
[31m-| POST   | `/api/analyze` | Analyze text + assessment          |[m
[31m-| GET    | `/api/trends`  | Aggregated anonymized trend data   |[m
[31m-| POST   | `/api/auth/student/signup` | Create a student account |[m
[31m-| POST   | `/api/auth/student/login` | Student sign in |[m
[31m-| POST   | `/api/auth/admin/login` | Separate administrator sign in |[m
[31m-| POST   | `/api/appointments` | Submit a private counselling appointment request |[m
[31m-| GET    | `/api/appointments` | Student's own requests or admin request queue |[m
[31m-[m
[31m-### Example: Analyze[m
[31m-[m
[31m-**Request:**[m
[31m-```json[m
[31m-POST /api/analyze[m
[31m-{[m
[31m-  "text": "I've been really stressed about my exams and I'm finding it difficult to concentrate.",[m
[31m-  "assessment": { "mood": 2, "overwhelm": 5, "concentration": 2, "connection": 3, "overall": 2 }[m
[31m-}[m
[31m-```[m
[32m+[m[32m## Seeded Demo Accounts (Local Development)[m
 [m
[31m-**Response:**[m
[31m-```json[m
[31m-{[m
[31m-  "concern": "Examination Stress",[m
[31m-  "observed_areas": ["Examination pressure", "Difficulty concentrating"],[m
[31m-  "support_level": "High",[m
[31m-  "well_being_score": 2.4,[m
[31m-  "description": "Your responses suggest you may be experiencing significant challenges...",[m
[31m-  "recommendations": ["Self-help resources", "Academic mentoring", "Peer support groups", "Institutional counseling"],[m
[31m-  "disclaimer": "Your responses suggest areas that may benefit from support. MindBridge does not diagnose mental-health conditions."[m
[31m-}[m
[31m-```[m
[32m+[m[32mWhen the backend initializes an empty database, it seeds sample accounts for testing all four portals:[m
[32m+[m
[32m+[m[32m| Portal | Login Route | Credentials |[m
[32m+[m[32m|---|---|---|[m
[32m+[m[32m| **Student** | `/login` | `student@mindbridge.edu` (or USN `1MB23CS042`) / `Student@123` |[m
[32m+[m[32m| **Counsellor** | `/login?portal=counsellor` | `dr.meera@mindbridge.edu` / `Counsellor@123` (or `arjun.rao@mindbridge.edu` / `Counsellor@123`) |[m
[32m+[m[32m| **Club Coordinator** | `/login?portal=coordinator` | `coordinator@mindbridge.edu` / `Coordinator@123` |[m
[32m+[m[32m| **Admin / Super Admin** | `/admin/login` | Configured via `MINDBRIDGE_ADMIN_EMAIL` & `MINDBRIDGE_ADMIN_PASSWORD` (or one-time Super Admin setup if no admin exists) |[m
 [m
 ---[m
 [m
[31m-## Features[m
[32m+[m[32m## ML Pipeline & Evaluation[m
 [m
[31m-- **Well-being Check-in** — Multi-step assessment with interactive emoji-scale cards[m
[31m-- **Text Input** — Free-text concern entry with character counter[m
[31m-- **Voice Input** — Browser Web Speech API integration with graceful fallback[m
[31m-- **AI Analysis** — TF-IDF + cosine similarity concern categorization + ML support level[m
[31m-- **Support Navigation** — 4 support categories: Self-Help, Peer, Academic, Professional[m
[31m-- **Well-being Tracking** — Recharts line charts showing trends over time[m
[31m-- **Institutional Dashboard** — Anonymized, aggregated insights with pie + line charts[m
[31m-- **Responsive Design** — Desktop and mobile layouts with sidebar navigation[m
[32m+[m[32mThe experimental research pipeline in `ml/` evaluates **Logistic Regression (Baseline)** and **Random Forest Classifier** on the Student Depression Dataset (`27,901` rows, stratified 80/20 split).[m
[32m+[m
[32m+[m[32m- Pre-trained artifacts live in `ml/saved_models/` and evaluation metrics in `ml/evaluation/metrics.json`.[m
[32m+[m[32m- To retrain locally (requires placing `Student Depression Dataset.csv` in `ml/dataset/`):[m
[32m+[m[32m  ```bash[m
[32m+[m[32m  python ml/training/train_models.py[m
[32m+[m[32m  ```[m
[32m+[m[32m- **Strict Separation:** Check-in well-being scoring (`checkin_heuristic`), TF-IDF concern categorization (`nlp_tfidf`), and dataset ML research estimates (`dataset_ml`) are stored and displayed separately, always framed as non-diagnostic support indicators.[m
 [m
 ---[m
 [m
[31m-## Pages[m
[31m-[m
[31m-| Route          | Page                     |[m
[31m-|----------------|--------------------------|[m
[31m-| `/`            | Landing Page             |[m
[31m-| `/dashboard`   | Student Dashboard        |[m
[31m-| `/checkin`     | Well-being Check-in      |[m
[31m-| `/express`     | Text + Voice Input       |[m
[31m-| `/analysis`    | AI Analysis Results      |[m
[31m-| `/support`     | Support Navigation       |[m
[31m-| `/progress`    | Well-being Tracking      |[m
[31m-| `/appointments` | Counselling Appointment Request |[m
[31m-| `/login`       | Student sign up / sign in |[m
[31m-| `/admin/login` | Separate administrator sign in |[m
[31m-| `/institution` | Admin insights and appointment queue |[m
[32m+[m[32m## Testing & Production Build[m
 [m
[31m----[m
[32m+[m[32m### Backend Tests (`pytest`)[m
 [m
[31m-## Important Notes[m
[32m+[m[32m```bash[m
[32m+[m[32mpython -m pytest backend/tests -v[m
[32m+[m[32m```[m
 [m
[31m-- MindBridge **never** claims a student "has" a mental illness[m
[31m-- All outputs use language like *"Your responses suggest..."* and *"Possible concern identified..."*[m
[31m-- The NLP model uses TF-IDF cosine similarity — it is a prototype, not a clinical system[m
[31m-- The ML support-level model uses weighted scoring — transparent and explainable[m
[31m-- Student and administrator API access uses expiring bearer tokens; student passwords are stored as salted scrypt hashes[m
[31m-- The admin login requires server-side `MINDBRIDGE_ADMIN_EMAIL` and `MINDBRIDGE_ADMIN_PASSWORD` configuration[m
[31m-- Appointment requests are stored in the application database and shown to the authorized admin; no email delivery is configured[m
[31m-- Authentication, check-ins, and appointment requests require a running backend; institutional trend charts retain demo data until refreshed[m
[32m+[m[32mCovers authentication, 4-portal RBAC and approvals, counsellor/coordinator/admin workflows, slot conflict checks, support plans, privacy suppression, ML/NLP endpoints, and AI Chat lifecycle (including Gemini SDK integration, OpenAI fallback, timeouts, crisis safety cards, and cross-student privacy blocking).[m
 [m
[31m----[m
[32m+[m[32m### Frontend Production Build[m
 [m
[31m-## Demo Flow[m
[32m+[m[32m```bash[m
[32m+[m[32mnpm --prefix frontend run build[m
[32m+[m[32m```[m
 [m
[31m-1. Configure the admin credentials and start the backend, then open **http://localhost:5173**[m
[31m-2. Create a student account or sign in, then click **Start Check-in** → complete the 5-question assessment[m
[31m-3. On the Express page, type or speak:[m
[31m-   > *"I've been really stressed about my exams and I'm finding it difficult to concentrate."*[m
[31m-4. Click **Analyze My Response**[m
[31m-5. View the concern analysis results (requires backend running)[m
[31m-6. Click **View Support Options** → explore support resources[m
[31m-7. Check **My Progress** for well-being trends[m
[31m-8. Use **/appointments** to send an appointment request; sign in at **/admin/login** to review requests in the admin dashboard[m
[32m+[m[32mOutputs the optimized static bundle to `frontend/dist/`.[m
 [m
 ---[m
 [m
[31m-*Academic Prototype — MindBridge, 2024*[m
[32m+[m[32m## Deployment (Render + Vercel)[m
[32m+[m
[32m+[m[32m### Backend on Render (`render.yaml`)[m
[32m+[m
[32m+[m[32m1. Connect your repository on [render.com](https://render.com) (Render auto-detects `render.yaml` with `rootDir: backend`).[m
[32m+[m[32m   - **Build Command:** `python3 -m venv venv && ./venv/bin/pip install -r requirements.txt`[m
[32m+[m[32m   - **Start Command:** `./venv/bin/uvicorn app.main:app --host 0.0.0.0 --port $PORT`[m
[32m+[m[32m2. Configure environment variables in Render Dashboard:[m
[32m+[m[32m   - `DATABASE_URL` (Render PostgreSQL URL, or persistent SQLite disk path via `MINDBRIDGE_DB_PATH`)[m
[32m+[m[32m   - `MINDBRIDGE_ADMIN_EMAIL` and `MINDBRIDGE_ADMIN_PASSWORD`[m
[32m+[m[32m   - `MINDBRIDGE_TOKEN_SECRET` (long random secret)[m
[32m+[m[32m   - `CORS_ORIGINS` (your Vercel frontend URL, e.g. `https://your-app.vercel.app`)[m
[32m+[m[32m   - `GEMINI_API_KEY` (and optional `OPENAI_API_KEY`)[m
[32m+[m[32m3. Verify `https://<your-render-url>/health` returns `{"status": "ok"}`.[m
[32m+[m
[32m+[m[32m### Frontend on Vercel (`frontend/vercel.json`)[m
[32m+[m
[32m+[m[32m1. Import the repository on [vercel.com](https://vercel.com) with **Root Directory** set to `frontend`.[m
[32m+[m[32m2. Add environment variable `VITE_API_URL=https://<your-render-url>`.[m
[32m+[m[32m3. Deploy — `frontend/vercel.json` handles SPA client-side route rewrites (`/(.*) -> /index.html`).[m
