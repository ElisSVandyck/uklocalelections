"""
UK local election modelling — feature panel construction.

Consumes the artifacts from build_base_data.py and produces model-ready
feature panels for training and prediction.

Outputs:
    training_panel.parquet   — 2025 contests with 2021 priors + 2025 demographics
    prediction_panel.parquet — 2026 contests with 2022 priors + 2025 demographics
                               (2025 demographics used as best proxy for 2026)

Panel format is WIDE:
    One row per contest.
    Target columns: vote_share_Labour, vote_share_Conservative, ... (one per party)
    Prior columns:  prior_Labour_share, prior_Labour_stood, ... (share + indicator)
    Demographic columns: pct_degree, pct_owned, etc.
    Geography columns: match_scope, area_type, nuts1

Prior matching uses three-tier fallback:
    1. Direct post_id match (same exact post had a prior contest) — cleanest
    2. Slug match (same LAD/CTY + normalised post_label) — handles boundary re-codes
    3. LSOA crosswalk (biggest-overlap 2021 ward/division by LSOA footprint) — last resort

Usage:
    python build_features.py
"""

from __future__ import annotations
import re
from pathlib import Path
import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
CACHE_DIR = Path("cache")
LOOKUP_DIR = Path("lookup_files")

# Parties we build explicit target / prior columns for. Others folded into Other.
MODEL_PARTIES = [
    "Labour",
    "Conservative",
    "Liberal Democrats",
    "Green",
    "Reform UK",
    "Independent",
    "Other",
]

# Demographic feature columns (everything from census aggregation except metadata)
DEMO_META_COLS = {"n_lsoas", "total_weight", "WD22CD", "WD22NM", "WD23CD", "WD23NM",
                  "WD24CD", "WD24NM", "WD25CD", "WD25NM", "CED25CD", "CED25NM"}


# ---------------------------------------------------------------------------
# Load cache + fresh lookups needed for crosswalk
# ---------------------------------------------------------------------------
def load_cache():
    cache = {
        "results": pd.read_parquet(CACHE_DIR / "results.parquet"),
        "contest_party_wd": pd.read_parquet(CACHE_DIR / "contest_party_wd.parquet"),
        "contest_party_all": pd.read_parquet(CACHE_DIR / "contest_party_all.parquet"),
        "ward_demo_2022": pd.read_parquet(CACHE_DIR / "ward_demo_2022.parquet"),
        "ward_demo_2023": pd.read_parquet(CACHE_DIR / "ward_demo_2023.parquet"),
        "ward_demo_2024": pd.read_parquet(CACHE_DIR / "ward_demo_2024.parquet"),
        "ward_demo_2025": pd.read_parquet(CACHE_DIR / "ward_demo_2025.parquet"),
        "division_demo_2025": pd.read_parquet(CACHE_DIR / "division_demo_2025.parquet"),
    }
    # Need raw lookups for LSOA crosswalks (ward and CED variants)
    cache["lsoa_to_ew_21"] = pd.read_csv(
        LOOKUP_DIR / "lsoa_2021_to_ew_2021.csv", low_memory=False,
    )
    cache["lsoa_to_ew_22"] = pd.read_csv(
        LOOKUP_DIR / "Lower_Layer_Super_Output_Area_(2021)_to_Ward_(2022)_to_LAD_(2022)_Lookup_in_England_and_Wales_v3.csv",
        low_memory=False,
    )
    cache["lsoa_to_lad_25"] = pd.read_csv(
        LOOKUP_DIR / "LSOA_(2021)_to_Electoral_Ward_(2025)_to_LAD_(2025)_Best_Fit_Lookup_in_EW_v2.csv",
        low_memory=False,
    )
    cache["ward_to_ced_21"] = pd.read_csv(
        LOOKUP_DIR / "ward_to_ced_2021.csv", low_memory=False,
    )
    cache["ward_to_ced_25"] = pd.read_csv(
        LOOKUP_DIR / "ward_to_ced_2025.csv", low_memory=False,
    )
    return cache


# ---------------------------------------------------------------------------
# Three-tier prior matcher
# ---------------------------------------------------------------------------
def _norm_name(s: pd.Series) -> pd.Series:
    """Normalise ward/division names for fuzzy matching."""
    return (
        s.astype(str).str.lower()
         .str.replace(r"\s+ed$", "", regex=True)
         .str.replace(r"\s+&\s+", " and ", regex=True)
         .str.replace(r"[^a-z0-9 ]", " ", regex=True)
         .str.replace(r"\s+", " ", regex=True)
         .str.strip()
    )


def build_lsoa_crosswalk(target_lookup, prior_lookup, target_code_col, prior_code_col):
    """
    For each target-year ward, find the prior-year ward with largest LSOA
    overlap. Returns a DataFrame with columns:
        target_code, prior_code, n_overlap_lsoas, target_total_lsoas, overlap_fraction
    """
    target_lsoas = target_lookup[["LSOA21CD", target_code_col]].copy()
    # Handle LSOA11 vs LSOA21 — direct code equality works for ~95%
    prior_lsoa_col = "LSOA11CD" if "LSOA11CD" in prior_lookup.columns else "LSOA21CD"
    prior_lsoas = prior_lookup[[prior_lsoa_col, prior_code_col]].rename(
        columns={prior_lsoa_col: "LSOA21CD"}
    )

    joined = target_lsoas.merge(prior_lsoas, on="LSOA21CD", how="inner")
    counts = (
        joined.groupby([target_code_col, prior_code_col])
        .size().reset_index(name="n_overlap_lsoas")
    )
    # Pick the biggest overlap per target
    picks = (
        counts.sort_values("n_overlap_lsoas", ascending=False)
        .drop_duplicates(target_code_col)
    )
    # Overlap fraction: how much of target was covered by the chosen prior
    target_sizes = target_lsoas.groupby(target_code_col).size().rename("target_total_lsoas")
    picks = picks.merge(target_sizes, left_on=target_code_col, right_index=True)
    picks["overlap_fraction"] = picks["n_overlap_lsoas"] / picks["target_total_lsoas"]
    return picks.rename(columns={target_code_col: "target_code", prior_code_col: "prior_code"})


def build_ced_crosswalk(
    target_lsoa_to_ward, target_ward_to_ced, target_ward_col, target_ced_col,
    prior_lsoa_to_ward, prior_ward_to_ced, prior_ward_col, prior_ced_col,
):
    """
    For each target-year CED, find the prior-year CED with the largest LSOA
    overlap by chaining: LSOA → target ward → target CED, and LSOA → prior
    ward → prior CED, then matching on LSOA.

    Returns: target_code (CED), prior_code (CED), n_overlap_lsoas, overlap_fraction
    """
    # LSOA → target CED (via target ward)
    target = target_lsoa_to_ward[["LSOA21CD", target_ward_col]].merge(
        target_ward_to_ced[[target_ward_col, target_ced_col]],
        on=target_ward_col, how="inner",
    )[["LSOA21CD", target_ced_col]].drop_duplicates()

    # LSOA → prior CED (via prior ward)
    prior_lsoa_col = "LSOA11CD" if "LSOA11CD" in prior_lsoa_to_ward.columns else "LSOA21CD"
    prior = prior_lsoa_to_ward[[prior_lsoa_col, prior_ward_col]].merge(
        prior_ward_to_ced[[prior_ward_col, prior_ced_col]],
        on=prior_ward_col, how="inner",
    )[[prior_lsoa_col, prior_ced_col]].rename(columns={prior_lsoa_col: "LSOA21CD"})
    prior = prior.drop_duplicates()

    # Join on LSOA
    joined = target.merge(prior, on="LSOA21CD", how="inner")
    counts = (
        joined.groupby([target_ced_col, prior_ced_col])
        .size().reset_index(name="n_overlap_lsoas")
    )
    picks = (
        counts.sort_values("n_overlap_lsoas", ascending=False)
        .drop_duplicates(target_ced_col)
    )
    target_sizes = target.groupby(target_ced_col).size().rename("target_total_lsoas")
    picks = picks.merge(target_sizes, left_on=target_ced_col, right_index=True)
    picks["overlap_fraction"] = picks["n_overlap_lsoas"] / picks["target_total_lsoas"]
    return picks.rename(columns={target_ced_col: "target_code", prior_ced_col: "prior_code"})


def match_priors(targets: pd.DataFrame, priors_all: pd.DataFrame,
                 crosswalk: pd.DataFrame) -> pd.DataFrame:
    """
    For each target contest, find its best prior contest using:
        1. Direct post_id match (most recent scheduled contest in same post)
        2. Slug match (same match_scope + normalised post_label, most recent)
        3. LSOA crosswalk (biggest-overlap prior ward, most recent there)

    Arguments:
        targets     — contest_party_wd rows we want priors for (1 row per contest)
        priors_all  — ALL scheduled (non-by-election) contests that could be priors
                      (typically contest_party_wd with year < target year)
        crosswalk   — target_code → prior_code mapping via LSOA overlap

    Returns one row per target with:
        ballot_paper_id (target), prior_ballot_id, match_method, match_confidence,
        prior_years_ago
    """
    targets = targets.drop_duplicates("ballot_paper_id").copy()
    priors_all = priors_all.drop_duplicates("ballot_paper_id").copy()

    # TIER 1: direct post_id match — most recent prior scheduled contest in same post
    prior_by_post = (
        priors_all.sort_values("election_date")
        .groupby("post_id")
        .tail(1)[["post_id", "ballot_paper_id", "election_date"]]
        .rename(columns={"ballot_paper_id": "prior_ballot_id",
                         "election_date": "prior_date"})
    )
    t1 = targets.merge(prior_by_post, on="post_id", how="left")
    t1_matched = t1["prior_ballot_id"].notna()
    t1.loc[t1_matched, "match_method"] = "direct"

    # TIER 2: slug match — same match_scope + normalised post_label, most recent
    # Only apply where tier 1 failed.
    t1["label_norm"] = _norm_name(t1["post_label"])
    priors_slug = priors_all[["match_scope", "post_label", "ballot_paper_id", "election_date"]].copy()
    priors_slug["label_norm"] = _norm_name(priors_slug["post_label"])
    priors_slug_latest = (
        priors_slug.sort_values("election_date")
        .groupby(["match_scope", "label_norm"])
        .tail(1)
        .rename(columns={"ballot_paper_id": "slug_prior_id",
                         "election_date": "slug_prior_date"})
        [["match_scope", "label_norm", "slug_prior_id", "slug_prior_date"]]
    )
    t2 = t1.merge(priors_slug_latest, on=["match_scope", "label_norm"], how="left")
    # Only use slug matches for rows where tier 1 was missing
    apply_slug = ~t1_matched & t2["slug_prior_id"].notna()
    t2.loc[apply_slug, "prior_ballot_id"] = t2.loc[apply_slug, "slug_prior_id"]
    t2.loc[apply_slug, "prior_date"] = t2.loc[apply_slug, "slug_prior_date"]
    t2.loc[apply_slug, "match_method"] = "slug"

    # TIER 3: LSOA crosswalk — for rows still without a prior, use the
    # crosswalk table to find a prior ward by LSOA overlap, then pick most
    # recent contest in that prior ward
    xwalk = crosswalk[["target_code", "prior_code", "overlap_fraction"]].copy()
    t3 = t2.merge(xwalk, left_on="gss", right_on="target_code", how="left")
    # Attach most-recent prior ballot for each prior_code (treating prior_code as its gss)
    priors_by_gss = (
        priors_all.sort_values("election_date")
        .groupby("gss").tail(1)
        [["gss", "ballot_paper_id", "election_date"]]
        .rename(columns={"gss": "prior_code",
                         "ballot_paper_id": "xwalk_prior_id",
                         "election_date": "xwalk_prior_date"})
    )
    t3 = t3.merge(priors_by_gss, on="prior_code", how="left")
    still_missing = t3["prior_ballot_id"].isna()
    apply_xwalk = still_missing & t3["xwalk_prior_id"].notna()
    t3.loc[apply_xwalk, "prior_ballot_id"] = t3.loc[apply_xwalk, "xwalk_prior_id"]
    t3.loc[apply_xwalk, "prior_date"] = t3.loc[apply_xwalk, "xwalk_prior_date"]
    t3.loc[apply_xwalk, "match_method"] = "crosswalk"
    t3["match_confidence"] = t3["overlap_fraction"].where(
        t3["match_method"] == "crosswalk", other=1.0
    )

    # Prior-years-ago
    t3["prior_years_ago"] = (
        (t3["election_date"] - t3["prior_date"]).dt.days / 365.25
    )

    t3["match_method"] = t3["match_method"].fillna("none")
    return t3[[
        "ballot_paper_id", "prior_ballot_id", "prior_date",
        "match_method", "match_confidence", "prior_years_ago",
    ]]


# ---------------------------------------------------------------------------
# Prior-share feature construction
# ---------------------------------------------------------------------------
def build_prior_features(priors_all: pd.DataFrame, parties: list[str]) -> pd.DataFrame:
    """
    For each historical ballot, produce a wide row of party shares + stood flags.

    Columns: ballot_paper_id, prior_<party>_share, prior_<party>_stood, prior_turnout
    
    prior_<party>_share is the 50/50 blended share from build_contest_party,
    which correctly credits partial-slate parties (e.g. a party that fielded
    1 candidate for 2 seats gets 1.5× their naive sum-share).
    """
    # Wide party shares
    shares = (
        priors_all[priors_all["party"].isin(parties)]
        .pivot_table(index="ballot_paper_id", columns="party",
                     values="vote_share", aggfunc="first")
    )
    # Reindex to all parties in case some don't appear
    shares = shares.reindex(columns=parties)

    # "Stood" indicator is just "value isn't NaN" — party appears in pivot as NaN
    # if they didn't stand in that ballot.
    stood = shares.notna()

    # Rename columns
    shares.columns = [f"prior_{p.replace(' ', '_')}_share" for p in parties]
    stood.columns = [f"prior_{p.replace(' ', '_')}_stood" for p in parties]

    out = pd.concat([shares, stood], axis=1).reset_index()

    # Attach meta: turnout, winner (which party won)
    meta = (
        priors_all.drop_duplicates("ballot_paper_id")[
            ["ballot_paper_id", "turnout_percentage", "seats_contested"]
        ].rename(columns={"turnout_percentage": "prior_turnout",
                          "seats_contested": "prior_seats_contested"})
    )
    out = out.merge(meta, on="ballot_paper_id", how="left")
    return out


# ---------------------------------------------------------------------------
# Target-share construction (wide format, one column per party)
# ---------------------------------------------------------------------------
def build_target_shares(contest_party_wd: pd.DataFrame, parties: list[str],
                        target_year: int) -> pd.DataFrame:
    """
    For contests in target_year, produce wide-format target columns.

    Each party produces two columns:
      vote_share_<party>     — NaN if the party didn't field a candidate,
                               actual share otherwise. NaN (not 0) lets the
                               modelling code filter out didn't-stand cases
                               per party so the model isn't trained to predict
                               "0 when party absent" alongside the real share.
      <party>_stood_current  — bool. True if the party fielded at least one
                               candidate in that contest. Useful for masking
                               predictions post-hoc and for diagnostics.
    """
    sub = contest_party_wd[
        (contest_party_wd["election_date"].dt.year == target_year)
        & (~contest_party_wd["by_election"])
    ]
    shares = (
        sub[sub["party"].isin(parties)]
        .pivot_table(index="ballot_paper_id", columns="party",
                     values="vote_share", aggfunc="first")
        .reindex(columns=parties)
        # no fillna — keep NaN where party didn't stand
    )
    stood = shares.notna()

    shares.columns = [f"vote_share_{p.replace(' ', '_')}" for p in parties]
    stood.columns = [f"{p.replace(' ', '_')}_stood_current" for p in parties]
    out = pd.concat([shares, stood], axis=1).reset_index()
    return out


# ---------------------------------------------------------------------------
# Demographics join
# ---------------------------------------------------------------------------
def attach_demographics(panel: pd.DataFrame, ward_demo: pd.DataFrame,
                        division_demo: pd.DataFrame) -> pd.DataFrame:
    """
    Join ward/division demographics onto panel by GSS code.
    Both demo frames expected to have the code column as column index 0
    (e.g. WD25CD or CED25CD).
    """
    ward_code_col = ward_demo.columns[0]
    div_code_col = division_demo.columns[0]

    # Join demographics — first try ward, then division, combine
    w = panel.merge(
        ward_demo, left_on="gss", right_on=ward_code_col, how="left",
        suffixes=("", "_ward"),
    ).drop(columns=[ward_code_col], errors="ignore")

    # For rows where ward didn't match, try division
    has_ward_demo = w.filter(like="pct_").notna().any(axis=1)
    w_missing = panel[~panel["ballot_paper_id"].isin(
        w.loc[has_ward_demo, "ballot_paper_id"]
    )]
    d = w_missing.merge(
        division_demo, left_on="gss", right_on=div_code_col, how="left",
    ).drop(columns=[div_code_col], errors="ignore")

    # Combine: ward-matched rows + division-matched rows (disjoint)
    combined = pd.concat([w[has_ward_demo], d], ignore_index=True)

    # Drop demo meta cols if present
    combined = combined.drop(
        columns=[c for c in DEMO_META_COLS if c in combined.columns],
        errors="ignore",
    )
    return combined


# ---------------------------------------------------------------------------
# Main panel builder
# ---------------------------------------------------------------------------
def build_panel(
    targets: pd.DataFrame,
    priors_all: pd.DataFrame,
    ward_demo: pd.DataFrame,
    division_demo: pd.DataFrame,
    crosswalk: pd.DataFrame,
    parties: list[str],
    target_year: int | None,
) -> pd.DataFrame:
    """
    Assemble a feature panel. If target_year is None, no target columns are
    added (prediction mode).
    """
    # One row per target contest, with meta
    panel = targets.drop_duplicates("ballot_paper_id")[[
        "ballot_paper_id", "election_date", "post_id", "post_label",
        "gss", "nuts1", "by_election", "seats_contested",
        "lad_cd", "lad_nm", "cty_cd", "cty_nm", "match_scope",
    ]].copy()

    # Area type: ward or division
    panel["area_type"] = panel["gss"].str[:3].map(
        {"E05": "ward", "W05": "ward", "E58": "division"}
    ).fillna("other")

    # Target shares
    if target_year is not None:
        target_shares = build_target_shares(priors_all, parties, target_year)
        # priors_all here is the whole contest_party_wd — so target_year should
        # actually be pulled from it.  It's a bit awkward that targets and priors
        # both come from the same frame; see main() for how we split.
        panel = panel.merge(target_shares, on="ballot_paper_id", how="left")

        # Defensive cast: `<party>_stood_current` comes in as bool but a left-merge
        # with missing rows (edge case — shouldn't happen in training) would upcast
        # to object. Same pattern as prior_<party>_likely_stood below.
        stood_current_cols = [f"{p.replace(' ', '_')}_stood_current" for p in parties]
        for col in stood_current_cols:
            if col in panel.columns:
                panel[col] = (panel[col] == True).astype(bool)

    # Prior matching
    matches = match_priors(targets, priors_all, crosswalk)
    panel = panel.merge(matches, on="ballot_paper_id", how="left")

    # Prior features from matched prior_ballot_id
    prior_features = build_prior_features(priors_all, parties)
    panel = panel.merge(
        prior_features.rename(columns={"ballot_paper_id": "prior_ballot_id"}),
        on="prior_ballot_id", how="left",
    )

    # After the left-merge, rows without a matched prior have NaN in the
    # `_stood` columns (pandas upcasts bool+NaN to object dtype). We produce
    # two variants of the stood flag for different use cases:
    #
    #   prior_<party>_stood        — nullable boolean (pandas "boolean" dtype).
    #                                True/False where prior matched, NA where
    #                                no prior exists. Preserves the distinction
    #                                between "didn't stand" and "unknown".
    #                                Not suitable for LightGBM.
    #   prior_<party>_likely_stood — numpy bool. True only if the prior was
    #                                matched AND the party stood. NaN/False
    #                                both collapse to False. Suitable for
    #                                LightGBM; use this as the feature.
    stood_cols = [f"prior_{p.replace(' ', '_')}_stood" for p in parties]
    for col in stood_cols:
        if col not in panel.columns:
            continue
        likely_col = col.replace("_stood", "_likely_stood")
        # Comparison to True cleanly handles True/False/None/NaN:
        # True == True → True; anything else → False.
        panel[likely_col] = (panel[col] == True).astype(bool)
        # Keep the original as nullable boolean for downstream inspection
        panel[col] = panel[col].astype("boolean")

    # Demographics
    panel = attach_demographics(panel, ward_demo, division_demo)

    return panel


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def _build_training_cycle(
    cp, target_year, prior_year_max,
    ward_demo, division_demo,
    lsoa_to_ward_target, target_ward_col,
    ward_to_ced_target, target_ced_col,
    parties,
    lsoa_to_ward_prior=None, prior_ward_col=None,
    ward_to_ced_prior=None, prior_ced_col=None,
):
    """
    Build one training panel for a cycle (target_year ← most recent prior
    scheduled contest in same post, up to prior_year_max).

    If lsoa_to_ward_prior / ward_to_ced_prior are None, the LSOA crosswalk tier
    is skipped — only direct post_id and slug matching fire. Use this for
    cycles where we don't have a prior-year boundary lookup available.

    Returns a training panel with:
      - target columns (vote_share_<party>) + stood_current flags
      - demographic features (attached via gss using target-year demos)
      - prior features (matched via direct / slug / [crosswalk])
    """
    scheduled = cp[~cp["by_election"]].copy()
    scheduled_with_results = scheduled[scheduled["has_results"] & ~scheduled["is_uncontested"]]

    targets = scheduled_with_results[
        scheduled_with_results["election_date"].dt.year == target_year
    ]
    priors_pool = scheduled_with_results[
        scheduled_with_results["election_date"].dt.year < target_year
    ]
    print(f"  target contests ({target_year}, with results): {targets['ballot_paper_id'].nunique():,}")
    print(f"  candidate prior contests (pre-{target_year}):  {priors_pool['ballot_paper_id'].nunique():,}")

    # Build crosswalk only if a distinct prior lookup was supplied.
    if lsoa_to_ward_prior is not None and ward_to_ced_prior is not None:
        xwalk_ward = build_lsoa_crosswalk(
            target_lookup=lsoa_to_ward_target,
            prior_lookup=lsoa_to_ward_prior,
            target_code_col=target_ward_col,
            prior_code_col=prior_ward_col,
        )
        xwalk_ced = build_ced_crosswalk(
            target_lsoa_to_ward=lsoa_to_ward_target,
            target_ward_to_ced=ward_to_ced_target,
            target_ward_col=target_ward_col,
            target_ced_col=target_ced_col,
            prior_lsoa_to_ward=lsoa_to_ward_prior,
            prior_ward_to_ced=ward_to_ced_prior,
            prior_ward_col=prior_ward_col,
            prior_ced_col=prior_ced_col,
        )
        xwalk = pd.concat([xwalk_ward, xwalk_ced], ignore_index=True)
        print(f"  crosswalk: {len(xwalk_ward):,} ward→ward + {len(xwalk_ced):,} CED→CED")
    else:
        # No prior lookup — supply empty crosswalk with the expected schema so
        # match_priors runs cleanly, and tier 3 simply matches nothing.
        xwalk = pd.DataFrame(
            columns=["target_code", "prior_code", "n_overlap_lsoas",
                     "target_total_lsoas", "overlap_fraction"]
        )
        print(f"  crosswalk: (no prior-year lookup available — direct + slug only)")

    panel = build_panel(
        targets=targets,
        priors_all=priors_pool,
        ward_demo=ward_demo,
        division_demo=division_demo,
        crosswalk=xwalk,
        parties=parties,
        target_year=target_year,
    )
    # Replace target with real shares from the full contest_party frame. Drop
    # both the share columns and the stood_current flags — build_target_shares
    # produces both and we rebuild them both from `cp`.
    drop_target_cols = [
        c for c in panel.columns
        if c.startswith("vote_share_") or c.endswith("_stood_current")
    ]
    panel = panel.drop(columns=drop_target_cols, errors="ignore")
    target_shares = build_target_shares(cp, parties, target_year)
    panel = panel.merge(target_shares, on="ballot_paper_id", how="left")

    # Defensive cast of the _stood_current columns after rebuild
    stood_current_cols = [f"{p.replace(' ', '_')}_stood_current" for p in parties]
    for col in stood_current_cols:
        if col in panel.columns:
            panel[col] = (panel[col] == True).astype(bool)

    print(f"  panel rows: {len(panel):,}")
    print(f"  match methods:")
    print(panel["match_method"].value_counts().to_string())
    return panel


# ---------------------------------------------------------------------------
# Append 2026 boundary-review patches to prediction panel
# ---------------------------------------------------------------------------
def append_boundary_patches(
    prediction_panel: pd.DataFrame,
    cp_full: pd.DataFrame,
    parties: list[str],
) -> pd.DataFrame:
    """
    Append the 308 ballots missing GSS codes (boundary-review Bradford etc.
    + Surrey/Essex/Norfolk/Suffolk reorg) to the 2026 prediction panel.

    Reads three patch files produced by patch_2026_boundaries.py:
      - patch_2026_boundaries.parquet  (ballot_paper_id → synthetic gss + match_source)
      - patch_2026_demographics.parquet (synthetic gss → demographic pct_* cols)
      - patch_2026_priors.parquet      (synthetic gss → prior_<party>_share + likely_stood)

    Assembles rows matching the prediction_panel schema, carrying match_source
    forward so downstream code knows confidence tier. Silently skips if patch
    files don't exist (so the pipeline still works before they're built).
    """
    patch_boundaries_path = CACHE_DIR / "patch_2026_boundaries.parquet"
    if not patch_boundaries_path.exists():
        print("  (no boundary patches to append — patch_2026_boundaries.py not run)")
        return prediction_panel

    pb = pd.read_parquet(patch_boundaries_path)
    pd_ = pd.read_parquet(CACHE_DIR / "patch_2026_demographics.parquet")
    pp = pd.read_parquet(CACHE_DIR / "patch_2026_priors.parquet")

    # Pull ballot-level metadata (seats_contested, post_label, nuts1, post_id,
    # etc.) from cp_full for the patched ballots
    missing_meta = (
        cp_full[cp_full["ballot_paper_id"].isin(pb["ballot_paper_id"])]
        .drop_duplicates("ballot_paper_id")
        [["ballot_paper_id", "election_id", "election_date", "post_id",
          "post_label", "nuts1", "by_election", "seats_contested",
          "has_results", "is_uncontested"]]
    )

    # Build the patched rows with same schema as prediction_panel
    patched = pb[["ballot_paper_id", "gss", "match_source", "lad_cd",
                  "lad_nm"]].merge(missing_meta, on="ballot_paper_id", how="left")

    # Attach demographics
    patched = patched.merge(pd_, on="gss", how="left")

    # Attach priors
    patched = patched.merge(pp, on="gss", how="left")

    # Fill in schema columns that don't apply to patched rows
    patched["cycle"] = "2022_2026"
    patched["era"] = "post_22"
    patched["match_method"] = "boundary_patch"  # flag in match_method for visibility
    patched["match_scope"] = None  # no scheduled lookup used
    patched["prior_ballot_id"] = None
    patched["prior_date"] = pd.NaT

    # Align columns — add missing columns as NaN, drop any that aren't in the panel
    for col in prediction_panel.columns:
        if col not in patched.columns:
            patched[col] = np.nan
    extras = [c for c in patched.columns if c not in prediction_panel.columns]
    if extras:
        patched = patched.drop(columns=extras)
    patched = patched[prediction_panel.columns]

    print(f"  appending {len(patched):,} boundary-patch rows to prediction panel")
    print(f"    patch match_source breakdown:")
    print(patched["match_source"].value_counts().to_string())

    return pd.concat([prediction_panel, patched], ignore_index=True)


def main():
    print("Loading cache...")
    C = load_cache()
    cp = C["contest_party_wd"]
    cp_full = C["contest_party_all"]
    cp["election_date"] = pd.to_datetime(cp["election_date"], errors="coerce")
    cp_full["election_date"] = pd.to_datetime(cp_full["election_date"], errors="coerce")

    # ==================================================================
    # TRAINING PANEL — pooled across two cycles:
    #   cycle 2021→2025: 2025 target, 2021 priors (plus any earlier same-post)
    #   cycle 2018→2022: 2022 target, 2018 priors (plus any earlier same-post)
    # Both use 2025-vintage demographics as features since that's the best
    # available census-derived signal for modern boundaries. The `cycle`
    # flag lets the model learn cycle-specific effects if they differ.
    # ==================================================================
    print("\n" + "=" * 70)
    print("TRAINING PANEL — 2021→2025 cycle")
    print("=" * 70)
    panel_25 = _build_training_cycle(
        cp=cp, target_year=2025, prior_year_max=2021,
        ward_demo=C["ward_demo_2025"],
        division_demo=C["division_demo_2025"],
        lsoa_to_ward_target=C["lsoa_to_lad_25"],
        lsoa_to_ward_prior=C["lsoa_to_ew_21"],
        target_ward_col="WD25CD", prior_ward_col="WD21CD",
        ward_to_ced_target=C["ward_to_ced_25"],
        ward_to_ced_prior=C["ward_to_ced_21"],
        target_ced_col="CED25CD", prior_ced_col="CED21CD",
        parties=MODEL_PARTIES,
    )
    panel_25["cycle"] = "2021_2025"
    panel_25["era"] = "post_22"

    print("\n" + "=" * 70)
    print("TRAINING PANEL — 2018→2022 cycle")
    print("=" * 70)
    # For the 2022 cycle we don't have a 2018-boundary ward/CED lookup, so the
    # LSOA crosswalk tier is skipped. Priors match via direct post_id and slug
    # only, which cover the vast majority of cases (most councils didn't
    # redraw boundaries between 2018 and 2022).
    panel_22 = _build_training_cycle(
        cp=cp, target_year=2022, prior_year_max=2018,
        ward_demo=C["ward_demo_2022"],
        division_demo=C["division_demo_2025"],  # no 2022 CED demos; 2025 proxy
        lsoa_to_ward_target=C["lsoa_to_ew_22"],
        target_ward_col="WD22CD",
        ward_to_ced_target=C["ward_to_ced_25"],
        target_ced_col="CED25CD",
        parties=MODEL_PARTIES,
        # prior args omitted → crosswalk skipped
    )
    panel_22["cycle"] = "2018_2022"
    panel_22["era"] = "pre_22"

    # Pool
    training_panel = pd.concat([panel_25, panel_22], ignore_index=True)
    print(f"\n  pooled training panel rows: {len(training_panel):,}")
    print(f"    2021→2025: {(training_panel['cycle'] == '2021_2025').sum():,}")
    print(f"    2018→2022: {(training_panel['cycle'] == '2018_2022').sum():,}")
    print(f"  rows with all demographics populated: "
          f"{training_panel.filter(like='pct_').notna().all(axis=1).sum():,}")
    # Under the new target convention, a row has target = NaN for any party
    # that didn't stand. "All seven populated" is rare and uninformative; we
    # instead report per-party "stood" coverage.
    target_cols = [c for c in training_panel.columns if c.startswith("vote_share_")]
    print(f"  target coverage per party (rows where party stood):")
    for c in target_cols:
        party = c.replace("vote_share_", "")
        n = training_panel[c].notna().sum()
        print(f"    {party:<20} {n:,} / {len(training_panel):,}")

    training_panel.to_parquet(CACHE_DIR / "training_panel.parquet")
    print(f"  saved to {CACHE_DIR / 'training_panel.parquet'}")

    # ==================================================================
    # PREDICTION PANEL: 2026 targets with 2022-or-earlier priors
    # ==================================================================
    print("\n" + "=" * 70)
    print("PREDICTION PANEL (2026 targets, 2022-or-earlier priors)")
    print("=" * 70)
    # Prediction uses the full `scheduled` (including future / no-result rows)
    # on the target side, and `scheduled_with_results` for the prior pool.
    scheduled = cp[~cp["by_election"]].copy()
    scheduled_with_results = scheduled[scheduled["has_results"] & ~scheduled["is_uncontested"]]

    targets_2026 = scheduled[scheduled["election_date"].dt.year == 2026]
    priors_pre_2026 = scheduled_with_results[
        scheduled_with_results["election_date"].dt.year < 2026
    ]
    print(f"  target contests (2026, incl. future):  {targets_2026['ballot_paper_id'].nunique():,}")
    already_have = targets_2026[targets_2026["has_results"]]["ballot_paper_id"].nunique()
    print(f"    of which already have results:       {already_have:,}")
    print(f"  candidate prior contests (pre-2026):   {priors_pre_2026['ballot_paper_id'].nunique():,}")

    xwalk_ward_26 = build_lsoa_crosswalk(
        target_lookup=C["lsoa_to_lad_25"],
        prior_lookup=C["lsoa_to_ew_22"],
        target_code_col="WD25CD",
        prior_code_col="WD22CD",
    )
    xwalk_ced_26 = build_ced_crosswalk(
        target_lsoa_to_ward=C["lsoa_to_lad_25"],
        target_ward_to_ced=C["ward_to_ced_25"],
        target_ward_col="WD25CD",
        target_ced_col="CED25CD",
        prior_lsoa_to_ward=C["lsoa_to_ew_21"],
        prior_ward_to_ced=C["ward_to_ced_21"],
        prior_ward_col="WD21CD",
        prior_ced_col="CED21CD",
    )
    xwalk_26 = pd.concat([xwalk_ward_26, xwalk_ced_26], ignore_index=True)
    print(f"  crosswalk: {len(xwalk_ward_26):,} ward→ward + {len(xwalk_ced_26):,} CED→CED")

    prediction_panel = build_panel(
        targets=targets_2026,
        priors_all=priors_pre_2026,
        ward_demo=C["ward_demo_2025"],
        division_demo=C["division_demo_2025"],
        crosswalk=xwalk_26,
        parties=MODEL_PARTIES,
        target_year=None,
    )
    # Tag cycle and era for consistency with training panel.
    # era = "post_22" links 2026 to the 2021→2025 training cycle, so the
    # model uses post-partygate / post-Brexit-era learned function at inference.
    # The 2018→2022 era (pre_22) contributes demographic/structural signal
    # via its full training rows but its mood-specific patterns are
    # partitioned off via the era flag.
    prediction_panel["cycle"] = "2022_2026"
    prediction_panel["era"] = "post_22"
    prediction_panel["match_source"] = "scheduled"  # default for all non-patched rows

    # -------------------------------------------------------------------
    # Merge in 2026 boundary-review patches
    # -------------------------------------------------------------------
    # The 308 ballots missing GSS codes (Bradford/Calderdale etc. ward
    # reviews + Surrey/Essex/Norfolk/Suffolk council reorg) are built
    # separately by patch_2026_boundaries.py and appended here with a
    # `match_source` column indicating which fallback tier was used.
    prediction_panel = append_boundary_patches(
        prediction_panel, cp_full, MODEL_PARTIES
    )

    print(f"  panel rows: {len(prediction_panel):,}")
    print(f"  match_source distribution:")
    print(prediction_panel["match_source"].value_counts().to_string())
    print(f"  match methods:")
    print(prediction_panel["match_method"].value_counts().to_string())
    print(f"  rows with all demographics populated: "
          f"{prediction_panel.filter(like='pct_').notna().all(axis=1).sum():,}")

    prediction_panel.to_parquet(CACHE_DIR / "prediction_panel.parquet")
    print(f"  saved to {CACHE_DIR / 'prediction_panel.parquet'}")

    # ==================================================================
    # BY-ELECTION PANEL: by-election contests with results since May 2025.
    # Same feature structure as the 2026 prediction panel (uses 2025-vintage
    # demographics, 2022 ward crosswalk for prior matching, etc.) but the
    # targets are the actual by-election results. Used to evaluate how the
    # base model's predictions track real-world outcomes over time.
    #
    # Priors for each by-election come only from SCHEDULED contests (not
    # other by-elections), so the match logic mirrors what the base model
    # was trained on.
    # ==================================================================
    print("\n" + "=" * 70)
    print("BY-ELECTION PANEL (by-elections since 2025-05-02, for model tracking)")
    print("=" * 70)
    BYELECTION_CUTOFF = pd.Timestamp("2025-05-02")
    byelections_all = cp[cp["by_election"]].copy()
    byelections = byelections_all[
        (byelections_all["election_date"] >= BYELECTION_CUTOFF)
        & byelections_all["has_results"]
        & ~byelections_all["is_uncontested"]
    ].copy()
    # Priors: scheduled contests before each by-election's date. For simplicity
    # we use all pre-2026 scheduled contests (match_priors picks the most
    # recent per post anyway — it doesn't care about the by-election's date).
    priors_for_by = scheduled_with_results[
        scheduled_with_results["election_date"].dt.year < 2026
    ]
    print(f"  by-election contests: {byelections['ballot_paper_id'].nunique():,}")
    print(f"  candidate prior scheduled contests: {priors_for_by['ballot_paper_id'].nunique():,}")

    # Same crosswalk as 2026 panel (by-election wards are current boundaries,
    # priors come from 2022 scheduled or earlier).
    byelection_panel = build_panel(
        targets=byelections,
        priors_all=priors_for_by,
        ward_demo=C["ward_demo_2025"],
        division_demo=C["division_demo_2025"],
        crosswalk=xwalk_26,
        parties=MODEL_PARTIES,
        target_year=None,  # targets attached separately below
    )
    # Attach real by-election shares as targets
    byelection_panel = byelection_panel.drop(
        columns=[c for c in byelection_panel.columns
                 if c.startswith("vote_share_") or c.endswith("_stood_current")],
        errors="ignore",
    )
    # build_target_shares filters to non-by-elections by default — so we
    # need a custom target builder for by-elections
    by_long = byelections[byelections["party"].isin(MODEL_PARTIES)]
    by_shares = (
        by_long.pivot_table(
            index="ballot_paper_id", columns="party",
            values="vote_share", aggfunc="first",
        )
        .reindex(columns=MODEL_PARTIES)
    )
    by_stood = by_shares.notna()
    by_shares.columns = [f"vote_share_{p.replace(' ', '_')}" for p in MODEL_PARTIES]
    by_stood.columns = [f"{p.replace(' ', '_')}_stood_current" for p in MODEL_PARTIES]
    by_targets = pd.concat([by_shares, by_stood], axis=1).reset_index()
    byelection_panel = byelection_panel.merge(
        by_targets, on="ballot_paper_id", how="left",
    )
    # Cast stood_current to clean bool
    for p in MODEL_PARTIES:
        col = f"{p.replace(' ', '_')}_stood_current"
        if col in byelection_panel.columns:
            byelection_panel[col] = (byelection_panel[col] == True).astype(bool)

    byelection_panel["cycle"] = "2021_2025"  # treat as continuation of 2025 cycle for model
    byelection_panel["era"] = "post_22"

    print(f"  panel rows: {len(byelection_panel):,}")
    print(f"  match methods:")
    print(byelection_panel["match_method"].value_counts().to_string())

    byelection_panel.to_parquet(CACHE_DIR / "byelection_panel.parquet")
    print(f"  saved to {CACHE_DIR / 'byelection_panel.parquet'}")

    print("\nDone.")


if __name__ == "__main__":
    main()