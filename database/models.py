"""Normalized SQLAlchemy ORM models for the Placement Drive Management System."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


class Student(Base):
    """Registered or imported student profile and academic record."""

    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint("cgpa >= 0.0 AND cgpa <= 10.0", name="ck_student_cgpa_range"),
        CheckConstraint("backlogs >= 0", name="ck_student_backlogs_non_neg"),
        Index("ix_students_branch_cgpa_year", "branch", "cgpa", "graduation_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    roll_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    branch: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    college_tier: Mapped[str | None] = mapped_column(String(20), nullable=True)
    cgpa: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False, index=True)
    graduation_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    backlogs: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)
    gender: Mapped[str | None] = mapped_column(String(10), nullable=True)
    ssc_percentage: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    hsc_percentage: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    degree_percentage: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    aptitude_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    internships_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    projects_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    hackathons_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    work_experience: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_placed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    placed_package_lpa: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    source_dataset: Mapped[str | None] = mapped_column(String(60), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    skills: Mapped[list["StudentSkill"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    certifications: Mapped[list["Certification"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    applications: Mapped[list["Application"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    achievement_verifications: Mapped[list["AchievementVerification"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )


class Admin(Base):
    """Placement cell administrator account."""

    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str] = mapped_column(
        String(80), nullable=False, default="Training & Placement Cell"
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    created_drives: Mapped[list["PlacementDrive"]] = relationship(back_populates="created_by_admin")
    reviewed_verifications: Mapped[list["AchievementVerification"]] = relationship(
        back_populates="reviewed_by_admin"
    )


class Company(Base):
    """Recruiting company profile."""

    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(140), unique=True, nullable=False, index=True)
    industry: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(120), nullable=False)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    drives: Mapped[list["PlacementDrive"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )


class PlacementDrive(Base):
    """Campus placement drive with eligibility criteria."""

    __tablename__ = "placement_drives"
    __table_args__ = (
        CheckConstraint("min_cgpa >= 0.0 AND min_cgpa <= 10.0", name="ck_drive_min_cgpa"),
        CheckConstraint("max_backlogs >= 0", name="ck_drive_max_backlogs"),
        CheckConstraint("package_lpa >= 0", name="ck_drive_package_non_neg"),
        Index("ix_drives_status_year", "status", "eligible_graduation_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    job_role: Mapped[str] = mapped_column(String(120), nullable=False)
    package_lpa: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    min_cgpa: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False, default=6.0)
    max_backlogs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    eligible_branches: Mapped[str] = mapped_column(String(255), nullable=False)
    eligible_graduation_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    min_internships: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    min_aptitude_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=0.0)
    required_skills: Mapped[str | None] = mapped_column(Text, nullable=True)
    drive_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    application_deadline: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Open", index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_admin_id: Mapped[int | None] = mapped_column(
        ForeignKey("admins.id", ondelete="SET NULL"), nullable=True
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    company: Mapped["Company"] = relationship(back_populates="drives")
    created_by_admin: Mapped["Admin | None"] = relationship(back_populates="created_drives")
    applications: Mapped[list["Application"]] = relationship(
        back_populates="drive", cascade="all, delete-orphan"
    )


class Application(Base):
    """Student application to a placement drive."""

    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("student_id", "drive_id", name="uq_student_drive_application"),
        Index("ix_applications_drive_status", "drive_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    drive_id: Mapped[int] = mapped_column(
        ForeignKey("placement_drives.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Applied", index=True)
    eligibility_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    applied_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    student: Mapped["Student"] = relationship(back_populates="applications")
    drive: Mapped["PlacementDrive"] = relationship(back_populates="applications")


class StudentSkill(Base):
    """Normalized skill proficiency records for a student."""

    __tablename__ = "student_skills"
    __table_args__ = (
        UniqueConstraint("student_id", "skill_name", name="uq_student_skill"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    skill_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    proficiency_score: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False, default=5.0)
    proficiency_level: Mapped[str] = mapped_column(
        String(30), nullable=False, default="Intermediate"
    )

    student: Mapped["Student"] = relationship(back_populates="skills")


class Certification(Base):
    """Normalized certifications earned by a student."""

    __tablename__ = "certifications"
    __table_args__ = (
        UniqueConstraint(
            "student_id", "title", "issuing_organization", name="uq_student_certification"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    issuing_organization: Mapped[str] = mapped_column(String(120), nullable=False)
    credential_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    issue_year: Mapped[int | None] = mapped_column(Integer, nullable=True)

    student: Mapped["Student"] = relationship(back_populates="certifications")


class AchievementVerification(Base):
    """Student achievement submission and admin verification workflow record."""

    __tablename__ = "achievement_verifications"
    __table_args__ = (
        Index(
            "ix_achievement_verif_student_status",
            "student_id",
            "status",
        ),
    )

    verification_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    achievement_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    organization: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    completion_date: Mapped[date] = mapped_column(Date, nullable=False)
    certificate_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verification_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    document_path: Mapped[str] = mapped_column(String(500), nullable=False)
    document_original_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    document_mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    document_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    student_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_method: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="Pending Verification", index=True
    )
    admin_id: Mapped[int | None] = mapped_column(
        ForeignKey("admins.id", ondelete="SET NULL"), nullable=True, index=True
    )
    admin_remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    student: Mapped["Student"] = relationship(back_populates="achievement_verifications")
    reviewed_by_admin: Mapped["Admin | None"] = relationship(
        back_populates="reviewed_verifications"
    )
    audit_logs: Mapped[list["AchievementVerificationAudit"]] = relationship(
        back_populates="verification",
        cascade="all, delete-orphan",
        order_by="AchievementVerificationAudit.created_at.desc(), AchievementVerificationAudit.audit_id.desc()",
    )


class AchievementVerificationAudit(Base):
    """Immutable audit history for achievement verification submissions and admin decisions."""

    __tablename__ = "achievement_verification_audits"

    audit_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    verification_id: Mapped[int] = mapped_column(
        ForeignKey("achievement_verifications.verification_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_role: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    verification_method: Mapped[str | None] = mapped_column(String(80), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    verification: Mapped["AchievementVerification"] = relationship(back_populates="audit_logs")
