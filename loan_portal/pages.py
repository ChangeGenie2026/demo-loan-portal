"""HTML pages from the templates in templates/. Every value is HTML-escaped."""

from __future__ import annotations

from collections.abc import Mapping
from functools import cache
from html import escape
from pathlib import Path
from string import Template

from .db import Application

TEMPLATES = Path(__file__).resolve().parent / "templates"


@cache
def _template(name: str) -> Template:
    return Template((TEMPLATES / name).read_text(encoding="utf-8"))


def _dollars(cents: int) -> str:
    return f"{cents // 100:,}"


def render(
    title: str, name: str, values: Mapping[str, str], trusted: Mapping[str, str] = {}
) -> str:
    """A full page: the named template inside the layout.

    Args:
        title: The page title.
        name: The template file.
        values: Values to escape and fill in.
        trusted: Fragments this module built itself, already escaped.
    """
    safe = {k: escape(v) for k, v in values.items()} | dict(trusted)
    body = _template(name).substitute(safe)
    return _template("layout.html").substitute(title=escape(title), body=body)


def application_form(fields: Mapping[str, str], errors: Mapping[str, str]) -> str:
    """The application form, with what was typed and any errors."""
    names = ("applicant", "applicant_email", "annual_income", "amount", "term_months")
    values = {n: fields.get(n, "") for n in names}
    items = "".join(f"<li>{escape(message)}</li>" for message in errors.values())
    error_list = f'<ul class="errors">{items}</ul>' if items else ""
    return render("Apply", "application_form.html", values, {"errors": error_list})


def application_detail(application: Application) -> str:
    """One application with its status."""
    score = "" if application.risk_score is None else str(application.risk_score)
    return render(
        f"Application {application.id}",
        "application_detail.html",
        {
            "id": str(application.id),
            "applicant": application.applicant,
            "amount": _dollars(application.amount_cents),
            "term_months": str(application.term_months),
            "status": application.status,
            "risk_score": score,
        },
    )


def application_list(applications: list[Application]) -> str:
    """The newest applications."""
    rows = "".join(
        f'<tr><td><a href="/applications/{a.id}">{a.id}</a></td><td>{escape(a.applicant)}</td>'
        f"<td>${_dollars(a.amount_cents)}</td><td>{escape(a.status)}</td></tr>"
        for a in applications
    )
    return render("Applications", "application_list.html", {}, {"rows": rows})
