"""Company management operations."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from database.models import Company


def list_companies(
    session: Session,
    *,
    search: str | None = None,
    industry: str | None = None,
) -> list[Company]:
    """Return companies ordered by name with optional search and industry filter."""
    stmt = select(Company).options(selectinload(Company.drives))
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Company.name.ilike(term),
                Company.location.ilike(term),
                Company.industry.ilike(term),
            )
        )
    if industry and industry != "All":
        stmt = stmt.where(Company.industry == industry)
    stmt = stmt.order_by(Company.name.asc())
    return list(session.execute(stmt).scalars().all())


def create_company(
    session: Session,
    *,
    name: str,
    industry: str,
    location: str,
    website: str | None = None,
    description: str | None = None,
    is_demo: bool = False,
) -> tuple[bool, str, Company | None]:
    """Create a recruiting company after uniqueness validation."""
    name_clean = " ".join((name or "").strip().split())
    industry_clean = " ".join((industry or "").strip().split())
    location_clean = " ".join((location or "").strip().split())
    if not name_clean or not industry_clean or not location_clean:
        return False, "Company name, industry, and location are required.", None

    existing = session.execute(
        select(Company).where(Company.name.ilike(name_clean))
    ).scalar_one_or_none()
    if existing is not None:
        return False, f"Company '{name_clean}' already exists.", None

    company = Company(
        name=name_clean,
        industry=industry_clean,
        location=location_clean,
        website=(website or "").strip() or None,
        description=(description or "").strip() or None,
        is_demo=is_demo,
    )
    session.add(company)
    session.flush()
    return True, f"Company '{name_clean}' added successfully.", company


def delete_company(session: Session, company_id: int) -> tuple[bool, str]:
    """Delete a company and its dependent drives."""
    company = session.get(Company, company_id)
    if company is None:
        return False, "Company not found."
    name = company.name
    session.delete(company)
    session.flush()
    return True, f"Company '{name}' deleted."
