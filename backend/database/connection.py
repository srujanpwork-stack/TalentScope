"""Database connection, engine management, and schema initialization."""

from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine

logger = logging.getLogger("talentscope.db")

DEFAULT_DATABASE_URL = (
    "postgresql+psycopg2://talentscope:talentscope_dev_password@localhost:5432/talentscope"
)

_engine: Engine | None = None


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        url = get_database_url()
        connect_args = {"connect_timeout": 10} if url.startswith("postgresql") else {}
        _engine = create_engine(
            url,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20,
            future=True,
            connect_args=connect_args,
        )
    return _engine


@contextmanager
def get_connection() -> Generator[Connection, None, None]:
    engine = get_engine()
    with engine.begin() as conn:
        yield conn


def check_connection() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.warning("Database connection check failed: %s", exc)
        return False


def init_schema() -> None:
    """Execute schema.sql idempotently."""
    schema_path = Path(__file__).parent / "schema.sql"
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema file not found at {schema_path}")

    sql_text = schema_path.read_text(encoding="utf-8")
    raw_conn = get_engine().raw_connection()
    try:
        with raw_conn.cursor() as cur:
            cur.execute(sql_text)
        raw_conn.commit()
        logger.info("Database schema verified successfully.")
    except Exception:
        raw_conn.rollback()
        raise
    finally:
        raw_conn.close()

