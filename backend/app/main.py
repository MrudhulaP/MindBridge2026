"""
MindBridge FastAPI Backend
"""
import datetime
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.database import initialize_database
from app.api.auth import router as auth_router
from app.api.student import router as student_router
from app.api.counsellor import router as counsellor_router
from app.api.campus import router as campus_router
from app.api.admin import router as admin_router
from app.api.chat import router as chat_router
from app.api.notifications import router as notifications_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database(seed=True)
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "AI-assisted student well-being and campus support-navigation ecosystem. "
        "Non-diagnostic academic prototype — NOT a clinical diagnostic system."
    ),
    version=settings.VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(settings.UPLOAD_DIR)), name="uploads")

app.include_router(auth_router)
app.include_router(student_router)
app.include_router(counsellor_router)
app.include_router(campus_router)
app.include_router(admin_router)
app.include_router(chat_router)
app.include_router(notifications_router)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "version": settings.VERSION,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
