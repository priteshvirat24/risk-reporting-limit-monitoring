"""End-to-end pipeline: ingest -> QA -> SQL monitoring -> escalation -> tests -> publish."""
import sqlite3
from pathlib import Path

import pandas as pd

from . import escalation, monitoring, quality, reporting


class ReconciliationError(Exception):
    """Raised when the published report does not tie back to its source."""


def tie_out(clean: pd.DataFrame, daily: pd.DataFrame, drivers: pd.DataFrame) -> None:
    """Release tests: the report must reconcile to the source before it is published."""
    if round(daily["exposure"].sum(), 1) != round(clean["exposure_usd_m"].sum(), 1):
        raise ReconciliationError("Daily report total does not equal source total")
    if len(daily) != clean[["as_of", "portfolio"]].drop_duplicates().shape[0]:
        raise ReconciliationError("Daily report row count differs from date x portfolio grid")
    by_driver = drivers.groupby(["as_of", "portfolio"])["exposure_usd_m"].sum().round(2)
    by_daily = daily.set_index(["as_of", "portfolio"])["exposure"].round(2)
    if not (by_driver - by_daily).abs().le(0.011).all():
        raise ReconciliationError("Drivers do not sum to portfolio exposure")
    first_day_blanks = daily.groupby("portfolio")["dod_change"].apply(lambda s: s.isna().sum())
    if not first_day_blanks.eq(1).all():
        raise ReconciliationError("Day-on-day change must be blank only on each portfolio's first day")


def run(data_dir: Path, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Ingest
    raw = pd.read_csv(data_dir / "positions_raw.csv")
    limits = pd.read_csv(data_dir / "limits.csv")

    # 2. QA: report on raw feed, remediate, then block unless the clean data passes everything
    qa_raw = quality.run_checks(raw, limits, stage="raw feed")
    clean, quarantine = quality.remediate(raw)
    qa_clean = quality.run_checks(clean, limits, stage="after remediation")
    pd.concat([qa_raw, qa_clean]).to_csv(out_dir / "qa_report.csv", index=False)
    quarantine.to_csv(out_dir / "quarantine.csv", index=False)
    quality.assert_clean(qa_clean)

    # 3-5. SQL: aggregate, attach limits, classify, day-on-day; plus drivers and weekly view
    daily = monitoring.daily_report(clean, limits)
    drivers = monitoring.drivers(clean, limits)
    weekly = monitoring.weekly_report(daily)

    # 6. Exceptions and escalation
    exceptions = escalation.exception_log(daily)

    # 7. Release tests, then publish
    tie_out(clean, daily, drivers)
    daily.to_csv(out_dir / "daily_report.csv", index=False)
    drivers.to_csv(out_dir / "drivers.csv", index=False)
    weekly.to_csv(out_dir / "weekly_report.csv", index=False)
    exceptions.to_csv(out_dir / "exception_log.csv", index=False)
    with sqlite3.connect(out_dir / "risk_reporting.db") as con:     # for ad-hoc SQL / Tableau
        for name, df in [("positions", clean), ("limits", limits), ("daily_report", daily),
                         ("drivers", drivers), ("weekly_report", weekly), ("exception_log", exceptions)]:
            df.to_sql(name, con, index=False, if_exists="replace")
    reporting.dashboard_png(daily, drivers, out_dir / "dashboard_preview.png")
    note = reporting.commentary(daily, drivers, exceptions, qa_raw)
    (out_dir / "commentary.md").write_text(note)

    summary = {
        "raw_rows": len(raw), "clean_rows": len(clean), "quarantined": len(quarantine),
        "portfolio_days": len(daily),
        "status_counts": daily["status"].value_counts().to_dict(),
        "exceptions": len(exceptions),
    }
    return summary
