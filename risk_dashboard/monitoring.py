"""Run the SQL limit-monitoring logic and build the weekly view."""
import sqlite3
from pathlib import Path

import pandas as pd

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"


def _run_sql(name: str, positions: pd.DataFrame, limits: pd.DataFrame) -> pd.DataFrame:
    with sqlite3.connect(":memory:") as con:
        positions.to_sql("positions", con, index=False)
        limits.to_sql("limits", con, index=False)
        return pd.read_sql((SQL_DIR / name).read_text(), con)


def daily_report(positions: pd.DataFrame, limits: pd.DataFrame) -> pd.DataFrame:
    """Portfolio-level exposure, utilisation, status and day-on-day change."""
    return _run_sql("daily_limit_report.sql", positions, limits)


def drivers(positions: pd.DataFrame, limits: pd.DataFrame) -> pd.DataFrame:
    """Asset-class-level exposure and day-on-day change (drill-down)."""
    return _run_sql("drivers.sql", positions, limits)


def weekly_report(daily: pd.DataFrame) -> pd.DataFrame:
    """Exposure is a point-in-time stock, so a week is summarised by its last snapshot,
    its peak utilisation and the number of breach / warning days - never by summing days."""
    d = daily.copy()
    d["week"] = pd.to_datetime(d["as_of"]).dt.strftime("%G-W%V")
    return (d.sort_values("as_of")
             .groupby(["week", "portfolio"])
             .agg(week_end_date=("as_of", "last"),
                  week_end_exposure=("exposure", "last"),
                  peak_utilisation=("utilisation", "max"),
                  breach_days=("status", lambda s: int((s == "BREACH").sum())),
                  warning_days=("status", lambda s: int((s == "WARNING").sum())))
             .reset_index())
