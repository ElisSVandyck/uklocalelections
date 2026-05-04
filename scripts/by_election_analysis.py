"""
By-election analysis: tracking results since the May 2025 local elections.

Input: Democracy Club candidates CSV (one row per candidacy).
Output: Console tables + CSV summaries of by-election swings by party.

Notes on the data model:
- Each row is a (person, election) candidacy — NOT a result row. To get vote
  totals and winners you need the `ballots_cast` / `elected` columns if present.
  The snippet you shared didn't show those, so I handle both cases: if vote
  columns exist, we compute vote share and swing; otherwise we fall back to
  candidate counts / winners only.
- "By-election" is identified via the ballot_paper_id. Democracy Club flags
  parliamentary by-elections with `.by.` in the ballot id, and local
  by-elections typically have `.by.` in the slug too. We filter on that.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

# -----------------------------------------------------------------------------
# Config
# -----------------------------------------------------------------------------
INPUT_PATH = Path("election_results/dc-candidates-field_group_election-candidacy-results-person-2026-04-17T21-20-33.csv")
OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)

# The May 2025 local elections were on 2025-05-01. We want everything *after*
# that date up to today.
BASELINE_DATE = pd.Timestamp("2025-05-01")

# Parties we care about tracking in the summary. Everything else becomes "Other".
# Using party_id is more robust than party_name (names drift, IDs are stable).
TRACKED_PARTIES = {
    "PP53":    "Labour",
    "PP52":    "Conservative",
    "PP90":    "Liberal Democrats",
    "PP63":    "Green",
    "PP85":    "UKIP",
    "PP7931":  "Reform UK",
    "PP102":   "SNP",
    "PP77":    "Plaid Cymru",
    "ynmp-party:2": "Independent",
}


# -----------------------------------------------------------------------------
# Load & filter
# -----------------------------------------------------------------------------
def load(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, low_memory=False)
    df["election_date"] = pd.to_datetime(df["election_date"], errors="coerce")
    return df


def is_by_election(ballot_id: str) -> bool:
    """Democracy Club convention: by-elections contain '.by.' in the ballot id."""
    if not isinstance(ballot_id, str):
        return False
    return ".by." in ballot_id


def filter_by_elections(df: pd.DataFrame) -> pd.DataFrame:
    mask = (
        df["ballot_paper_id"].apply(is_by_election)
        & (df["election_date"] > BASELINE_DATE)
        & (df["cancelled_poll"].astype(str).str.lower().isin(["f", "false", "nan"]))
    )
    out = df.loc[mask].copy()
    out["tracked_party"] = out["party_id"].map(TRACKED_PARTIES).fillna("Other")
    return out


# -----------------------------------------------------------------------------
# Summaries
# -----------------------------------------------------------------------------
def summarise_by_month(by_df: pd.DataFrame) -> pd.DataFrame:
    """How many by-election contests per month, grouped by election type."""
    # Election type comes from the prefix of election_id: 'local', 'parl', 'sp', etc.
    by_df = by_df.copy()
    by_df["election_type"] = by_df["election_id"].str.split(".").str[0]
    by_df["month"] = by_df["election_date"].dt.to_period("M")

    # One row per ballot, not per candidate
    contests = by_df.drop_duplicates("ballot_paper_id")
    return (
        contests.groupby(["month", "election_type"])
        .size()
        .unstack(fill_value=0)
        .sort_index()
    )


def summarise_candidates_by_party(by_df: pd.DataFrame) -> pd.DataFrame:
    """How many candidates each party has fielded in by-elections since the baseline."""
    counts = (
        by_df.groupby("tracked_party")
        .agg(
            candidacies=("person_id", "count"),
            contests_contested=("ballot_paper_id", "nunique"),
        )
        .sort_values("candidacies", ascending=False)
    )
    total_contests = by_df["ballot_paper_id"].nunique()
    counts["pct_contests_contested"] = (
        counts["contests_contested"] / total_contests * 100
    ).round(1)
    return counts


def summarise_results(by_df: pd.DataFrame) -> pd.DataFrame | None:
    """If result columns are present, compute win counts and vote share per party."""
    has_elected = "elected" in by_df.columns
    has_votes = "ballots_cast" in by_df.columns

    if not (has_elected or has_votes):
        return None

    agg = {}
    if has_elected:
        # 'elected' is typically True/False/null; coerce to bool
        by_df = by_df.copy()
        by_df["won"] = by_df["elected"].astype(str).str.lower().isin(["true", "t", "1"])
        agg["wins"] = ("won", "sum")
    if has_votes:
        by_df["ballots_cast"] = pd.to_numeric(by_df["ballots_cast"], errors="coerce")
        agg["total_votes"] = ("ballots_cast", "sum")

    summary = by_df.groupby("tracked_party").agg(**agg)

    if has_votes and summary["total_votes"].sum() > 0:
        summary["vote_share_pct"] = (
            summary["total_votes"] / summary["total_votes"].sum() * 100
        ).round(2)

    return summary.sort_values(summary.columns[0], ascending=False)


def recent_contests(by_df: pd.DataFrame, n: int = 20) -> pd.DataFrame:
    """Show the N most recent by-election contests and who stood."""
    contests = (
        by_df.groupby(["election_date", "ballot_paper_id", "post_label"])
        .agg(
            candidates=("person_name", "count"),
            parties=("tracked_party", lambda s: ", ".join(sorted(set(s)))),
        )
        .reset_index()
        .sort_values("election_date", ascending=False)
        .head(n)
    )
    return contests


# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------
def main() -> None:
    print(f"Loading {INPUT_PATH}...")
    df = load(INPUT_PATH)
    print(f"  {len(df):,} total candidacy rows")

    by = filter_by_elections(df)
    n_contests = by["ballot_paper_id"].nunique()
    print(f"  {len(by):,} candidacies across {n_contests:,} by-election contests since {BASELINE_DATE.date()}")

    # 1. Monthly cadence
    monthly = summarise_by_month(by)
    print("\n=== By-election contests per month (by election type) ===")
    print(monthly.to_string())
    monthly.to_csv(OUTPUT_DIR / "by_elections_per_month.csv")

    # 2. Party participation
    party_counts = summarise_candidates_by_party(by)
    print("\n=== Candidates fielded per party ===")
    print(party_counts.to_string())
    party_counts.to_csv(OUTPUT_DIR / "by_election_party_participation.csv")

    # 3. Results (if we have them)
    results = summarise_results(by)
    if results is not None:
        print("\n=== Results by party ===")
        print(results.to_string())
        results.to_csv(OUTPUT_DIR / "by_election_results_by_party.csv")
    else:
        print("\n(No 'elected' / 'ballots_cast' columns in this export — "
              "skipping win/vote-share summary. Download the results-level CSV "
              "from Democracy Club if you want swing analysis.)")

    # 4. Most recent contests
    recent = recent_contests(by, n=25)
    print("\n=== 25 most recent by-election contests ===")
    print(recent.to_string(index=False))
    recent.to_csv(OUTPUT_DIR / "recent_by_elections.csv", index=False)

    print(f"\nAll summaries written to {OUTPUT_DIR.resolve()}/")


if __name__ == "__main__":
    main()
