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
APP_SECRET_KEY: str = os.getenv("APP_SECRET_KEY", "dev-secret-change-in-production")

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
