"""PostgreSQL database connection and session management via SQLAlchemy."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from config import DB_NAME, get_database_url

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def get_engine(database_name: str | None = None) -> Engine:
    """Create or return the singleton SQLAlchemy engine for PostgreSQL."""
    global _engine
    if database_name is not None and database_name != DB_NAME:
        return create_engine(
            get_database_url(database_name),
            pool_pre_ping=True,
            future=True,
        )
    if _engine is None:
        _engine = create_engine(
            get_database_url(DB_NAME),
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            future=True,
        )
    return _engine


def reset_engine() -> None:
    """Dispose cached engine/sessionmaker (useful in tests or config reloads)."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None


def get_session_factory() -> sessionmaker[Session]:
    """Return a configured SQLAlchemy sessionmaker."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
    return _SessionLocal


@contextmanager
def get_db_session() -> Iterator[Session]:
    """Provide a transactional database session scope."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def test_connection(database_name: str | None = None) -> tuple[bool, str]:
    """Verify PostgreSQL connectivity and return status plus server version/error."""
    engine = None
    try:
        engine = get_engine(database_name)
        with engine.connect() as conn:
            version = conn.execute(text("SELECT version();")).scalar_one()
        return True, str(version)
    except Exception as exc:
        return False, str(exc)
    finally:
        if engine is not None and database_name is not None and database_name != DB_NAME:
            engine.dispose()
