"""Validation and standardization helpers for academic and authentication fields."""

from __future__ import annotations

import io
import re
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image, UnidentifiedImageError

from config import ALLOWED_ACHIEVEMENT_EXTENSIONS, MAX_ACHIEVEMENT_FILE_SIZE_BYTES

BRANCH_NORMALIZATION_MAP: dict[str, str] = {
    "cse": "CSE",
    "cs": "CSE",
    "computer science": "CSE",
    "computer science and engineering": "CSE",
    "it": "IT",
    "information technology": "IT",
    "ece": "ECE",
    "electronics and communication": "ECE",
    "ee": "EE",
    "eee": "EE",
    "electrical": "EE",
    "electrical engineering": "EE",
    "me": "ME",
    "mech": "ME",
    "mechanical": "ME",
    "mechanical engineering": "ME",
    "ce": "CE",
    "civil": "CE",
    "civil engineering": "CE",
    "che": "CHE",
    "chemical": "CHE",
    "chemical engineering": "CHE",
    "sci&tech": "Sci&Tech",
    "sci & tech": "Sci&Tech",
    "comm&mgmt": "Comm&Mgmt",
    "comm & mgmt": "Comm&Mgmt",
    "others": "Others",
    "other": "Others",
}

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def standardize_branch(branch: str | None) -> str:
    """Normalize branch or degree stream names into canonical codes."""
    if branch is None:
        return "Others"
    cleaned = " ".join(str(branch).strip().split())
    if not cleaned:
        return "Others"
    return BRANCH_NORMALIZATION_MAP.get(cleaned.lower(), cleaned)


def validate_cgpa(cgpa: float | int | None) -> tuple[bool, str]:
    """Validate CGPA on a 0.0 to 10.0 scale."""
    if cgpa is None:
        return False, "CGPA is required."
    try:
        value = float(cgpa)
    except (TypeError, ValueError):
        return False, "CGPA must be a valid number."
    if not (0.0 <= value <= 10.0):
        return False, "CGPA must be between 0.0 and 10.0."
    return True, ""


def validate_graduation_year(year: int | None) -> tuple[bool, str]:
    """Validate graduation year within realistic academic bounds."""
    if year is None:
        return False, "Graduation year is required."
    try:
        value = int(year)
    except (TypeError, ValueError):
        return False, "Graduation year must be an integer."
    if not (2015 <= value <= 2035):
        return False, "Graduation year must be between 2015 and 2035."
    return True, ""


def validate_backlogs(backlogs: int | None) -> tuple[bool, str]:
    """Validate active backlogs count."""
    if backlogs is None:
        return False, "Active backlogs count is required."
    try:
        value = int(backlogs)
    except (TypeError, ValueError):
        return False, "Backlogs must be a whole number."
    if not (0 <= value <= 30):
        return False, "Backlogs must be between 0 and 30."
    return True, ""


def validate_email(email: str | None) -> tuple[bool, str]:
    """Validate basic email address format."""
    if not email or not str(email).strip():
        return False, "Email address is required."
    if not EMAIL_REGEX.match(str(email).strip()):
        return False, "Please enter a valid email address."
    return True, ""


def validate_password(password: str | None) -> tuple[bool, str]:
    """Validate password meets minimum security length."""
    if not password:
        return False, "Password is required."
    if len(password) < 6:
        return False, "Password must be at least 6 characters long."
    return True, ""


def validate_package_lpa(package_lpa: float | int | None) -> tuple[bool, str]:
    """Validate compensation package in LPA."""
    if package_lpa is None:
        return True, ""
    try:
        value = float(package_lpa)
    except (TypeError, ValueError):
        return False, "Package (LPA) must be numeric."
    if value < 0 or value > 250:
        return False, "Package (LPA) must be between 0 and 250 LPA."
    return True, ""


def validate_verification_url(url: str | None) -> tuple[bool, str]:
    """Validate an optional official credential verification URL."""
    cleaned = (url or "").strip()
    if not cleaned:
        return True, ""
    if any(ch.isspace() for ch in cleaned):
        return False, "Verification URL cannot contain spaces."
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return False, "Verification URL must start with http:// or https:// and include a valid domain."
    return True, ""


_BLOCKED_EXECUTABLE_SIGNATURES: tuple[bytes, ...] = (
    b"MZ",          # Windows PE / EXE / DLL
    b"\x7fELF",     # Linux ELF executable
    b"#!",          # Shell / script shebang
    b"\xfe\xed\xfa",
    b"\xcf\xfa\xed\xfe",
    b"PK\x03\x04",  # ZIP / JAR / Office macro archive
)

_BLOCKED_EXECUTABLE_EXTENSIONS: set[str] = {
    ".exe", ".dll", ".bat", ".cmd", ".sh", ".ps1", ".msi", ".vbs",
    ".js", ".jsx", ".ts", ".py", ".php", ".pl", ".rb", ".jar",
    ".com", ".scr", ".pif", ".hta", ".html", ".htm", ".svg",
}


def validate_uploaded_achievement_file(
    filename: str | None,
    file_bytes: bytes | None,
    *,
    max_size_bytes: int = MAX_ACHIEVEMENT_FILE_SIZE_BYTES,
) -> tuple[bool, str, str]:
    """Validate uploaded PDF/JPG/PNG achievement evidence and reject executables.

    Returns (is_valid, error_message, mime_type).
    """
    if not filename or not str(filename).strip():
        return False, "Supporting certificate or document file is required.", ""

    clean_name = Path(str(filename).strip()).name
    ext = Path(clean_name).suffix.lower()

    if ext in _BLOCKED_EXECUTABLE_EXTENSIONS:
        return False, f"Executable or script files ('{ext}') are strictly prohibited.", ""

    if ext not in ALLOWED_ACHIEVEMENT_EXTENSIONS:
        allowed = ", ".join(ALLOWED_ACHIEVEMENT_EXTENSIONS)
        return False, f"Unsupported file type '{ext or 'unknown'}'. Allowed formats: {allowed}.", ""

    if not file_bytes:
        return False, "Uploaded file is empty.", ""

    if len(file_bytes) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        return False, f"File exceeds the maximum allowed size of {max_mb:.1f} MB.", ""

    for sig in _BLOCKED_EXECUTABLE_SIGNATURES:
        if file_bytes.startswith(sig):
            return False, "Executable or archive content detected; upload rejected.", ""

    if ext == ".pdf":
        header_window = file_bytes[:16]
        if b"%PDF-" not in header_window:
            return False, "Invalid PDF file: missing %PDF header.", ""
        return True, "", "application/pdf"

    # Validate raster image integrity with Pillow
    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            img.verify()
            fmt = (img.format or "").upper()
    except (UnidentifiedImageError, OSError, ValueError):
        return False, "Invalid or corrupted image file.", ""

    if ext in {".jpg", ".jpeg"} and fmt != "JPEG":
        return False, "File content does not match JPEG image format.", ""
    if ext == ".png" and fmt != "PNG":
        return False, "File content does not match PNG image format.", ""

    mime = "image/jpeg" if ext in {".jpg", ".jpeg"} else "image/png"
    return True, "", mime
