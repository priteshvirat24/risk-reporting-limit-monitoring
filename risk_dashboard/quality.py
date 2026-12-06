"""Data-quality controls: accuracy, completeness, consistency.

Two stages:
  1. `run_checks` on the RAW feed  -> reported in qa_report.csv (informational)
  2. `remediate` the known, safe-to-fix defects, quarantining anything ambiguous
  3. `run_checks` again on the CLEAN data -> every check must PASS or the run stops
"""
import pandas as pd

KEY = ["as_of", "portfolio", "asset_class"]


class DataQualityError(Exception):
    """Raised when data fails a blocking check; the report must not be published."""


def run_checks(df: pd.DataFrame, limits: pd.DataFrame, stage: str) -> pd.DataFrame:
    results = []

    def check(name, passed, detail):
        results.append({"stage": stage, "check": name,
                        "result": "PASS" if passed else "FAIL", "detail": detail})

    dates = pd.to_datetime(df["as_of"], errors="coerce")
    n_bad_dates = int(dates.isna().sum())
    check("Validity: as_of is a valid date", n_bad_dates == 0, f"{n_bad_dates} unparseable date(s)")

    n_null = int(df["exposure_usd_m"].isna().sum())
    check("Completeness: no missing exposures", n_null == 0, f"{n_null} null value(s)")

    n_neg = int((df["exposure_usd_m"] < 0).sum())
    check("Validity: exposure >= 0", n_neg == 0, f"{n_neg} negative value(s)")

    n_dup = int(df.duplicated(subset=KEY, keep=False).sum())
    check("Uniqueness: one row per date/portfolio/asset class", n_dup == 0,
          f"{n_dup} row(s) share a key")

    # Completeness against the expected grid: every business day x portfolio x asset class
    bdays = pd.bdate_range(dates.min(), dates.max())
    expected = len(bdays) * df["portfolio"].nunique() * df["asset_class"].nunique()
    present = df.dropna(subset=["exposure_usd_m"]).drop_duplicates(subset=KEY)
    check("Completeness: full business-day grid present", len(present) == expected and len(df) == expected,
          f"expected {expected} rows, received {len(df)}")

    missing = sorted(set(df["portfolio"]) - set(limits["portfolio"]))
    check("Consistency: every portfolio has an approved limit", not missing,
          f"missing limits: {missing or 'none'}")

    bad_limits = int((limits["limit_usd_m"] <= 0).sum() + limits["limit_usd_m"].isna().sum())
    check("Validity: limits are positive numbers", bad_limits == 0, f"{bad_limits} invalid limit(s)")
    return pd.DataFrame(results)


def remediate(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fix only what is unambiguous; quarantine the rest for the data owner.

    * rows with a missing or negative exposure -> quarantined (never filled in)
    * exact duplicate rows -> dropped (identical information)
    * same key with DIFFERENT values -> both quarantined (we cannot tell which is right)
    """
    bad_value = df["exposure_usd_m"].isna() | (df["exposure_usd_m"] < 0)
    quarantine = df[bad_value].assign(reason="missing or negative exposure")
    clean = df[~bad_value].drop_duplicates()                      # exact duplicates only

    conflict = clean.duplicated(subset=KEY, keep=False)
    if conflict.any():
        quarantine = pd.concat([quarantine,
                                clean[conflict].assign(reason="conflicting values for same key")])
        clean = clean[~conflict]
    return clean.reset_index(drop=True), quarantine.reset_index(drop=True)


def assert_clean(checks: pd.DataFrame) -> None:
    failed = checks[checks["result"] == "FAIL"]
    if not failed.empty:
        raise DataQualityError("Blocking data-quality checks failed:\n" + failed.to_string(index=False))
