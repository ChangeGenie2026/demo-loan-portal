"""Tests for the loan portal. Underwriting is faked with httpx's MockTransport."""

import json
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from loan_portal import db, pages
from loan_portal.applications import InvalidApplicationError, parse_form
from loan_portal.main import app

FORM = {
    "applicant": "Jordan Example",
    "applicant_email": "jordan@example.test",
    "annual_income": "60000",
    "amount": "12000",
    "term_months": "60",
}
Handler = Callable[[httpx.Request], httpx.Response]


def underwriting(decision: str = "approve", score: int = 82) -> Handler:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/score"
        body = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "assessment_id": 1,
                "applicant_id": body["applicant_id"],
                "score": score,
                "decision": decision,
            },
        )

    return handle


@pytest.fixture
def portal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Callable[[Handler], TestClient]]:
    monkeypatch.setenv("LOAN_PORTAL_DB", str(tmp_path / "portal.db"))
    monkeypatch.setenv("UNDERWRITING_URL", "http://underwriting.test")
    clients: list[TestClient] = []

    def start(handler: Handler) -> TestClient:
        client = TestClient(app).__enter__()
        app.state.http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        clients.append(client)
        return client

    yield start
    for client in clients:
        client.__exit__(None, None, None)


def test_submit_and_view(portal: Callable[[Handler], TestClient]) -> None:
    client = portal(underwriting())
    response = client.post("/applications", data=FORM, follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (303, "/applications/1")
    page = client.get("/applications/1").text
    assert "Jordan Example" in page and "approved" in page and "$12,000" in page
    listing = client.get("/applications").text
    assert '<a href="/applications/1">1</a>' in listing


@pytest.mark.parametrize(("decision", "status"), [("refer", "referred"), ("decline", "declined")])
def test_decisions(portal: Callable[[Handler], TestClient], decision: str, status: str) -> None:
    client = portal(underwriting(decision, 30))
    client.post("/applications", data=FORM)
    assert f'<dd id="status">{status}</dd>' in client.get("/applications/1").text


def test_underwriting_down_means_pending_review(portal: Callable[[Handler], TestClient]) -> None:
    client = portal(lambda request: httpx.Response(503))
    client.post("/applications", data=FORM)
    assert "pending_review" in client.get("/applications/1").text


def test_invalid_form_shows_errors_and_escapes(portal: Callable[[Handler], TestClient]) -> None:
    client = portal(underwriting())
    bad = {**FORM, "applicant": "<script>x</script>", "amount": "0", "applicant_email": "nope"}
    response = client.post("/applications", data=bad)
    assert response.status_code == 422
    assert "<script>" not in response.text and "&lt;script&gt;" in response.text
    assert "Enter a valid email address." in response.text


def test_pages_and_limits(portal: Callable[[Handler], TestClient]) -> None:
    client = portal(underwriting())
    assert client.get("/health").json() == {"status": "ok"}
    assert 'id="application-form"' in client.get("/applications/new").text
    assert client.get("/", follow_redirects=False).headers["location"] == "/applications"
    assert client.get("/applications/99").status_code == 404
    huge = client.post("/applications", content=b"a=" + b"x" * 20_000)
    assert huge.status_code == 413


def test_names_are_escaped_on_every_page(tmp_path: Path) -> None:
    conn = db.connect(str(tmp_path / "p.db"))
    app_id = db.insert_application(conn, "<b>Bold</b>", "b@example.test", 1, 100, 12)
    application = db.get_application(conn, app_id)
    assert application is not None
    assert "<b>Bold</b>" not in pages.application_detail(application)
    assert "<b>Bold</b>" not in pages.application_list([application])


@pytest.mark.parametrize(
    "change",
    [{"applicant": " "}, {"annual_income": "-5"}, {"term_months": "3"}, {"amount": "abc"}],
)
def test_parse_form_rejects(change: dict[str, str]) -> None:
    with pytest.raises(InvalidApplicationError) as caught:
        parse_form({**FORM, **change})
    assert caught.value.errors


def test_parse_form_converts_to_cents() -> None:
    form = parse_form(FORM)
    assert (form.annual_income_cents, form.amount_cents, form.term_months) == (
        6_000_000,
        1_200_000,
        60,
    )
