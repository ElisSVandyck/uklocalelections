"""
Build by-election swing signal for 2026 prediction.

For each by-election held since May 2025:
  1. Match it to the ward's most recent scheduled prior (same match logic as
     build_features.py — direct post_id → slug → LSOA crosswalk).
  2. Compute per-party differential swing: byelection_share − prior_share.
     A party standing in the by-election but not in the prior contributes a
     swing relative to a zero-prior baseline. A party standing in the prior
     but not in the by-election contributes the opposite.

Aggregate swings to:
  - National swing per party (turnout-weighted where available)
  - Regional swing per NUTS1 × party (shrunk toward national when thin)

Outputs parquet: `byelection_signal.parquet` with columns
  region (or "__NATIONAL__"), party, n_byelections, n_with_prior,
  mean_swing_raw, mean_swing_weighted, shrunk_swing

Notes on modelling choices (see conversation for rationale):
  - No reason filter — scandals average out in aggregate, and filtering
    would halve the usable n (216 → ~125) for marginal noise reduction.
  - Scandal effects and candidate-level incumbency are deferred to stage 2
    (seat allocator), not handled here.
  - Differential swing (not absolute share) is the signal — it controls for
    ward-specific starting points.
"""

import pandas as pd
import numpy as np
from pathlib import Path

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"

# Start date for "recent" by-elections — one day after May 2025 polling day
# so that the 1 May 2025 scheduled contests are in the prior pool, not the
# by-election pool.
RECENT_CUTOFF = pd.Timestamp("2025-05-02")

# Parties we model (match build_features.MODEL_PARTIES)
MODEL_PARTIES = [
    "Labour", "Conservative", "Liberal Democrats", "Green",
    "Reform UK", "Independent", "Other",
]

# Shrinkage strength: how many "virtual" national observations to blend into
# each regional estimate. Higher k → more shrinkage toward national.
# A region with n=10 real observations and k=20 gets 1/3 weight on the
# regional number, 2/3 on the national. Tuned by eye; could be refined.
SHRINKAGE_K = 20.0


# ---------------------------------------------------------------------------
# Prior matching (mirrors match_priors in build_features but simpler — no
# crosswalk needed since by-elections are almost always in stable-boundary
# wards, and if the ward did get redrawn the by-election would use the new
# boundaries anyway).
# ---------------------------------------------------------------------------
def _norm_name(s: pd.Series) -> pd.Series:
    return (
        s.astype(str).str.lower()
         .str.replace(r"\s+ed$", "", regex=True)
         .str.replace(r"\s+&\s+", " and ", regex=True)
         .str.replace(r"[^a-z0-9 ]", " ", regex=True)
         .str.replace(r"\s+", " ", regex=True)
         .str.strip()
    )


def match_byelection_priors(byelections: pd.DataFrame,
                             priors_pool: pd.DataFrame) -> pd.DataFrame:
    """
    For each by-election ballot, find its prior scheduled contest.
    Tier 1: direct post_id match (most recent).
    Tier 2: slug match on match_scope + normalised post_label (most recent).

    Returns columns: ballot_paper_id, prior_ballot_id, prior_date, match_method
    """
    targets = byelections.drop_duplicates("ballot_paper_id")[
        ["ballot_paper_id", "election_date", "post_id",
         "post_label", "gss", "match_scope"]
    ].copy()

    # Tier 1: direct post_id
    priors_direct = (
        priors_pool.sort_values("election_date")
        .drop_duplicates("ballot_paper_id")
        .sort_values("election_date")
        .groupby("post_id").tail(1)
        [["post_id", "ballot_paper_id", "election_date"]]
        .rename(columns={"ballot_paper_id": "direct_prior_id",
                         "election_date": "direct_prior_date"})
    )
    t1 = targets.merge(priors_direct, on="post_id", how="left")
    t1["prior_ballot_id"] = t1["direct_prior_id"]
    t1["prior_date"] = t1["direct_prior_date"]
    t1["match_method"] = np.where(t1["prior_ballot_id"].notna(), "direct", None)
    t1_matched = t1["prior_ballot_id"].notna()

    # Tier 2: slug
    t1["label_norm"] = _norm_name(t1["post_label"])
    priors_slug = priors_pool[[
        "match_scope", "post_label", "ballot_paper_id", "election_date"
    ]].copy()
    priors_slug["label_norm"] = _norm_name(priors_slug["post_label"])
    priors_slug_latest = (
        priors_slug.sort_values("election_date")
        .drop_duplicates("ballot_paper_id")
        .groupby(["match_scope", "label_norm"]).tail(1)
        .rename(columns={"ballot_paper_id": "slug_prior_id",
                         "election_date": "slug_prior_date"})
        [["match_scope", "label_norm", "slug_prior_id", "slug_prior_date"]]
    )
    t2 = t1.merge(priors_slug_latest, on=["match_scope", "label_norm"], how="left")
    apply_slug = ~t1_matched & t2["slug_prior_id"].notna()
    t2.loc[apply_slug, "prior_ballot_id"] = t2.loc[apply_slug, "slug_prior_id"]
    t2.loc[apply_slug, "prior_date"] = t2.loc[apply_slug, "slug_prior_date"]
    t2.loc[apply_slug, "match_method"] = "slug"

    t2["match_method"] = t2["match_method"].fillna("none")
    return t2[["ballot_paper_id", "prior_ballot_id", "prior_date", "match_method"]]


# ---------------------------------------------------------------------------
# Swing computation
# ---------------------------------------------------------------------------
def compute_swings(byelections: pd.DataFrame, priors_pool: pd.DataFrame,
                    matches: pd.DataFrame, parties: list[str]) -> pd.DataFrame:
    """
    Compute per-party swing for each by-election.

    Returns long-format DataFrame with one row per (ballot_paper_id, party):
      ballot_paper_id, party, byelection_share, prior_share, swing,
      nuts1, turnout_percentage, election_date
    """
    # Long-format by-election shares (one row per (ballot, party))
    by_long = byelections[byelections["party"].isin(parties)][[
        "ballot_paper_id", "party", "vote_share", "nuts1",
        "turnout_percentage", "election_date",
    ]].rename(columns={"vote_share": "byelection_share"})

    # Long-format prior shares
    prior_long = priors_pool[priors_pool["party"].isin(parties)][[
        "ballot_paper_id", "party", "vote_share",
    ]].rename(columns={
        "ballot_paper_id": "prior_ballot_id",
        "vote_share": "prior_share",
    })

    # Attach prior_ballot_id via matches
    by_long = by_long.merge(matches, on="ballot_paper_id", how="left")
    # Attach prior shares
    swings = by_long.merge(
        prior_long, on=["prior_ballot_id", "party"], how="left",
    )

    # Some cells will have NaN byelection_share (party didn't stand in by-election)
    # or NaN prior_share (party didn't stand in prior). We want to represent
    # "didn't stand" as 0 share for swing purposes — it's an explicit absence,
    # not missing data.
    swings["byelection_share"] = swings["byelection_share"].fillna(0.0)
    swings["prior_share"] = swings["prior_share"].fillna(0.0)

    # Only compute swing for by-elections that actually matched a prior
    has_prior = swings["prior_ballot_id"].notna()
    swings["swing"] = np.where(has_prior,
                                swings["byelection_share"] - swings["prior_share"],
                                np.nan)

    return swings


# ---------------------------------------------------------------------------
# Aggregation with shrinkage
# ---------------------------------------------------------------------------
def aggregate_swings(swings: pd.DataFrame, parties: list[str],
                      shrinkage_k: float) -> pd.DataFrame:
    """
    Aggregate swings to national and regional (NUTS1) level per party, with
    shrinkage of regional estimates toward national mean.

    Swings are weighted by by-election turnout_percentage where available;
    where turnout is missing, row is unweighted (weight = 1).
    """
    swings = swings.dropna(subset=["swing"]).copy()
    # Weight: use turnout_percentage, fallback to 1
    swings["weight"] = swings["turnout_percentage"].fillna(
        swings["turnout_percentage"].median()
    )

    rows = []

    for party in parties:
        p_swings = swings[swings["party"] == party]
        if len(p_swings) == 0:
            continue

        # National estimate
        national_weighted = (p_swings["swing"] * p_swings["weight"]).sum() / p_swings["weight"].sum()
        national_raw = p_swings["swing"].mean()
        rows.append({
            "region": "__NATIONAL__",
            "party": party,
            "n_byelections": len(p_swings),
            "mean_swing_raw": national_raw,
            "mean_swing_weighted": national_weighted,
            "shrunk_swing": national_weighted,   # nothing to shrink for national
        })

        # Regional estimates, shrunk toward national
        for region, reg_swings in p_swings.groupby("nuts1"):
            if len(reg_swings) == 0:
                continue
            reg_weighted = (reg_swings["swing"] * reg_swings["weight"]).sum() / reg_swings["weight"].sum()
            reg_raw = reg_swings["swing"].mean()
            n = len(reg_swings)
            # Shrinkage formula: weighted average of regional and national
            # effective_swing = (n * regional + k * national) / (n + k)
            shrunk = (n * reg_weighted + shrinkage_k * national_weighted) / (n + shrinkage_k)
            rows.append({
                "region": region,
                "party": party,
                "n_byelections": n,
                "mean_swing_raw": reg_raw,
                "mean_swing_weighted": reg_weighted,
                "shrunk_swing": shrunk,
            })

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("Loading contest_party_wd...")
    cp = pd.read_parquet(CACHE_DIR / "contest_party_wd.parquet")
    cp["election_date"] = pd.to_datetime(cp["election_date"], errors="coerce")

    # -----------------------------------------------------------------
    # Split into by-elections (target) and scheduled contests (prior pool)
    # -----------------------------------------------------------------
    byelections_all = cp[cp["by_election"]].copy()
    scheduled = cp[~cp["by_election"]].copy()
    scheduled_with_results = scheduled[
        scheduled["has_results"] & ~scheduled["is_uncontested"]
    ]

    # Recent by-elections with results
    recent = byelections_all[
        (byelections_all["election_date"] >= RECENT_CUTOFF)
        & byelections_all["has_results"]
        & ~byelections_all["is_uncontested"]
    ].copy()

    n_ballots = recent["ballot_paper_id"].nunique()
    print(f"By-elections since {RECENT_CUTOFF.date()}: {n_ballots:,}")
    print(f"  candidate prior scheduled contests: {scheduled_with_results['ballot_paper_id'].nunique():,}")

    # -----------------------------------------------------------------
    # Match priors
    # -----------------------------------------------------------------
    matches = match_byelection_priors(recent, scheduled_with_results)
    print(f"\nMatch methods:")
    print(matches["match_method"].value_counts().to_string())

    # -----------------------------------------------------------------
    # Compute swings
    # -----------------------------------------------------------------
    swings = compute_swings(recent, scheduled_with_results, matches, MODEL_PARTIES)
    n_with_swing = swings.dropna(subset=["swing"])["ballot_paper_id"].nunique()
    print(f"\nBy-elections with computable swing: {n_with_swing:,} / {n_ballots:,}")

    # -----------------------------------------------------------------
    # Aggregate with shrinkage
    # -----------------------------------------------------------------
    signal = aggregate_swings(swings, MODEL_PARTIES, SHRINKAGE_K)

    # -----------------------------------------------------------------
    # Validate: look at the national numbers
    # -----------------------------------------------------------------
    print("\n" + "=" * 60)
    print("NATIONAL SWINGS BY PARTY")
    print("=" * 60)
    national = signal[signal["region"] == "__NATIONAL__"].copy()
    national = national.sort_values("mean_swing_weighted", ascending=False)
    print(national[["party", "n_byelections", "mean_swing_raw",
                    "mean_swing_weighted"]].to_string(index=False))

    print("\n" + "=" * 60)
    print("REGIONAL SWINGS (shrunk) — Conservative & Reform only for compactness")
    print("=" * 60)
    for party in ["Conservative", "Reform UK"]:
        print(f"\n{party}:")
        p_reg = signal[(signal["party"] == party)
                       & (signal["region"] != "__NATIONAL__")]
        p_reg = p_reg.sort_values("shrunk_swing", ascending=False)
        print(p_reg[["region", "n_byelections", "mean_swing_weighted",
                     "shrunk_swing"]].to_string(index=False))

    # -----------------------------------------------------------------
    # Save
    # -----------------------------------------------------------------
    signal.to_parquet(CACHE_DIR / "byelection_signal.parquet")
    swings.to_parquet(CACHE_DIR / "byelection_swings_raw.parquet")
    print(f"\nSaved:")
    print(f"  cache/byelection_signal.parquet ({len(signal):,} rows)")
    print(f"  cache/byelection_swings_raw.parquet ({len(swings):,} rows)")


if __name__ == "__main__":
    main()