"""Data inspection, cleaning, validation, and standardization for Kaggle placement datasets."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from config import PROCESSED_DATA_DIR, RAW_DATA_DIR
from utils.validators import standardize_branch

SYNTHETIC_RAW_PATH = (
    RAW_DATA_DIR / "student_placement_prediction" / "student_placement_synthetic.csv"
)
CAMPUS_RAW_PATH = (
    RAW_DATA_DIR / "campus_recruitment" / "Placement_Data_Full_Class.csv"
)

SYNTHETIC_PROCESSED_PATH = PROCESSED_DATA_DIR / "student_placement_cleaned.csv"
CAMPUS_PROCESSED_PATH = PROCESSED_DATA_DIR / "campus_recruitment_cleaned.csv"

EXPECTED_SYNTHETIC_COLUMNS = [
    "branch",
    "college_tier",
    "cgpa",
    "backlogs",
    "coding_skills",
    "dsa_score",
    "aptitude_score",
    "communication_skills",
    "ml_knowledge",
    "system_design",
    "internships",
    "projects_count",
    "certifications",
    "hackathons",
    "open_source_contributions",
    "extracurriculars",
    "placement_status",
    "salary_package_lpa",
]

EXPECTED_CAMPUS_COLUMNS = [
    "sl_no",
    "gender",
    "ssc_p",
    "ssc_b",
    "hsc_p",
    "hsc_b",
    "hsc_s",
    "degree_p",
    "degree_t",
    "workex",
    "etest_p",
    "specialisation",
    "mba_p",
    "status",
    "salary",
]


@dataclass
class CleaningReport:
    """Summary metrics produced by cleaning a single CSV dataset."""

    dataset_name: str
    raw_path: str
    processed_path: str
    raw_rows: int
    duplicates_removed: int
    invalid_rows_removed: int
    cleaned_rows: int
    columns: list[str]


def _verify_columns(df: pd.DataFrame, expected: list[str], name: str) -> None:
    """Ensure all expected columns exist without inventing missing schema fields."""
    missing = [col for col in expected if col not in df.columns]
    if missing:
        raise ValueError(f"{name} is missing expected columns: {missing}")


def clean_synthetic_placement_dataset(
    raw_path: Path = SYNTHETIC_RAW_PATH,
    output_path: Path = SYNTHETIC_PROCESSED_PATH,
) -> CleaningReport:
    """Clean and validate student_placement_synthetic.csv while preserving raw data."""
    if not raw_path.exists():
        raise FileNotFoundError(f"Raw dataset not found: {raw_path}")

    df = pd.read_csv(raw_path)
    _verify_columns(df, EXPECTED_SYNTHETIC_COLUMNS, "student_placement_synthetic.csv")
    df = df[EXPECTED_SYNTHETIC_COLUMNS].copy()
    raw_rows = len(df)

    # Strip whitespace and standardize categorical fields
    df["branch"] = df["branch"].astype(str).str.strip().map(standardize_branch)
    df["college_tier"] = df["college_tier"].astype(str).str.strip()

    # Coerce numeric columns safely
    numeric_cols = [
        "cgpa",
        "backlogs",
        "coding_skills",
        "dsa_score",
        "aptitude_score",
        "communication_skills",
        "ml_knowledge",
        "system_design",
        "internships",
        "projects_count",
        "certifications",
        "hackathons",
        "open_source_contributions",
        "extracurriculars",
        "placement_status",
        "salary_package_lpa",
    ]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Drop exact duplicates
    before_dedup = len(df)
    df = df.drop_duplicates()
    duplicates_removed = before_dedup - len(df)

    # Validate required fields and domain ranges
    valid_mask = (
        df["branch"].ne("")
        & df["college_tier"].isin(["Tier-1", "Tier-2", "Tier-3"])
        & df["cgpa"].between(0.0, 10.0)
        & df["backlogs"].between(0, 30)
        & df["coding_skills"].between(0.0, 10.0)
        & df["dsa_score"].between(0.0, 10.0)
        & df["aptitude_score"].between(0.0, 100.0)
        & df["communication_skills"].between(0.0, 10.0)
        & df["ml_knowledge"].between(0.0, 10.0)
        & df["system_design"].between(0.0, 10.0)
        & df["internships"].ge(0)
        & df["projects_count"].ge(0)
        & df["certifications"].ge(0)
        & df["hackathons"].ge(0)
        & df["open_source_contributions"].ge(0)
        & df["extracurriculars"].ge(0)
        & df["placement_status"].isin([0, 1])
    )
    # Placed students must have positive salary; unplaced students should have NaN salary
    salary_valid = (
        ((df["placement_status"] == 1) & df["salary_package_lpa"].gt(0))
        | ((df["placement_status"] == 0) & df["salary_package_lpa"].isna())
    )
    valid_mask = valid_mask & salary_valid

    invalid_rows_removed = int((~valid_mask).sum())
    df = df.loc[valid_mask].copy()

    int_cols = [
        "backlogs",
        "internships",
        "projects_count",
        "certifications",
        "hackathons",
        "open_source_contributions",
        "extracurriculars",
        "placement_status",
    ]
    for col in int_cols:
        df[col] = df[col].astype(int)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)

    return CleaningReport(
        dataset_name="student_placement_synthetic",
        raw_path=str(raw_path),
        processed_path=str(output_path),
        raw_rows=raw_rows,
        duplicates_removed=duplicates_removed,
        invalid_rows_removed=invalid_rows_removed,
        cleaned_rows=len(df),
        columns=list(df.columns),
    )


def clean_campus_recruitment_dataset(
    raw_path: Path = CAMPUS_RAW_PATH,
    output_path: Path = CAMPUS_PROCESSED_PATH,
) -> CleaningReport:
    """Clean and validate Placement_Data_Full_Class.csv while preserving raw data."""
    if not raw_path.exists():
        raise FileNotFoundError(f"Raw dataset not found: {raw_path}")

    df = pd.read_csv(raw_path)
    _verify_columns(df, EXPECTED_CAMPUS_COLUMNS, "Placement_Data_Full_Class.csv")
    df = df[EXPECTED_CAMPUS_COLUMNS].copy()
    raw_rows = len(df)

    string_cols = [
        "gender",
        "ssc_b",
        "hsc_b",
        "hsc_s",
        "degree_t",
        "workex",
        "specialisation",
        "status",
    ]
    for col in string_cols:
        df[col] = df[col].astype(str).str.strip()

    df["degree_t"] = df["degree_t"].map(standardize_branch)
    df["gender"] = df["gender"].str.upper()
    df["workex"] = df["workex"].str.title()
    df["status"] = df["status"].str.title()

    numeric_cols = ["sl_no", "ssc_p", "hsc_p", "degree_p", "etest_p", "mba_p", "salary"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    before_dedup = len(df)
    df = df.drop_duplicates(subset=[col for col in EXPECTED_CAMPUS_COLUMNS if col != "sl_no"])
    duplicates_removed = before_dedup - len(df)

    valid_mask = (
        df["sl_no"].notna()
        & df["gender"].isin(["M", "F"])
        & df["ssc_p"].between(0.0, 100.0)
        & df["hsc_p"].between(0.0, 100.0)
        & df["degree_p"].between(0.0, 100.0)
        & df["etest_p"].between(0.0, 100.0)
        & df["mba_p"].between(0.0, 100.0)
        & df["workex"].isin(["Yes", "No"])
        & df["status"].isin(["Placed", "Not Placed"])
        & (
            ((df["status"] == "Placed") & df["salary"].gt(0))
            | ((df["status"] == "Not Placed") & df["salary"].isna())
        )
    )
    invalid_rows_removed = int((~valid_mask).sum())
    df = df.loc[valid_mask].copy()
    df["sl_no"] = df["sl_no"].astype(int)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)

    return CleaningReport(
        dataset_name="campus_recruitment",
        raw_path=str(raw_path),
        processed_path=str(output_path),
        raw_rows=raw_rows,
        duplicates_removed=duplicates_removed,
        invalid_rows_removed=invalid_rows_removed,
        cleaned_rows=len(df),
        columns=list(df.columns),
    )


def clean_all_datasets() -> list[CleaningReport]:
    """Run cleaning for both Kaggle datasets and return reports."""
    return [
        clean_synthetic_placement_dataset(),
        clean_campus_recruitment_dataset(),
    ]


if __name__ == "__main__":
    reports = clean_all_datasets()
    for r in reports:
        print(
            f"[{r.dataset_name}] raw={r.raw_rows}, duplicates_removed={r.duplicates_removed}, "
            f"invalid_removed={r.invalid_rows_removed}, cleaned={r.cleaned_rows} -> {r.processed_path}"
        )
