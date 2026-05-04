"""
Backtest optimal δ on 2018→2022 OOF predictions.

Reuses allocate_seats' core functions so the backtest uses IDENTICAL logic
to the live pipeline.

For each δ:
  - Allocate seats for every 2022 scheduled ward using OOF predictions
  - Compare predicted winners to actual 2022 winners
  - Count seats correctly allocated (sum over wards of min(predicted_party,
    actual_party) across parties)

Output: cache/backtest_delta_2022.parquet with δ vs accuracy.
"""

import sys
import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache"
sys.path.insert(0, str(ROOT / "scripts"))

# Reuse the allocator's exact logic
from allocate_seats import (
    PARTIES,
    MODEL_TO_CANONICAL,
    load_decay_dict,
    project_ward,
)

DELTAS = [0.0, 0.1, 0.2, 0.3, 0.333, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0]


def main():
    print("Loading artefacts...")
    oof = pd.read_parquet(CACHE / "base_2022_model_oof_predictions.parquet")
    decay_dict = load_decay_dict(CACHE / "decay_table.parquet")
    results = pd.read_parquet(CACHE / "results.parquet")

    # Pivot OOF to wide: one row per ballot, pred_<party> columns
    oof_wide = (
        oof.pivot(index="ballot_paper_id", columns="party", values="predicted")
           .reset_index()
    )
    # Ensure all 7 party columns present (Reform_UK may be missing if skipped)
    for p in PARTIES:
        if p not in oof_wide.columns:
            oof_wide[p] = 0.0
    oof_wide[PARTIES] = oof_wide[PARTIES].fillna(0.0).clip(0, 100)
    print(f"OOF predictions: {len(oof_wide)} ballots")

    # 2022 May scheduled contests — actuals + nominations
    r_2022 = results[
        (results["election_date"] == pd.Timestamp("2022-05-05")) &
        (~results["by_election"])
    ].copy()
    print(f"2022 scheduled result rows: {len(r_2022)}")

    # Nominations per (ballot, canonical_party): count candidates
    noms_by_ballot = (
        r_2022.groupby(["ballot_paper_id", "party"])
        .size().reset_index(name="n_candidates")
        .groupby("ballot_paper_id")
        .apply(lambda sub: dict(zip(sub["party"], sub["n_candidates"])))
        .to_dict()
    )

    # Seats contested per ballot
    seats_by_ballot = (
        r_2022.drop_duplicates("ballot_paper_id")
        .set_index("ballot_paper_id")["seats_contested"]
        .astype(int).to_dict()
    )

    # Actual winners: {ballot: {canonical_party: n_seats_won}}
    actual_by_ballot = {}
    for (bid, party), n in r_2022[r_2022["elected"]].groupby(["ballot_paper_id", "party"]).size().items():
        actual_by_ballot.setdefault(bid, {})[party] = int(n)

    # Only backtest ballots present in all three: OOF, nominations, actuals
    scorable = (set(oof_wide["ballot_paper_id"])
                & set(noms_by_ballot.keys())
                & set(actual_by_ballot.keys()))
    print(f"Scorable ballots (in OOF ∩ nominations ∩ actuals): {len(scorable)}")

    oof_indexed = oof_wide.set_index("ballot_paper_id")

    # Sweep δ
    results_rows = []
    for delta in DELTAS:
        total_seats = 0
        seats_correct = 0
        wards_scored = 0

        for bid in scorable:
            seats = seats_by_ballot.get(bid)
            noms = noms_by_ballot.get(bid, {})
            if not seats or not noms:
                continue

            # Party shares keyed on model-schema party names (underscored)
            party_shares = {
                p: float(oof_indexed.loc[bid, p])
                for p in PARTIES
                if oof_indexed.loc[bid, p] > 0
            }
            # Filter to parties that actually had nominations (canonical names)
            active_shares = {}
            active_noms = {}
            for p in PARTIES:
                canonical = MODEL_TO_CANONICAL[p]
                if canonical in noms and noms[canonical] > 0:
                    active_shares[p] = party_shares.get(p, 0.0)
                    active_noms[p] = int(noms[canonical])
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

            # Convert predicted winners to {canonical_party: count}
            elected = result[result["elected"]]
            predicted = {
                MODEL_TO_CANONICAL[row["party"]]: int(count)
                for (row_party, count), row in zip(
                    elected["party"].value_counts().items(),
                    elected.drop_duplicates("party").to_dict("records")
                )
                for row_party in [row["party"]]
            }
            # Simpler: just count per party in elected
            predicted = (
                elected.assign(canonical=elected["party"].map(MODEL_TO_CANONICAL))
                       .groupby("canonical").size().to_dict()
            )

            actual = actual_by_ballot.get(bid, {})

            # Seat-level accuracy: sum over all parties of min(predicted, actual)
            all_parties = set(predicted.keys()) | set(actual.keys())
            ward_correct = sum(
                min(predicted.get(p, 0), actual.get(p, 0)) for p in all_parties
            )
            total_seats += seats
            seats_correct += ward_correct
            wards_scored += 1

        accuracy = seats_correct / total_seats if total_seats else 0.0
        results_rows.append({
            "delta": delta,
            "wards_scored": wards_scored,
            "seats_correct": seats_correct,
            "seats_total": total_seats,
            "accuracy": round(accuracy, 4),
        })
        print(f"  δ={delta:.3f}: {seats_correct:,}/{total_seats:,} = {accuracy:.3%}")

    results_df = pd.DataFrame(results_rows)
    results_df.to_parquet(CACHE / "backtest_delta_2022.parquet")

    best = results_df.loc[results_df["accuracy"].idxmax()]
    print(f"\n=== Optimal δ (maximum seat allocation accuracy, 2022 OOF) ===")
    print(f"  δ = {best['delta']}")
    print(f"  Seats correctly allocated: {int(best['seats_correct']):,}/{int(best['seats_total']):,}")
    print(f"  Accuracy: {best['accuracy']:.3%}")


if __name__ == "__main__":
    main()