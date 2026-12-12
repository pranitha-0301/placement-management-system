"""Validation and standardization helpers for academic and authentication fields."""

from __future__ import annotations

import re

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
