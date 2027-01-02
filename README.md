MindBridge
AI-Assisted Student Well-Being, Support Navigation & Campus Ecosystem
Bridging the gap between recognizing a student's concern and finding the right support.

Live Application: https://mind-bridge2026.vercel.app
Project Overview
MindBridge is an AI-assisted student well-being and support-navigation platform designed for students in higher-education institutions. It provides a structured digital space where students can reflect on their well-being, explore relevant support options, and connect with campus resources.

The platform brings together students, counsellors, club coordinators, and institutional administrators in one connected ecosystem with role-based access control. It combines guided check-ins, private reflections, Natural Language Processing (NLP), machine-learning experimentation, AI-assisted conversations, counselling workflows, and campus engagement features.

MindBridge aims to make it easier for students to move from recognizing a concern to finding an appropriate source of support.
Important Disclaimer: MindBridge is a non-diagnostic academic support-navigation platform. It does not diagnose mental-health conditions, provide clinical treatment, or replace qualified counsellors, healthcare professionals, or emergency services. Its indicators and recommendations are intended for awareness and support navigation only. If someone is in immediate danger in India, contact 112 or Tele-MANAS at 14416 / 1-800-891-4416.

Project Objectives
- Provide students with an accessible space for well-being check-ins and personal reflections.
- Help students explore suitable support pathways based on the concerns they choose to share.
- Connect students with counselling, peer support, academic guidance, and campus activities.
- Support counsellors with consent-based case and appointment workflows.
- Enable campus clubs to coordinate events and student engagement.
- Provide institutions with aggregated insights while applying privacy safeguards.
Key Features
1. Student Portal
A dedicated space for student well-being, support discovery, and campus participation.
- Well-Being Check-ins: Guided daily and weekly check-ins to record how a student is feeling.
- Private Reflections: Text-based reflections and browser-supported voice input.
- Concern Categorization: Lightweight NLP using TF-IDF similarity, keyword matching, and rule-based fallbacks to categorize broad concern areas.
- Support Recommendations: Explainable suggestions that guide students towards relevant support options.
- MindBridge AI Chat: Conversational support powered by Google Gemini, with optional OpenAI fallback, persistent per-student conversation history, and server-side safety responses.
- Campus Connect: Club discovery, event recommendations, memberships, and event participation.
- Peer Circles: Counsellor-moderated peer-support spaces.
- MindBridge Vibes: Mood-matched multilingual music recommendations and mindfulness/focus activity logging.
- Counselling Appointments: Appointment booking, rescheduling, and availability-aware slot selection.
- Progress & Support Journey: Mood calendar, personal goals, follow-up reminders, and a timeline of support-related activities.
- Profile Management: Student account and profile information.
2. Counsellor Portal
A dedicated workspace for managing consent-based student support workflows.
- Case Management: Manage cases for students who have provided the required consent.
- Appointment Management: View appointment requests and manage availability.
- Confidential Notes: Maintain private counsellor notes with restricted access.
- Support Plans: Create and share appropriate support plans.
- Follow-ups: Schedule follow-up activities and reminders.
- Peer Circle Moderation: Moderate student peer-support circles.
Confidential counsellor notes are restricted to authorized counsellor access and are not exposed in student or administrator views.
3. Club Coordinator Portal
A campus engagement workspace for club and event coordination.
- Club Management: Create and manage club profiles and submit them for administrative approval.
- Event Management: Create, update, and manage events, including image uploads.
- Membership Management: Review and process membership requests.
- Attendance Tracking: Track event attendance and export attendance records as CSV.
- Announcements: Publish targeted club and event announcements.
Club coordination workflows are kept separate from confidential student well-being and counselling records.
4. Admin & Super Admin Portal
Institution-level administration and platform oversight.
- Institutional Analytics: View aggregated institutional analytics.
- Privacy Suppression: Apply small-group suppression through a configurable minimum analytics group size.
- Approval Management: Review counsellor, coordinator, and club approval requests.
- Event Moderation: Review and moderate campus events.
- Resource Management: Manage support resources and platform settings.
- Audit Logs: Review platform activity logs.
- Institutional Reports: Generate CSV and PDF reports.
- Super Admin Onboarding: Support invitation and onboarding workflows.
AI, NLP & Machine Learning
MindBridge uses different AI, NLP, and machine-learning components for different purposes. Their outputs are kept separate and are not presented as a clinical diagnosis.
AI-Assisted Chat
The chat service integrates Google Gemini through the official google-genai SDK. An optional OpenAI integration can be configured as a fallback. AI provider credentials and requests are handled by the backend rather than exposed in frontend code.
NLP-Based Concern Categorization
The backend NLP component uses:
- TF-IDF similarity to compare text with concern categories.
- Keyword matching to identify relevant terms.
- Rule-based fallback logic when needed.
- Crisis-language keyword checks for safety-oriented response handling.
This component categorizes broad themes in student-submitted text to help guide support navigation.
Dataset-Based Machine Learning
The research pipeline uses the Student Depression Dataset to compare:
- Logistic Regression as a baseline model.
- Random Forest Classifier as a second model.
The documented experiment uses a stratified 80/20 train-test split on a dataset containing 27,901 rows.

Model artifacts are stored in ml/saved_models/, while evaluation metrics and visualizations are stored in ml/evaluation/. Evaluation outputs include confusion matrices, ROC/F1 comparisons, and feature-importance visualizations.
Separation of Model Outputs
MindBridge keeps the following components distinct:
1. Check-in Heuristic: Rule-based indicators derived from check-in responses.
2. NLP Categorization: Text categorization using TF-IDF and keywords.
3. Dataset ML Estimate: Experimental model output based on the Student Depression Dataset.
These components are intended for awareness and support navigation only. They must not be interpreted as medical or psychological diagnoses.
Technology Stack
Layer	Technologies
Frontend	React 18, Vite 5, Tailwind CSS 3, React Router 6
UI & Visualization	Lucide React, Recharts
Backend	Python, FastAPI, Uvicorn
API & Validation	Pydantic, HTTPX
Database & ORM	SQLAlchemy, SQLite, PostgreSQL
AI Chat	Google Gemini (google-genai), optional OpenAI (openai)
NLP & Machine Learning	scikit-learn, TF-IDF, Logistic Regression, Random Forest
Data Processing	pandas, NumPy, joblib
Testing	pytest, FastAPI TestClient
Deployment	Vercel frontend, Render backend deployment configuration
Local Infrastructure	Docker Compose
System Architecture
MindBridge follows a frontend-backend architecture. The frontend provides role-specific user interfaces, while the FastAPI backend manages authentication, permissions, application workflows, data access, and server-side AI integrations.
                 Student / Counsellor / Coordinator / Admin
                                  |
                                  v
                       React + Vite Frontend
                                  |
                           HTTP API Requests
                                  |
                                  v
                           FastAPI Backend
                                  |
             +--------------------+--------------------+
             |                    |                    |
             v                    v                    v
       Authentication        Application APIs      AI / NLP / ML
          and RBAC           and Workflows           Services
             |                    |                    |
             +--------------------+--------------------+
                                  |
                                  v
                         SQLAlchemy Data Layer
                                  |
                                  v
                         SQLite / PostgreSQL
Privacy, Security & Responsible Design
MindBridge is designed around role separation and responsible handling of student information.
- Role-Based Access Control (RBAC): Student, counsellor, coordinator, and administrator routes and permissions are separated.
- Consent-Aware Workflows: Counsellor case access is intended for students who have provided the required consent.
- Confidential Counsellor Notes: Notes are restricted from student and administrator views.
- Analytics Privacy: Small groups are suppressed to reduce the risk of identifying individuals through aggregated reports.
- Campus Data Separation: Club and event workflows do not use confidential mental-health or counselling records.
- Authentication Safeguards: Password hashing, signed bearer tokens, and protected API dependencies are implemented in the backend.
- Backend-Only AI Credentials: Gemini and OpenAI API keys are configured on the backend and must never be exposed in frontend code.
- Non-Diagnostic Positioning: Check-in indicators, NLP categories, ML estimates, and AI responses are not clinical diagnoses.
Project Structure
MindBridge2026/
├── backend/
│   ├── app/
│   │   ├── api/                 # Auth, student, counsellor, campus, admin and chat APIs
│   │   ├── core/                # Application configuration
│   │   ├── models/              # SQLAlchemy database models
│   │   ├── notifications/       # Optional SMTP email notifications
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   ├── services/            # AI chat, audit, notification and recommendation services
│   │   ├── auth.py              # Password hashing, tokens and RBAC dependencies
│   │   ├── database.py          # Database engine and session management
│   │   ├── db_seed.py           # Demo and default data seeding
│   │   ├── main.py              # FastAPI application entry point
│   │   ├── ml_model.py          # Non-diagnostic check-in scoring and ML bridge
│   │   ├── music.py             # Multilingual music recommendation engine
│   │   └── nlp.py               # TF-IDF, keyword categorization and crisis checks
│   ├── tests/                   # Backend test suite
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/          # Shared components and portal layouts
│   │   ├── context/             # Application session and state context
│   │   ├── lib/                 # API client and download helpers
│   │   ├── pages/               # Student, counsellor, coordinator and admin pages
│   │   └── App.jsx              # Frontend route definitions
│   ├── package.json
│   ├── vercel.json
│   └── vite.config.js
│
├── ml/
│   ├── dataset/                 # Dataset location
│   ├── evaluation/              # Metrics and evaluation plots
│   ├── inference/               # Model inference utilities
│   ├── preprocessing/           # Data cleaning and preprocessing pipeline
│   ├── saved_models/            # Serialized trained model artifacts
│   └── training/                # Model training and evaluation scripts
│
├── .env.example                 # Environment variable template
├── docker-compose.yml           # Local PostgreSQL, backend and frontend stack
├── render.yaml                  # Render backend deployment blueprint
└── README.md
Getting Started
The application is already deployed. The following instructions are for developers who want to run the source code locally.
Prerequisites
- Python and pip
- Node.js and npm
- Git
- Docker Desktop (optional, for Docker Compose)
- Gemini or OpenAI API credentials (if enabling the external AI chat integration)
1. Clone the Repository
git clone <YOUR_REPOSITORY_URL>
cd MindBridge2026
Replace <YOUR_REPOSITORY_URL> with the URL of your Git repository.
2. Configure Environment Variables
Copy the example environment file:
cp .env.example backend/.env
On Windows PowerShell:
Copy-Item .env.example backend/.env
Configure the required values in backend/.env.
Variable	Purpose
DATABASE_URL	SQLite or PostgreSQL connection URL
MINDBRIDGE_DB_PATH	Optional SQLite database path override
MINDBRIDGE_ADMIN_EMAIL	Administrator login email
MINDBRIDGE_ADMIN_PASSWORD	Administrator password
MINDBRIDGE_TOKEN_SECRET	Secret used for token signing
CORS_ORIGINS	Comma-separated allowed frontend origins
MIN_ANALYTICS_GROUP_SIZE	Minimum group size for disaggregated analytics
GEMINI_API_KEY	Backend Google Gemini API key
GEMINI_MODEL	Gemini model identifier
OPENAI_API_KEY	Optional backend OpenAI fallback key
OPENAI_MODEL	OpenAI fallback model identifier
AI_PROVIDER	AI provider selection: auto, gemini, openai, or openai_compatible
AI_TIMEOUT_SECONDS	External AI request timeout
SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD	Optional email notification settings
SMTP_FROM_EMAIL, SMTP_USE_TLS	Optional email sender and TLS settings
VITE_API_URL	Backend base URL used by the frontend build
Security Note: Never commit real .env files or expose API keys in frontend code. Keep Gemini and OpenAI credentials in backend environment variables only. Use strong, unique secrets in production.

3. Configure AI Chat (Optional)
1. Create an API key through Google AI Studio.
2. Add the key to backend/.env:
   GEMINI_API_KEY=your-gemini-api-key
3. Optionally configure OpenAI as a fallback:
   OPENAI_API_KEY=your-openai-api-key
   AI_PROVIDER=auto
4. Restart the backend.
The chat status endpoint is available at:
http://localhost:8000/api/chat/status
4. Start the Backend
From the repository root:
cd backend
python -m venv venv
Activate the virtual environment.

Windows PowerShell:
.\venv\Scripts\Activate.ps1
macOS / Linux:
source venv/bin/activate
Install dependencies and start the API:
pip install -r requirements.txt
uvicorn app.main:app --reload
Backend local URLs:
- API: http://localhost:8000
- Interactive API Documentation: http://localhost:8000/docs
- Health Check: http://localhost:8000/health
5. Start the Frontend
Open a second terminal from the repository root:
cd frontend
npm install
npm run dev
Open the frontend at:
http://localhost:5173
The Vite development configuration proxies /api, /health, and /uploads requests to the local backend at http://localhost:8000.
6. Run with Docker Compose (Optional)
From the repository root:
docker compose up --build
This starts the services defined in docker-compose.yml.
Demo Accounts
When an empty database is initialized, the backend seeds sample accounts for local testing.
Portal	Login Route	Demo Credentials
Student	/login	student@mindbridge.edu or USN 1MB23CS042 / Student@123
Counsellor	/login?portal=counsellor	dr.meera@mindbridge.edu / Counsellor@123
Club Coordinator	/login?portal=coordinator	coordinator@mindbridge.edu / Coordinator@123
Admin / Super Admin	/admin/login	Configured through admin environment variables or the one-time setup flow
Security Warning: These are development/demo credentials only. Do not use them for a public production deployment. Change or disable seeded credentials and configure secure administrator credentials before exposing an instance to real users.

Model Training
The dataset-based ML pipeline can be retrained locally.
1. Place the dataset file at ml/dataset/Student Depression Dataset.csv.
2. From the repository root, run:
python ml/training/train_models.py
Trained model artifacts are stored in ml/saved_models/, and evaluation outputs are stored in ml/evaluation/.
Testing & Production Build
Run Backend Tests
From the repository root, with backend dependencies installed:
python -m pytest backend/tests -v
The test suite covers areas including:
- Authentication and role-based access control.
- Portal permissions and approval workflows.
- Counsellor and coordinator workflows.
- Appointment slot conflict checks.
- Support plans and follow-up workflows.
- Privacy suppression in institutional analytics.
- ML and NLP endpoints.
- AI chat lifecycle, provider integration, fallback handling, and safety responses.
Build the Frontend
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
   - `DATABASE_URL` (Render PostgreSQL URL; required for student accounts and other data to survive service restarts and deployments)
   - `MINDBRIDGE_ADMIN_EMAIL` and `MINDBRIDGE_ADMIN_PASSWORD`
   - `MINDBRIDGE_TOKEN_SECRET` (long random secret)
   - `CORS_ORIGINS` (your Vercel frontend URL, e.g. `https://your-app.vercel.app`)
   - `GEMINI_API_KEY` (and optional `OPENAI_API_KEY`)
   Do not rely on the default SQLite database for a hosted Render service; its filesystem is not persistent across deployments.
3. Verify `https://<your-render-url>/health` returns `{"status": "ok"}`.

### Frontend on Vercel (`frontend/vercel.json`)

1. Import the repository on [vercel.com](https://vercel.com) with **Root Directory** set to `frontend`.
2. Add environment variable `VITE_API_URL=https://<your-render-url>`.
3. Deploy — `frontend/vercel.json` handles SPA client-side route rewrites (`/(.*) -> /index.html`).
