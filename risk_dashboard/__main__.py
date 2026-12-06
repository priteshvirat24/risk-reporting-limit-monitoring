"""Command line entry point:  python -m risk_dashboard  [--data data] [--out outputs] [--regenerate]"""
import argparse
from pathlib import Path

from . import data_gen, pipeline
from .quality import DataQualityError

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    p = argparse.ArgumentParser(description="Daily risk limit monitoring pipeline")
    p.add_argument("--data", type=Path, default=ROOT / "data", help="folder with positions_raw.csv and limits.csv")
    p.add_argument("--out", type=Path, default=ROOT / "outputs", help="output folder")
    p.add_argument("--regenerate", action="store_true", help="rebuild the synthetic input data first")
    a = p.parse_args()
    if a.regenerate or not (a.data / "positions_raw.csv").exists():
        data_gen.write(a.data)
    try:
        s = pipeline.run(a.data, a.out)
    except DataQualityError as e:
        raise SystemExit(f"STOPPED - report not published.\n{e}")
    print(f"Ingested {s['raw_rows']} raw rows -> {s['clean_rows']} clean ({s['quarantined']} quarantined)")
    print(f"{s['portfolio_days']} portfolio-days: {s['status_counts']}")
    print(f"{s['exceptions']} exceptions logged. Outputs in {a.out}")


if __name__ == "__main__":
    main()
