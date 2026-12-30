MindBridge
AI-Assisted Student Well-Being, Support Navigation & Campus Ecosystem
MindBridge is a web-based platform designed to help higher-education students navigate well-being support and campus resources through one connected, role-based ecosystem.

It brings together student self-reflection tools, AI-assisted conversations, support recommendations, counselling workflows, peer engagement, and institutional administration. The goal is to make it easier for students to move from recognizing a concern to finding an appropriate source of support.

Live application: https://mind-bridge2026.vercel.app
Project at a Glance
	
Project	MindBridge
Domain	Student Well-Being, AI-assisted Support Navigation, Campus Engagement
Application	Web platform
Frontend	React, Vite, Tailwind CSS
Backend	Python, FastAPI
Database	SQLite / PostgreSQL
AI and ML	Google Gemini, optional OpenAI, scikit-learn, TF-IDF
Deployment	Vercel frontend; Render backend deployment configuration
Why MindBridge?
Students may experience academic pressure, exam stress, loneliness, adjustment difficulties, or other challenges, but finding the right support can be difficult. Support information and campus services may also be spread across different channels.

MindBridge addresses this gap by providing a centralized platform where students can:
- Reflect on their well-being through guided check-ins and private reflections.
- Explore support suggestions based on the concerns they choose to share.
- Access an AI-assisted conversational experience.
- Discover campus clubs, events, and peer-support opportunities.
- Connect with counselling and other institutional support pathways.
MindBridge is designed as a support-navigation and awareness tool, not a clinical assessment system.
Core Modules
1. Student Portal
A personal space for student well-being, support discovery, and campus participation.
- Well-being check-ins: Guided daily and weekly check-ins.
- Private reflections: Text reflections and browser-supported voice input.
- Concern analysis: Lightweight NLP using TF-IDF similarity, keyword matching, and rule-based fallbacks to categorize broad concern areas.
- Support recommendations: Explainable suggestions that guide students towards relevant support options.
- MindBridge AI Chat: Conversational support powered by Google Gemini, with optional OpenAI fallback, persistent per-student conversation history, and server-side safety responses.
- Campus Connect: Club discovery, event recommendations, memberships, and event participation.
- Peer Circles: Counsellor-moderated peer-support spaces.
- MindBridge Vibes: Mood-matched multilingual music recommendations and mindfulness/focus activity logging.
- Counselling appointments: Appointment booking, rescheduling, and availability-aware slot selection.
- Progress and Support Journey: Mood calendar, goals, follow-up reminders, and a timeline of support-related activities.
- Profile management: Student account and profile information.
2. Counsellor Portal
A dedicated workspace for managing consent-based student support.
- Manage cases for students who have provided the required consent.
- View appointment requests and manage availability.
- Maintain confidential counsellor notes.
- Create and share support plans.
- Schedule follow-ups.
- Moderate peer-support circles.
Confidential counsellor notes are restricted to authorized counsellor access and are not available in student or administrator views.
3. Club Coordinator Portal
A campus engagement workspace for club and event coordination.
- Create and manage club profiles and submit them for approval.
- Create, edit, and manage events, including image uploads.
- Review membership requests.
- Track event attendance and export attendance records as CSV.
- Publish club and event announcements.
Club coordination workflows are kept separate from confidential student well-being and counselling records.
4. Admin and Super Admin Portal
Institution-level administration and oversight.
- View aggregated institutional analytics.
- Apply small-group suppression through a configurable minimum analytics group size.
- Review counsellor, coordinator, and club approval requests.
- Moderate campus events.
- Manage support resources and platform settings.
- Review audit logs.
- Generate institutional CSV and PDF reports.
- Support Super Admin invitation and onboarding workflows.
AI, NLP and Machine Learning
MindBridge uses different AI, NLP, and machine-learning components for different purposes. Their outputs are kept separate and are not presented as a clinical diagnosis.
AI-assisted chat
The chat service integrates the Google Gemini API through the official google-genai SDK. An optional OpenAI integration can be configured as a fallback. AI provider credentials and requests are handled by the backend rather than exposed in frontend code.
NLP-based concern categorization
The backend NLP component uses:
- TF-IDF similarity.
- Keyword matching.
- Rule-based fallback logic.
- Crisis-language keyword checks for safety-oriented response handling.
This component categorizes broad themes in student-submitted text to help guide support navigation.
Dataset-based ML experimentation
The research pipeline uses the Student Depression Dataset to compare:
- Logistic Regression as a baseline model.
- Random Forest Classifier.
The documented experiment uses a stratified 80/20 train-test split on a dataset containing 27,901 rows. Model artifacts are stored in ml/saved_models/, while evaluation metrics and plots are stored in ml/evaluation/.

The project includes evaluation outputs such as confusion matrices, ROC/F1 comparisons, and feature-importance visualizations.
Separate interpretation of outputs
MindBridge keeps these components distinct:
1. Check-in heuristic: Rule-based indicators derived from check-in responses.
2. NLP categorization: Text categorization using TF-IDF and keywords.
3. Dataset ML estimate: Experimental model output based on the Student Depression Dataset.
These components are intended for awareness and support navigation only.
Technology Stack
Component	Technologies
Frontend	React 18, Vite 5, Tailwind CSS 3, React Router 6
UI and Charts	Lucide React, Recharts
Backend	Python, FastAPI, Uvicorn
API Validation	Pydantic
Database and ORM	SQLAlchemy, SQLite, PostgreSQL
AI Chat	Google Gemini (google-genai), optional OpenAI (openai)
NLP and ML	scikit-learn, TF-IDF, Logistic Regression, Random Forest
Data Processing	pandas, NumPy, joblib
Testing	pytest, FastAPI TestClient
Deployment	Vercel, Render deployment configuration
Architecture
                         MindBridge Web Application
                                    |
                                    v
                         React + Vite Frontend
                                    |
                              HTTP API
                                    |
                                    v
                            FastAPI Backend
                                    |
             +----------------------+----------------------+
             |                      |                      |
             v                      v                      v
       Authentication          Portal APIs            AI / NLP / ML
          and RBAC             and Services              Services
             |                      |                      |
             +----------------------+----------------------+
                                    |
                                    v
                           SQLAlchemy Data Layer
                                    |
                                    v
                           SQLite / PostgreSQL
The frontend provides the role-specific user interfaces. The FastAPI backend manages authentication, permissions, business logic, data access, and server-side AI integrations.
Role-Based Access and Privacy
MindBridge uses role-based access control to separate the responsibilities and information available to each portal.
- Students access their own well-being tools, reflections, appointments, and campus features.
- Counsellors access consent-based support workflows and confidential counselling notes.
- Club coordinators manage club and event activities without access to confidential well-being records.
- Administrators manage platform operations and view aggregated institutional information subject to privacy safeguards.
Additional safeguards include password hashing, signed bearer tokens, protected API dependencies, audit logging, and small-group suppression in institutional analytics.
Repository Structure
MindBridge2026/
├── backend/
│   ├── app/
│   │   ├── api/                 # Student, counsellor, campus, admin, auth and chat APIs
│   │   ├── core/                # Application configuration
│   │   ├── models/              # SQLAlchemy models
│   │   ├── notifications/       # Optional email notification service
│   │   ├── schemas/             # Pydantic schemas
│   │   ├── services/            # AI chat, audit, notifications and recommendations
│   │   ├── auth.py              # Authentication and RBAC
│   │   ├── database.py          # Database configuration and sessions
│   │   ├── db_seed.py           # Demo and default data seeding
│   │   ├── main.py              # FastAPI application entry point
│   │   ├── ml_model.py          # Check-in scoring and ML integration
│   │   ├── music.py             # Music recommendation logic
│   │   └── nlp.py               # NLP categorization and crisis checks
│   ├── tests/                   # Backend tests
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/          # Shared UI and portal layouts
│   │   ├── context/             # Application context and session state
│   │   ├── lib/                 # API client and download helpers
│   │   ├── pages/               # Portal pages and feature screens
│   │   └── App.jsx              # Frontend route definitions
│   ├── package.json
│   ├── vercel.json
│   └── vite.config.js
│
├── ml/
│   ├── dataset/                 # Dataset location
│   ├── evaluation/              # Metrics and evaluation visualizations
│   ├── inference/               # Model inference utilities
│   ├── preprocessing/           # Data preprocessing pipeline
│   ├── saved_models/            # Trained model artifacts
│   └── training/                # Model training and evaluation scripts
│
├── .env.example
├── docker-compose.yml
├── render.yaml
└── README.md
Local Development
The application is deployed. The following instructions are provided for developers who want to run the source code locally.
Requirements
- Python and pip
- Node.js and npm
- Git
- Docker Desktop (optional)
- Gemini or OpenAI API credentials (if enabling the external AI chat integration)
1. Clone the repository
git clone <YOUR_REPOSITORY_URL>
cd MindBridge2026
Replace <YOUR_REPOSITORY_URL> with the actual repository URL.
2. Configure the backend environment
Copy the example environment file:
cp .env.example backend/.env
On Windows PowerShell:
Copy-Item .env.example backend/.env
Configure the required values in backend/.env. Common settings include:
Variable	Purpose
DATABASE_URL	Database connection URL
MINDBRIDGE_ADMIN_EMAIL	Administrator login email
MINDBRIDGE_ADMIN_PASSWORD	Administrator password
MINDBRIDGE_TOKEN_SECRET	Token-signing secret
CORS_ORIGINS	Allowed frontend origins
MIN_ANALYTICS_GROUP_SIZE	Minimum analytics group size
GEMINI_API_KEY	Backend Gemini API key
OPENAI_API_KEY	Optional OpenAI fallback key
AI_PROVIDER	AI provider selection
VITE_API_URL	Backend URL used by the frontend
Never commit real .env files or expose AI provider keys in frontend code.
3. Run the backend
cd backend
python -m venv venv
Activate the environment.

Windows PowerShell
.\venv\Scripts\Activate.ps1
macOS / Linux
source venv/bin/activate
Install dependencies and start the API:
pip install -r requirements.txt
uvicorn app.main:app --reload
Backend local URLs:
- API: http://localhost:8000
- API documentation: http://localhost:8000/docs
- Health check: http://localhost:8000/health
4. Run the frontend
Open a second terminal from the repository root:
cd frontend
npm install
npm run dev
Open http://localhost:5173 in your browser.
5. Optional: Run with Docker Compose
From the repository root:
docker compose up --build
Testing and Build
Run backend tests from the repository root:
python -m pytest backend/tests -v
Build the frontend for production:
npm --prefix frontend run build
The frontend build output is generated in frontend/dist/.
Deployment
MindBridge is available as a deployed web application:

https://mind-bridge2026.vercel.app

The repository also contains deployment configuration for the frontend (frontend/vercel.json) and backend (render.yaml). The deployed frontend uses the configured backend API endpoint through the VITE_API_URL environment variable.
Responsible Use
MindBridge is an academic, non-diagnostic support-navigation platform. It does not diagnose mental-health conditions, provide clinical treatment, or replace qualified counsellors, healthcare professionals, or emergency services. AI-generated responses and model outputs may be imperfect and should not be treated as professional advice.

For immediate danger in India, contact 112 or Tele-MANAS at 14416 / 1-800-891-4416. Outside India, contact the appropriate local emergency or crisis service.
Future Scope
- Expand institution-specific support resources and referral workflows.
- Improve accessibility and multilingual interaction support.
- Conduct further usability testing with students, counsellors, and campus coordinators.
- Strengthen privacy, security, and operational monitoring for institutional use.
- Evaluate model performance and responsible-use safeguards with appropriate, privacy-conscious data.
MindBridge — Connecting students with the support and community around them.
