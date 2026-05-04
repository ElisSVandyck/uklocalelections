"""
Build updater signal from by-election residuals.

Consumes: cache/base_model_byelection_residuals.parquet
  — one row per (by-election × party-that-stood), with columns:
    ballot_paper_id, party, election_date, nuts1, post_label,
    actual, predicted, residual

Produces: cache/updater_signal.parquet
  — one row per (region, party), with columns:
    region ("__NATIONAL__" or a NUTS1 name), party,
    n_all, n_recent,
    residual_all_mean, residual_all_shrunk,
    residual_recent_mean, residual_recent_shrunk

Methodology:
  - `residual_all`    = mean residual across ALL usable by-elections since
                        RECENT_CUTOFF (the base model's tracking cutoff)
  - `residual_recent` = mean residual across by-elections within the last
                        RECENT_DAYS days from the most recent by-election date
                        in the dataset
  - Regional estimates are shrunk toward the national mean using a standard
    Bayesian-style formula:
        shrunk = (n * regional + k * national) / (n + k)
    where k is the shrinkage strength (higher = more shrinkage). The `all`
    and `recent` variants use the same shrinkage constant but apply it
    separately.
  - "Other" and "Independent" are passed through unchanged — the base model
    can't predict them, so the residual is near-meaningless as a "drift"
    signal. Downstream consumers should treat them with caution.
"""

import pandas as pd
import numpy as np
from pathlib import Path

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"

RECENT_DAYS = 90           # window for "recent drift" aggregation
SHRINKAGE_K = 20.0         # regional estimates shrink toward national; higher = more

# Alpha coefficient: how strongly to apply the by-election residual as an
# adjustment to base predictions. 0.0 = ignore; 1.0 = full residual.
# Reasons to discount below 1:
#   - by-election turnout ~15-20% vs ~35-40% scheduled → swings inflated
#   - by-election voters more engaged/protest-inclined → not representative
#   - residual aggregation has shrinkage + smoothing noise
# 0.5 is a sensible starting value — approximately half of the by-election
# drift applied to the prediction.
ALPHA = 0.5

# How to blend the "recent" and "all" signals. Weight on recent (0..1).
# 1.0 = use only recent window; 0.0 = use only all-time.
# 0.6 gives slightly more weight to recent drift (Green surge, Reform peak-past
# effects) without abandoning older data.
RECENT_WEIGHT = 0.6

PARTIES = [
    "Labour", "Conservative", "Liberal_Democrats", "Green",
    "Reform_UK", "Independent", "Other",
]


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------
def aggregate_one_window(resid: pd.DataFrame, parties: list[str],
                         shrinkage_k: float) -> pd.DataFrame:
    """
    Aggregate residuals to (region, party) level with shrinkage toward
    national. Input `resid` should already be filtered to the time window
    you want (e.g. "all" or "recent"). Returns DataFrame with columns:
        region, party, n, mean, shrunk
    """
    rows = []
    for party in parties:
        p = resid[resid["party"] == party]
        if len(p) == 0:
            continue

        # National first (needed for shrinkage of regional)
        national_mean = p["residual"].mean()
        rows.append({
            "region": "__NATIONAL__",
            "party": party,
            "n": len(p),
            "mean": national_mean,
            "shrunk": national_mean,   # national isn't shrunk
        })

        # Regional
        for region, p_reg in p.groupby("nuts1"):
            n = len(p_reg)
            reg_mean = p_reg["residual"].mean()
            shrunk = (n * reg_mean + shrinkage_k * national_mean) / (n + shrinkage_k)
            rows.append({
                "region": region,
                "party": party,
                "n": n,
                "mean": reg_mean,
                "shrunk": shrunk,
            })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("Loading by-election residuals...")
    resid = pd.read_parquet(CACHE_DIR / "base_model_byelection_residuals.parquet")
    resid["election_date"] = pd.to_datetime(resid["election_date"], errors="coerce")

    print(f"  total (by-election × party) rows: {len(resid):,}")
    print(f"  date range: {resid['election_date'].min().date()} "
          f"to {resid['election_date'].max().date()}")

    # Define the recent window relative to the most recent by-election date
    # in the dataset, not relative to "today" — keeps the builder reproducible
    max_date = resid["election_date"].max()
    recent_cutoff = max_date - pd.Timedelta(days=RECENT_DAYS)
    resid_recent = resid[resid["election_date"] >= recent_cutoff].copy()
    print(f"\n  'recent' window: {recent_cutoff.date()} → {max_date.date()} "
          f"({len(resid_recent):,} rows, {resid_recent['ballot_paper_id'].nunique()} by-elections)")

    # -----------------------------------------------------------------
    # Aggregate both windows
    # -----------------------------------------------------------------
    agg_all = aggregate_one_window(resid, PARTIES, SHRINKAGE_K)
    agg_recent = aggregate_one_window(resid_recent, PARTIES, SHRINKAGE_K)

    # Merge the two aggregations on (region, party) so each row has both
    # signals side-by-side. Some (region, party) combos may be present in
    # `all` but absent from `recent` (no recent by-elections) — use outer
    # join and leave NaN where recent data is missing.
    signal = agg_all.rename(columns={
        "n": "n_all",
        "mean": "residual_all_mean",
        "shrunk": "residual_all_shrunk",
    }).merge(
        agg_recent.rename(columns={
            "n": "n_recent",
            "mean": "residual_recent_mean",
            "shrunk": "residual_recent_shrunk",
        }),
        on=["region", "party"], how="outer",
    )

    # Fill n_recent=0 where there were no recent observations
    signal["n_recent"] = signal["n_recent"].fillna(0).astype(int)

    # -----------------------------------------------------------------
    # Diagnostic print
    # -----------------------------------------------------------------
    print("\n" + "=" * 70)
    print("NATIONAL UPDATER SIGNAL")
    print("=" * 70)
    nat = signal[signal["region"] == "__NATIONAL__"].copy()
    nat = nat.sort_values("residual_all_mean", ascending=False)
    print(nat[[
        "party", "n_all", "residual_all_mean",
        "n_recent", "residual_recent_mean",
    ]].round(2).to_string(index=False))

    print("\n" + "=" * 70)
    print("REGIONAL UPDATER SIGNAL — Green (where we suspect recent surge)")
    print("=" * 70)
    gp = signal[(signal["party"] == "Green") & (signal["region"] != "__NATIONAL__")]
    gp = gp.sort_values("residual_recent_shrunk", ascending=False)
    print(gp[[
        "region", "n_all", "residual_all_shrunk",
        "n_recent", "residual_recent_shrunk",
    ]].round(2).to_string(index=False))

    # -----------------------------------------------------------------
    # Save signal
    # -----------------------------------------------------------------
    signal.to_parquet(CACHE_DIR / "updater_signal.parquet")
    print(f"\nSaved: {CACHE_DIR / 'updater_signal.parquet'}  ({len(signal):,} rows)")

    # =================================================================
    # APPLY signal to base predictions → updated predictions
    # =================================================================
    print("\n" + "=" * 70)
    print(f"APPLYING UPDATER TO BASE PREDICTIONS  "
          f"(α={ALPHA}, recent_weight={RECENT_WEIGHT})")
    print("=" * 70)

    base_pred = pd.read_parquet(CACHE_DIR / "base_model_predictions_2026.parquet")
    panel     = pd.read_parquet(CACHE_DIR / "prediction_panel.parquet")[
        ["ballot_paper_id", "post_label", "nuts1", "gss"]
    ]

    # Join region onto base predictions
    merged = base_pred.merge(panel, on="ballot_paper_id", how="left")

    # Build the effective signal per (region, party) using a principled
    # blend that doesn't silently drop recent-trend information when a
    # region lacks recent data.
    #
    # Priority of inputs (best to worst):
    #   1. regional_recent  — direct recent regional evidence
    #   2. national_recent  — captures the national drift that a region
    #                          with no recent by-elections would likely
    #                          share in (e.g. London + Green surge)
    #   3. regional_all     — older regional baseline
    #   4. national_all     — final fallback
    #
    # Blend logic:
    #   - If regional_recent available: 60% regional_recent + 40% regional_all
    #   - Else if regional_all AND national_recent available:
    #          60% national_recent + 40% regional_all
    #     (use national for the "where things are going" signal, but keep
    #     the regional-specific level as a baseline anchor)
    #   - Else fall through to whatever we have, preferring national_recent
    #     over regional_all over national_all
    sig_wide = signal.copy()

    # Build per-party national_recent and national_all lookups
    national_recent_by_party = (
        sig_wide[sig_wide["region"] == "__NATIONAL__"]
        .set_index("party")["residual_recent_shrunk"]
    )
    national_all_by_party = (
        sig_wide[sig_wide["region"] == "__NATIONAL__"]
        .set_index("party")["residual_all_shrunk"]
    )

    def compute_effective(row):
        party = row["party"]
        reg_recent = row["residual_recent_shrunk"]
        reg_all = row["residual_all_shrunk"]
        nat_recent = national_recent_by_party.get(party, np.nan)
        nat_all = national_all_by_party.get(party, np.nan)

        # Tier 1: regional recent available
        if pd.notna(reg_recent) and pd.notna(reg_all):
            return RECENT_WEIGHT * reg_recent + (1 - RECENT_WEIGHT) * reg_all
        # Tier 2: no regional recent but national recent and regional all both available
        if pd.notna(nat_recent) and pd.notna(reg_all):
            return RECENT_WEIGHT * nat_recent + (1 - RECENT_WEIGHT) * reg_all
        # Tier 3: only regional recent or only regional all
        if pd.notna(reg_recent):
            return reg_recent
        if pd.notna(reg_all):
            return reg_all
        # Tier 4: fall back to national
        if pd.notna(nat_recent):
            return nat_recent
        if pd.notna(nat_all):
            return nat_all
        return 0.0

    sig_wide["effective_signal"] = sig_wide.apply(compute_effective, axis=1)

    # For the fallback when the region×party row is missing entirely from
    # sig_wide (very rare — means no by-election touched that region with
    # that party), use the national effective signal.
    national_effective = (
        sig_wide[sig_wide["region"] == "__NATIONAL__"]
        .set_index("party")["effective_signal"]
    )

    # Join effective signal onto each (ward, party) combination
    updated_out = merged[["ballot_paper_id", "post_label", "nuts1"]].copy()
    for party in PARTIES:
        base_col = f"pred_{party}"
        updated_col = f"upd_{party}"
        # Build per-region signal lookup for this party
        p_sig = sig_wide[sig_wide["party"] == party][
            ["region", "effective_signal"]
        ].rename(columns={"effective_signal": f"_sig_{party}"})
        j = merged[["ballot_paper_id", "nuts1", base_col]].merge(
            p_sig, left_on="nuts1", right_on="region", how="left"
        )
        # Fallback to national for wards in regions with no data for this party
        national_val = national_effective.get(party, 0.0)
        sig_col = j[f"_sig_{party}"].fillna(national_val)
        # Apply with α discount
        updated_out[f"pred_{party}"] = merged[base_col]      # preserve base for comparison
        updated_out[updated_col] = (merged[base_col] + ALPHA * sig_col).clip(0, 100)

    # -----------------------------------------------------------------
    # Save updated predictions
    # -----------------------------------------------------------------
    # Keep only the updated columns (upd_<party>) as the canonical output;
    # `pred_<party>` columns are carried too for debug/comparison.
    out_path = CACHE_DIR / "updated_model_predictions_2026.parquet"
    updated_out.to_parquet(out_path)
    print(f"Saved: {out_path}")

    # -----------------------------------------------------------------
    # Sanity diagnostics: show a handful of test wards before vs after
    # -----------------------------------------------------------------
    print("\n" + "=" * 70)
    print("SANITY CHECK: base vs updated for known wards")
    print("=" * 70)
    test_wards = [
        "Lavender",           # safe-ish Con London
        "Tottenham Central",  # safe Labour London
        "South Tottenham",
        "Parr",               # non-London Labour stronghold
        "Markhouse",          # east London collapse
        "Valence",            # Barking & Dagenham
    ]
    for name in test_wards:
        rows = updated_out[updated_out["post_label"] == name]
        if len(rows) == 0:
            continue
        r = rows.iloc[0]
        print(f"\n{name} ({r['nuts1']}):")
        print(f"  {'party':<20} {'base':>6} {'upd':>6} {'Δ':>6}")
        for p in PARTIES:
            base_v = r[f"pred_{p}"]
            upd_v = r[f"upd_{p}"]
            print(f"  {p:<20} {base_v:>6.1f} {upd_v:>6.1f} {upd_v - base_v:>+6.1f}")


if __name__ == "__main__":
    main()