"""Generate the reproducible synthetic input data in data/.

Real position data is confidential, so the project uses synthetic data with a fixed
random seed. The data tells a realistic story: portfolio Alpha's equity exposure grows
until it breaches its limit, and the raw feed contains two data-quality defects
(a duplicated row and a corrupted row with a missing exposure) for the QA layer to catch.
"""
from pathlib import Path

import numpy as np
import pandas as pd

PORTFOLIOS = ["Alpha", "Beta", "Gamma"]
ASSET_CLASSES = ["Equity", "Rates", "FX"]


def generate(seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (positions_raw, limits). Exposures are gross exposure in USD millions."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2026-01-05", periods=10)            # 10 business days, Mon-Fri

    start = {"Alpha": [40, 30, 15], "Beta": [35, 50, 20], "Gamma": [20, 25, 25]}
    drift = {"Alpha": [3.0, 0.5, 0.3], "Beta": [-0.8, -0.5, 0.2], "Gamma": [0.6, 0.1, 0.9]}

    rows = []
    for p in PORTFOLIOS:
        for i, ac in enumerate(ASSET_CLASSES):
            level = start[p][i]
            for d in dates:                                      # random walk with drift
                level = max(level + drift[p][i] + rng.normal(0, 1.2), 0)
                rows.append({"as_of": d.strftime("%Y-%m-%d"), "portfolio": p,
                             "asset_class": ac, "exposure_usd_m": round(level, 2)})
    positions = pd.DataFrame(rows)

    # Two realistic feed defects
    raw = pd.concat([positions, positions.iloc[[5]]], ignore_index=True)       # duplicated row
    raw.loc[len(raw)] = ["2026-01-16", "Gamma", "FX", None]                     # corrupted copy, NULL exposure

    limits = pd.DataFrame({
        "portfolio":   PORTFOLIOS,
        "limit_usd_m": [110.0, 120.0, 90.0],
        "warn_pct":    [0.80, 0.80, 0.80],
        "risk_owner":  ["Desk Head - Alpha", "Desk Head - Beta", "Desk Head - Gamma"],
    })
    return raw, limits


def write(data_dir: Path, seed: int = 42) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    raw, limits = generate(seed)
    raw.to_csv(data_dir / "positions_raw.csv", index=False)
    limits.to_csv(data_dir / "limits.csv", index=False)


if __name__ == "__main__":
    write(Path(__file__).resolve().parents[1] / "data")
