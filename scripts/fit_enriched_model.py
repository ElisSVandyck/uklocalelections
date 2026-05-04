"""
Fit enriched LightGBM vote-share model — base model architecture extended to
include by-elections as weighted training rows.

Compared to fit_base_model.py, this model:
  - Trains on scheduled 2025 + all 216 recent by-elections (not just scheduled)
  - Applies sample weights per row:
      * Scheduled contests:   weight = 1.0 (canonical training signal)
      * By-elections:         weight = TURNOUT_DISCOUNT * exp(-days_ago / TAU_DAYS)
    Where `days_ago` is relative to the most recent by-election in the data.
  - Adds `is_by_election` as a feature flag so the model can learn (if useful)
    systematic differences between scheduled and by-election electorates.
  - Retains monotonic constraints on own-party priors and per-party stood filter.

Outputs:
  cache/enriched_model_predictions_2026.parquet     — 2026 predictions
  cache/enriched_model_cv_metrics.parquet           — CV metrics per party

Base model and updater remain independent — all three are separate outputs
the user can compare.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import lightgbm as lgb
from sklearn.model_selection import KFold
from sklearn.metrics import mean_absolute_error, mean_squared_error

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"

PARTIES = [
    "Labour", "Conservative", "Liberal_Democrats", "Green",
    "Reform_UK", "Independent", "Other",
]

TRAINING_CYCLE = "2021_2025"

# By-election weighting parameters
TURNOUT_DISCOUNT = 0.7   # by-election base weight vs scheduled (discount for
                         # lower turnout / more protest-y electorate)
TAU_DAYS = 180           # exponential decay half-life for by-election recency.
                         # With tau=180: today's by-election weighs ~0.7, one
                         # from 6 months ago weighs ~0.26, one from 12 months
                         # ago weighs ~0.10.

# LightGBM hyperparameters — same as base model for comparability
LGBM_PARAMS = dict(
    n_estimators=1000,
    learning_rate=0.05,
    num_leaves=31,
    min_child_samples=20,
    random_state=42,
    verbose=-1,
)
CV_SPLITS = 5


# ---------------------------------------------------------------------------
# Feature setup — same as base model
# ---------------------------------------------------------------------------
def build_feature_cols(train: pd.DataFrame) -> tuple[list[str], list[str]]:
    drop = [
        "ballot_paper_id", "post_id", "post_label", "gss",
        "prior_ballot_id", "prior_date", "election_date",
        "match_scope", "lad_cd", "lad_nm", "cty_cd", "cty_nm",
        "by_election", "match_confidence",
    ]
    target_cols = [f"vote_share_{p}" for p in PARTIES]
    stood_current_cols = [f"{p}_stood_current" for p in PARTIES]
    ambiguous_stood = [
        c for c in train.columns
        if c.endswith("_stood") and not c.endswith("_likely_stood")
    ]
    # `sample_weight` is a computed column used for fitting — not a feature
    bookkeeping = ["sample_weight"]
    feature_cols = [
        c for c in train.columns
        if c not in drop + target_cols + stood_current_cols + ambiguous_stood + bookkeeping
    ]
    categorical_cols = [c for c in ["nuts1", "area_type", "match_method",
                                     "cycle", "is_by_election"]
                        if c in feature_cols]
    return feature_cols, categorical_cols


# ---------------------------------------------------------------------------
# Monotonic constraint helper — same as base model
# ---------------------------------------------------------------------------
def build_monotone_constraints(feature_cols: list[str], party: str) -> list[int]:
    constraints = [0] * len(feature_cols)
    own_share = f"prior_{party}_share"
    own_stood = f"prior_{party}_likely_stood"
    if own_share in feature_cols:
        constraints[feature_cols.index(own_share)] = 1
    if own_stood in feature_cols:
        constraints[feature_cols.index(own_stood)] = 1
    return constraints


# ---------------------------------------------------------------------------
# Panel assembly
# ---------------------------------------------------------------------------
def build_enriched_training(train_scheduled: pd.DataFrame,
                             by_panel: pd.DataFrame) -> pd.DataFrame:
    """
    Concat scheduled training rows with by-election rows. Add:
      - is_by_election flag
      - sample_weight column
    """
    train_scheduled = train_scheduled.copy()
    train_scheduled["is_by_election"] = False
    train_scheduled["sample_weight"] = 1.0

    by = by_panel.copy()
    by["is_by_election"] = True

    # Compute recency weight per by-election
    by["election_date"] = pd.to_datetime(by["election_date"], errors="coerce")
    max_date = by["election_date"].max()
    days_ago = (max_date - by["election_date"]).dt.days.clip(lower=0)
    recency = np.exp(-days_ago / TAU_DAYS)
    by["sample_weight"] = TURNOUT_DISCOUNT * recency

    # Align columns — use the superset
    combined = pd.concat([train_scheduled, by], ignore_index=True, sort=False)
    return combined


# ---------------------------------------------------------------------------
# Model fitting
# ---------------------------------------------------------------------------
def fit_cv(party: str, train_sub: pd.DataFrame, feature_cols: list[str],
           cat_cols: list[str], n_splits: int,
           monotone_constraints: list[int]) -> dict:
    target = f"vote_share_{party}"
    X = train_sub[feature_cols]
    y = train_sub[target]
    w = train_sub["sample_weight"].values

    params = dict(LGBM_PARAMS)
    params["monotone_constraints"] = monotone_constraints

    kf = KFold(n_splits=n_splits, shuffle=True, random_state=42)
    oof = np.full(len(train_sub), np.nan)

    for tr_idx, va_idx in kf.split(X):
        model = lgb.LGBMRegressor(**params)
        model.fit(
            X.iloc[tr_idx], y.iloc[tr_idx],
            sample_weight=w[tr_idx],
            eval_set=[(X.iloc[va_idx], y.iloc[va_idx])],
            eval_sample_weight=[w[va_idx]],
            categorical_feature=cat_cols,
            callbacks=[lgb.early_stopping(50), lgb.log_evaluation(0)],
        )
        oof[va_idx] = model.predict(X.iloc[va_idx])

    # Weight-aware metrics (unweighted also reported for reference)
    err = y.values - oof
    mae_unw = np.mean(np.abs(err))
    mae_w = np.average(np.abs(err), weights=w)
    rmse_unw = np.sqrt(np.mean(err ** 2))
    rmse_w = np.sqrt(np.average(err ** 2, weights=w))

    return {
        "mae": mae_unw,
        "mae_weighted": mae_w,
        "rmse": rmse_unw,
        "rmse_weighted": rmse_w,
        "oof": oof,
    }


def fit_full(party: str, train_sub: pd.DataFrame, feature_cols: list[str],
             cat_cols: list[str],
             monotone_constraints: list[int]) -> lgb.LGBMRegressor:
    target = f"vote_share_{party}"
    X = train_sub[feature_cols]
    y = train_sub[target]
    w = train_sub["sample_weight"].values

    params = dict(LGBM_PARAMS)
    params["monotone_constraints"] = monotone_constraints

    model = lgb.LGBMRegressor(**params)
    model.fit(X, y, sample_weight=w, categorical_feature=cat_cols)
    return model


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("Loading panels...")
    train_all = pd.read_parquet(CACHE_DIR / "training_panel.parquet")
    pred_2026 = pd.read_parquet(CACHE_DIR / "prediction_panel.parquet")
    by_panel = pd.read_parquet(CACHE_DIR / "byelection_panel.parquet")

    train_scheduled = train_all[train_all["cycle"] == TRAINING_CYCLE].reset_index(drop=True)
    print(f"  scheduled training rows ({TRAINING_CYCLE}): {len(train_scheduled):,}")
    print(f"  by-election rows:                          {len(by_panel):,}")
    print(f"  2026 prediction rows:                      {len(pred_2026):,}")

    # -----------------------------------------------------------------
    # Build enriched training panel with sample weights
    # -----------------------------------------------------------------
    train = build_enriched_training(train_scheduled, by_panel)
    print(f"\n  enriched training rows: {len(train):,}")

    # Diagnostic: weight distribution
    print(f"  weight distribution:")
    print(f"    scheduled weight (all 1.0): {(train['sample_weight'] == 1.0).sum():,} rows")
    by_weights = train.loc[train["is_by_election"], "sample_weight"]
    print(f"    by-election weights: min={by_weights.min():.3f}, "
          f"median={by_weights.median():.3f}, max={by_weights.max():.3f}")

    # -----------------------------------------------------------------
    # Feature setup
    # -----------------------------------------------------------------
    feature_cols, cat_cols = build_feature_cols(train)
    print(f"\nFeatures: {len(feature_cols)} total")
    print(f"Categoricals: {cat_cols}")

    # Cast categoricals and is_by_election
    for df in (train, pred_2026):
        if "is_by_election" not in df.columns:
            df["is_by_election"] = False
        for col in cat_cols:
            if col in df.columns:
                df[col] = df[col].astype("category")

    # -----------------------------------------------------------------
    # Per-party: CV + full fit
    # -----------------------------------------------------------------
    cv_metrics = []
    pred_out = pred_2026[["ballot_paper_id"]].copy()

    for party in PARTIES:
        target = f"vote_share_{party}"
        stood_col = f"{party}_stood_current"

        mask = train[stood_col] == True
        train_sub = train[mask].reset_index(drop=True)

        n_sched = (train_sub["is_by_election"] == False).sum()
        n_by = (train_sub["is_by_election"] == True).sum()
        print(f"\n{party}: {len(train_sub):,} training rows  "
              f"({n_sched:,} scheduled + {n_by:,} by-elections)")

        mono = build_monotone_constraints(feature_cols, party)

        cv = fit_cv(party, train_sub, feature_cols, cat_cols, CV_SPLITS,
                    monotone_constraints=mono)
        print(f"  CV MAE (unweighted): {cv['mae']:.2f}  "
              f"MAE (weighted): {cv['mae_weighted']:.2f}  "
              f"RMSE: {cv['rmse']:.2f}")
        cv_metrics.append({
            "party": party,
            "n_train": len(train_sub),
            "n_scheduled": int(n_sched),
            "n_byelection": int(n_by),
            "mae": round(cv["mae"], 3),
            "mae_weighted": round(cv["mae_weighted"], 3),
            "rmse": round(cv["rmse"], 3),
            "rmse_weighted": round(cv["rmse_weighted"], 3),
        })

        model = fit_full(party, train_sub, feature_cols, cat_cols,
                         monotone_constraints=mono)
        pred_out[f"pred_{party}"] = model.predict(pred_2026[feature_cols])

    # Clip
    pred_cols = [f"pred_{p}" for p in PARTIES]
    pred_out[pred_cols] = pred_out[pred_cols].clip(0, 100)

    # -----------------------------------------------------------------
    # Save
    # -----------------------------------------------------------------
    cv_df = pd.DataFrame(cv_metrics)
    pred_out.to_parquet(CACHE_DIR / "enriched_model_predictions_2026.parquet")
    cv_df.to_parquet(CACHE_DIR / "enriched_model_cv_metrics.parquet")

    print("\n" + "=" * 60)
    print("ENRICHED MODEL — CV metrics")
    print("=" * 60)
    print(cv_df.to_string(index=False))

    print(f"\nSaved:")
    print(f"  {CACHE_DIR / 'enriched_model_predictions_2026.parquet'}")
    print(f"  {CACHE_DIR / 'enriched_model_cv_metrics.parquet'}")


if __name__ == "__main__":
    main()