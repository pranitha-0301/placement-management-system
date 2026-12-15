"""Central configuration for the Placement Drive Management System."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"

load_dotenv(BASE_DIR / ".env")

DB_HOST: str = os.getenv("DB_HOST", "localhost")
DB_PORT: int = int(os.getenv("DB_PORT", "5432"))
DB_NAME: str = os.getenv("DB_NAME", "placement_management")
DB_USER: str = os.getenv("DB_USER", "postgres")
DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")

APP_TITLE: str = os.getenv("APP_TITLE", "Placement Drive Management System")
APP_ENV: str = os.getenv("APP_ENV", "development").strip().lower()
APP_SECRET_KEY: str = os.getenv("APP_SECRET_KEY", "dev-secret-change-in-production")

# Secure non-public storage for uploaded student verification documents
SECURE_UPLOAD_DIR: Path = Path(
    os.getenv("SECURE_UPLOAD_DIR", str(BASE_DIR / ".secure_storage" / "achievements"))
).resolve()
MAX_ACHIEVEMENT_FILE_SIZE_BYTES: int = 5 * 1024 * 1024  # 5 MB
ALLOWED_ACHIEVEMENT_EXTENSIONS: tuple[str, ...] = (".pdf", ".jpg", ".jpeg", ".png")

ACHIEVEMENT_CATEGORIES: list[str] = [
    "Certification",
    "Internship",
    "Hackathon",
    "Other",
]

VERIFICATION_STATUSES: list[str] = [
    "Pending Verification",
    "Verified",
    "Rejected",
    "More Information Required",
]

VERIFICATION_METHODS: list[str] = [
    "Manual certificate review",
    "Official credential verification URL",
    "Certificate ID verification",
    "QR code verification",
    "Issuing organization confirmation",
]


def is_development_mode() -> bool:
    """Return True only when running in local development environment."""
    return APP_ENV in {"dev", "development", "local"}


def get_dev_test_accounts() -> dict[str, dict[str, str]]:
    """Return development-only seed/test account identifiers (never for public UI display)."""
    if not is_development_mode():
        return {}
    return {
        "admin": {
            "username": os.getenv("DEV_ADMIN_USERNAME", "admin"),
            "password": os.getenv("DEV_ADMIN_PASSWORD", "Admin@2026"),
        },
        "student_btech": {
            "identifier": os.getenv("DEV_STUDENT_BTECH", "aarav.sharma@university.edu"),
            "password": os.getenv("DEV_STUDENT_PASSWORD", "Student@2026"),
        },
        "student_pg": {
            "identifier": os.getenv("DEV_STUDENT_PG", "rohan.mehta@university.edu"),
            "password": os.getenv("DEV_STUDENT_PASSWORD", "Student@2026"),
        },
    }

VALID_BRANCHES: list[str] = [
    "CSE",
    "IT",
    "ECE",
    "EE",
    "ME",
    "CE",
    "CHE",
    "Sci&Tech",
    "Comm&Mgmt",
    "Others",
]

VALID_GRADUATION_YEARS: list[int] = [2024, 2025, 2026, 2027, 2028]

APPLICATION_STATUSES: list[str] = [
    "Applied",
    "Shortlisted",
    "Interviewing",
    "Selected",
    "Rejected",
    "Withdrawn",
]

DRIVE_STATUSES: list[str] = ["Open", "Closed", "Upcoming", "Completed"]


def get_database_url(database_name: str | None = None) -> URL:
    """Build a SQLAlchemy PostgreSQL connection URL from environment variables."""
    return URL.create(
        drivername="postgresql+psycopg2",
        username=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT,
        database=database_name or DB_NAME,
    )
