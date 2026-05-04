"""
UK local election modelling — base data pipeline.

Produces three validated artifacts from raw Democracy Club + ONS files:
    results         — one row per candidate per contest (candidate-level shares)
    contest_party   — one row per (contest, party), with full geography enrichment
    ward_demo_*     — ward-level demographics aggregated from LSOA census data
    division_demo_* — division-level demographics (for county electoral divisions)

Everything downstream (prior matching, feature engineering, model training) is
built on these artifacts. This script does NOT build priors or training panels.

Usage:
    python build_base_data.py
    → writes parquet files to cache/

Validation:
    Every step prints coverage / sanity stats. If any number looks off, re-run
    that section rather than carrying forward silently.
"""

from __future__ import annotations
import re
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
DATA_DIR = Path("election_results")
LOOKUP_DIR = Path("lookup_files")
CACHE_DIR = Path("cache")
CACHE_DIR.mkdir(exist_ok=True)

MASTER_CSV = DATA_DIR / "dc-candidates-field_group_election-candidacy-results-person-2026-05-04T22-44-17.csv"

# Blend parameter for party share (see compute_blended_share docstring).
# 0.0 = pure sum-of-candidates (partial slates penalised); 1.0 = full-slate
# extrapolation; 0.5 = 50/50 compromise (recommended, default).
# Change and rerun to retune this across the pipeline.
SHARE_BLEND = 0.5

# Party ID → standardised label. PP54 (Labour & Co-op) folded into Labour.
TRACKED_PARTIES = {
    "PP53":         "Labour",
    "PP54":         "Labour",  # Labour and Co-operative
    "PP52":         "Conservative",
    "PP90":         "Liberal Democrats",
    "PP63":         "Green",
    "PP85":         "UKIP",
    "PP7931":       "Reform UK",
    "PP102":        "SNP",
    "PP77":         "Plaid Cymru",
    "ynmp-party:2": "Independent",
}

# Columns to retain on `results` after tidying
KEEP_COLS = [
    "person_id", "person_name",
    "election_id", "ballot_paper_id", "election_date",
    "post_id", "post_label", "gss", "nuts1",
    "party_id", "party_name",
    "votes_cast", "seats_contested", "by_election", "by_election_reason",
    "elected", "turnout_percentage", "total_electorate",
]

# Legacy 3-letter post_id prefixes → county name (lowercased, for matching)
# Used to patch pre-GSS-era and some current county-division contests where
# Democracy Club uses its legacy council code instead of a GSS code.
LEGACY_PREFIX_TO_COUNTY = {
    "DBY": "derbyshire",    "HRT": "hertfordshire",
    "KEN": "kent",          "OXF": "oxfordshire",
    "HAM": "hampshire",     "NYK": "north yorkshire",
    "GLS": "gloucestershire","STS": "staffordshire",
    "LAN": "lancashire",    "LIN": "lincolnshire",
    "NTT": "nottinghamshire","NFK": "norfolk",
    "SFK": "suffolk",       "ESS": "essex",
    "SRY": "surrey",        "CAM": "cambridgeshire",
    "WOR": "worcestershire","WAR": "warwickshire",
    "DEV": "devon",         "SOM": "somerset",
    "DOR": "dorset",        "ERY": "east riding of yorkshire",
    "LEC": "leicestershire","NTH": "northamptonshire",
    "CMA": "cumbria",       "ESX": "east sussex",
    "WSX": "west sussex",
}


# ---------------------------------------------------------------------------
# Step 1: load raw data
# ---------------------------------------------------------------------------
def load_raw():
    """Load Democracy Club candidacy CSV and all ONS lookup files."""
    master = pd.read_csv(MASTER_CSV, low_memory=False)

    lookups = {
        # LSOA → ward lookups for each boundary vintage we have
        "lsoa_to_ew_21": pd.read_csv(LOOKUP_DIR / "lsoa_2021_to_ew_2021.csv", low_memory=False),
        "lsoa_to_ew_22": pd.read_csv(LOOKUP_DIR / "Lower_Layer_Super_Output_Area_(2021)_to_Ward_(2022)_to_LAD_(2022)_Lookup_in_England_and_Wales_v3.csv", low_memory=False),
        "lsoa_to_ew_23": pd.read_csv(LOOKUP_DIR / "LSOA_(2021)_to_Electoral_Ward_(2023)_to_LAD_(2023)_Best_Fit_Lookup_in_EW.csv", low_memory=False),
        "lsoa_to_ew_24": pd.read_csv(LOOKUP_DIR / "LSOA_(2021)_to_Electoral_Ward_(2024)_to_LAD_(2024)_Best_Fit_Lookup_in_EW.csv", low_memory=False),
        "lsoa_to_lad_25": pd.read_csv(LOOKUP_DIR / "LSOA_(2021)_to_Electoral_Ward_(2025)_to_LAD_(2025)_Best_Fit_Lookup_in_EW_v2.csv", low_memory=False),
        # Ward → County Electoral Division lookups
        "ward_to_ced_21": pd.read_csv(LOOKUP_DIR / "ward_to_ced_2021.csv", low_memory=False),
        "ward_to_ced_25": pd.read_csv(LOOKUP_DIR / "ward_to_ced_2025.csv", low_memory=False),
        # LSOA population-weighted centroids (used for crosswalks / spatial fallbacks)
        "lsoa_centroids": pd.read_csv(LOOKUP_DIR / "LSOA_PopCentroids_EW_2021_V4_1371881608596881068.csv"),
        # Census demographics by LSOA
        "census": pd.read_csv(LOOKUP_DIR / "lsoa_census_data.csv"),
    }
    print(f"Loaded master: {len(master):,} candidacy rows")
    for name, df in lookups.items():
        print(f"Loaded {name}: {df.shape}")
    return master, lookups


# ---------------------------------------------------------------------------
# Step 2: tidy → results, contest_party
# ---------------------------------------------------------------------------
def tidy(raw: pd.DataFrame) -> pd.DataFrame:
    """
    Clean Democracy Club data to candidate-level analytical form.

    Key transformations:
    - Filter cancelled polls and Northern Ireland (structural filters — these
      rows are never usable)
    - Keep rows with missing vote counts (future contests where results don't
      exist yet — essential for the prediction universe). `has_results` flag
      tells downstream code whether vote shares are meaningful.
    - Map party_id → canonical party label (Labour Co-op folded into Labour)
    - Compute vote_share_candidate where votes_cast is populated; NaN where
      results haven't been filed yet.
    """
    df = raw.copy()

    # Types
    df["election_date"] = pd.to_datetime(df["election_date"], errors="coerce")
    for col in ["votes_cast", "seats_contested", "turnout_percentage", "total_electorate"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["seats_contested"] = df["seats_contested"].fillna(1).astype(int)
    for col in ["by_election", "elected", "cancelled_poll"]:
        df[col] = df[col].astype(str).str.lower().isin(["t", "true", "1"])

    # Structural filters — apply to all rows regardless of result status:
    #   - Cancelled polls (they didn't happen)
    #   - Northern Ireland (different party system, different voting method)
    df = df[~df["cancelled_poll"]].copy()
    df = df[~df["gss"].astype(str).str.startswith("N", na=False)].copy()

    # Mark which rows have completed results. Future / uncontested contests
    # keep their candidacy rows but vote_share_candidate will be NaN.
    df["has_results"] = df["votes_cast"].notna()

    # Also flag uncontested ballots (results filed but 0 votes, e.g. City of
    # London unopposed elections). These have `has_results=True` but all vote
    # shares would be NaN after division-by-zero; caller can filter these if
    # they want only genuine contested results.
    ballot_totals = df.groupby("ballot_paper_id")["votes_cast"].transform("sum")
    df["is_uncontested"] = df["has_results"] & (ballot_totals == 0)

    # Party label
    df["party"] = df["party_id"].map(TRACKED_PARTIES).fillna("Other")

    # Candidate-level vote share, normalised by seats. Only computable where
    # results are filed AND ballot wasn't uncontested. Safe division for the
    # rest of the rows.
    df["normalised_votes"] = df["votes_cast"] / df["seats_contested"]
    contest_totals = df.groupby("ballot_paper_id")["normalised_votes"].transform("sum")
    df["vote_share_candidate"] = (df["normalised_votes"] / contest_totals) * 100
    # Any rows where division produced inf/NaN from zero totals: already NaN,
    # which is the correct signal.

    keep = [c for c in KEEP_COLS if c in df.columns] + [
        "party", "normalised_votes", "vote_share_candidate",
        "has_results", "is_uncontested",
    ]
    return df[keep].reset_index(drop=True)


def compute_blended_share(sum_share: pd.Series, n_candidates: pd.Series,
                          seats_contested: pd.Series, blend: float = 0.5) -> pd.Series:
    """
    Compute the blended party share. Parameterised by `blend` ∈ [0, 1]:

        blend = 0.0 → pure sum share. Partial-slate parties fully penalised.
        blend = 0.5 → 50/50 compromise (default). Recommended for modelling.
        blend = 1.0 → pure full-slate extrapolation. Partial-slate parties get
                      their performance extrapolated as if they'd fielded a
                      full slate.

    Formula:
        blended = sum_share × ((1 - blend) + blend × (seats / n_candidates))

    Derivation:
        sum_share        = Σ candidate shares
        extrapolated     = (seats / n) × sum_share   (what a full slate would hit
                                                       if avg candidate performance
                                                       held)
        blended          = (1 - b) × sum_share + b × extrapolated

    Properties (blend = 0.5):
      - Full slate (n == seats): factor = 1, blended = sum_share (no change).
      - Single candidate for 2 seats: factor = 1.5, blended = 1.5 × sum_share.
      - Doesn't sum to 100 per ballot in multi-seat contests — by design.
        The modelling objective is picking winners / relative strength, not
        preserving a cosmetic sum property.

    Test case (Lavender 2022, 2-seat ward, blend = 0.5):
      Conservative (2 of 2 candidates, sum_share 45.1):   45.1
      Labour       (2 of 2 candidates, sum_share 39.1):   39.1
      Green        (1 of 2 candidates, sum_share  7.0):   10.4
      Lib Dem      (2 of 2 candidates, sum_share  8.8):    8.8
    """
    assert 0.0 <= blend <= 1.0, f"blend must be in [0, 1], got {blend}"
    factor = (1.0 - blend) + blend * (seats_contested / n_candidates)
    return sum_share * factor


def build_contest_party(results: pd.DataFrame) -> pd.DataFrame:
    """
    Collapse candidate-level results to one row per (contest, party).

    Produces two share columns:
      vote_share          — 50/50 blend (see compute_blended_share). This is the
                            modelling target — best reflects party strength under
                            varying slate sizes.
      vote_share_sum      — naive sum of candidate shares (old Method 2).
                            Preserved for analysis / comparison. Sums to 100 per
                            ballot when results are filed.

    Carries `has_results` and `is_uncontested` flags from results so downstream
    consumers can filter to training-suitable rows (has_results & ~is_uncontested)
    or prediction-universe rows (regardless of results).
    """
    cp = (
        results.groupby(["ballot_paper_id", "party"], as_index=False)
        .agg(
            vote_share_sum=("vote_share_candidate", "sum"),
            n_candidates=("person_id", "count"),
            total_votes=("votes_cast", "sum"),
            any_elected=("elected", "any"),
        )
    )
    meta = (
        results.drop_duplicates("ballot_paper_id")[[
            "ballot_paper_id", "election_id", "election_date",
            "post_id", "post_label", "gss", "nuts1",
            "by_election", "by_election_reason", "seats_contested",
            "turnout_percentage", "total_electorate",
            "has_results", "is_uncontested",
        ]]
    )
    cp = cp.merge(meta, on="ballot_paper_id", how="left")

    # Compute blended share as the primary modelling target
    cp["vote_share"] = compute_blended_share(
        sum_share=cp["vote_share_sum"],
        n_candidates=cp["n_candidates"],
        seats_contested=cp["seats_contested"],
        blend=SHARE_BLEND,
    )

    return cp


# ---------------------------------------------------------------------------
# Step 3: patch legacy post_id prefixes to recover GSS codes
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


def patch_legacy_gss(contest_party: pd.DataFrame, lookups: dict) -> pd.DataFrame:
    """
    Recover GSS codes for contests using Democracy Club's legacy 3-letter
    post_id prefixes (e.g. DBY:derbyshire-dales) by name-matching against
    the 2025 and 2021 CED lookups, scoped to the expected county.

    Operates in-place on contest_party by filling null `gss` values. Returns
    the updated frame.
    """
    # Build (county_norm, name_norm) → CED code lookups for 2025 and 2021
    def ced_lookup(df, code_col, name_col, cty_col):
        out = df.drop_duplicates(code_col)[[code_col, name_col, cty_col]].copy()
        out["name_norm"] = _norm_name(out[name_col])
        out["cty_norm"] = _norm_name(out[cty_col])
        return out.rename(columns={code_col: "ced_code"})[["ced_code", "name_norm", "cty_norm"]]

    ced_25 = ced_lookup(lookups["ward_to_ced_25"], "CED25CD", "CED25NM", "CTY25NM")
    ced_21 = ced_lookup(lookups["ward_to_ced_21"], "CED21CD", "CED21NM", "CTY21NM")

    # Identify contests with legacy post_id (3-letter prefix + slug) and no GSS
    legacy = contest_party[
        contest_party["gss"].isna()
        & contest_party["post_id"].str.contains(":", na=False)
    ].copy()
    legacy["prefix"] = legacy["post_id"].str.split(":").str[0]
    legacy["county_norm"] = legacy["prefix"].map(LEGACY_PREFIX_TO_COUNTY)
    legacy["label_norm"] = _norm_name(legacy["post_label"])
    legacy = legacy.dropna(subset=["county_norm"])

    # Try 2025 CEDs first, then 2021
    patched_25 = legacy.merge(
        ced_25, left_on=["county_norm", "label_norm"],
        right_on=["cty_norm", "name_norm"], how="left",
    )[["ballot_paper_id", "ced_code"]].rename(columns={"ced_code": "ced25"})
    patched_21 = legacy.merge(
        ced_21, left_on=["county_norm", "label_norm"],
        right_on=["cty_norm", "name_norm"], how="left",
    )[["ballot_paper_id", "ced_code"]].rename(columns={"ced_code": "ced21"})

    patches = patched_25.merge(patched_21, on="ballot_paper_id", how="outer")
    patches["gss_patched"] = patches["ced25"].combine_first(patches["ced21"])
    patches = patches.dropna(subset=["gss_patched"]).drop_duplicates("ballot_paper_id")
    patches = patches[["ballot_paper_id", "gss_patched"]]

    print(f"  patched {patches['ballot_paper_id'].nunique():,} ballots with legacy GSS")

    # Apply patch
    contest_party = contest_party.merge(patches, on="ballot_paper_id", how="left")
    contest_party["gss"] = contest_party["gss"].combine_first(contest_party["gss_patched"])
    return contest_party.drop(columns=["gss_patched"])


def patch_legacy_gss_wards(contest_party: pd.DataFrame, lookups: dict) -> pd.DataFrame:
    """
    Second-tier patching for ward-level contests (as opposed to county CEDs
    handled by patch_legacy_gss). Some metropolitan boroughs and unitaries
    (Barnsley `BNS:`, Bradford `BRD:`, etc.) use legacy 3-letter post_id
    prefixes with no GSS code attached. We recover the WD25 ward code by:

      1. Extracting the council slug from ballot_paper_id:
         `local.barnsley.athersley-and-new-lodge.2026-05-07` → `barnsley`
      2. Matching slug to LAD25NM (normalised) to get LAD25CD
      3. Within that LAD, matching normalised post_label to WD25NM → WD25CD

    Fully automatic — no hardcoded prefix→LAD mapping needed. Operates on
    rows where gss is still NaN after patch_legacy_gss has run.
    """
    lsoa_lad_25 = lookups["lsoa_to_lad_25"]

    # Build a clean (LAD name, ward name) → (WD25CD, LAD25CD) lookup
    ward_lookup = (
        lsoa_lad_25[["WD25CD", "WD25NM", "LAD25CD", "LAD25NM"]]
        .drop_duplicates("WD25CD")
        .copy()
    )
    ward_lookup["lad_norm"] = _norm_name(ward_lookup["LAD25NM"])
    ward_lookup["ward_norm"] = _norm_name(ward_lookup["WD25NM"])

    # Rows still missing gss — extract council slug from ballot_paper_id
    still_missing = contest_party[contest_party["gss"].isna()].copy()
    if len(still_missing) == 0:
        return contest_party

    still_missing["council_slug"] = (
        still_missing["ballot_paper_id"]
        .str.extract(r"local\.([^.]+)", expand=False)
    )
    # Convert "barking-and-dagenham" → "barking and dagenham" for matching
    still_missing["council_norm"] = (
        still_missing["council_slug"].astype(str)
        .str.replace("-", " ", regex=False)
    )
    still_missing["label_norm"] = _norm_name(still_missing["post_label"])

    # Join on (council_norm, label_norm) == (lad_norm, ward_norm)
    patched = still_missing.merge(
        ward_lookup[["lad_norm", "ward_norm", "WD25CD"]],
        left_on=["council_norm", "label_norm"],
        right_on=["lad_norm", "ward_norm"],
        how="left",
    )[["ballot_paper_id", "WD25CD"]].rename(columns={"WD25CD": "gss_patched_ward"})
    patched = patched.dropna(subset=["gss_patched_ward"]).drop_duplicates("ballot_paper_id")

    print(f"  patched {len(patched):,} ballots with ward-level GSS recovery")

    # Apply patch
    contest_party = contest_party.merge(patched, on="ballot_paper_id", how="left")
    contest_party["gss"] = contest_party["gss"].combine_first(contest_party["gss_patched_ward"])
    return contest_party.drop(columns=["gss_patched_ward"])


# ---------------------------------------------------------------------------
# Step 4: geography enrichment (LAD, CTY, match_scope)
# ---------------------------------------------------------------------------
def enrich_geography(contest_party: pd.DataFrame, lookups: dict) -> pd.DataFrame:
    """
    Attach `lad_cd`, `lad_nm`, `cty_cd`, `cty_nm`, `match_scope` to every row.

    match_scope is the scope for slug-matching priors:
      - CTY for divisions (county scope — CEDs are stable within county)
      - LAD for wards (district scope — ward boundaries can drift, but are
        consistent within an LAD across a single year)
    """
    # Ward → LAD: combine all years' lookups, take first-seen value per GSS
    ward_lad = pd.concat([
        lookups["lsoa_to_ew_22"].rename(columns={"WD22CD": "gss", "LAD22CD": "lad_cd", "LAD22NM": "lad_nm"})[["gss", "lad_cd", "lad_nm"]],
        lookups["lsoa_to_ew_23"].rename(columns={"WD23CD": "gss", "LAD23CD": "lad_cd", "LAD23NM": "lad_nm"})[["gss", "lad_cd", "lad_nm"]],
        lookups["lsoa_to_ew_24"].rename(columns={"WD24CD": "gss", "LAD24CD": "lad_cd", "LAD24NM": "lad_nm"})[["gss", "lad_cd", "lad_nm"]],
        lookups["lsoa_to_lad_25"].rename(columns={"WD25CD": "gss", "LAD25CD": "lad_cd", "LAD25NM": "lad_nm"})[["gss", "lad_cd", "lad_nm"]],
    ]).drop_duplicates("gss")

    # Division → LAD (any LAD within the division's county)
    div_lad = pd.concat([
        lookups["ward_to_ced_21"].rename(columns={"CED21CD": "gss", "LAD21CD": "lad_cd", "LAD21NM": "lad_nm"})[["gss", "lad_cd", "lad_nm"]],
        lookups["ward_to_ced_25"].rename(columns={"CED25CD": "gss", "LAD25CD": "lad_cd", "LAD25NM": "lad_nm"})[["gss", "lad_cd", "lad_nm"]],
    ]).drop_duplicates("gss")

    gss_to_lad = pd.concat([ward_lad, div_lad]).drop_duplicates("gss")

    # Division → CTY
    div_cty = pd.concat([
        lookups["ward_to_ced_21"].rename(columns={"CED21CD": "gss", "CTY21CD": "cty_cd", "CTY21NM": "cty_nm"})[["gss", "cty_cd", "cty_nm"]],
        lookups["ward_to_ced_25"].rename(columns={"CED25CD": "gss", "CTY25CD": "cty_cd", "CTY25NM": "cty_nm"})[["gss", "cty_cd", "cty_nm"]],
    ]).drop_duplicates("gss")

    cp = contest_party.merge(gss_to_lad, on="gss", how="left")
    cp = cp.merge(div_cty, on="gss", how="left")
    cp["match_scope"] = cp["cty_cd"].combine_first(cp["lad_cd"])
    return cp


# ---------------------------------------------------------------------------
# Step 5: build demographic aggregations per boundary vintage
# ---------------------------------------------------------------------------
def build_ward_demographics(
    census: pd.DataFrame,
    lsoa_to_ward: pd.DataFrame,
    lsoa_col: str,
    ward_code_col: str,
    ward_name_col: str | None = None,
) -> pd.DataFrame:
    """
    Aggregate LSOA-level census features up to ward level, unweighted
    (LSOAs are designed to have ~equal population ~1,500, so unweighted
    is a reasonable approximation).
    """
    census = census.copy()
    census["_weight"] = 1.0
    clash = [c for c in [ward_code_col, ward_name_col] if c and c in census.columns]
    if clash:
        census = census.drop(columns=clash)

    cols = [lsoa_col, ward_code_col] + ([ward_name_col] if ward_name_col else [])
    joined = census.merge(lsoa_to_ward[cols], left_on="LSOA21CD", right_on=lsoa_col, how="inner")

    exclude = {"_weight", "LSOA21CD", lsoa_col, ward_code_col, ward_name_col}
    numeric = [c for c in joined.select_dtypes(include="number").columns if c not in exclude]

    weighted = joined[numeric].multiply(joined["_weight"], axis=0)
    weighted[ward_code_col] = joined[ward_code_col].values
    sums = weighted.groupby(ward_code_col).sum()
    weight_sums = joined.groupby(ward_code_col)["_weight"].sum()
    out = sums.div(weight_sums, axis=0)
    out["n_lsoas"] = joined.groupby(ward_code_col).size()
    if ward_name_col:
        out[ward_name_col] = joined.groupby(ward_code_col)[ward_name_col].first()
    return out.reset_index()


def build_division_demographics(
    census: pd.DataFrame,
    lsoa_to_ward: pd.DataFrame,
    ward_to_ced: pd.DataFrame,
    ward_code_col: str,
    ced_code_col: str,
    ced_name_col: str,
) -> pd.DataFrame:
    """
    Aggregate LSOA → ward → CED, splitting multi-division wards equally.
    """
    census = census.copy()
    census["_weight"] = 1.0
    for col in [ward_code_col, ced_code_col, ced_name_col]:
        if col in census.columns:
            census = census.drop(columns=[col])

    # LSOA → ward
    lw = census.merge(lsoa_to_ward[["LSOA21CD", ward_code_col]], on="LSOA21CD", how="inner")

    # Ward → CED (some wards split across divisions; weight split equally)
    wc = ward_to_ced[[ward_code_col, ced_code_col, ced_name_col]].copy()
    div_counts = wc.groupby(ward_code_col).size().rename("n_divs")
    wc = wc.merge(div_counts, on=ward_code_col)

    lc = lw.merge(wc, on=ward_code_col, how="inner")
    lc["_weight"] = lc["_weight"] / lc["n_divs"]

    exclude = {"_weight", "LSOA21CD", ward_code_col, ced_code_col, ced_name_col, "n_divs"}
    numeric = [c for c in lc.select_dtypes(include="number").columns if c not in exclude]
    weighted = lc[numeric].multiply(lc["_weight"], axis=0)
    weighted[ced_code_col] = lc[ced_code_col].values
    sums = weighted.groupby(ced_code_col).sum()
    weight_sums = lc.groupby(ced_code_col)["_weight"].sum()
    out = sums.div(weight_sums, axis=0)
    out["n_lsoas"] = lc.groupby(ced_code_col).size()
    out[ced_name_col] = lc.groupby(ced_code_col)[ced_name_col].first()
    return out.reset_index()


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def validate_results(results: pd.DataFrame) -> None:
    n_contests = results["ballot_paper_id"].nunique()
    n_contests_with = results[results["has_results"]]["ballot_paper_id"].nunique()
    n_contests_without = n_contests - n_contests_with

    # Only check share sums on contests with results (uncontested excluded since
    # shares are NaN there)
    scored = results[results["has_results"] & ~results["is_uncontested"]]
    cand_sums = scored.groupby("ballot_paper_id")["vote_share_candidate"].sum()
    ok = ((cand_sums >= 99.5) & (cand_sums <= 100.5)).sum()

    print(f"  {len(results):,} candidate rows, {n_contests:,} contests")
    print(f"    with results: {n_contests_with:,}")
    print(f"    without results (future / uncontested): {n_contests_without:,}")
    print(f"  candidate shares sum to ~100: {ok:,}/{len(cand_sums):,} (scored contests only)")


def validate_contest_party(cp: pd.DataFrame) -> None:
    n_contests = cp["ballot_paper_id"].nunique()
    scored = cp[cp["has_results"] & ~cp["is_uncontested"]]

    # vote_share_sum should sum to ~100 per ballot (it's naive sum-of-candidates)
    sum_sums = scored.groupby("ballot_paper_id")["vote_share_sum"].sum()
    ok_sum = ((sum_sums >= 99.5) & (sum_sums <= 100.5)).sum()

    # vote_share (blended) will NOT sum to 100 — factor up for partial-slate parties
    blend_sums = scored.groupby("ballot_paper_id")["vote_share"].sum()

    print(f"  {len(cp):,} (contest, party) rows, {n_contests:,} contests")
    print(f"  vote_share_sum sums to ~100 per ballot: {ok_sum:,}/{len(sum_sums):,} (sanity check)")
    print(f"  vote_share (blended) sum per ballot — median {blend_sums.median():.1f}, "
          f"p90 {blend_sums.quantile(0.9):.1f} (will exceed 100 for wards with partial-slate parties)")
    print(f"  gss populated: {cp['gss'].notna().mean()*100:.1f}%")


def validate_coverage(cp_wd: pd.DataFrame) -> None:
    print(f"  ward/division contests by year:")
    for year in sorted(cp_wd["election_date"].dt.year.dropna().unique().astype(int)):
        sub = cp_wd[cp_wd["election_date"].dt.year == year].drop_duplicates("ballot_paper_id")
        scope = sub["match_scope"].notna().sum()
        with_res = sub["has_results"].sum()
        print(
            f"    {year}: {len(sub):,} contests | "
            f"with_results {with_res:,} | "
            f"match_scope {scope:,} ({scope/len(sub)*100:.1f}%)"
        )

    # Explicit May 7 2026 scheduled count — this is the canonical prediction
    # universe. Compared against master file's ~2,949 local ballots / ~5,043 seats.
    may7 = cp_wd[
        (cp_wd["election_date"] == pd.Timestamp("2026-05-07"))
        & ~cp_wd["by_election"]
    ].drop_duplicates("ballot_paper_id")
    if len(may7) > 0:
        total_seats = may7["seats_contested"].sum()
        print(f"\n  MAY 7 2026 SCHEDULED (prediction universe):")
        print(f"    contests: {len(may7):,}")
        print(f"    total seats: {int(total_seats):,}")
        print(f"    seats-contested distribution:")
        for n, count in may7["seats_contested"].value_counts().sort_index().items():
            print(f"      {int(n)}-seat: {count:,} contests ({int(n) * count:,} seats)")


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------
def main():
    print("=" * 70)
    print("1. LOAD RAW DATA")
    print("=" * 70)
    master, lookups = load_raw()

    print("\n" + "=" * 70)
    print("2. TIDY → results")
    print("=" * 70)
    results = tidy(master)
    validate_results(results)

    print("\n" + "=" * 70)
    print("3. BUILD contest_party")
    print("=" * 70)
    contest_party = build_contest_party(results)
    validate_contest_party(contest_party)

    print("\n" + "=" * 70)
    print("4. PATCH LEGACY GSS CODES")
    print("=" * 70)
    print("\n  Tier 1: county CEDs (via prefix → county name)")
    contest_party = patch_legacy_gss(contest_party, lookups)
    print("\n  Tier 2: ward-level (via ballot_paper_id → LAD slug → ward name)")
    contest_party = patch_legacy_gss_wards(contest_party, lookups)
    validate_contest_party(contest_party)

    print("\n" + "=" * 70)
    print("5. ENRICH GEOGRAPHY (lad, cty, match_scope)")
    print("=" * 70)
    contest_party = enrich_geography(contest_party, lookups)

    # Filter to ward/division only — this is our modelling universe
    ward_division_prefixes = ("E05", "W05", "E58")
    contest_party_wd = contest_party[
        contest_party["gss"].str.startswith(ward_division_prefixes, na=False)
    ].copy()
    validate_coverage(contest_party_wd)

    print("\n" + "=" * 70)
    print("6. BUILD WARD + DIVISION DEMOGRAPHICS")
    print("=" * 70)
    census = lookups["census"]
    ward_demos = {}
    for year, (lookup_key, wcd, wnm) in [
        (2022, ("lsoa_to_ew_22", "WD22CD", "WD22NM")),
        (2023, ("lsoa_to_ew_23", "WD23CD", "WD23NM")),
        (2024, ("lsoa_to_ew_24", "WD24CD", "WD24NM")),
        (2025, ("lsoa_to_lad_25", "WD25CD", "WD25NM")),
    ]:
        demo = build_ward_demographics(
            census, lookups[lookup_key], lsoa_col="LSOA21CD",
            ward_code_col=wcd, ward_name_col=wnm,
        )
        ward_demos[year] = demo
        print(f"  ward_demo_{year}: {len(demo):,} wards")

    division_demos = {}
    for year, (lookup_lsoa, lookup_ced, wcd, cced, cnm) in [
        (2025, ("lsoa_to_lad_25", "ward_to_ced_25", "WD25CD", "CED25CD", "CED25NM")),
    ]:
        demo = build_division_demographics(
            census, lookups[lookup_lsoa], lookups[lookup_ced],
            ward_code_col=wcd, ced_code_col=cced, ced_name_col=cnm,
        )
        division_demos[year] = demo
        print(f"  division_demo_{year}: {len(demo):,} divisions")

    print("\n" + "=" * 70)
    print("7. SAVE ARTIFACTS")
    print("=" * 70)
    results.to_parquet(CACHE_DIR / "results.parquet")
    contest_party.to_parquet(CACHE_DIR / "contest_party_all.parquet")
    contest_party_wd.to_parquet(CACHE_DIR / "contest_party_wd.parquet")
    for year, demo in ward_demos.items():
        demo.to_parquet(CACHE_DIR / f"ward_demo_{year}.parquet")
    for year, demo in division_demos.items():
        demo.to_parquet(CACHE_DIR / f"division_demo_{year}.parquet")
    print(f"  written to {CACHE_DIR.resolve()}/")
    print("\nDone.")


if __name__ == "__main__":
    main()