"""
Recover 2026 boundary-review wards that have no GSS code in the master data.

Problem: ~300 May-7 2026 ballots (Bradford, Barnsley, Calderdale etc. post-
review + Surrey/Essex/Norfolk/Suffolk reorg councils) have `gss = NaN` because
ONS hasn't published a 2026 LSOA → ward lookup yet. These wards have real
election contests but no GSS code for features / priors to attach.

This module applies a four-tier fallback to produce a usable panel row for
each missing ballot:

  Tier A  — direct match: unchanged ward name exists in 2025 lookup (rare
            for these cases but checked first)
  Tier B  — boundary substring: new ward name contains a component matching
            an existing 2025 ward in the same LAD
              e.g. "Ilkley & Addingham" (new) inherits from "Ilkley" (2025)
            Multi-component names split on & and ,; demographics averaged
            over matched components weighted by LSOA count
  Tier C  — LAD average: new ward, can't name-match any existing ward in the
            LAD, but LAD itself is in our lookup. Demographics = LAD-wide
            LSOA average. Priors = LAD's average 2022 party vote shares.
  Tier D  — region average: the council itself is new (east-surrey, essex
            district reorg etc.). Demographics from NUTS1 regional average.
            Priors from NUTS1 regional 2022 averages. Least confident.

Every patched ballot gets a `match_source` column so downstream code knows
which tier was used and can weight / flag accordingly.

Synthetic GSS codes follow the pattern `SYN_<LAD_HINT>_<SLUG>` and are stable
across re-runs. When a proper 2026 LSOA lookup becomes available later, this
module can be replaced by direct lookup — downstream code is unaffected
because it consumes the same outputs.

Outputs:
  cache/patch_2026_boundaries.parquet
    one row per patched ballot, columns:
      ballot_paper_id, gss (synthetic), match_source, match_details,
      lad_cd, lad_nm, nuts1
  cache/patch_2026_demographics.parquet
    one row per synthetic GSS, columns:
      gss, <demographic pct_* etc. columns>, n_lsoas
  cache/patch_2026_priors.parquet
    one row per synthetic GSS, columns:
      gss, prior_<party>_share, prior_<party>_likely_stood, prior_turnout
    (priors are inherited from matched predecessor wards, LAD average, or
     region average depending on match_source)
"""

import pandas as pd
import numpy as np
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"
LOOKUP_DIR = ROOT / "lookup_files"

PARTIES = [
    "Labour", "Conservative", "Liberal Democrats", "Green",
    "Reform UK", "Independent", "Other",
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    """Normalise a name for matching."""
    if pd.isna(s):
        return ""
    out = str(s).lower()
    out = re.sub(r"\s+&\s+", " and ", out)
    out = re.sub(r"[^a-z0-9 ]", " ", out)
    out = re.sub(r"\s+", " ", out).strip()
    return out


def _name_components(name: str) -> list[str]:
    """Split a ward name like 'Hebden Bridge & Todmorden East' into
    ['hebden bridge', 'todmorden east']."""
    if pd.isna(name):
        return []
    parts = re.split(r"\s*[&,]\s*", str(name))
    return [_norm(p) for p in parts if p.strip()]


def _synthetic_gss(lad_hint: str, ward_slug: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", ward_slug.lower()).strip("_")[:40]
    return f"SYN_{lad_hint.upper()}_{slug.upper()}"


# ---------------------------------------------------------------------------
# Load everything we need
# ---------------------------------------------------------------------------
def load_inputs():
    cp = pd.read_parquet(CACHE_DIR / "contest_party_wd.parquet")
    cp["election_date"] = pd.to_datetime(cp["election_date"], errors="coerce")

    # Build the "missing" frame — 2026 scheduled, has no gss
    contest_party_full = pd.read_parquet(CACHE_DIR / "contest_party_all.parquet")
    contest_party_full["election_date"] = pd.to_datetime(
        contest_party_full["election_date"], errors="coerce"
    )
    missing = contest_party_full[
        (contest_party_full["election_date"] == pd.Timestamp("2026-05-07"))
        & ~contest_party_full["by_election"]
        & contest_party_full["gss"].isna()
    ].drop_duplicates("ballot_paper_id").copy()

    # Council slug from ballot_paper_id
    missing["council_slug"] = missing["ballot_paper_id"].str.extract(r"local\.([^.]+)", expand=False)
    missing["council_norm"] = missing["council_slug"].str.replace("-", " ", regex=False)
    missing["label_norm"] = missing["post_label"].apply(_norm)
    missing["label_components"] = missing["post_label"].apply(_name_components)
    missing["prefix"] = missing["post_id"].str.split(":").str[0]

    # Load the 2025 LSOA→Ward→LAD lookup — the main lookup for known wards
    lsoa_lad_25 = pd.read_csv(
        LOOKUP_DIR / "LSOA_(2021)_to_Electoral_Ward_(2025)_to_LAD_(2025)_Best_Fit_Lookup_in_EW_v2.csv",
        low_memory=False,
    )

    # Ward-level lookup (one row per 2025 ward)
    ward_25 = lsoa_lad_25.drop_duplicates("WD25CD")[
        ["WD25CD", "WD25NM", "LAD25CD", "LAD25NM"]
    ].copy()
    ward_25["ward_norm"] = ward_25["WD25NM"].apply(_norm)
    ward_25["lad_norm"] = ward_25["LAD25NM"].apply(_norm)

    # LAD-level lookup
    lad_25 = ward_25.drop_duplicates("LAD25CD")[["LAD25CD", "LAD25NM", "lad_norm"]].copy()

    # Ward-level demographics (from cache)
    ward_demo = pd.read_parquet(CACHE_DIR / "ward_demo_2025.parquet")

    # LSOA census (for LAD / region averages)
    lsoa_census = pd.read_csv(LOOKUP_DIR / "lsoa_census_data.csv", low_memory=False)

    return {
        "missing": missing,
        "cp": cp,
        "lsoa_lad_25": lsoa_lad_25,
        "ward_25": ward_25,
        "lad_25": lad_25,
        "ward_demo": ward_demo,
        "lsoa_census": lsoa_census,
        "contest_party_full": contest_party_full,
    }


# ---------------------------------------------------------------------------
# Tier matchers
# ---------------------------------------------------------------------------
def try_direct_match(row: pd.Series, ward_25: pd.DataFrame) -> dict | None:
    """Tier A — exact ward-name + LAD-name match against 2025 lookup."""
    cand = ward_25[
        (ward_25["lad_norm"] == row["council_norm"])
        & (ward_25["ward_norm"] == row["label_norm"])
    ]
    if len(cand) == 0:
        return None
    w = cand.iloc[0]
    return {
        "match_source": "direct",
        "matched_wards": [w["WD25CD"]],
        "lad_cd": w["LAD25CD"],
        "lad_nm": w["LAD25NM"],
    }


def try_substring_match(row: pd.Series, ward_25: pd.DataFrame) -> dict | None:
    """Tier B — any component of the new ward name matches an existing ward
    in the same LAD (merger inherits)."""
    lad_wards = ward_25[ward_25["lad_norm"] == row["council_norm"]]
    if len(lad_wards) == 0:
        return None

    matched = []
    for comp in row["label_components"]:
        # Exact component match first
        exact = lad_wards[lad_wards["ward_norm"] == comp]
        if len(exact) > 0:
            matched.extend(exact["WD25CD"].tolist())
            continue
        # Then substring: ward_norm is contained in component OR component
        # contains ward_norm (e.g. "ilkley" ⊂ "ilkley and addingham" new ward's
        # component "ilkley" matches)
        for _, w in lad_wards.iterrows():
            wn = w["ward_norm"]
            if wn in comp or comp in wn:
                if w["WD25CD"] not in matched:
                    matched.append(w["WD25CD"])

    if not matched:
        return None

    lad_row = lad_wards.iloc[0]
    return {
        "match_source": "boundary_substring",
        "matched_wards": matched,
        "lad_cd": lad_row["LAD25CD"],
        "lad_nm": lad_row["LAD25NM"],
    }


def try_lad_average(row: pd.Series, ward_25: pd.DataFrame) -> dict | None:
    """Tier C — LAD exists in lookup but no ward-level name match."""
    lad_wards = ward_25[ward_25["lad_norm"] == row["council_norm"]]
    if len(lad_wards) == 0:
        return None
    lad_row = lad_wards.iloc[0]
    return {
        "match_source": "lad_average",
        "matched_wards": lad_wards["WD25CD"].tolist(),  # all wards in LAD
        "lad_cd": lad_row["LAD25CD"],
        "lad_nm": lad_row["LAD25NM"],
    }


def region_fallback(row: pd.Series) -> dict:
    """Tier D — council itself doesn't exist. Returns region-level placeholder.
    nuts1 comes from the ballot's own nuts1 column (set when the raw row was
    created)."""
    return {
        "match_source": "region_average",
        "matched_wards": [],
        "lad_cd": None,
        "lad_nm": None,
    }


# ---------------------------------------------------------------------------
# Build patch rows: for each missing ballot, run the tier chain
# ---------------------------------------------------------------------------
def run_tier_chain(missing: pd.DataFrame, ward_25: pd.DataFrame) -> pd.DataFrame:
    rows = []
    tier_counts = {"direct": 0, "boundary_substring": 0,
                   "lad_average": 0, "region_average": 0}

    for _, r in missing.iterrows():
        matched = (try_direct_match(r, ward_25)
                   or try_substring_match(r, ward_25)
                   or try_lad_average(r, ward_25)
                   or region_fallback(r))
        tier_counts[matched["match_source"]] += 1

        # Synthetic GSS — carefully coalesce NaN/None/empty to something usable
        def _first_good(*vals):
            for v in vals:
                if v is not None and not (isinstance(v, float) and pd.isna(v)) and str(v).strip():
                    return str(v)
            return "REGION"
        lad_hint = _first_good(matched["lad_nm"], r["council_slug"])[:10]
        syn_gss = _synthetic_gss(lad_hint, r["label_norm"].replace(" ", "_"))

        rows.append({
            "ballot_paper_id": r["ballot_paper_id"],
            "post_label": r["post_label"],
            "council_slug": r["council_slug"],
            "nuts1": r["nuts1"],
            "gss": syn_gss,
            "match_source": matched["match_source"],
            "matched_wards": ",".join(matched["matched_wards"]) if matched["matched_wards"] else "",
            "lad_cd": matched["lad_cd"],
            "lad_nm": matched["lad_nm"],
        })

    print(f"\n  Tier distribution:")
    for tier, n in tier_counts.items():
        print(f"    {tier:<20} {n:>4}")

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Build demographics for each synthetic GSS
# ---------------------------------------------------------------------------
def build_patch_demographics(
    patch_rows: pd.DataFrame,
    ward_demo: pd.DataFrame,
    lsoa_lad_25: pd.DataFrame,
    lsoa_census: pd.DataFrame,
) -> pd.DataFrame:
    """For each patched GSS, compute demographic features from matched wards
    (for tier B) or LAD LSOAs (tier C) or region LSOAs (tier D)."""
    # Identify demographic columns (pct_* etc.) from ward_demo
    non_feature = {"WD25CD", "WD25NM", "n_lsoas"}
    demo_cols = [c for c in ward_demo.columns if c not in non_feature]
    ward_demo = ward_demo.copy()
    ward_demo = ward_demo.rename(columns={ward_demo.columns[0]: "WD25CD"})

    # LSOA code → LAD25CD lookup
    lsoa_to_lad = lsoa_lad_25[["LSOA21CD", "LAD25CD", "LAD25NM"]].drop_duplicates()

    # LAD-level demographics: take LSOA-average grouped by LAD
    # The census file may use LSOA21CD or LSOA11CD — detect the right key
    lsoa_key = None
    for candidate in ["LSOA21CD", "LSOA11CD", "lsoa21cd", "lsoa_code"]:
        if candidate in lsoa_census.columns:
            lsoa_key = candidate
            break
    if lsoa_key is None:
        raise ValueError(
            f"No LSOA key found in census columns. "
            f"Available: {list(lsoa_census.columns)[:20]}"
        )
    print(f"    using lsoa_census key: {lsoa_key}")

    # If census already has LAD25CD (pre-enriched), skip the merge
    if "LAD25CD" in lsoa_census.columns:
        lsoa_with_lad = lsoa_census.copy()
        print(f"    census pre-enriched with LAD25CD — skipping merge")
    else:
        lsoa_with_lad = lsoa_census.merge(
            lsoa_to_lad, left_on=lsoa_key, right_on="LSOA21CD", how="inner"
        )
        if "LAD25CD" not in lsoa_with_lad.columns:
            raise ValueError(
                f"Merge failed to produce LAD25CD. "
                f"Columns after merge: {list(lsoa_with_lad.columns)[:30]}"
            )

    print(f"    rows: {len(lsoa_with_lad):,}  "
          f"distinct LAD25CDs: {lsoa_with_lad['LAD25CD'].nunique():,}")

    numeric_cols = [c for c in lsoa_with_lad.select_dtypes(include="number").columns
                    if c != "LAD25CD" and c in demo_cols]
    lad_demo = (
        lsoa_with_lad.groupby("LAD25CD")[numeric_cols].mean().reset_index()
    )
    lad_demo["n_lsoas"] = lsoa_with_lad.groupby("LAD25CD").size().values

    # Region-level demographics: NUTS1 from LAD25NM → NUTS1 would need mapping;
    # simpler to compute over all of England+Wales and provide as a last-resort
    # fallback. For NUTS1-specific we'd need a LAD→NUTS1 map. For now compute
    # one national-average row; callers using region_fallback get that.
    # (Refinement: to split by NUTS1 properly, need LAD→NUTS1 map. Defer.)
    national_demo = {
        c: lsoa_census[c].mean() for c in numeric_cols
        if c in lsoa_census.columns
    }
    national_demo["n_lsoas"] = len(lsoa_census)

    # For each patched row, assemble demo
    out = []
    for _, r in patch_rows.iterrows():
        gss = r["gss"]
        source = r["match_source"]
        demo = {"gss": gss}

        if source in ("direct", "boundary_substring"):
            matched_wd = [w for w in r["matched_wards"].split(",") if w]
            sub = ward_demo[ward_demo["WD25CD"].isin(matched_wd)]
            if len(sub) > 0:
                # Weight by n_lsoas if present, else equal
                if "n_lsoas" in sub.columns and sub["n_lsoas"].sum() > 0:
                    w = sub["n_lsoas"].values
                    for col in demo_cols:
                        if col in sub.columns:
                            demo[col] = np.average(sub[col].fillna(0), weights=w)
                else:
                    for col in demo_cols:
                        if col in sub.columns:
                            demo[col] = sub[col].mean()
                demo["n_lsoas"] = sub["n_lsoas"].sum() if "n_lsoas" in sub else np.nan
            else:
                # Couldn't find matched wards in demo — fall to LAD
                source = "lad_average"

        if source == "lad_average":
            if r["lad_cd"] and r["lad_cd"] in lad_demo["LAD25CD"].values:
                sub = lad_demo[lad_demo["LAD25CD"] == r["lad_cd"]].iloc[0]
                for col in numeric_cols:
                    demo[col] = sub[col]
                demo["n_lsoas"] = sub["n_lsoas"]
            else:
                source = "region_average"

        if source == "region_average":
            for col, v in national_demo.items():
                demo[col] = v

        out.append(demo)

    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# Build priors for each synthetic GSS
# ---------------------------------------------------------------------------
def build_patch_priors(
    patch_rows: pd.DataFrame,
    contest_party_full: pd.DataFrame,
    ward_25: pd.DataFrame,
    parties: list[str],
) -> pd.DataFrame:
    """For each patched GSS, compute synthetic priors.

    Tiers B (boundary_substring) and A (direct) use predecessor ward(s)'
    2022 vote shares.
    Tier C (lad_average) uses LAD-average 2022 shares.
    Tier D (region_average) uses NUTS1-average 2022 shares.
    """
    # 2022 scheduled contests with results
    cp22 = contest_party_full[
        (contest_party_full["election_date"].dt.year == 2022)
        & ~contest_party_full["by_election"]
        & contest_party_full["has_results"]
        & ~contest_party_full["is_uncontested"]
    ].copy()

    # Ward-level priors by (gss, party) — wide format
    cp22_wide = (
        cp22[cp22["party"].isin(parties)]
        .pivot_table(index="gss", columns="party", values="vote_share",
                     aggfunc="first")
    )

    # LAD-level priors — average of ward priors within each LAD
    # Need LAD for each 2022 GSS: use ward_25 as a best-effort map
    gss_to_lad = ward_25.set_index("WD25CD")["LAD25CD"].to_dict()
    # Also handle E58 CED priors by skipping (they're division-level, not ward)
    cp22_wide_lad = cp22_wide.copy()
    cp22_wide_lad["LAD25CD"] = cp22_wide_lad.index.map(gss_to_lad)
    lad_priors = cp22_wide_lad.groupby("LAD25CD")[parties].mean()

    # Region-level priors — average over all 2022 wards (national)
    national_priors = cp22_wide[parties].mean()

    # NUTS1-level priors — we have nuts1 on cp22; group by it
    cp22_with_nuts = cp22[["gss", "nuts1"]].drop_duplicates()
    cp22_wide_with_nuts = cp22_wide.join(cp22_with_nuts.set_index("gss"))
    nuts1_priors = cp22_wide_with_nuts.groupby("nuts1")[parties].mean()

    rows = []
    for _, r in patch_rows.iterrows():
        gss = r["gss"]
        source = r["match_source"]
        priors = {"gss": gss}

        matched_wd = [w for w in r["matched_wards"].split(",") if w]

        if source in ("direct", "boundary_substring") and matched_wd:
            sub = cp22_wide.loc[cp22_wide.index.isin(matched_wd)]
            if len(sub) > 0:
                for p in parties:
                    col_name = f"prior_{p.replace(' ', '_')}_share"
                    priors[col_name] = sub[p].mean() if p in sub.columns else np.nan
                    priors[f"prior_{p.replace(' ', '_')}_likely_stood"] = \
                        (sub[p].notna().any() if p in sub.columns else False)
                rows.append(priors)
                continue

        if source == "lad_average" and r["lad_cd"] and r["lad_cd"] in lad_priors.index:
            sub = lad_priors.loc[r["lad_cd"]]
            for p in parties:
                col_name = f"prior_{p.replace(' ', '_')}_share"
                priors[col_name] = sub.get(p, np.nan)
                priors[f"prior_{p.replace(' ', '_')}_likely_stood"] = \
                    pd.notna(sub.get(p, np.nan))
            rows.append(priors)
            continue

        # Region fallback: use NUTS1 priors if available, else national
        region = r["nuts1"]
        if region and region in nuts1_priors.index:
            sub = nuts1_priors.loc[region]
        else:
            sub = national_priors
        for p in parties:
            col_name = f"prior_{p.replace(' ', '_')}_share"
            priors[col_name] = sub.get(p, np.nan)
            priors[f"prior_{p.replace(' ', '_')}_likely_stood"] = \
                pd.notna(sub.get(p, np.nan))
        rows.append(priors)

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("Loading inputs...")
    x = load_inputs()

    missing = x["missing"]
    print(f"  missing 2026 ballots (no gss): {len(missing):,}")

    print("\nRunning tier chain...")
    patch_rows = run_tier_chain(missing, x["ward_25"])

    print("\nBuilding synthetic demographics...")
    patch_demo = build_patch_demographics(
        patch_rows, x["ward_demo"], x["lsoa_lad_25"], x["lsoa_census"],
    )
    print(f"  synthetic demographics built: {len(patch_demo):,} rows")

    print("\nBuilding synthetic priors...")
    patch_priors = build_patch_priors(
        patch_rows, x["contest_party_full"], x["ward_25"], PARTIES,
    )
    print(f"  synthetic priors built: {len(patch_priors):,} rows")

    # Save
    patch_rows.to_parquet(CACHE_DIR / "patch_2026_boundaries.parquet")
    patch_demo.to_parquet(CACHE_DIR / "patch_2026_demographics.parquet")
    patch_priors.to_parquet(CACHE_DIR / "patch_2026_priors.parquet")

    print("\nSaved:")
    print(f"  {CACHE_DIR / 'patch_2026_boundaries.parquet'}")
    print(f"  {CACHE_DIR / 'patch_2026_demographics.parquet'}")
    print(f"  {CACHE_DIR / 'patch_2026_priors.parquet'}")

    # Diagnostic: sample rows per tier
    print("\n" + "=" * 70)
    print("SAMPLE PATCHED ROWS BY TIER")
    print("=" * 70)
    for tier in ["direct", "boundary_substring", "lad_average", "region_average"]:
        sub = patch_rows[patch_rows["match_source"] == tier].head(5)
        if len(sub) == 0:
            continue
        print(f"\n{tier.upper()}:")
        print(sub[["ballot_paper_id", "post_label", "lad_nm",
                   "matched_wards"]].to_string(index=False))


if __name__ == "__main__":
    main()