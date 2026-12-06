import pandas as pd
import pytest

from risk_dashboard import data_gen, escalation, monitoring, pipeline, quality


def _limits(**kw):
    rows = [{"portfolio": p, "limit_usd_m": v, "warn_pct": 0.8, "risk_owner": "owner"} for p, v in kw.items()]
    return pd.DataFrame(rows)


def test_status_boundaries_and_missing_limit():
    """79.9% OK, exactly 80% WARNING, exactly 100% WARNING (not over), 100.1% BREACH, no limit flagged."""
    pos = pd.DataFrame({
        "as_of": ["2026-01-05"] * 5,
        "portfolio": ["P1", "P2", "P3", "P4", "P5"],
        "asset_class": ["Equity"] * 5,
        "exposure_usd_m": [79.9, 80.0, 100.0, 100.1, 50.0],
    })
    daily = monitoring.daily_report(pos, _limits(P1=100, P2=100, P3=100, P4=100))
    assert daily.set_index("portfolio")["status"].to_dict() == {
        "P1": "OK", "P2": "WARNING", "P3": "WARNING", "P4": "BREACH", "P5": "NO LIMIT"}


def test_day_on_day_is_partitioned_and_spans_weekends():
    pos = pd.DataFrame({
        "as_of": ["2026-01-09", "2026-01-12", "2026-01-09", "2026-01-12"],      # Friday -> Monday
        "portfolio": ["A", "A", "B", "B"], "asset_class": ["Equity"] * 4,
        "exposure_usd_m": [10.0, 12.5, 50.0, 40.0],
    })
    daily = monitoring.daily_report(pos, _limits(A=100, B=100)).set_index(["portfolio", "as_of"])
    assert pd.isna(daily.loc[("A", "2026-01-09"), "dod_change"])
    assert daily.loc[("A", "2026-01-12"), "dod_change"] == 2.5
    assert daily.loc[("B", "2026-01-12"), "dod_change"] == -10.0          # B never compared with A


def test_qa_catches_feed_defects_and_remediation_quarantines_null():
    raw, limits = data_gen.generate()
    qa = quality.run_checks(raw, limits, "raw").set_index("check")["result"]
    assert qa["Completeness: no missing exposures"] == "FAIL"
    assert qa["Uniqueness: one row per date/portfolio/asset class"] == "FAIL"
    clean, quarantine = quality.remediate(raw)
    assert len(raw) == 92 and len(clean) == 90 and len(quarantine) == 1
    quality.assert_clean(quality.run_checks(clean, limits, "clean"))       # does not raise


def test_missing_limit_stops_the_run(tmp_path):
    raw, limits = data_gen.generate()
    raw.to_csv(tmp_path / "positions_raw.csv", index=False)
    limits[limits["portfolio"] != "Gamma"].to_csv(tmp_path / "limits.csv", index=False)
    with pytest.raises(quality.DataQualityError):
        pipeline.run(tmp_path, tmp_path / "out")


def test_breach_age_and_escalation_levels():
    daily = pd.DataFrame({
        "as_of": ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08"],
        "portfolio": ["A"] * 4, "exposure": [101.0, 104.0, 90.0, 120.0],
        "limit_usd_m": [100.0] * 4, "utilisation": [1.01, 1.04, 0.90, 1.20],
        "status": ["BREACH", "BREACH", "WARNING", "BREACH"], "dod_change": [None, 3, -14, 30],
        "risk_owner": ["o"] * 4,
    })
    exc = escalation.exception_log(daily)
    assert exc["breach_age"].tolist() == [1, 2, 0, 1]                       # resets after a non-breach day
    assert exc["breach_type"].tolist() == ["NEW", "ONGOING", "", "NEW"]
    assert exc["escalation_level"].str[:2].tolist() == ["L2", "L2", "L1", "L3"]
    assert exc["exception_id"].is_unique


def test_end_to_end_results(tmp_path):
    data_gen.write(tmp_path)
    summary = pipeline.run(tmp_path, tmp_path / "out")
    assert summary["status_counts"] == {"WARNING": 21, "BREACH": 4, "OK": 5}
    daily = pd.read_csv(tmp_path / "out" / "daily_report.csv")
    alpha = daily[(daily.portfolio == "Alpha") & (daily.as_of == "2026-01-16")].iloc[0]
    assert alpha["exposure"] == 123.61 and alpha["status"] == "BREACH"
    assert set(daily[daily.status == "BREACH"]["as_of"]) == {"2026-01-13", "2026-01-14", "2026-01-15", "2026-01-16"}
