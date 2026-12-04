"""HTTP routes of the loan portal.

Run:  uvicorn loan_portal.main:app --port 8000
Settings: LOAN_PORTAL_DB (SQLite path, default ./loan_portal.db) and UNDERWRITING_URL
(default http://localhost:8001).
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Annotated
from urllib.parse import parse_qs

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from . import db, pages
from .applications import InvalidApplicationError, parse_form, submit_application

MAX_FORM_BYTES = 10_000


@asynccontextmanager
async def lifespan(api: FastAPI) -> AsyncIterator[None]:
    """One HTTP client for calls to underwriting, closed when the app stops."""
    async with httpx.AsyncClient() as client:
        api.state.http = client
        yield


app = FastAPI(title="Loan Portal", version="1.0.0", lifespan=lifespan)


def database() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: a connection for this request."""
    conn = db.connect(os.environ.get("LOAN_PORTAL_DB", "loan_portal.db"))
    try:
        yield conn
    finally:
        conn.close()


Database = Annotated[sqlite3.Connection, Depends(database)]


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check."""
    return {"status": "ok"}


@app.get("/")
def home() -> RedirectResponse:
    """The list of applications."""
    return RedirectResponse("/applications")


@app.get("/applications", response_class=HTMLResponse)
def list_applications(conn: Database) -> str:
    """The newest applications."""
    return pages.application_list(db.list_applications(conn))


@app.get("/applications/new", response_class=HTMLResponse)
def new_application() -> str:
    """The empty application form."""
    return pages.application_form({}, {})


@app.post("/applications", response_model=None)
async def create_application(request: Request, conn: Database) -> HTMLResponse | RedirectResponse:
    """Submit the form: invalid input shows the form again; otherwise go to the result."""
    raw = await request.body()
    if len(raw) > MAX_FORM_BYTES:
        raise HTTPException(413, "The form is too large.")
    fields = {k: v[0] for k, v in parse_qs(raw.decode("utf-8", "replace")).items()}
    try:
        form = parse_form(fields)
    except InvalidApplicationError as e:
        return HTMLResponse(pages.application_form(fields, e.errors), status_code=422)
    url = os.environ.get("UNDERWRITING_URL", "http://localhost:8001")
    application = await submit_application(conn, request.app.state.http, url, form)
    return RedirectResponse(f"/applications/{application.id}", status_code=303)


@app.get("/applications/{application_id}", response_class=HTMLResponse)
def show_application(application_id: int, conn: Database) -> str:
    """One application and its status."""
    application = db.get_application(conn, application_id)
    if application is None:
        raise HTTPException(404, "No such application.")
    return pages.application_detail(application)
