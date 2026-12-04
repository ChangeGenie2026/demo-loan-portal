"""Submitting a loan application: validate the form, store it, have it scored."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass

import httpx

from . import db
from .underwriting import UnderwritingUnavailableError, request_score

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
STATUS_FOR = {"approve": "approved", "refer": "referred", "decline": "declined"}


class InvalidApplicationError(ValueError):
    """The form has missing or invalid fields.

    Attributes:
        errors: A message per field.
    """

    def __init__(self, errors: dict[str, str]) -> None:
        super().__init__("; ".join(f"{k}: {v}" for k, v in errors.items()))
        self.errors = errors


@dataclass(frozen=True)
class ApplicationForm:
    """The fields of the application form, validated."""

    applicant: str
    applicant_email: str
    annual_income_cents: int
    amount_cents: int
    term_months: int


def _whole_number(raw: str, low: int, high: int) -> int | None:
    value = raw.strip()
    if not value.isdigit():
        return None
    number = int(value)
    return number if low <= number <= high else None


def parse_form(fields: Mapping[str, str]) -> ApplicationForm:
    """Validate the submitted form.

    Raises:
        InvalidApplicationError: With a message per bad field.
    """
    errors: dict[str, str] = {}
    applicant = fields.get("applicant", "").strip()
    if not 1 <= len(applicant) <= 200:
        errors["applicant"] = "Enter the applicant's full name."
    email = fields.get("applicant_email", "").strip()
    if not EMAIL.match(email) or len(email) > 254:
        errors["applicant_email"] = "Enter a valid email address."
    income = _whole_number(fields.get("annual_income", ""), 0, 10_000_000)
    if income is None:
        errors["annual_income"] = "Enter the yearly income in whole dollars."
    amount = _whole_number(fields.get("amount", ""), 1, 1_000_000)
    if amount is None:
        errors["amount"] = "Enter an amount from 1 to 1,000,000 dollars."
    term = _whole_number(fields.get("term_months", ""), 6, 360)
    if term is None:
        errors["term_months"] = "Enter a term from 6 to 360 months."
    if errors or income is None or amount is None or term is None:
        raise InvalidApplicationError(errors)
    return ApplicationForm(applicant, email, income * 100, amount * 100, term)


async def submit_application(
    conn: sqlite3.Connection,
    client: httpx.AsyncClient,
    underwriting_url: str,
    form: ApplicationForm,
) -> db.Application:
    """Store the application, then record underwriting's decision.

    If underwriting can't be reached, the application waits as pending_review.
    """
    application_id = db.insert_application(
        conn,
        form.applicant,
        form.applicant_email,
        form.annual_income_cents,
        form.amount_cents,
        form.term_months,
    )
    try:
        score = await request_score(
            client,
            underwriting_url,
            application_id=application_id,
            applicant=form.applicant,
            annual_income_cents=form.annual_income_cents,
            amount_cents=form.amount_cents,
            term_months=form.term_months,
        )
    except UnderwritingUnavailableError:
        db.set_decision(conn, application_id, "pending_review", None)
    else:
        db.set_decision(
            conn, application_id, STATUS_FOR.get(score.decision, "referred"), score.score
        )
    application = db.get_application(conn, application_id)
    if application is None:
        raise RuntimeError("The application was not stored.")
    return application
