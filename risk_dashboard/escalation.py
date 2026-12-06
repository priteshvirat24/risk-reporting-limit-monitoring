"""Exception logging and the escalation workflow."""
import pandas as pd

# Escalation ladder (utilisation of the approved limit)
L2_MAX_UTILISATION = 1.05   # breaches up to 105% -> Level 2; above -> Level 3


def escalation_level(status: str, utilisation: float) -> str:
    if status == "NO LIMIT":
        return "L2: unconfigured limit - risk manager to configure, same day"
    if status == "WARNING":
        return "L1: analyst monitors, desk informed"
    if utilisation <= L2_MAX_UTILISATION:
        return "L2: desk head + market risk manager, same day"
    return "L3: head of market risk, immediate"


def exception_log(daily: pd.DataFrame) -> pd.DataFrame:
    """One record per portfolio-day in WARNING, BREACH or NO LIMIT.

    * exception_id is deterministic (date + portfolio) so a re-run updates the same record
      instead of creating duplicates
    * breach_age counts consecutive breach days, so a new breach can be told apart from
      an ongoing one
    """
    d = daily.sort_values(["portfolio", "as_of"]).copy()
    is_breach = d["status"].eq("BREACH")
    run_id = (~is_breach).groupby(d["portfolio"]).cumsum()          # resets after each non-breach day
    d["breach_age"] = is_breach.groupby([d["portfolio"], run_id]).cumsum().astype(int)

    exc = d[d["status"].isin(["WARNING", "BREACH", "NO LIMIT"])].copy()
    exc["exception_id"] = "EXC-" + exc["as_of"].str.replace("-", "") + "-" + exc["portfolio"].str.upper()
    exc["excess_usd_m"] = (exc["exposure"] - exc["limit_usd_m"]).clip(lower=0).round(2)
    exc["breach_type"] = exc["breach_age"].map(lambda a: "" if a == 0 else ("NEW" if a == 1 else "ONGOING"))
    exc["escalation_level"] = [escalation_level(s, u) for s, u in zip(exc["status"], exc["utilisation"])]
    exc["state"] = "OPEN"
    exc["maker"] = "risk_analyst"
    exc["checker"] = "risk_manager"
    cols = ["exception_id", "as_of", "portfolio", "status", "breach_type", "breach_age", "exposure",
            "limit_usd_m", "utilisation", "excess_usd_m", "escalation_level", "risk_owner",
            "state", "maker", "checker"]
    return exc[cols].sort_values(["as_of", "portfolio"]).reset_index(drop=True)
