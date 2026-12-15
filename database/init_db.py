"""Database initialization, schema creation, and dataset seeding."""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import selectinload

from config import DB_NAME, get_dev_test_accounts
from database.connection import get_db_session, get_engine, test_connection
from database.models import (
    AchievementVerification,
    AchievementVerificationAudit,
    Admin,
    Application,
    Base,
    Certification,
    Company,
    PlacementDrive,
    Student,
    StudentSkill,
)
from modules.achievements import review_achievement, submit_achievement
from modules.authentication import hash_password
from modules.eligibility import evaluate_eligibility
from utils.data_cleaning import (
    CAMPUS_PROCESSED_PATH,
    SYNTHETIC_PROCESSED_PATH,
    clean_all_datasets,
)

_dev_accounts = get_dev_test_accounts()
SEED_ADMIN_PASSWORD = _dev_accounts.get("admin", {}).get("password", "Admin@2026")
SEED_STUDENT_PASSWORD = _dev_accounts.get("student_btech", {}).get("password", "Student@2026")

FIRST_NAMES = [
    "Aarav", "Ananya", "Rohan", "Priya", "Vikram", "Sneha", "Aditya", "Kavya",
    "Siddharth", "Ishita", "Arjun", "Meera", "Karthik", "Divya", "Nikhil", "Pooja",
    "Rahul", "Neha", "Varun", "Riya", "Pranav", "Shreya", "Harsh", "Tanvi", "Dev",
]

LAST_NAMES = [
    "Sharma", "Verma", "Mehta", "Nair", "Reddy", "Iyer", "Joshi", "Menon",
    "Gupta", "Kapoor", "Patel", "Rao", "Kulkarni", "Desai", "Bhat", "Agarwal",
    "Saxena", "Malhotra", "Pillai", "Choudhary", "Bansal", "Mishra", "Sinha", "Tiwari",
]


def _make_realistic_name(index: int) -> tuple[str, str]:
    """Generate a deterministic, realistic full name and email slug."""
    first = FIRST_NAMES[index % len(FIRST_NAMES)]
    last = LAST_NAMES[(index // len(FIRST_NAMES)) % len(LAST_NAMES)]
    full_name = f"{first} {last}"
    if index == 0:
        email = f"{first.lower()}.{last.lower()}@university.edu"
    else:
        email = f"{first.lower()}.{last.lower()}{index + 1}@university.edu"
    return full_name, email


def ensure_database_exists() -> tuple[bool, str]:
    """Create the target PostgreSQL database if it does not already exist."""
    maintenance_engine = get_engine(database_name="postgres")
    try:
        with maintenance_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :db_name"),
                {"db_name": DB_NAME},
            ).scalar_one_or_none()
            if not exists:
                if not DB_NAME.replace("_", "").isalnum():
                    raise ValueError(f"Unsafe database name: {DB_NAME}")
                conn.execute(text(f'CREATE DATABASE "{DB_NAME}"'))
                return True, f"Created PostgreSQL database '{DB_NAME}'."
            return True, f"PostgreSQL database '{DB_NAME}' already exists."
    except Exception as exc:
        return False, f"Failed to verify/create database '{DB_NAME}': {exc}"
    finally:
        maintenance_engine.dispose()


def create_tables() -> None:
    """Create all normalized relational tables in PostgreSQL."""
    engine = get_engine()
    Base.metadata.create_all(bind=engine)


def _seed_admin(session) -> Admin:
    existing = session.execute(
        select(Admin).where(Admin.username == "admin")
    ).scalar_one_or_none()
    if existing is not None:
        existing.full_name = "Dr. Rajesh Kulkarni"
        existing.email = "rajesh.kulkarni@placementcell.edu"
        existing.password_hash = hash_password(SEED_ADMIN_PASSWORD)
        session.flush()
        return existing

    admin = Admin(
        username="admin",
        full_name="Dr. Rajesh Kulkarni",
        email="rajesh.kulkarni@placementcell.edu",
        password_hash=hash_password(SEED_ADMIN_PASSWORD),
        department="Training & Placement Cell",
        is_demo=True,
    )
    session.add(admin)
    session.flush()
    return admin


def _seed_students_from_datasets(
    session,
    *,
    synthetic_limit: int = 350,
    campus_limit: int = 215,
) -> list[Student]:
    """Import cleaned academic records into students, student_skills, and certifications."""
    existing_count = session.execute(select(func.count(Student.id))).scalar_one() or 0
    if existing_count > 0:
        return list(session.execute(select(Student).order_by(Student.id.asc())).scalars().all())

    if not SYNTHETIC_PROCESSED_PATH.exists() or not CAMPUS_PROCESSED_PATH.exists():
        clean_all_datasets()

    student_pw_hash = hash_password(SEED_STUDENT_PASSWORD)
    created_students: list[Student] = []

    if Path(SYNTHETIC_PROCESSED_PATH).exists():
        df_syn = pd.read_csv(SYNTHETIC_PROCESSED_PATH)
        sample_df = df_syn.sample(
            n=min(synthetic_limit, len(df_syn)), random_state=42
        ).reset_index(drop=True)

        grad_years = [2025, 2026, 2026, 2027]
        cert_catalog = [
            ("AWS Certified Cloud Practitioner", "Amazon Web Services"),
            ("Python for Data Science", "Coursera"),
            ("SQL & Relational Databases", "Oracle Academy"),
            ("Full-Stack Web Engineering", "freeCodeCamp"),
            ("Machine Learning Specialization", "DeepLearning.AI"),
        ]

        for idx, row in sample_df.iterrows():
            seq = idx + 1
            roll_no = f"26BT{seq:04d}"
            full_name, email = _make_realistic_name(idx)
            is_placed = bool(int(row["placement_status"]) == 1)
            pkg = (
                round(float(row["salary_package_lpa"]), 2)
                if is_placed and pd.notna(row["salary_package_lpa"])
                else None
            )
            grad_year = grad_years[idx % len(grad_years)]
            student = Student(
                roll_number=roll_no,
                full_name=full_name,
                email=email,
                password_hash=student_pw_hash,
                branch=str(row["branch"]),
                college_tier=str(row["college_tier"]),
                cgpa=round(float(row["cgpa"]), 2),
                graduation_year=grad_year,
                backlogs=int(row["backlogs"]),
                aptitude_score=round(float(row["aptitude_score"]), 2),
                internships_count=int(row["internships"]),
                projects_count=int(row["projects_count"]),
                hackathons_count=int(row["hackathons"]),
                work_experience=bool(int(row["internships"]) > 0),
                is_placed=is_placed,
                placed_package_lpa=pkg,
                source_dataset="btech_cohort",
                is_demo=True,
            )
            session.add(student)
            session.flush()

            skill_pairs = [
                ("Coding", float(row["coding_skills"])),
                ("DSA", float(row["dsa_score"])),
                ("Communication", float(row["communication_skills"])),
                ("Machine Learning", float(row["ml_knowledge"])),
                ("System Design", float(row["system_design"])),
            ]
            for s_name, s_score in skill_pairs:
                if s_score >= 8.0:
                    level = "Advanced"
                elif s_score >= 5.0:
                    level = "Intermediate"
                else:
                    level = "Beginner"
                session.add(
                    StudentSkill(
                        student_id=student.id,
                        skill_name=s_name,
                        proficiency_score=round(s_score, 2),
                        proficiency_level=level,
                    )
                )

            cert_count = min(int(row["certifications"]), len(cert_catalog))
            for c_idx in range(cert_count):
                title, org = cert_catalog[(idx + c_idx) % len(cert_catalog)]
                session.add(
                    Certification(
                        student_id=student.id,
                        title=title,
                        issuing_organization=org,
                        credential_id=f"CERT-{roll_no}-{c_idx + 1}",
                        issue_year=grad_year - 1,
                    )
                )
            created_students.append(student)

    if Path(CAMPUS_PROCESSED_PATH).exists():
        df_cmp = pd.read_csv(CAMPUS_PROCESSED_PATH).head(campus_limit).reset_index(drop=True)
        offset = synthetic_limit
        for idx, row in df_cmp.iterrows():
            sl_no = int(row["sl_no"])
            roll_no = f"25PG{sl_no:04d}"
            full_name, email = _make_realistic_name(offset + idx)
            if idx == 0:
                email = "rohan.mehta@university.edu"
                full_name = "Rohan Mehta"
            is_placed = str(row["status"]).strip().lower() == "placed"
            pkg_lpa = (
                round(float(row["salary"]) / 100000.0, 2)
                if is_placed and pd.notna(row["salary"])
                else None
            )
            degree_p = float(row["degree_p"])
            equiv_cgpa = round(min(10.0, max(0.0, degree_p / 10.0)), 2)
            has_workex = str(row["workex"]).strip().lower() == "yes"
            grad_year = 2025 if idx % 2 == 0 else 2026

            student = Student(
                roll_number=roll_no,
                full_name=full_name,
                email=email,
                password_hash=student_pw_hash,
                branch=str(row["degree_t"]),
                cgpa=equiv_cgpa,
                graduation_year=grad_year,
                backlogs=0 if degree_p >= 60.0 else 1,
                gender=str(row["gender"]),
                ssc_percentage=round(float(row["ssc_p"]), 2),
                hsc_percentage=round(float(row["hsc_p"]), 2),
                degree_percentage=round(degree_p, 2),
                aptitude_score=round(float(row["etest_p"]), 2),
                internships_count=1 if has_workex else 0,
                projects_count=2 if degree_p >= 65.0 else 1,
                hackathons_count=0,
                work_experience=has_workex,
                is_placed=is_placed,
                placed_package_lpa=pkg_lpa,
                source_dataset="pg_cohort",
                is_demo=True,
            )
            session.add(student)
            session.flush()

            session.add(
                StudentSkill(
                    student_id=student.id,
                    skill_name=f"{row['specialisation']} Analytics",
                    proficiency_score=round(min(10.0, float(row["mba_p"]) / 10.0), 2),
                    proficiency_level="Intermediate",
                )
            )
            session.add(
                StudentSkill(
                    student_id=student.id,
                    skill_name="Employability Aptitude",
                    proficiency_score=round(min(10.0, float(row["etest_p"]) / 10.0), 2),
                    proficiency_level="Advanced" if float(row["etest_p"]) >= 80 else "Intermediate",
                )
            )
            created_students.append(student)

    session.flush()
    return created_students


def _seed_companies_drives_applications(session, admin: Admin) -> None:
    """Create realistic recruiting companies, placement drives, and applications."""
    existing_companies = session.execute(select(func.count(Company.id))).scalar_one() or 0
    if existing_companies > 0:
        legacy_2025_drive = session.execute(
            select(PlacementDrive)
            .join(Company)
            .where(
                Company.name == "InfraGrid Solutions",
                PlacementDrive.title == "Process & Operations Analyst — 2025 Batch",
                PlacementDrive.is_demo.is_(True),
                PlacementDrive.eligible_branches == "CE,CHE,ME,EE,Comm&Mgmt",
            )
        ).scalar_one_or_none()
        if legacy_2025_drive is not None:
            legacy_2025_drive.eligible_branches = "ALL"
        return

    companies_data = [
        {
            "name": "NovaTech Systems",
            "industry": "Software & Cloud",
            "location": "Bengaluru, India",
            "website": "https://novatechsystems.in",
            "description": "Enterprise cloud architecture and distributed platform engineering.",
        },
        {
            "name": "FinPulse Analytics",
            "industry": "FinTech & Analytics",
            "location": "Mumbai, India",
            "website": "https://finpulseanalytics.in",
            "description": "Quantitative financial modeling, risk analytics, and payment platforms.",
        },
        {
            "name": "CloudScale India",
            "industry": "Cloud Infrastructure",
            "location": "Hyderabad, India",
            "website": "https://cloudscale.in",
            "description": "High-availability SaaS infrastructure and DevOps automation.",
        },
        {
            "name": "AeroCore Engineering",
            "industry": "Core Engineering",
            "location": "Pune, India",
            "website": "https://aerocore.in",
            "description": "Precision mechanical, electrical, and embedded systems engineering.",
        },
        {
            "name": "QuantumEdge AI",
            "industry": "Artificial Intelligence",
            "location": "Bengaluru, India",
            "website": "https://quantumedge.ai",
            "description": "Applied machine learning, computer vision, and enterprise AI systems.",
        },
        {
            "name": "InfraGrid Solutions",
            "industry": "Infrastructure & Energy",
            "location": "Chennai, India",
            "website": "https://infragrid.in",
            "description": "Industrial automation, civil infrastructure, and energy systems.",
        },
    ]

    companies_by_name: dict[str, Company] = {}
    for item in companies_data:
        company = Company(**item, is_demo=True)
        session.add(company)
        session.flush()
        companies_by_name[company.name] = company

    today = date.today()
    drives_data = [
        {
            "company": "NovaTech Systems",
            "title": "Software Engineer — Campus Drive 2026",
            "job_role": "Software Development Engineer",
            "package_lpa": 14.50,
            "min_cgpa": 7.00,
            "max_backlogs": 0,
            "eligible_branches": "CSE,IT,ECE",
            "eligible_graduation_year": 2026,
            "min_internships": 0,
            "min_aptitude_score": 55.0,
            "required_skills": "Coding,DSA",
            "drive_date": today + timedelta(days=25),
            "application_deadline": today + timedelta(days=18),
            "status": "Open",
            "description": "Full-time backend and distributed platform engineering role.",
        },
        {
            "company": "FinPulse Analytics",
            "title": "Business & Data Analyst — 2026 Batch",
            "job_role": "Data & Business Analyst",
            "package_lpa": 10.25,
            "min_cgpa": 6.50,
            "max_backlogs": 1,
            "eligible_branches": "ALL",
            "eligible_graduation_year": 2026,
            "min_internships": 0,
            "min_aptitude_score": 50.0,
            "required_skills": None,
            "drive_date": today + timedelta(days=30),
            "application_deadline": today + timedelta(days=21),
            "status": "Open",
            "description": "Analytical consulting, SQL reporting, and risk modeling graduate role.",
        },
        {
            "company": "CloudScale India",
            "title": "Cloud Reliability Engineer — 2026 Batch",
            "job_role": "Site Reliability Engineer",
            "package_lpa": 12.00,
            "min_cgpa": 6.80,
            "max_backlogs": 0,
            "eligible_branches": "CSE,IT,ECE,EE",
            "eligible_graduation_year": 2026,
            "min_internships": 1,
            "min_aptitude_score": 60.0,
            "required_skills": "Coding,System Design",
            "drive_date": today + timedelta(days=35),
            "application_deadline": today + timedelta(days=24),
            "status": "Open",
            "description": "Cloud automation, Kubernetes operations, and production reliability.",
        },
        {
            "company": "AeroCore Engineering",
            "title": "Graduate Engineer Trainee — 2026 Batch",
            "job_role": "Graduate Engineer Trainee",
            "package_lpa": 8.75,
            "min_cgpa": 6.00,
            "max_backlogs": 1,
            "eligible_branches": "ME,EE,ECE,CE",
            "eligible_graduation_year": 2026,
            "min_internships": 0,
            "min_aptitude_score": 45.0,
            "required_skills": None,
            "drive_date": today + timedelta(days=40),
            "application_deadline": today + timedelta(days=28),
            "status": "Open",
            "description": "Core engineering rotation across R&D, embedded controls, and plant ops.",
        },
        {
            "company": "QuantumEdge AI",
            "title": "Associate ML Engineer — 2027 Batch",
            "job_role": "Machine Learning Engineer",
            "package_lpa": 16.00,
            "min_cgpa": 7.50,
            "max_backlogs": 0,
            "eligible_branches": "CSE,IT,ECE",
            "eligible_graduation_year": 2027,
            "min_internships": 1,
            "min_aptitude_score": 65.0,
            "required_skills": "Coding,Machine Learning",
            "drive_date": today + timedelta(days=45),
            "application_deadline": today + timedelta(days=32),
            "status": "Open",
            "description": "Pre-placement ML engineering track for 2027 graduating cohort.",
        },
        {
            "company": "InfraGrid Solutions",
            "title": "Process & Operations Analyst — 2025 Batch",
            "job_role": "Operations Engineer",
            "package_lpa": 7.80,
            "min_cgpa": 6.00,
            "max_backlogs": 2,
            "eligible_branches": "ALL",
            "eligible_graduation_year": 2025,
            "min_internships": 0,
            "min_aptitude_score": 40.0,
            "required_skills": None,
            "drive_date": today + timedelta(days=20),
            "application_deadline": today + timedelta(days=14),
            "status": "Open",
            "description": "Industrial operations, supply chain, and plant process management.",
        },
        {
            "company": "FinPulse Analytics",
            "title": "Management Trainee — Spring Cycle 2025",
            "job_role": "Management Trainee",
            "package_lpa": 6.50,
            "min_cgpa": 5.80,
            "max_backlogs": 1,
            "eligible_branches": "Comm&Mgmt,Sci&Tech,Others",
            "eligible_graduation_year": 2025,
            "min_internships": 0,
            "min_aptitude_score": 50.0,
            "required_skills": None,
            "drive_date": today - timedelta(days=10),
            "application_deadline": today - timedelta(days=18),
            "status": "Completed",
            "description": "Completed campus recruitment cycle for management graduates.",
        },
    ]

    drives: list[PlacementDrive] = []
    for d in drives_data:
        comp = companies_by_name[d["company"]]
        drive = PlacementDrive(
            company_id=comp.id,
            title=d["title"],
            job_role=d["job_role"],
            package_lpa=d["package_lpa"],
            min_cgpa=d["min_cgpa"],
            max_backlogs=d["max_backlogs"],
            eligible_branches=d["eligible_branches"],
            eligible_graduation_year=d["eligible_graduation_year"],
            min_internships=d["min_internships"],
            min_aptitude_score=d["min_aptitude_score"],
            required_skills=d["required_skills"],
            drive_date=d["drive_date"],
            application_deadline=d["application_deadline"],
            status=d["status"],
            description=d["description"],
            created_by_admin_id=admin.id,
            is_demo=True,
        )
        session.add(drive)
        session.flush()
        drives.append(drive)

    students = (
        session.execute(
            select(Student)
            .options(selectinload(Student.skills))
            .order_by(Student.id.asc())
        )
        .scalars()
        .all()
    )
    statuses = ["Applied", "Shortlisted", "Interviewing", "Selected", "Rejected"]
    remarks_by_status = {
        "Applied": "Application submitted; awaiting screening.",
        "Shortlisted": "Cleared online aptitude & resume screening.",
        "Interviewing": "Scheduled for technical & HR interview panel.",
        "Selected": "Final offer extended by recruiting team.",
        "Rejected": "Did not meet final interview evaluation cutoff.",
    }

    app_count = 0
    for drive in drives:
        per_drive = 0
        for student in students:
            if per_drive >= 14:
                break
            if drive.status == "Open":
                elig = evaluate_eligibility(student, drive, reference_date=today)
                is_ok = elig.is_eligible
            else:
                is_ok = (
                    float(student.cgpa) >= float(drive.min_cgpa)
                    and int(student.backlogs) <= int(drive.max_backlogs)
                    and int(student.graduation_year) == int(drive.eligible_graduation_year)
                )
            if not is_ok:
                continue

            chosen_status = statuses[(app_count + per_drive) % len(statuses)]
            if drive.status == "Completed" and chosen_status == "Applied":
                chosen_status = "Selected"

            session.add(
                Application(
                    student_id=student.id,
                    drive_id=drive.id,
                    status=chosen_status,
                    eligibility_verified=True,
                    remarks=remarks_by_status[chosen_status],
                    is_demo=True,
                )
            )
            per_drive += 1
            app_count += 1

    session.flush()


def _build_demo_certificate_png(
    student_name: str,
    roll_number: str,
    title: str,
    organization: str,
    category: str,
    completion_dt: date,
    cert_id: str | None,
) -> bytes:
    """Generate a clean sample certificate PNG image for seeded demo verifications."""
    img = Image.new("RGB", (920, 580), color=(248, 250, 252))
    draw = ImageDraw.Draw(img)
    draw.rectangle([18, 18, 902, 562], outline=(15, 41, 66), width=6)
    draw.rectangle([32, 32, 888, 548], outline=(29, 78, 216), width=2)
    draw.rectangle([32, 32, 888, 118], fill=(15, 41, 66))
    draw.text((64, 62), f"{organization.upper()}  |  OFFICIAL {category.upper()} RECORD", fill=(255, 255, 255))
    draw.text((64, 155), "CERTIFICATE OF ACHIEVEMENT", fill=(29, 78, 216))
    draw.text((64, 210), f"Awarded to: {student_name} ({roll_number})", fill=(15, 41, 66))
    draw.text((64, 260), f"Achievement: {title}", fill=(30, 41, 59))
    draw.text((64, 310), f"Issuing Organization: {organization}", fill=(51, 65, 85))
    draw.text((64, 355), f"Completion Date: {completion_dt.isoformat()}", fill=(51, 65, 85))
    if cert_id:
        draw.text((64, 400), f"Credential ID: {cert_id}", fill=(51, 65, 85))
    draw.line([(64, 465), (856, 465)], fill=(203, 213, 225), width=2)
    draw.text((64, 488), "Sample document generated for Placement Drive Management System demo", fill=(100, 116, 139))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _build_demo_certificate_pdf(
    student_name: str,
    title: str,
    organization: str,
    completion_dt: date,
) -> bytes:
    """Generate a valid minimal PDF certificate document for demo verification records."""
    safe = lambda s: s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    text_stream = (
        "BT\n"
        "/F1 18 Tf\n"
        "50 740 Td\n"
        f"({safe(organization)} - Official Document) Tj\n"
        "/F1 14 Tf\n"
        "0 -40 Td\n"
        f"(Recipient: {safe(student_name)}) Tj\n"
        "0 -28 Td\n"
        f"(Achievement: {safe(title)}) Tj\n"
        "0 -28 Td\n"
        f"(Completed: {completion_dt.isoformat()}) Tj\n"
        "ET\n"
    ).encode("latin-1", errors="replace")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(text_stream)} >>\nstream\n".encode("ascii") + text_stream + b"endstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def _seed_achievement_verifications(session, admin: Admin) -> None:
    """Seed realistic achievement verification submissions and review decisions if table is empty."""
    existing_count = (
        session.execute(select(func.count(AchievementVerification.verification_id))).scalar_one()
        or 0
    )
    if existing_count > 0:
        return

    btech_demo = session.execute(
        select(Student).where(Student.email == "aarav.sharma@university.edu")
    ).scalar_one_or_none()
    pg_demo = session.execute(
        select(Student).where(Student.email == "rohan.mehta@university.edu")
    ).scalar_one_or_none()
    other_students = list(
        session.execute(
            select(Student)
            .where(Student.email.notin_(["aarav.sharma@university.edu", "rohan.mehta@university.edu"]))
            .order_by(Student.id.asc())
            .limit(4)
        )
        .scalars()
        .all()
    )

    pool = [s for s in [btech_demo, pg_demo, *other_students] if s is not None]
    if not pool:
        return

    def _pick(idx: int) -> Student:
        return pool[idx % len(pool)]

    today = date.today()
    demo_specs = [
        {
            "student": _pick(0),
            "category": "Certification",
            "title": "AWS Certified Cloud Practitioner",
            "organization": "Amazon Web Services",
            "completion_date": today - timedelta(days=95),
            "certificate_id": "AWS-CCP-2026-8841",
            "verification_url": "https://aws.amazon.com/verification/AWS-CCP-2026-8841",
            "student_notes": "Completed AWS Cloud Practitioner CLF-C02 exam.",
            "ext": "png",
            "action": "Verify",
            "method": "Official credential verification URL",
            "remarks": "Credential confirmed directly via official AWS verification registry.",
        },
        {
            "student": _pick(0),
            "category": "Internship",
            "title": "Backend Platform Engineering Intern",
            "organization": "NovaTech Systems",
            "completion_date": today - timedelta(days=45),
            "certificate_id": "NTS-INT-2026-119",
            "verification_url": None,
            "student_notes": "8-week summer internship working on FastAPI & PostgreSQL microservices.",
            "ext": "pdf",
            "action": None,
            "method": None,
            "remarks": None,
        },
        {
            "student": _pick(0),
            "category": "Hackathon",
            "title": "Smart India Hackathon — Grand Finalist",
            "organization": "Ministry of Education Innovation Cell",
            "completion_date": today - timedelta(days=60),
            "certificate_id": "SIH-2026-GF-302",
            "verification_url": "https://sih.gov.in/verify/SIH-2026-GF-302",
            "student_notes": "Team Lead for campus placement automation track.",
            "ext": "png",
            "action": "Request More Information",
            "method": "QR code verification",
            "remarks": "Please upload a clearer scan showing the bottom-right verification QR code.",
        },
        {
            "student": _pick(1),
            "category": "Internship",
            "title": "Business & Risk Analytics Intern",
            "organization": "FinPulse Analytics",
            "completion_date": today - timedelta(days=75),
            "certificate_id": "FPA-2026-4412",
            "verification_url": None,
            "student_notes": "Completed 12-week PG analytics internship in Mumbai.",
            "ext": "png",
            "action": "Verify",
            "method": "Issuing organization confirmation",
            "remarks": "Confirmed internship tenure and completion letter with FinPulse HR.",
        },
        {
            "student": _pick(1),
            "category": "Certification",
            "title": "Google Cloud Digital Leader",
            "organization": "Google Cloud",
            "completion_date": today - timedelta(days=30),
            "certificate_id": "GCP-DL-77210",
            "verification_url": "https://www.credential.net/77210",
            "student_notes": "Cloud strategy and data governance certification.",
            "ext": "pdf",
            "action": None,
            "method": None,
            "remarks": None,
        },
        {
            "student": _pick(2),
            "category": "Hackathon",
            "title": "National FinTech Ideathon — 1st Runner Up",
            "organization": "NPCI & IIT Madras",
            "completion_date": today - timedelta(days=110),
            "certificate_id": "NPCI-FIN-2026-09",
            "verification_url": None,
            "student_notes": "Built real-time UPI fraud anomaly scoring prototype.",
            "ext": "png",
            "action": "Verify",
            "method": "Manual certificate review",
            "remarks": "Signed certificate details, seal, and event roster verified manually.",
        },
        {
            "student": _pick(3),
            "category": "Certification",
            "title": "Oracle Database SQL Certified Associate",
            "organization": "Oracle Academy",
            "completion_date": today - timedelta(days=52),
            "certificate_id": "ORA-SQL-55901",
            "verification_url": "https://catalog-education.oracle.com/verify/ORA-SQL-55901",
            "student_notes": "Completed SQL fundamentals and query tuning certification.",
            "ext": "png",
            "action": "Verify",
            "method": "Certificate ID verification",
            "remarks": "Certificate ID validated against Oracle Academy issuance format.",
        },
        {
            "student": _pick(4),
            "category": "Other",
            "title": "Open Source Campus Maintainer Fellowship",
            "organization": "Campus Tech Society",
            "completion_date": today - timedelta(days=20),
            "certificate_id": None,
            "verification_url": None,
            "student_notes": "Maintained campus open-source portal repositories.",
            "ext": "png",
            "action": "Reject",
            "method": "Manual certificate review",
            "remarks": "Submitted document lacks faculty advisor signature and verifiable event dates.",
        },
    ]

    for idx, spec in enumerate(demo_specs, start=1):
        stu: Student = spec["student"]
        if spec["ext"] == "pdf":
            doc_bytes = _build_demo_certificate_pdf(
                stu.full_name,
                spec["title"],
                spec["organization"],
                spec["completion_date"],
            )
            doc_name = f"demo_achievement_{idx}.pdf"
        else:
            doc_bytes = _build_demo_certificate_png(
                stu.full_name,
                stu.roll_number,
                spec["title"],
                spec["organization"],
                spec["category"],
                spec["completion_date"],
                spec["certificate_id"],
            )
            doc_name = f"demo_achievement_{idx}.png"

        ok_sub, _, rec = submit_achievement(
            session,
            student_id=stu.id,
            achievement_type=spec["category"],
            title=spec["title"],
            organization=spec["organization"],
            completion_date=spec["completion_date"],
            certificate_id=spec["certificate_id"],
            verification_url=spec["verification_url"],
            document_name=doc_name,
            document_bytes=doc_bytes,
            student_notes=spec["student_notes"],
        )
        if ok_sub and rec is not None and spec["action"] is not None:
            review_achievement(
                session,
                verification_id=rec.verification_id,
                admin_id=admin.id,
                action=spec["action"],
                verification_method=spec["method"],
                admin_remarks=spec["remarks"],
            )

    session.flush()


def initialize_database(
    *, seed_demo_data: bool = True, refresh_seed: bool = False
) -> dict[str, object]:
    """Ensure DB exists, create all tables, clean datasets, and seed initial records."""
    ok_db, db_msg = ensure_database_exists()
    if not ok_db:
        raise RuntimeError(db_msg)

    ok_conn, conn_msg = test_connection()
    if not ok_conn:
        raise RuntimeError(
            f"Connected to postgres maintenance DB, but failed on {DB_NAME}: {conn_msg}"
        )

    create_tables()

    if refresh_seed:
        with get_db_session() as session:
            session.execute(delete(Application).where(Application.is_demo.is_(True)))
            session.execute(delete(PlacementDrive).where(PlacementDrive.is_demo.is_(True)))
            session.execute(delete(Company).where(Company.is_demo.is_(True)))
            session.execute(delete(Student).where(Student.is_demo.is_(True)))
            session.flush()

    if seed_demo_data:
        if not SYNTHETIC_PROCESSED_PATH.exists() or not CAMPUS_PROCESSED_PATH.exists():
            clean_all_datasets()
        with get_db_session() as session:
            admin = _seed_admin(session)
            students = _seed_students_from_datasets(session)
            _seed_companies_drives_applications(session, admin)
            _seed_achievement_verifications(session, admin)
            return {
                "database_message": db_msg,
                "connection_version": conn_msg,
                "students_in_db": session.execute(select(func.count(Student.id))).scalar_one(),
                "companies_in_db": session.execute(select(func.count(Company.id))).scalar_one(),
                "drives_in_db": session.execute(select(func.count(PlacementDrive.id))).scalar_one(),
                "applications_in_db": session.execute(
                    select(func.count(Application.id))
                ).scalar_one(),
                "achievements_in_db": session.execute(
                    select(func.count(AchievementVerification.verification_id))
                ).scalar_one(),
                "seeded_batch_count": len(students),
            }

    return {"database_message": db_msg, "connection_version": conn_msg}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Initialize PostgreSQL placement_management DB.")
    parser.add_argument(
        "--schema-only",
        action="store_true",
        help="Create database and tables without seeding records.",
    )
    parser.add_argument(
        "--refresh-seed",
        action="store_true",
        help="Refresh initial seeded records without removing manually registered users.",
    )
    args = parser.parse_args()
    result = initialize_database(
        seed_demo_data=not args.schema_only,
        refresh_seed=args.refresh_seed,
    )
    for k, v in result.items():
        print(f"{k}: {v}")
