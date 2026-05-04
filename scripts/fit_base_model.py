"""
Fit base LightGBM vote-share model and save outputs.

Base model architecture:
  - One model per party (7 parties)
  - Trained on 2025-cycle scheduled contests only (pooling 2022 not helpful —
    see cycle-split MAE analysis)
  - Per-party training filter: only rows where that party stood in the target
    contest (avoids learning the "didn't stand = 0" signal which contaminated
    the model's function space)
  - Features: priors (blended share + likely_stood flags), demographics,
    geographic categoricals (nuts1, area_type, match_method)
  - Full-data fit (no CV splits) — for final predictions we use all available
    training data. CV results are reported for diagnostic MAE/RMSE only.

Outputs:
  cache/base_model_predictions_2026.parquet
    — one row per 2026 contest, columns: ballot_paper_id + pred_<party> for
      each party. Predictions are clipped to [0, 100]. No normalisation —
      downstream consumers decide whether to normalise or not.

  cache/base_model_byelection_residuals.parquet
    — one row per (by-election × party) where the party stood, with columns:
      ballot_paper_id, party, election_date, nuts1, post_label,
      actual, predicted, residual
    — feeds the updater-signal builder.

  cache/base_model_cv_metrics.parquet
    — per-party MAE / RMSE from 5-fold CV, for diagnostic record.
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
TRAINING_CYCLE = "2021_2025"  # pooling with 2022 didn't help (see cycle-split MAE)

# LightGBM hyperparameters — kept simple for v1, tune later if needed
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
# Feature setup
# ---------------------------------------------------------------------------
def build_feature_cols(train: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Return (FEATURE_COLS, CATEGORICAL_COLS)."""
    drop = [
        "ballot_paper_id", "post_id", "post_label", "gss",
        "prior_ballot_id", "prior_date", "election_date",
        "match_scope", "lad_cd", "lad_nm", "cty_cd", "cty_nm",
        "by_election", "match_confidence",
    ]
    target_cols = [f"vote_share_{p}" for p in PARTIES]
    stood_current_cols = [f"{p}_stood_current" for p in PARTIES]
    # Ambiguous nullable-bool _stood cols (as opposed to _likely_stood which
    # is clean bool — those ARE features)
    ambiguous_stood = [
        c for c in train.columns
        if c.endswith("_stood") and not c.endswith("_likely_stood")
    ]
    feature_cols = [
        c for c in train.columns
        if c not in drop + target_cols + stood_current_cols + ambiguous_stood
    ]
    categorical_cols = [c for c in ["nuts1", "area_type", "match_method", "cycle", "era"]]
    return feature_cols, categorical_cols


# ---------------------------------------------------------------------------
# Monotonic constraint helpers
# ---------------------------------------------------------------------------
def build_monotone_constraints(feature_cols: list[str], party: str) -> list[int]:
    """
    Build a monotonicity constraint vector for LightGBM, one entry per feature:
        +1  → prediction monotonically increases with feature
         0  → no constraint
        -1  → prediction monotonically decreases with feature

    For each party's model we constrain:
      - prior_<party>_share          → +1  (own-party prior must push prediction up)
      - prior_<party>_likely_stood   → +1  (having stood before weakly implies more support)
    No other features are constrained — we let the model learn those freely.

    The constraint eliminates regression-to-mean for high-prior wards without
    dictating the magnitude: model can still swing small if it wants, but it
    can't predict Labour at 36% in a 72% Labour prior ward purely because of
    training-data drift.
    """
    constraints = [0] * len(feature_cols)
    own_share = f"prior_{party}_share"
    own_stood = f"prior_{party}_likely_stood"
    if own_share in feature_cols:
        constraints[feature_cols.index(own_share)] = 1
    if own_stood in feature_cols:
        constraints[feature_cols.index(own_stood)] = 1
    return constraints


# ---------------------------------------------------------------------------
# Model fitting
# ---------------------------------------------------------------------------
def fit_cv(party: str, train_sub: pd.DataFrame, feature_cols: list[str],
           cat_cols: list[str], n_splits: int,
           monotone_constraints: list[int] | None = None) -> dict:
    """Fit CV models for one party, return metrics and OOF predictions."""
    target = f"vote_share_{party}"
    X = train_sub[feature_cols]
    y = train_sub[target]

    params = dict(LGBM_PARAMS)
    if monotone_constraints is not None:
        params["monotone_constraints"] = monotone_constraints

    kf = KFold(n_splits=n_splits, shuffle=True, random_state=42)
    oof = np.full(len(train_sub), np.nan)

    for tr_idx, va_idx in kf.split(X):
        model = lgb.LGBMRegressor(**params)
        model.fit(
            X.iloc[tr_idx], y.iloc[tr_idx],
            eval_set=[(X.iloc[va_idx], y.iloc[va_idx])],
            categorical_feature=cat_cols,
            callbacks=[lgb.early_stopping(50), lgb.log_evaluation(0)],
        )
        oof[va_idx] = model.predict(X.iloc[va_idx])

    return {
        "mae": mean_absolute_error(y, oof),
        "rmse": np.sqrt(mean_squared_error(y, oof)),
        "oof": oof,
        "actual": y.values,
    }


def fit_full(party: str, train_sub: pd.DataFrame, feature_cols: list[str],
             cat_cols: list[str],
             monotone_constraints: list[int] | None = None) -> lgb.LGBMRegressor:
    """Fit a single model on all of train_sub — used for final predictions."""
    target = f"vote_share_{party}"
    X = train_sub[feature_cols]
    y = train_sub[target]

    params = dict(LGBM_PARAMS)
    if monotone_constraints is not None:
        params["monotone_constraints"] = monotone_constraints

    model = lgb.LGBMRegressor(**params)
    model.fit(X, y, categorical_feature=cat_cols)
    return model


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("Loading panels...")
    train_all = pd.read_parquet(CACHE_DIR / "training_panel.parquet")
    pred_2026 = pd.read_parquet(CACHE_DIR / "prediction_panel.parquet")
    by_panel = pd.read_parquet(CACHE_DIR / "byelection_panel.parquet")

    train = train_all[train_all["cycle"] == TRAINING_CYCLE].reset_index(drop=True)
    print(f"  training rows ({TRAINING_CYCLE}): {len(train):,}")
    print(f"  2026 prediction rows: {len(pred_2026):,}")
    print(f"  by-election scoring rows: {len(by_panel):,}")

    feature_cols, cat_cols = build_feature_cols(train)
    print(f"\nFeatures: {len(feature_cols)} total")
    print(f"Categoricals: {cat_cols}")

    # Cast categoricals consistently across all three panels
    for df in (train, pred_2026, by_panel):
        for col in cat_cols:
            if col in df.columns:
                df[col] = df[col].astype("category")

    # -----------------------------------------------------------------
    # Per-party: CV for metrics + full fit for final predictions
    # -----------------------------------------------------------------
    cv_metrics = []
    pred_2026_out = pred_2026[["ballot_paper_id"]].copy()
    by_resid_rows = []

    for party in PARTIES:
        target = f"vote_share_{party}"
        stood_col = f"{party}_stood_current"

        # Filter training to rows where this party stood
        mask = train[stood_col] == True
        train_sub = train[mask].reset_index(drop=True)

        print(f"\n{party}: {len(train_sub):,} training rows")

        # Monotonic constraints: own-party prior share and stood-flag push
        # predictions up (prevents regression-to-mean where Labour 72% prior
        # wards get predicted at Labour 36%).
        mono = build_monotone_constraints(feature_cols, party)
        n_constrained = sum(1 for c in mono if c != 0)
        print(f"  monotonic constraints on {n_constrained} features")

        # --- CV for honest metrics ---
        cv = fit_cv(party, train_sub, feature_cols, cat_cols, CV_SPLITS,
                    monotone_constraints=mono)
        print(f"  CV MAE: {cv['mae']:.2f}  RMSE: {cv['rmse']:.2f}")
        cv_metrics.append({
            "party": party,
            "n_train": len(train_sub),
            "mae": round(cv["mae"], 3),
            "rmse": round(cv["rmse"], 3),
        })

        # --- Full-data fit for final predictions ---
        model = fit_full(party, train_sub, feature_cols, cat_cols,
                         monotone_constraints=mono)

        # --- Predict on 2026 panel ---
        pred_2026_out[f"pred_{party}"] = model.predict(pred_2026[feature_cols])

        # --- Score by-elections (only rows where party stood) ---
        by_pred_all = model.predict(by_panel[feature_cols])
        stood_mask_by = (by_panel[stood_col] == True).values
        sub = by_panel.loc[stood_mask_by, [
            "ballot_paper_id", "election_date", "nuts1", "post_label", target,
        ]].copy()
        sub["party"] = party
        sub["predicted"] = by_pred_all[stood_mask_by]
        sub = sub.rename(columns={target: "actual"})
        sub["residual"] = sub["actual"] - sub["predicted"]
        by_resid_rows.append(sub)

    # -----------------------------------------------------------------
    # Clip 2026 predictions to [0, 100]
    # -----------------------------------------------------------------
    pred_cols = [f"pred_{p}" for p in PARTIES]
    pred_2026_out[pred_cols] = pred_2026_out[pred_cols].clip(0, 100)

    # -----------------------------------------------------------------
    # Save
    # -----------------------------------------------------------------
    cv_df = pd.DataFrame(cv_metrics)
    by_resid_df = pd.concat(by_resid_rows, ignore_index=True)

    pred_2026_out.to_parquet(CACHE_DIR / "base_model_predictions_2026.parquet")
    by_resid_df.to_parquet(CACHE_DIR / "base_model_byelection_residuals.parquet")
    cv_df.to_parquet(CACHE_DIR / "base_model_cv_metrics.parquet")

    print("\n" + "=" * 60)
    print("BASE MODEL — CV metrics")
    print("=" * 60)
    print(cv_df.to_string(index=False))

    print("\n" + "=" * 60)
    print("BASE MODEL — by-election residuals summary")
    print("=" * 60)
    summary = by_resid_df.groupby("party").agg(
        n=("residual", "count"),
        mean_resid=("residual", "mean"),
        median_resid=("residual", "median"),
        mae=("residual", lambda x: x.abs().mean()),
        rmse=("residual", lambda x: np.sqrt((x ** 2).mean())),
    ).round(2)
    print(summary.to_string())

    print(f"\nSaved:")
    print(f"  {CACHE_DIR / 'base_model_predictions_2026.parquet'}")
    print(f"  {CACHE_DIR / 'base_model_byelection_residuals.parquet'}")
    print(f"  {CACHE_DIR / 'base_model_cv_metrics.parquet'}")


if __name__ == "__main__":
    main()