CREATE TABLE IF NOT EXISTS exposure_fact (
  as_of_date TEXT NOT NULL, desk TEXT NOT NULL, portfolio TEXT NOT NULL,
  risk_type TEXT NOT NULL, exposure_amount REAL NOT NULL CHECK(exposure_amount >= 0),
  currency TEXT NOT NULL, limit_amount REAL NOT NULL CHECK(limit_amount > 0),
  utilization REAL NOT NULL, breach_flag INTEGER NOT NULL,
  PRIMARY KEY (as_of_date, desk, portfolio, risk_type)
);
CREATE TABLE IF NOT EXISTS escalation_log (
  as_of_date TEXT NOT NULL, risk_type TEXT NOT NULL, exposure_amount REAL NOT NULL,
  limit_amount REAL NOT NULL, utilization REAL NOT NULL, severity TEXT NOT NULL,
  owner TEXT NOT NULL, escalation_contact TEXT NOT NULL,
  PRIMARY KEY (as_of_date, risk_type)
);
CREATE TABLE IF NOT EXISTS qa_results (
  check_name TEXT NOT NULL, status TEXT NOT NULL, details TEXT NOT NULL
);
