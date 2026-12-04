"""Storage on SQLite for loan applications."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

SCHEMA = Path(__file__).resolve().parent / "schema.sql"


@dataclass(frozen=True)
class Application:
    """A loan application as stored."""

    id: int
    applicant: str
    applicant_email: str
    annual_income_cents: int
    amount_cents: int
    term_months: int
    status: str
    risk_score: int | None


def connect(path: str) -> sqlite3.Connection:
    """Open the database and create the table if it doesn't exist."""
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    return conn


def insert_application(
    conn: sqlite3.Connection,
    applicant: str,
    applicant_email: str,
    annual_income_cents: int,
    amount_cents: int,
    term_months: int,
) -> int:
    """Store a new application and return its ID."""
    cursor = conn.execute(
        "INSERT INTO applications (applicant, applicant_email, annual_income_cents, "
        "amount_cents, term_months) VALUES (?, ?, ?, ?, ?)",
        (applicant, applicant_email, annual_income_cents, amount_cents, term_months),
    )
    conn.commit()
    return int(cursor.lastrowid or 0)


def set_decision(
    conn: sqlite3.Connection, application_id: int, status: str, risk_score: int | None
) -> None:
    """Record underwriting's decision."""
    conn.execute(
        "UPDATE applications SET status = ?, risk_score = ? WHERE id = ?",
        (status, risk_score, application_id),
    )
    conn.commit()


_COLUMNS = (
    "SELECT id, applicant, applicant_email, annual_income_cents, amount_cents, term_months, "
    "status, risk_score FROM applications"
)


def get_application(conn: sqlite3.Connection, application_id: int) -> Application | None:
    """An application by ID, or None."""
    row = conn.execute(_COLUMNS + " WHERE id = ?", (application_id,)).fetchone()
    return None if row is None else Application(*row)


def list_applications(conn: sqlite3.Connection, limit: int = 50) -> list[Application]:
    """The newest applications first."""
    rows = conn.execute(_COLUMNS + " ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [Application(*row) for row in rows]
