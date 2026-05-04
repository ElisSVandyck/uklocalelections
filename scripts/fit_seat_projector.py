"""
Compute and save the empirical decay table from historical candidate-level
results.

For each (party, seats_contested, candidate_rank):
  - candidate_rank = 1 is the party's lead candidate in that contest (highest vote share)
  - candidate_rank = 2 is second-best, etc.
  - ratio_to_lead = candidate_share / lead_candidate_share

We aggregate across all scheduled multi-seat contests in the dataset, producing
median and percentile statistics per (party, seats, rank) cell. The median is
the decay factor used by allocate_seats.py.

Output:
  cache/decay_table.parquet   — long-format rows with columns
    party, seats_contested, candidate_rank, n, median, p25, p75, p10, p90

Design note: we pool across years rather than compute per-cycle decay, because
the decay dynamics (intra-party candidate drop-off) are driven by personal
vote / slate ordering / ballot position effects that are stable over time.
National mood shifts affect party-level share but barely affect intra-party
dispersion.
"""

import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"

# Parties to produce decay statistics for. Reform UK is included despite
# thin history — it had ~230 2-seat and 3-seat contests in 2025, enough
# for a rough estimate.
PARTIES = ["Labour", "Conservative", "Liberal Democrats", "Green",
           "Reform UK", "Independent", "Other"]

# Minimum cell size for a decay value to be reported as reliable.
# Cells below this get a "_reliable=False" flag but still populate,
# for fallback lookups.
MIN_N_RELIABLE = 20


def compute_decay_table(results: pd.DataFrame, parties: list[str]) -> pd.DataFrame:
    """Compute candidate rank ratios across all multi-seat scheduled contests."""
    multi_seat = results[
        results["has_results"]
        & ~results["is_uncontested"]
        & (results["seats_contested"] >= 2)
        & results["party"].isin(parties)
    ].copy()

    # Within each (ballot, party), rank candidates by vote share descending
    # and compute each candidate's ratio to the lead candidate.
    def _rank_and_ratio(sub):
        sub = sub.sort_values("vote_share_candidate", ascending=False).reset_index(drop=True)
        lead = sub.iloc[0]["vote_share_candidate"]
        if lead == 0 or pd.isna(lead):
            return None
        sub["candidate_rank"] = range(1, len(sub) + 1)
        sub["ratio_to_lead"] = sub["vote_share_candidate"] / lead
        return sub

    ratios = (
        multi_seat
        .groupby(["ballot_paper_id", "party", "seats_contested"], group_keys=False)
        .apply(_rank_and_ratio)
    )

    if ratios is None or len(ratios) == 0:
        return pd.DataFrame()

    ratios = ratios.dropna(subset=["ratio_to_lead"])
    print(f"  Candidate-rows with computed ratios: {len(ratios):,}")

    # Aggregate to (party, seats_contested, candidate_rank) cells
    agg = (
        ratios.groupby(["party", "seats_contested", "candidate_rank"])
        .agg(
            n=("ratio_to_lead", "count"),
            median=("ratio_to_lead", "median"),
            p25=("ratio_to_lead", lambda x: x.quantile(0.25)),
            p75=("ratio_to_lead", lambda x: x.quantile(0.75)),
            p10=("ratio_to_lead", lambda x: x.quantile(0.10)),
            p90=("ratio_to_lead", lambda x: x.quantile(0.90)),
        )
        .reset_index()
    )
    agg["reliable"] = agg["n"] >= MIN_N_RELIABLE

    # Round for readability
    for col in ["median", "p25", "p75", "p10", "p90"]:
        agg[col] = agg[col].round(4)

    return agg


def main():
    print("Loading results...")
    results = pd.read_parquet(CACHE_DIR / "results.parquet")

    print(f"  candidate rows total: {len(results):,}")

    decay = compute_decay_table(results, PARTIES)
    if decay.empty:
        print("ERROR: no decay data computed")
        return

    print("\n" + "=" * 70)
    print("DECAY TABLE — median ratio_to_lead per (party, seats, rank)")
    print("=" * 70)
    for party in PARTIES:
        sub = decay[decay["party"] == party]
        if len(sub) == 0:
            continue
        print(f"\n{party}:")
        print(sub[["seats_contested", "candidate_rank", "n", "median",
                   "p25", "p75", "reliable"]].to_string(index=False))

    # Save
    out = CACHE_DIR / "decay_table.parquet"
    decay.to_parquet(out)
    print(f"\nSaved: {out}  ({len(decay):,} rows)")


if __name__ == "__main__":
    main()