"""
Allocate seats per ward using decay-based candidate ranking.

Reads:
  cache/decay_table.parquet         — empirical decay factors
  cache/prediction_panel.parquet    — 2026 ward metadata + nominations
  cache/contest_party_wd.parquet    — for cp_wd nominations (n_candidates per party)
  cache/<model>_predictions_2026.parquet  — ward-level party shares to allocate from

Produces one output parquet per (input_model, delta) combination:
  cache/seat_projection_2026_<input_model>_delta_<δ>.parquet

Configurable at top:
  INPUT_MODELS — list of model names to project from
  DELTAS       — list of decay-strength multipliers to run

Modular architecture:
  - `build_candidate_frame`: turns a ward's predicted party shares + nominations
                             into a candidate-level frame with baseline predicted
                             shares (party_share / n_candidates).
  - `apply_decay`: adjusts candidate shares by the decay table, scaled by delta.
  - `allocate_seats`: final ranking and seat assignment with hard constraint
                      (can't win more than nominated).

  Adjustment functions can be added to the pipeline without touching the
  allocator — just append to the adjustments list.
"""

import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"

PARTIES = ["Labour", "Conservative", "Liberal_Democrats", "Green",
           "Reform_UK", "Independent", "Other"]
# Mapping between our model's underscored parties and the canonical party
# names used in decay_table.parquet / contest_party_wd
MODEL_TO_CANONICAL = {
    "Labour": "Labour", "Conservative": "Conservative",
    "Liberal_Democrats": "Liberal Democrats", "Green": "Green",
    "Reform_UK": "Reform UK", "Independent": "Independent", "Other": "Other",
}

# Which predicted-share input parquets to project from
INPUT_MODELS = {
    "base":         ("base_model_predictions_2026.parquet",            "pred_"),
    "updated":      ("updated_model_predictions_2026.parquet",         "upd_"),
    "mrp":          ("mrp_updated_alpha_0.4_predictions_2026.parquet", "pred_"),
    "mrp_national": ("mrp_national_alpha_0.4_predictions_2026.parquet","pred_"),
}

DELTAS = [0.5]

# Decay strength multipliers to run (1.0 = full empirical decay; 0.0 = no decay)



# ---------------------------------------------------------------------------
# Decay table loading / lookup
# ---------------------------------------------------------------------------
def load_decay_dict(path: Path) -> dict:
    """
    Returns a dict keyed on (canonical_party, seats_contested, candidate_rank)
    with median decay as the value. Includes all cells regardless of n, but
    callers should use it with care for thin cells.
    """
    df = pd.read_parquet(path)
    return {
        (row["party"], int(row["seats_contested"]), int(row["candidate_rank"])):
            row["median"]
        for _, row in df.iterrows()
    }


def get_decay(decay_dict: dict, canonical_party: str,
              seats: int, rank: int) -> float:
    """
    Look up decay factor with fallback chain:
      1. Exact (party, seats, rank)
      2. Same party, smaller-seats closest available
      3. A generic fallback by rank (flat decay pattern)
    Rank 1 always returns 1.0 by construction (lead is anchor).
    """
    if rank == 1:
        return 1.0
    key = (canonical_party, seats, rank)
    if key in decay_dict:
        return decay_dict[key]
    # Try dropping to a smaller seats_contested bucket
    for s in range(seats - 1, 1, -1):
        alt = (canonical_party, s, rank)
        if alt in decay_dict:
            return decay_dict[alt]
    # Generic fallback — rough defaults based on observed patterns
    generic = {2: 0.88, 3: 0.82, 4: 0.78, 5: 0.60, 6: 0.40}
    return generic.get(rank, 0.5)


# ---------------------------------------------------------------------------
# Core allocator pieces — modular / composable
# ---------------------------------------------------------------------------
def build_candidate_frame(party_shares: dict, nominations: dict,
                          seats_contested: int) -> pd.DataFrame:
    """
    Expand one ward into a candidate-level DataFrame.

    For each party that fielded ≥1 candidate, produce rows for each candidate
    with baseline share = party_share / n_candidates.
    """
    rows = []
    for party, share in party_shares.items():
        n = nominations.get(party, 0)
        if n <= 0:
            continue
        baseline = share / n if n > 0 else 0.0
        for rank in range(1, n + 1):
            rows.append({
                "party": party,
                "candidate_rank": rank,
                "n_candidates": n,
                "seats_contested": seats_contested,
                "predicted_share": baseline,
            })
    return pd.DataFrame(rows)


def apply_decay(candidates: pd.DataFrame, decay_dict: dict,
                delta: float) -> pd.DataFrame:
    """
    Apply decay factors scaled by delta. Decayed shares are then renormalised
    so the sum of each party's candidates equals the original party prediction
    (preserves the level, redistributes among candidates).

    delta=0 → all decay factors become 1.0 (uniform within party → effectively
             collapses to winner-takes-all because candidates in the same party
             all have equal share, and whichever party leads wins everything).
    delta=1 → full empirical decay.
    """
    if len(candidates) == 0:
        return candidates
    df = candidates.copy()

    def _effective_decay(row):
        canonical = MODEL_TO_CANONICAL.get(row["party"], row["party"])
        median_decay = get_decay(decay_dict, canonical,
                                 int(row["seats_contested"]), int(row["candidate_rank"]))
        return 1.0 - delta * (1.0 - median_decay)

    df["decay_factor"] = df.apply(_effective_decay, axis=1)

    # Raw decayed share before renormalisation
    df["raw_decayed"] = df["predicted_share"] * df["decay_factor"]

    # Renormalise within each party so sum(candidates) = party_share (preserved
    # from the pre-decay baseline). This keeps the party-level prediction intact
    # while redistributing among candidates.
    party_totals_pre = df.groupby("party")["predicted_share"].transform("sum")
    party_totals_post = df.groupby("party")["raw_decayed"].transform("sum")
    # Avoid division-by-zero
    ratio = np.where(party_totals_post > 0,
                     party_totals_pre / party_totals_post, 1.0)
    df["predicted_share"] = df["raw_decayed"] * ratio
    df = df.drop(columns=["raw_decayed"])

    return df


def allocate_seats(candidates: pd.DataFrame, seats_contested: int) -> pd.DataFrame:
    """
    Rank all candidates across all parties by predicted share. Top
    seats_contested win. Hard constraint: can't win more seats than nominated
    (already enforced by construction — we only create `n_candidates` rows
    per party, so a party with 1 candidate can at most win 1 seat).

    Returns candidates frame with new `elected` bool column.
    """
    df = candidates.copy()
    df = df.sort_values("predicted_share", ascending=False).reset_index(drop=True)
    df["elected"] = False
    df.loc[:seats_contested - 1, "elected"] = True
    return df


def project_ward(party_shares: dict, nominations: dict,
                 seats_contested: int,
                 decay_dict: dict, delta: float,
                 adjustments: list = None) -> pd.DataFrame:
    """Full per-ward pipeline: build candidates → apply decay → apply optional
    adjustments → allocate seats."""
    cands = build_candidate_frame(party_shares, nominations, seats_contested)
    if len(cands) == 0:
        return cands
    cands = apply_decay(cands, decay_dict, delta)
    if adjustments:
        for adj in adjustments:
            cands = adj(cands)
    return allocate_seats(cands, seats_contested)


# ---------------------------------------------------------------------------
# Batch projection over 2026 panel
# ---------------------------------------------------------------------------
def project_all_wards(model_preds: pd.DataFrame, panel: pd.DataFrame,
                      cp_2026: pd.DataFrame, decay_dict: dict,
                      delta: float, pred_prefix: str) -> pd.DataFrame:
    """
    Runs project_ward across every 2026 contest. Returns a long-format frame
    with one row per (ballot, party, candidate_rank) + elected flag.
    """
    # Build nominations lookup: {ballot_paper_id: {party: n_candidates}}
    noms = (
        cp_2026.groupby("ballot_paper_id")
        .apply(lambda sub: dict(zip(sub["party"], sub["n_candidates"])))
        .to_dict()
    )

    # Seats_contested lookup (same across all parties in a contest)
    seats_lookup = (
        cp_2026.drop_duplicates("ballot_paper_id")
        .set_index("ballot_paper_id")["seats_contested"]
        .astype(int).to_dict()
    )

    rows = []
    for _, row in model_preds.iterrows():
        bid = row["ballot_paper_id"]
        seats = seats_lookup.get(bid)
        nominations = noms.get(bid, {})
        if not seats or not nominations:
            continue

        party_shares = {
            p: float(row[f"{pred_prefix}{p}"])
            for p in PARTIES
            if f"{pred_prefix}{p}" in row.index
        }
        # Only include parties that actually have nominations in this ward.
        # Use canonical mapping to cross-reference.
        active_shares = {}
        active_noms = {}
        for p in PARTIES:
            canonical = MODEL_TO_CANONICAL[p]
            if canonical in nominations and nominations[canonical] > 0:
                active_shares[p] = party_shares.get(p, 0.0)
                active_noms[p] = int(nominations[canonical])

        if not active_shares:
            continue

        result = project_ward(
            party_shares=active_shares,
            nominations=active_noms,
            seats_contested=seats,
            decay_dict=decay_dict,
            delta=delta,
        )
        if len(result) == 0:
            continue
        result["ballot_paper_id"] = bid
        rows.append(result)

    if not rows:
        return pd.DataFrame()
    return pd.concat(rows, ignore_index=True)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("Loading decay table + panels...")
    decay_dict = load_decay_dict(CACHE_DIR / "decay_table.parquet")
    panel = pd.read_parquet(CACHE_DIR / "prediction_panel.parquet")
    # Use contest_party_all (not _wd) because boundary-patched ballots use
    # synthetic GSS codes (SYN_*) that aren't in the E05/W05/E58 filter. Their
    # nomination counts are only in the full frame.
    cp = pd.read_parquet(CACHE_DIR / "contest_party_all.parquet")
    cp["election_date"] = pd.to_datetime(cp["election_date"], errors="coerce")

    # 2026 contests (scheduled May 2026 only — exclude early by-elections)
    cp_2026 = cp[(cp["election_date"].dt.year == 2026) & ~cp["by_election"]].copy()
    n_contests = cp_2026["ballot_paper_id"].nunique()
    print(f"  decay table cells: {len(decay_dict):,}")
    print(f"  2026 scheduled contests (incl. boundary patches): {n_contests:,}")

    # Build match_source lookup from prediction_panel so we can carry it into
    # the projection output
    match_source_lookup = (
        panel.set_index("ballot_paper_id")["match_source"].to_dict()
        if "match_source" in panel.columns else {}
    )

    # Project for each (model, delta) combination
    for model_name, (pred_file, prefix) in INPUT_MODELS.items():
        model_preds = pd.read_parquet(CACHE_DIR / pred_file)
        print(f"\n{'=' * 60}")
        print(f"Projecting from model: {model_name}  (prefix: {prefix})")
        print(f"{'=' * 60}")

        for delta in DELTAS:
            print(f"\n  delta = {delta:.3f}")
            projection = project_all_wards(
                model_preds, panel, cp_2026, decay_dict, delta, prefix,
            )
            if projection.empty:
                print(f"    (no projection produced)")
                continue

            # Attach match_source to every row so downstream consumers can
            # distinguish confident predictions from boundary-patch fallbacks.
            projection["match_source"] = projection["ballot_paper_id"].map(
                match_source_lookup
            ).fillna("scheduled")

            n_wards = projection["ballot_paper_id"].nunique()
            n_elected = projection["elected"].sum()
            elected = projection[projection["elected"]]
            seat_counts = elected.groupby("party").size().sort_values(ascending=False)

            print(f"    wards projected: {n_wards:,}  |  seats allocated: {n_elected:,}")
            print(f"    seats by party:")
            for party, n in seat_counts.items():
                print(f"      {party:<22} {n:>6,}")

            # Show seat counts broken down by match_source — flags how much
            # of the projection rests on confident vs patched predictions.
            ms_seats = (
                elected.groupby(["match_source", "party"])
                .size().unstack(fill_value=0)
            )
            print(f"    seats by match_source × party:")
            print(ms_seats.to_string().replace("\n", "\n      "))

            out_file = CACHE_DIR / f"seat_projection_2026_{model_name}_delta_{delta:.3f}.parquet"
            projection.to_parquet(out_file)

    print("\nDone.")


if __name__ == "__main__":
    main()