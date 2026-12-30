MindBridge
AI-Assisted Student Well-Being, Support Navigation & Campus Ecosystem
Bridging the gap between recognizing a student's concern and finding the right support.

Live Application: https://mind-bridge2026.vercel.app

Explore: Features · Technology Stack · Getting Started
Overview
MindBridge is an AI-assisted student well-being and support-navigation platform designed for students in higher-education institutions. It provides a structured digital space where students can reflect on their well-being, understand the type of support that may be helpful, and connect with relevant campus resources.

The platform brings students, counsellors, club coordinators, and institutional administrators into one role-based ecosystem. It combines guided check-ins, private reflections, lightweight Natural Language Processing (NLP), machine-learning research models, AI-assisted conversations, counselling workflows, and campus engagement features.

Live deployment: https://mind-bridge2026.vercel.app
Important disclaimer: MindBridge is an academic, non-diagnostic support-navigation platform. It does not diagnose mental-health conditions, provide clinical treatment, or replace qualified mental-health professionals or emergency services. Its indicators and recommendations are intended to support awareness and navigation only. If someone is in immediate danger in India, contact 112 or Tele-MANAS at 14416 / 1-800-891-4416. For other regions, contact the appropriate local emergency or crisis service.

Project Objectives
- Provide students with an accessible and private space for well-being check-ins and personal reflections.
- Help students identify relevant support pathways based on the concerns they choose to share.
- Make it easier to discover counselling services, peer support, academic guidance, and campus activities.
- Support counsellors with consent-based case and appointment workflows.
- Enable campus clubs to coordinate events and student engagement without accessing confidential well-being information.
- Provide institutions with aggregated, anonymized insights while applying privacy safeguards.
Key Features
1. Student Portal
The student portal brings together personal well-being tools and campus support services.
- Well-being check-ins: Guided daily and weekly check-ins to record how a student is feeling.
- Private reflections: Text-based reflections and browser-supported voice input.
- Concern categorization: Lightweight TF-IDF similarity and keyword-based NLP to identify broad concern categories from submitted text.
- Explainable support recommendations: Suggestions that help students navigate to suitable support options.
- MindBridge AI Chat: A conversational companion using the Google Gemini API, with an optional OpenAI fallback, persistent student conversation history, and server-side crisis-safety responses.
- Campus Connect: Club discovery, event recommendations, membership and event participation features.
- Peer Circles: Counsellor-moderated peer-support spaces.
- MindBridge Vibes: Mood-matched multilingual music recommendations and guided mindfulness/focus logging.
- Counselling appointments: Appointment booking, rescheduling, and availability-aware slot selection.
- Progress and Support Journey: Mood calendar, personal goals, follow-up reminders, and a timeline of support-related activities.
- Profile management: Student profile and account information.
2. Counsellor Portal
A dedicated workspace for counsellors to manage consent-based student support workflows.
- View and manage cases for students who have provided the required consent.
- Manage appointment requests, queues, and availability.
- Maintain confidential counsellor notes.
- Create and share appropriate support plans.
- Schedule follow-ups.
- Moderate peer-support circles.
Confidential counsellor notes are restricted to authorized counsellor access and are not exposed to students or administrators.
3. Club Coordinator Portal
Tools for campus club administration and student engagement.
- Manage club profiles and submit them for administrative approval.
- Create, update, and manage events, including event image uploads.
- Process membership requests.
- Track event attendance and export attendance data as CSV.
- Publish targeted club and event announcements.
Club coordination features are kept separate from student well-being and confidential counselling records.
4. Admin and Super Admin Portal
Institutional administration and platform oversight.
- View aggregated institutional analytics with small-group suppression using a configurable k-anonymity threshold.
- Review counsellor, coordinator, and club approval requests.
- Moderate campus events.
- Manage support resources and platform settings.
- Review audit logs.
- Generate institutional CSV and PDF reports.
- Support Super Admin invitation and onboarding workflows.
Privacy, Security & Responsible Use
MindBridge is designed around role separation and responsible handling of student information.
- Role-based access control (RBAC): Student, counsellor, coordinator, and administrator routes and permissions are separated.
- Consent-aware workflows: Counsellor case access is intended for consented student support.
- Confidential notes: Counsellor notes are restricted from student and administrator views.
- Analytics privacy: Small groups are suppressed to reduce the risk of identifying individuals through aggregated reports.
- Campus data separation: Club and event workflows do not use confidential mental-health or counselling records.
- Authentication safeguards: Password hashing, signed bearer tokens, and protected API dependencies are implemented in the backend.
- Backend-only AI credentials: Gemini and OpenAI API keys are configured on the backend and must never be exposed in frontend code.
- Non-diagnostic positioning: Check-in indicators, NLP categories, ML estimates, and AI responses are not clinical diagnoses.
Technology Stack
Layer	Technologies
Frontend	React 18, Vite 5, Tailwind CSS 3, React Router 6
UI and Visualization	Lucide React, Recharts
Backend	Python, FastAPI, Uvicorn
API and Data Validation	Pydantic, HTTPX
ORM and Database	SQLAlchemy, SQLite, PostgreSQL
AI Chat	Google Gemini (google-genai SDK), optional OpenAI (openai SDK)
NLP and Machine Learning	scikit-learn, TF-IDF, Logistic Regression, Random Forest
Data Processing	pandas, NumPy, joblib
Testing	pytest, FastAPI TestClient
Deployment	Vercel (frontend), Render (backend deployment configuration)
Local Infrastructure	Docker Compose
Machine Learning and NLP
MindBridge contains separate components for text-based concern categorization, check-in indicators, and dataset-based machine-learning experimentation. These components are kept distinct so that their outputs are not presented as a single clinical assessment.
Dataset-based model pipeline
The research pipeline uses the Student Depression Dataset to compare:
- Logistic Regression as a baseline model.
- Random Forest Classifier as a second model.
The documented experiment uses a stratified 80/20 train-test split on a dataset containing 27,901 rows. Model evaluation outputs are stored under ml/evaluation/, including metrics and visualizations.

To retrain the models, place the dataset file at ml/dataset/Student Depression Dataset.csv and run:
python ml/training/train_models.py
Trained model artifacts are stored in ml/saved_models/. Evaluation outputs include metrics and plots such as confusion matrices, ROC/F1 comparisons, and feature-importance visualizations.
NLP-based concern categorization
The backend NLP module uses TF-IDF similarity, keyword matching, and rule-based fallbacks to categorize submitted reflections into broad concern areas. It also includes crisis-language keyword checks that support safety-oriented response handling.
Separation of outputs
The application keeps the following components distinct:
1. Check-in heuristic: Rule-based well-being indicators derived from check-in responses.
2. NLP categorization: TF-IDF and keyword-based categorization of submitted text.
3. Dataset ML estimate: Experimental model output based on the Student Depression Dataset.
These are non-diagnostic indicators and must not be interpreted as medical or psychological diagnoses.
System Architecture
At a high level, MindBridge follows a frontend–backend architecture:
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
          and RBAC          and Workflows           Services
             |                    |                    |
             +--------------------+--------------------+
                                  |
                                  v
                         SQLAlchemy Database
                         SQLite / PostgreSQL
The frontend communicates with the FastAPI backend through HTTP API requests. The backend handles authentication, authorization, application workflows, data access, and server-side AI integrations.
Project Structure
MindBridge2026/
├── backend/
│   ├── app/
│   │   ├── api/                 # Authentication, student, counsellor, campus, admin and chat APIs
│   │   ├── core/                # Application configuration
│   │   ├── models/              # SQLAlchemy database models
│   │   ├── notifications/       # Optional SMTP email notifications
│   │   ├── schemas/             # Pydantic schemas
│   │   ├── services/            # AI chat, audit, notification and recommendation services
│   │   ├── auth.py              # Password hashing, tokens and RBAC dependencies
│   │   ├── database.py          # Database engine and session management
│   │   ├── db_seed.py           # Demo and default data seeding
│   │   ├── main.py              # FastAPI application entry point
│   │   ├── ml_model.py          # Non-diagnostic check-in scoring and ML bridge
│   │   ├── music.py             # Multilingual music recommendation logic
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
│   │   └── App.jsx              # Application routes
│   ├── package.json
│   ├── vercel.json
│   └── vite.config.js
│
├── ml/
│   ├── dataset/                 # Dataset location (not necessarily committed)
│   ├── evaluation/              # Metrics and evaluation plots
│   ├── inference/               # Model inference utilities
│   ├── preprocessing/           # Data cleaning and preprocessing pipeline
│   ├── saved_models/            # Serialized trained model artifacts
│   └── training/                # Model training scripts
│
├── .env.example                 # Environment variable template
├── docker-compose.yml           # Local PostgreSQL, backend and frontend stack
├── render.yaml                  # Render backend deployment blueprint
└── README.md
Getting Started
Prerequisites
Install the following before running the project locally:
- Python 3.10 or a compatible version supported by the backend dependencies.
- Node.js and npm.
- Git.
- Docker Desktop (optional, for Docker Compose).
- API credentials for Gemini or OpenAI if you want to use the external AI chat integration.
1. Clone the repository
git clone <YOUR_REPOSITORY_URL>
cd MindBridge2026
Replace <YOUR_REPOSITORY_URL> with the URL of your Git repository.
2. Configure environment variables
Create your local backend environment file from the provided template:
cp .env.example backend/.env
On Windows PowerShell, use:
Copy-Item .env.example backend/.env
Update the values in backend/.env as needed.
Variable	Purpose	Example
DATABASE_URL	Database connection URL	sqlite:///./mindbridge.sqlite3
MINDBRIDGE_DB_PATH	Optional SQLite database path override	./mindbridge.sqlite3
MINDBRIDGE_ADMIN_EMAIL	Admin login email	admin@mindbridge.edu
MINDBRIDGE_ADMIN_PASSWORD	Admin login password	Set a strong local password
MINDBRIDGE_TOKEN_SECRET	Secret used for token signing	Use a long random secret
CORS_ORIGINS	Comma-separated allowed frontend origins	http://localhost:5173
MIN_ANALYTICS_GROUP_SIZE	Minimum group size for disaggregated analytics	5
GEMINI_API_KEY	Backend Gemini API key	Your Gemini key
GEMINI_MODEL	Gemini model identifier	gemini-2.5-flash
OPENAI_API_KEY	Optional backend OpenAI fallback key	Your OpenAI key
OPENAI_MODEL	OpenAI fallback model identifier	gpt-4o-mini
AI_PROVIDER	AI provider selection	auto, gemini, openai, or openai_compatible
AI_TIMEOUT_SECONDS	External AI request timeout	25
SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD	Optional email notification settings	Provider-specific values
SMTP_FROM_EMAIL, SMTP_USE_TLS	Optional sender and TLS settings	Provider-specific values
VITE_API_URL	Backend base URL used by the frontend build	http://localhost:8000
Security: Do not commit .env files or expose API keys in frontend code. Keep Gemini and OpenAI credentials in backend environment variables only. Use strong, unique secrets in production and do not use example credentials for a live deployment.
3. Configure AI chat (optional)
1. Create an API key through Google AI Studio.
2. Add the key to backend/.env:
   GEMINI_API_KEY=your-gemini-api-key
3. Optionally configure OpenAI as a fallback:
   OPENAI_API_KEY=your-openai-api-key
   AI_PROVIDER=auto
4. Restart the backend.
The chat status endpoint is available at:
GET http://localhost:8000/api/chat/status
4. Install and run the backend
From the repository root:
cd backend
python -m venv venv
Activate the environment:

Windows PowerShell
.\venv\Scripts\Activate.ps1
macOS / Linux
source venv/bin/activate
Install dependencies and start the API:
pip install -r requirements.txt
uvicorn app.main:app --reload
Backend endpoints:
- API base: http://localhost:8000
- Interactive API documentation: http://localhost:8000/docs
- Health check: http://localhost:8000/health
5. Install and run the frontend
Open a second terminal from the repository root:
cd frontend
npm install
npm run dev
Open the local frontend at:
http://localhost:5173
The Vite development configuration proxies /api, /health, and /uploads requests to the local backend at http://localhost:8000.
6. Run with Docker Compose (optional)
From the repository root:
docker compose up --build
This starts the services defined in docker-compose.yml.
Demo Accounts
When an empty database is initialized, the backend seeds demo accounts for local testing.
Portal	Login route	Demo credentials
Student	/login	student@mindbridge.edu or USN 1MB23CS042 / Student@123
Counsellor	/login?portal=counsellor	dr.meera@mindbridge.edu / Counsellor@123
Club Coordinator	/login?portal=coordinator	coordinator@mindbridge.edu / Coordinator@123
Admin / Super Admin	/admin/login	Configured using admin environment variables or the one-time setup flow
These are development/demo credentials only. Do not use them for a public production deployment. Change or disable seeded credentials and configure secure administrator credentials before exposing an instance to real users.
Testing
Run backend tests
From the repository root, with the backend dependencies installed:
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
Build the frontend
npm --prefix frontend run build
The optimized production bundle is generated in:
frontend/dist/
Deployment
The repository includes configuration for deploying the frontend and backend separately.
Frontend — Vercel
The live frontend is available at:

https://mind-bridge2026.vercel.app

For a Vercel deployment:
1. Import the Git repository into Vercel.
2. Set the project Root Directory to frontend.
3. Configure the build settings based on the frontend project configuration.
4. Add the environment variable VITE_API_URL with the deployed backend base URL.
5. Deploy the project.
The frontend's vercel.json contains the SPA route rewrite configuration.
Backend — Render
The repository includes a render.yaml deployment blueprint.
1. Create a Render service connected to the repository.
2. Configure the backend service using the repository's Render blueprint.
3. Set the required production environment variables, including:
   - DATABASE_URL
   - MINDBRIDGE_ADMIN_EMAIL
   - MINDBRIDGE_ADMIN_PASSWORD
   - MINDBRIDGE_TOKEN_SECRET
   - CORS_ORIGINS (include the deployed Vercel frontend origin)
   - GEMINI_API_KEY and, optionally, OPENAI_API_KEY
4. Use a persistent database configuration appropriate for production.
5. Verify the backend health endpoint:
   https://<your-render-backend-url>/health
   It should return a healthy status response.
Deployment note: The public link above is the frontend application URL. The backend URL and production environment configuration are not listed here; configure VITE_API_URL and backend CORS with the actual deployed backend URL.
Future Scope
Potential extensions for the project include:
- More institution-specific support resources and configurable referral workflows.
- Expanded accessibility and multilingual interaction support.
- Additional evaluation with institution-approved, privacy-conscious datasets.
- Improved monitoring, security reviews, and operational observability.
- Further usability testing with students, counsellors, and campus coordinators.
Responsible Use
MindBridge is intended to help students navigate available support and campus resources. It should not be used as a diagnostic system, a substitute for professional counselling, or an emergency-response service. Any real-world institutional deployment should undergo appropriate privacy, security, accessibility, and professional review before handling sensitive student information.
