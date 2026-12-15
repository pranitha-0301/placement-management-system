# Placement Drive Management System

A full-stack campus **Placement Drive Management System** built with **Python**, **PostgreSQL**, **SQLAlchemy**, **Streamlit**, **Pandas/NumPy**, **Plotly**, and **Scikit-learn**.

## Features

- **Role-Based Authentication:** Separate Student and Admin login & registration using `bcrypt` password hashing.
- **Automated Eligibility Engine:** Evaluates minimum CGPA, maximum active backlogs, eligible branches, graduation year, minimum internships, aptitude score, required skills, and application deadlines. Ineligible students are blocked from applying with clear per-criterion explanations.
- **Student Dashboard:** View verified academic profile, update permitted profile fields, manage skills & certifications, see eligible drives first, apply with an optional recruiter message, and track application statuses.
- **Admin Dashboard:** Live PostgreSQL KPIs, student management, company & drive creation, eligibility rule configuration, application status pipeline updates, interactive Plotly analytics, and CSV report exports.
- **Kaggle Data Pipeline:** Preserves raw Kaggle CSVs under `data/raw/`, validates and standardizes records into `data/processed/`, and seeds PostgreSQL alongside clearly labelled `[DEMO]` company/drive/application records.

## Project Structure

```text
placement-management/
├── app.py
├── config.py
├── requirements.txt
├── .env.example
├── .gitignore
├── .streamlit/
│   └── config.toml
├── database/
│   ├── connection.py
│   ├── models.py
│   └── init_db.py
├── modules/
│   ├── authentication.py
│   ├── students.py
│   ├── companies.py
│   ├── placement_drives.py
│   ├── eligibility.py
│   ├── applications.py
│   └── analytics.py
├── data/
│   ├── raw/
│   └── processed/
├── utils/
│   ├── data_cleaning.py
│   ├── validators.py
│   └── ui_theme.py
├── pages/
│   ├── student_dashboard.py
│   └── admin_dashboard.py
└── tests/
    └── test_system.py
```

## Setup & Execution Commands (Windows PowerShell)

1. **Create a Python virtual environment**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Configure PostgreSQL**
   Ensure PostgreSQL (e.g., PostgreSQL 18) is running on `localhost:5432` with user `postgres`. The initialization script will automatically create the `placement_management` database if it does not exist.

4. **Configure environment variables**
   Copy `.env.example` to `.env` and set your PostgreSQL password:
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env`:
   ```env
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=placement_management
   DB_USER=postgres
   DB_PASSWORD=your_actual_postgres_password
   ```

5. **Download & clean Kaggle CSV datasets**
   Raw datasets are downloaded via Kaggle API (`suhanigupta04/student-placement-prediction-dataset` and `benroshan/factors-affecting-campus-placement`) into `data/raw/`, then cleaned into `data/processed/`:
   ```powershell
   python -m kaggle datasets download -d suhanigupta04/student-placement-prediction-dataset -p data\raw\student_placement_prediction --unzip
   python -m kaggle datasets download -d benroshan/factors-affecting-campus-placement -p data\raw\campus_recruitment --unzip
   python -m utils.data_cleaning
   ```

6. **Initialize PostgreSQL database tables & seed data**
   ```powershell
   python -m database.init_db
   ```

7. **Run automated tests**
   ```powershell
   pytest -v
   ```

8. **Launch the Streamlit application**
   ```powershell
   python -m streamlit run app.py
   ```
