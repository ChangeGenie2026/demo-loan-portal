-- Loan applications. `applicant` is the applicant's full name; underwriting knows the
-- same person by applicant_id ("APP-<id>").
CREATE TABLE IF NOT EXISTS applications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  applicant TEXT NOT NULL,
  applicant_email TEXT NOT NULL,
  annual_income_cents INTEGER NOT NULL CHECK (annual_income_cents >= 0),
  amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
  term_months INTEGER NOT NULL CHECK (term_months BETWEEN 6 AND 360),
  status TEXT NOT NULL DEFAULT 'submitted'
    CHECK (status IN ('submitted', 'approved', 'referred', 'declined', 'pending_review')),
  risk_score INTEGER,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
