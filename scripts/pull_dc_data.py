"""
Pull latest Democracy Club candidate/results export for local elections.

Usage:
    python scripts/pull_dc_data.py
    python scripts/pull_dc_data.py --date 2026-05-07   # single election date only

Saves to election_results/ with a timestamped filename.
"""

import argparse
import urllib.request
from datetime import datetime
from pathlib import Path

BASE_URL = "https://candidates.democracyclub.org.uk/data/export_csv/"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "election_results"


def build_url(election_date: str | None = None) -> str:
    params = "election_type=local&format=csv"
    if election_date:
        params += f"&election_date={election_date}"
    return f"{BASE_URL}?{params}"


def main():
    parser = argparse.ArgumentParser(description="Pull Democracy Club local election data")
    parser.add_argument("--date", type=str, default=None,
                        help="Filter to a single election date (YYYY-MM-DD)")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(exist_ok=True)
    url = build_url(args.date)
    timestamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
    suffix = f"_{args.date}" if args.date else ""
    outpath = OUTPUT_DIR / f"dc-local{suffix}_{timestamp}.csv"

    print(f"Pulling from: {url}")
    print(f"Saving to:    {outpath}")
    print("This may take a few minutes for the full export...")

    urllib.request.urlretrieve(url, outpath)

    size_mb = outpath.stat().st_size / 1_048_576
    print(f"Done. {size_mb:.1f} MB")


if __name__ == "__main__":
    main()
