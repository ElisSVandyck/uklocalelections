"""
Fit a counterfactual 2018→2022-cycle LightGBM vote-share model.

Same architecture as fit_base_model.py but:
  - Trains on cycle == "2018_2022" rows only
  - Saves outputs with base_2022_ prefix
  - Skips by-election residual scoring (post-2024 by-elections can't validate
    a 2018-2022-trained model)

This model exists as a counterfactual diagnostic, not for primary prediction:
  "What would 2026 look like if 2018-2022 political weather had continued?"
Differences from the base model reveal measured political realignment.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import lightgbm as lgb
from sklearn.model_selection import KFold
from sklearn.metrics import mean_absolute_error, mean_squared_error

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"

PARTIES = [
    "Labour", "Conservative", "Liberal_Democrats", "Green",
    "Reform_UK", "Independent", "Other",
]
TRAINING_CYCLE = "2018_2022"  # <-- THE change vs base

LGBM_PARAMS = dict(
    n_estimators=1000,
    learning_rate=0.05,
    num_leaves=31,
    min_child_samples=20,
    random_state=42,
    verbose=-1,
)
CV_SPLITS = 5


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
    feature_cols = [
        c for c in train.columns
        if c not in drop + target_cols + stood_current_cols + ambiguous_stood
    ]
    categorical_cols = [c for c in ["nuts1", "area_type", "match_method", "cycle", "era"]]
    return feature_cols, categorical_cols


def build_monotone_constraints(feature_cols: list[str], party: str) -> list[int]:
    constraints = [0] * len(feature_cols)
    own_share = f"prior_{party}_share"
    own_stood = f"prior_{party}_likely_stood"
    if own_share in feature_cols:
        constraints[feature_cols.index(own_share)] = 1
    if own_stood in feature_cols:
        constraints[feature_cols.index(own_stood)] = 1
    return constraints


def fit_cv(party, train_sub, feature_cols, cat_cols, n_splits, monotone_constraints=None):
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


def fit_full(party, train_sub, feature_cols, cat_cols, monotone_constraints=None):
    target = f"vote_share_{party}"
    X = train_sub[feature_cols]
    y = train_sub[target]

    params = dict(LGBM_PARAMS)
    if monotone_constraints is not None:
        params["monotone_constraints"] = monotone_constraints

    model = lgb.LGBMRegressor(**params)
    model.fit(X, y, categorical_feature=cat_cols)
    return model


def main():
    print(f"Loading panels... (training cycle: {TRAINING_CYCLE})")
    train_all = pd.read_parquet(CACHE_DIR / "training_panel.parquet")
    pred_2026 = pd.read_parquet(CACHE_DIR / "prediction_panel.parquet")

    train = train_all[train_all["cycle"] == TRAINING_CYCLE].reset_index(drop=True)
    print(f"  training rows ({TRAINING_CYCLE}): {len(train):,}")
    print(f"  2026 prediction rows: {len(pred_2026):,}")

    feature_cols, cat_cols = build_feature_cols(train)
    print(f"\nFeatures: {len(feature_cols)} total")
    print(f"Categoricals: {cat_cols}")

    for df in (train, pred_2026):
        for col in cat_cols:
            if col in df.columns:
                df[col] = df[col].astype("category")

    cv_metrics = []
    pred_2026_out = pred_2026[["ballot_paper_id"]].copy()
    oof_rows = []  # NEW

    for party in PARTIES:
        target = f"vote_share_{party}"
        stood_col = f"{party}_stood_current"

        mask = train[stood_col] == True
        train_sub = train[mask].reset_index(drop=True)

        print(f"\n{party}: {len(train_sub):,} training rows")

        mono = build_monotone_constraints(feature_cols, party)
        n_constrained = sum(1 for c in mono if c != 0)
        print(f"  monotonic constraints on {n_constrained} features")

        if len(train_sub) < 100:
            print(f"  SKIPPING {party} — too few training rows (<100)")
            pred_2026_out[f"pred_{party}"] = 0.0
            cv_metrics.append({
                "party": party, "n_train": len(train_sub),
                "mae": np.nan, "rmse": np.nan,
            })
            continue

        cv = fit_cv(party, train_sub, feature_cols, cat_cols, CV_SPLITS,
                    monotone_constraints=mono)
        print(f"  CV MAE: {cv['mae']:.2f}  RMSE: {cv['rmse']:.2f}")
        cv_metrics.append({
            "party": party,
            "n_train": len(train_sub),
            "mae": round(cv["mae"], 3),
            "rmse": round(cv["rmse"], 3),
        })

        # NEW: save OOF predictions
        oof_df = train_sub[["ballot_paper_id", "gss"]].copy()
        oof_df["party"] = party
        oof_df["actual"] = cv["actual"]
        oof_df["predicted"] = np.clip(cv["oof"], 0, 100)
        oof_rows.append(oof_df)

        model = fit_full(party, train_sub, feature_cols, cat_cols,
                         monotone_constraints=mono)
        pred_2026_out[f"pred_{party}"] = model.predict(pred_2026[feature_cols])

    pred_cols = [f"pred_{p}" for p in PARTIES]
    pred_2026_out[pred_cols] = pred_2026_out[pred_cols].clip(0, 100)

    cv_df = pd.DataFrame(cv_metrics)
    pred_2026_out.to_parquet(CACHE_DIR / "base_2022_model_predictions_2026.parquet")
    cv_df.to_parquet(CACHE_DIR / "base_2022_model_cv_metrics.parquet")

    print("\n" + "=" * 60)
    print("BASE 2022 MODEL — CV metrics")
    print("=" * 60)
    print(cv_df.to_string(index=False))

    print(f"\nSaved:")
    print(f"  {CACHE_DIR / 'base_2022_model_predictions_2026.parquet'}")
    print(f"  {CACHE_DIR / 'base_2022_model_cv_metrics.parquet'}")
    if oof_rows:
        oof_all = pd.concat(oof_rows, ignore_index=True)
        oof_all.to_parquet(CACHE_DIR / "base_2022_model_oof_predictions.parquet")
        print(f"  {CACHE_DIR / 'base_2022_model_oof_predictions.parquet'}")


if __name__ == "__main__":
    main()

