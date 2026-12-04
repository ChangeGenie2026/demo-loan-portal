"""Client for the underwriting API."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

log = logging.getLogger(__name__)
TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class Score:
    """Underwriting's answer."""

    score: int
    decision: str


class UnderwritingUnavailableError(Exception):
    """Underwriting could not be reached or answered with an error."""


def applicant_id(application_id: int) -> str:
    """How underwriting knows the applicant of an application."""
    return f"APP-{application_id}"


async def request_score(
    client: httpx.AsyncClient,
    base_url: str,
    *,
    application_id: int,
    applicant: str,
    annual_income_cents: int,
    amount_cents: int,
    term_months: int,
) -> Score:
    """Ask underwriting to score an application.

    Raises:
        UnderwritingUnavailableError: If underwriting fails or can't be reached.
    """
    payload = {
        "applicant_id": applicant_id(application_id),
        "full_name": applicant,
        "annual_income_cents": annual_income_cents,
        "amount_cents": amount_cents,
        "term_months": term_months,
    }
    try:
        response = await client.post(
            base_url.rstrip("/") + "/score", json=payload, timeout=TIMEOUT_SECONDS
        )
        response.raise_for_status()
        body = response.json()
        return Score(int(body["score"]), str(body["decision"]))
    except (httpx.HTTPError, ValueError, KeyError) as e:
        log.warning("underwriting unavailable: %s", type(e).__name__)
        raise UnderwritingUnavailableError from e
