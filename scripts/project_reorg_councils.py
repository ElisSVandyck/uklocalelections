"""
Project seats at council level for reorg councils where ward geography
doesn't exist yet (East Surrey, West Surrey, Essex/Norfolk/Suffolk district
reorgs).

These councils have 308 ballots in the master data but no GSS codes — their
ward boundaries are being drawn up for May 2026 without an associated ONS
LSOA → ward lookup. The ward-level projector can't meaningfully predict per-
ward outcomes here. Instead we aggregate at the council level:

  1. Get source 2021 vote shares for each reorg area (Surrey County Council
     2021 for East/West Surrey; Essex County Council 2021 for Essex reorg;
     etc.)
  2. Estimate 2021 → 2025 drift using counties that had elections in BOTH
     2021 and 2025 (Derbyshire, Cambridgeshire, Gloucestershire, etc.).
     Median drift per party is our estimate for counties that DIDN'T have
     2025 elections.
  3. Apply by-election updater drift on top (2025 → 2026, ~12 months).
  4. Convert adjusted vote shares → seat counts via an empirical vote→seat
     curve fit from 2025 county council results.
  5. Integer-round per-party seats using largest-remainder method, honouring
     total council seat count.

Output:
  cache/seat_projection_reorg_councils.parquet
    — one row per (council, party) with vote_share, seat_share, seats_allocated,
      total_council_seats, and source tier flags.
"""

import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"

# Model party names (underscored) vs raw party names (spaces) — we use raw
# names throughout here because cp has raw names
RAW_PARTIES = [
    "Labour", "Conservative", "Liberal Democrats", "Green",
    "Reform UK", "Independent", "Other",
]

# Mapping from reorg council slug → source county name in 2021 data
# (the county that this reorg-council is being carved out of).
# For multi-way reorgs (Surrey → East/West Surrey), both new councils source
# from the same old county — v1 assumes identical vote shares; a future
# refinement could hand-curate district-level mappings.
REORG_COUNCIL_TO_SOURCE = {
    "east-surrey": "Surrey",
    "west-surrey": "Surrey",
    "essex": "Essex",
    "norfolk": "Norfolk",
    "suffolk": "Suffolk",
}


# ---------------------------------------------------------------------------
# Data loaders
# ---------------------------------------------------------------------------
def load_inputs():
    cp = pd.read_parquet(CACHE_DIR / "contest_party_all.parquet")
    cp["election_date"] = pd.to_datetime(cp["election_date"], errors="coerce")

    results = pd.read_parquet(CACHE_DIR / "results.parquet")
    results["election_date"] = pd.to_datetime(results["election_date"], errors="coerce")

    patch = pd.read_parquet(CACHE_DIR / "patch_2026_boundaries.parquet")
    updater = pd.read_parquet(CACHE_DIR / "updater_signal.parquet")

    return cp, results, patch, updater


# ---------------------------------------------------------------------------
# County-level vote shares and seat shares for a given year
# ---------------------------------------------------------------------------
def compute_county_shares(cp: pd.DataFrame, results: pd.DataFrame,
                          year: int) -> pd.DataFrame:
    """
    For each (county, party) in `year`, compute:
      vote_share  — sum of party's candidate votes / total votes in county
      seat_share  — seats won by party / seats in county
      n_divisions — for diagnostic

    Only uses scheduled (non-by-election), result-reported, non-uncontested
    contests in counties (match_scope is a E10* county code).
    """
    cpy = cp[
        (cp["election_date"].dt.year == year)
        & ~cp["by_election"]
        & cp["has_results"]
        & ~cp["is_uncontested"]
        & cp["cty_nm"].notna()
    ].copy()

    if len(cpy) == 0:
        return pd.DataFrame()

    # Vote shares by (county, party): sum of total_votes per party / sum per county
    votes = (
        cpy.groupby(["cty_nm", "party"])["total_votes"].sum()
        .reset_index(name="party_votes")
    )
    cty_total = (
        cpy.groupby("cty_nm")["total_votes"].sum()
        .reset_index(name="cty_total_votes")
    )
    shares = votes.merge(cty_total, on="cty_nm")
    shares["vote_share"] = shares["party_votes"] / shares["cty_total_votes"] * 100

    # Seat shares: count elected=True rows per (county, party)
    ry = results[
        (results["election_date"].dt.year == year)
        & ~results["by_election"]
        & results["elected"].fillna(False)
    ]
    cpy_geog = cpy.drop_duplicates("ballot_paper_id")[["ballot_paper_id", "cty_nm"]]
    ry_geog = ry.merge(cpy_geog, on="ballot_paper_id", how="inner")
    seats = (
        ry_geog.groupby(["cty_nm", "party"]).size()
        .reset_index(name="party_seats")
    )
    cty_seats = (
        ry_geog.groupby("cty_nm").size()
        .reset_index(name="cty_total_seats")
    )
    seat_shares = seats.merge(cty_seats, on="cty_nm")
    seat_shares["seat_share"] = (
        seat_shares["party_seats"] / seat_shares["cty_total_seats"] * 100
    )

    out = shares.merge(seat_shares[["cty_nm", "party", "party_seats",
                                     "cty_total_seats", "seat_share"]],
                       on=["cty_nm", "party"], how="left")
    out["party_seats"] = out["party_seats"].fillna(0).astype(int)
    out["seat_share"] = out["seat_share"].fillna(0.0)
    out["year"] = year
    return out


# ---------------------------------------------------------------------------
# 2021 → 2025 drift: use counties that had elections in both years
# ---------------------------------------------------------------------------
def compute_drift_21_to_25(shares_21: pd.DataFrame,
                            shares_25: pd.DataFrame) -> pd.Series:
    """
    Per party: median drift (2025 vote share - 2021 vote share) across
    counties that appear in both years.
    """
    both = shares_21.merge(
        shares_25[["cty_nm", "party", "vote_share"]].rename(
            columns={"vote_share": "share_25"}),
        on=["cty_nm", "party"], how="inner"
    )
    both["drift"] = both["share_25"] - both["vote_share"]
    drift = both.groupby("party")["drift"].median()
    return drift


# ---------------------------------------------------------------------------
# Empirical vote → seat curve (from 2025 counties)
# ---------------------------------------------------------------------------
def build_vote_to_seat_lookup(shares_25: pd.DataFrame) -> pd.DataFrame:
    """
    Build a per-party lookup: for a given vote_share, what seat_share do we
    typically see? We bin vote_share into 5-point buckets and compute the
    median seat_share per bucket per party.
    """
    df = shares_25[["party", "vote_share", "seat_share"]].copy()
    df["vote_bucket"] = (df["vote_share"] // 5).astype(int) * 5  # floor to 5
    lookup = (
        df.groupby(["party", "vote_bucket"])["seat_share"]
        .agg(["median", "count"])
        .reset_index()
        .rename(columns={"median": "seat_share_med", "count": "n"})
    )
    return lookup


def lookup_seat_share(lookup: pd.DataFrame, party: str, vote_share: float) -> float:
    """Look up expected seat share given a party and vote share. Falls back
    to linear extrapolation if exact bucket unobserved."""
    party_lookup = lookup[lookup["party"] == party].sort_values("vote_bucket")
    if len(party_lookup) == 0:
        # Unknown party — fall back to proportional
        return vote_share

    vs = vote_share
    buckets = party_lookup["vote_bucket"].values
    shares = party_lookup["seat_share_med"].values

    if vs <= buckets[0]:
        # Below observed range: linear from origin to first bucket
        if buckets[0] == 0:
            return shares[0]
        return shares[0] * (vs / buckets[0])
    if vs >= buckets[-1]:
        # Above observed range: extrapolate beyond last bucket conservatively
        # — cap at 100%
        return min(100.0, shares[-1] + (vs - buckets[-1]) * (shares[-1] / buckets[-1]))
    # Interpolate between adjacent buckets
    for i in range(len(buckets) - 1):
        if buckets[i] <= vs <= buckets[i + 1]:
            w = (vs - buckets[i]) / (buckets[i + 1] - buckets[i])
            return shares[i] * (1 - w) + shares[i + 1] * w
    return vote_share  # shouldn't reach


# ---------------------------------------------------------------------------
# Largest-remainder rounding to total seats
# ---------------------------------------------------------------------------
def largest_remainder(shares: dict, total_seats: int) -> dict:
    """Round {party: share} to integer seat counts summing to total_seats."""
    raw = {p: s * total_seats / 100 for p, s in shares.items()}
    floored = {p: int(np.floor(v)) for p, v in raw.items()}
    remainders = {p: raw[p] - floored[p] for p in raw}
    remaining = total_seats - sum(floored.values())
    # Allocate remaining seats to parties with largest remainders
    by_remainder = sorted(remainders.items(), key=lambda kv: -kv[1])
    for p, _ in by_remainder[:remaining]:
        floored[p] += 1
    return floored


# ---------------------------------------------------------------------------
# Main: compute projections per reorg council
# ---------------------------------------------------------------------------
def main():
    print("Loading inputs...")
    cp, results, patch, updater = load_inputs()

    # Compute county-level shares for 2021 (source data) and 2025 (for drift
    # calibration + seat-share curve)
    print("\nComputing county shares 2021...")
    shares_21 = compute_county_shares(cp, results, 2021)
    print(f"  {shares_21['cty_nm'].nunique()} counties, {len(shares_21):,} (county, party) rows")

    print("\nComputing county shares 2025...")
    shares_25 = compute_county_shares(cp, results, 2025)
    print(f"  {shares_25['cty_nm'].nunique()} counties, {len(shares_25):,} (county, party) rows")

    # Drift 2021 → 2025 per party
    print("\nEstimating 2021 → 2025 drift (median across counties in both)...")
    drift_21_to_25 = compute_drift_21_to_25(shares_21, shares_25)
    print("  Median drift per party (vote-share percentage points):")
    for p, d in drift_21_to_25.items():
        print(f"    {p:<22} {d:+.2f}")

    # Build vote → seat curve from 2025
    print("\nBuilding vote → seat lookup from 2025 counties...")
    seat_curve = build_vote_to_seat_lookup(shares_25)
    print(f"  {len(seat_curve):,} (party, vote_bucket) cells")

    # Recent by-election drift 2025 → 2026 (national)
    national_recent_drift = (
        updater[updater["region"] == "__NATIONAL__"]
        .set_index("party")["residual_recent_shrunk"]
        .fillna(0.0)
    )
    print("\nNational recent-by-election drift (2025 → 2026):")
    for p in RAW_PARTIES:
        mapped_p = p.replace(" ", "_")
        val = national_recent_drift.get(mapped_p, 0.0)
        print(f"    {p:<22} {val:+.2f}")

    # For each reorg council, compute projection
    reorg_councils = patch[patch["match_source"] == "region_average"]
    reorg_councils = reorg_councils[reorg_councils["council_slug"].isin(REORG_COUNCIL_TO_SOURCE.keys())]

    if len(reorg_councils) == 0:
        print("\nNo reorg councils found in patch data")
        return

    # Council → total seats lookup from cp_full for May 2026
    cp_26 = cp[
        (cp["election_date"] == pd.Timestamp("2026-05-07"))
        & ~cp["by_election"]
    ].drop_duplicates("ballot_paper_id")
    cp_26["council_slug"] = cp_26["ballot_paper_id"].str.extract(r"local\.([^.]+)", expand=False)
    council_seats = (
        cp_26.groupby("council_slug")["seats_contested"].sum()
        .astype(int).to_dict()
    )

    print(f"\nProjecting {reorg_councils['council_slug'].nunique()} reorg councils...")
    out_rows = []

    for council_slug, source_county in REORG_COUNCIL_TO_SOURCE.items():
        if council_slug not in council_seats:
            print(f"  skipped: {council_slug} (no 2026 seats in data)")
            continue

        total_seats = council_seats[council_slug]
        src_shares = shares_21[shares_21["cty_nm"] == source_county]
        if len(src_shares) == 0:
            print(f"  skipped: no 2021 data for source county {source_county}")
            continue

        # Build per-party adjusted share
        adjusted_shares = {}
        for party in RAW_PARTIES:
            party_row = src_shares[src_shares["party"] == party]
            base_share = float(party_row["vote_share"].iloc[0]) if len(party_row) > 0 else 0.0

            drift_21_25 = float(drift_21_to_25.get(party, 0.0))
            drift_25_26 = float(national_recent_drift.get(party.replace(" ", "_"), 0.0))
            adj_share = base_share + drift_21_25 + drift_25_26
            adjusted_shares[party] = max(0.0, adj_share)

        # Renormalise so shares sum to 100
        total = sum(adjusted_shares.values())
        if total > 0:
            adjusted_shares = {p: v / total * 100 for p, v in adjusted_shares.items()}

        # Convert to expected seat share via 2025 empirical curve
        seat_shares = {}
        for party, vs in adjusted_shares.items():
            ss = lookup_seat_share(seat_curve, party, vs)
            seat_shares[party] = ss

        # Renormalise seat shares to 100
        ss_total = sum(seat_shares.values())
        if ss_total > 0:
            seat_shares = {p: v / ss_total * 100 for p, v in seat_shares.items()}

        # Allocate integer seats
        seat_counts = largest_remainder(seat_shares, total_seats)

        print(f"\n  {council_slug} (source: {source_county}, {total_seats} seats total):")
        print(f"    {'party':<22} {'vote_share':>10} {'seat_share':>10} {'seats':>6}")
        for party in RAW_PARTIES:
            vs = adjusted_shares.get(party, 0.0)
            ss = seat_shares.get(party, 0.0)
            n = seat_counts.get(party, 0)
            print(f"    {party:<22} {vs:>10.1f} {ss:>10.1f} {n:>6}")

            out_rows.append({
                "council_slug": council_slug,
                "source_county": source_county,
                "party": party,
                "vote_share_estimated": round(vs, 2),
                "seat_share_estimated": round(ss, 2),
                "seats_allocated": n,
                "total_council_seats": total_seats,
                "drift_21_to_25": round(drift_21_to_25.get(party, 0.0), 2),
                "drift_25_to_26": round(national_recent_drift.get(
                    party.replace(" ", "_"), 0.0), 2),
            })

    out_df = pd.DataFrame(out_rows)
    out_path = CACHE_DIR / "seat_projection_reorg_councils.parquet"
    out_df.to_parquet(out_path)
    print(f"\nSaved: {out_path}  ({len(out_df):,} rows)")


if __name__ == "__main__":
    main()