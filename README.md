# Loan Portal (ChangeGenie demo app)

A small, synthetic loan application site for demonstrating ChangeGenie. It is not a real product, and it holds no real data.

People fill in an application form. The portal stores the application and asks the [Underwriting API](https://github.com/ChangeGenie2026/demo-underwriting-api) to score it. Then it shows the decision.

Lending lets two people apply together, but the form has room for only one applicant. The demo uses ChangeGenie to add a co-borrower.

## What's here

| Part | Where |
|---|---|
| Screens (HTML templates) | `loan_portal/templates/`: the application form, the application, the list |
| Routes | `loan_portal/main.py`: `GET /applications`, `GET /applications/new`, `POST /applications`, `GET /applications/{id}` |
| Submitting an application | `loan_portal/applications.py`: `parse_form()`, `submit_application()` |
| Underwriting client | `loan_portal/underwriting.py`: `request_score()`; the applicant is `APP-<id>` there |
| Data | `loan_portal/schema.sql`: table `applications` (`applicant`, `applicant_email`, income, amount, term, status, risk score) |

## Run it

```powershell
python -m pip install -r requirements-dev.txt
uvicorn loan_portal.main:app --port 8000
```

Settings:

- `LOAN_PORTAL_DB`: the SQLite file, default `loan_portal.db`.
- `UNDERWRITING_URL`: default `http://localhost:8001`.

If underwriting can't be reached, applications wait as `pending_review`.

## Tests

```powershell
pytest
```

The tests fake underwriting with httpx's `MockTransport` and need at least 90% coverage. CI also runs ruff and mypy.

## Rules for changes

- Changes come through pull requests.
- ChangeGenie may only push to `genie/*` branches, which a repository ruleset enforces. Its pull requests are drafts.
- A person reviews and merges them.
