import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "local-development-key-change-me")
    MOBSF_URL = os.getenv("MOBSF_URL", "").strip().rstrip("/")
    MOBSF_API_KEY = os.getenv("MOBSF_API_KEY", "").strip()
    DATABASE_PATH = Path(
        os.getenv("DATABASE_PATH", "").strip()
        or str(ROOT_DIR / "backend" / "mobinspect.db")
    )
    UPLOAD_DIR = Path(
        os.getenv("UPLOAD_DIR", "").strip() or str(ROOT_DIR / "backend" / "uploads")
    )
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_UPLOAD_MB", "500")) * 1024 * 1024
    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "500"))
    MOBSF_TIMEOUT = int(os.getenv("MOBSF_TIMEOUT", "600"))
    MAX_REPORT_FINDINGS = 2000
    CORS_ORIGINS = os.getenv(
        "CORS_ORIGINS", "http://127.0.0.1:5000,http://localhost:5000"
    )
