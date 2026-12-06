"""Dashboard preview chart and auto-generated stakeholder commentary."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import ListedColormap

COLOURS = {"Alpha": "#4e79a7", "Beta": "#f28e2b", "Gamma": "#59a14f"}
STATUS_COLOURS = {"OK": "#59a14f", "WARNING": "#edc948", "BREACH": "#e15759"}


def dashboard_png(daily: pd.DataFrame, drivers: pd.DataFrame, path: Path) -> None:
    d = daily.assign(as_of=pd.to_datetime(daily["as_of"]))
    drv = drivers.assign(as_of=pd.to_datetime(drivers["as_of"]))
    latest_date = d["as_of"].max()
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    fig = plt.figure(figsize=(12, 7.2))
    fig.suptitle(f"Risk Limit Monitoring Dashboard  |  as of {latest_date:%d-%b-%Y}  |  USD m",
                 x=0.02, ha="left", fontsize=13, fontweight="bold")
    gs = fig.add_gridspec(2, 3, hspace=0.45, wspace=0.35)

    ax = fig.add_subplot(gs[0, :2])
    for p, g in d.groupby("portfolio"):
        ax.plot(g["as_of"], g["exposure"], marker="o", ms=3, color=COLOURS.get(p), label=p)
        ax.axhline(g["limit_usd_m"].iloc[0], color=COLOURS.get(p), ls="--", lw=0.8)
    br = d[d["status"] == "BREACH"]
    ax.scatter(br["as_of"], br["exposure"], s=70, facecolors="none", edgecolors="#e15759", lw=1.6, label="Breach")
    ax.set_title("1. Exposure trend vs limit (dashed = limit)", loc="left")
    ax.legend(frameon=False, ncol=4, loc="upper left"); ax.set_ylabel("USD m")
    ax.tick_params(axis="x", rotation=30)

    ax = fig.add_subplot(gs[0, 2])
    latest = d[d["as_of"] == latest_date]
    ax.barh(latest["portfolio"], latest["utilisation"] * 100,
            color=[STATUS_COLOURS.get(s, "grey") for s in latest["status"]])
    ax.axvline(80, color="grey", ls=":", lw=1); ax.axvline(100, color="#e15759", ls="--", lw=1)
    for i, (u, s) in enumerate(zip(latest["utilisation"], latest["status"])):
        ax.text(u * 100 + 1, i, f"{u:.1%} {s}", va="center", fontsize=8)
    ax.set_xlim(0, 140); ax.set_title("2. Utilisation today (%)", loc="left"); ax.invert_yaxis()

    ax = fig.add_subplot(gs[1, :2])
    util = d.pivot(index="portfolio", columns="as_of", values="utilisation")
    codes = d.pivot(index="portfolio", columns="as_of", values="status").apply(
        lambda c: c.map({"OK": 0, "WARNING": 1, "BREACH": 2})).values.astype(float)
    ax.imshow(codes, cmap=ListedColormap(list(STATUS_COLOURS.values())), vmin=0, vmax=2, aspect="auto")
    for i in range(util.shape[0]):
        for j in range(util.shape[1]):
            ax.text(j, i, f"{util.values[i, j]:.0%}", ha="center", va="center", fontsize=7.5)
    ax.set_yticks(range(util.shape[0]), util.index)
    ax.set_xticks(range(util.shape[1]), [c.strftime("%d-%b") for c in util.columns], rotation=30)
    ax.set_title("3. Status heat-map (green OK, yellow WARNING >=80%, red BREACH >100%)", loc="left")
    for sp in ax.spines.values():
        sp.set_visible(False)

    ax = fig.add_subplot(gs[1, 2])
    worst = latest.sort_values("utilisation").iloc[-1]["portfolio"]
    a = drv[(drv["portfolio"] == worst) & (drv["as_of"] == latest_date)]
    ax.bar(a["asset_class"], a["exposure_usd_m"], color=COLOURS.get(worst, "#4e79a7"))
    for x, (v, c) in enumerate(zip(a["exposure_usd_m"], a["dod_change"])):
        ax.text(x, v + 1, f"{v:.1f}\n(DoD {c:+.2f})", ha="center", fontsize=8)
    ax.set_ylim(0, a["exposure_usd_m"].max() * 1.3)
    ax.set_title(f"4. Drill-down: {worst} drivers today", loc="left")
    fig.savefig(path, dpi=140, bbox_inches="tight")
    plt.close(fig)


def commentary(daily: pd.DataFrame, drivers: pd.DataFrame, exceptions: pd.DataFrame, qa_raw: pd.DataFrame) -> str:
    """Plain-English daily note, most severe item first."""
    latest_date = daily["as_of"].max()
    first_date = daily["as_of"].min()
    today = daily[daily["as_of"] == latest_date].copy()
    order = {"BREACH": 0, "NO LIMIT": 1, "WARNING": 2, "OK": 3}
    today["rank"] = today["status"].map(order)
    lines = [f"# Daily Limit Report - {latest_date}", ""]
    for _, r in today.sort_values(["rank", "utilisation"], ascending=[True, False]).iterrows():
        p = r["portfolio"]
        drv_today = drivers[(drivers["portfolio"] == p) & (drivers["as_of"] == latest_date)]
        top = drv_today.sort_values("exposure_usd_m", ascending=False).iloc[0]
        top_start = drivers[(drivers["portfolio"] == p) & (drivers["as_of"] == first_date)
                            & (drivers["asset_class"] == top["asset_class"])]["exposure_usd_m"].iloc[0]
        head = f"**{p}: {r['status']}**"
        exc = exceptions[(exceptions["portfolio"] == p) & (exceptions["as_of"] == latest_date)]
        if r["status"] == "BREACH":
            age = int(exc["breach_age"].iloc[0])
            head += f" (day {age} of breach; {exc['escalation_level'].iloc[0]})"
        body = (f"Exposure ${r['exposure']:.2f}m vs ${r['limit_usd_m']:.0f}m limit "
                f"({r['utilisation']:.1%}), {r['dod_change']:+.2f}m day-on-day. "
                f"Largest driver: {top['asset_class']} ${top['exposure_usd_m']:.2f}m "
                f"({top['dod_change']:+.2f}m today, {top_start:.2f}m on {first_date}).")
        if r["status"] == "BREACH":
            body += (f" Excess ${r['exposure'] - r['limit_usd_m']:.2f}m. Action: desk head to provide a "
                     "remediation plan (reduce or hedge, or request a temporary limit increase) by end of day.")
        elif r["status"] == "WARNING":
            recent = daily[daily["portfolio"] == p].tail(5)["dod_change"].mean()
            headroom = r["limit_usd_m"] - r["exposure"]
            if recent > 0:
                body += (f" Headroom ${headroom:.2f}m; at the recent average increase of "
                         f"${recent:.2f}m/day the limit would be reached in about {headroom / recent:.1f} business days.")
        lines += [f"- {head}. {body}", ""]
    fails = qa_raw[qa_raw["result"] == "FAIL"]
    if not fails.empty:
        lines.append("**Data quality:** raw feed failed " + ", ".join(fails["check"].str.split(":").str[0].str.lower().unique())
                     + " checks; defects were remediated or quarantined (see qa_report.csv, quarantine.csv). "
                       "Report ties to source.")
    return "\n".join(lines) + "\n"
