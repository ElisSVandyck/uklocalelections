"""
Generate a headline projection report combining:
  - Bottom-up ward-level projections (from allocate_seats.py)
  - Council-down projections for reorg councils (from project_reorg_councils.py)

The bottom-up projection's low-confidence "region_average" wards (East Surrey,
West Surrey, Essex/Norfolk/Suffolk district reorgs) are replaced by the
council-down projections — single source of truth per council, bottom-up
where we trust it, council-down where we don't.

Outputs:
  cache/report_2026_national_<model>_<delta>.parquet
    national party totals for the headline scenario

  cache/report_2026_by_council_<model>_<delta>.parquet
    per-council party seat counts, with method + confidence flag per row

  README.md
    Human-readable markdown summary (also serves as repo README) with headline,
    per-council breakdown, confidence tier summary, sensitivity analysis,
    methodology notes.

Configuration at top: HEADLINE_MODEL, HEADLINE_DELTA, SCENARIOS.
New model versions (e.g., MRP-adjusted) can be added as scenarios without
changing report structure.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"
OUTPUT_DIR = ROOT

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
# Headline scenario — the "main answer"
HEADLINE_MODEL = "mrp_national"  # base | updated | mrp | mrp_national
HEADLINE_DELTA = 0.5             # decay strength — 0.5 backtest-flat across 0-0.8

# Scenarios for sensitivity section: (label, model, delta)
SCENARIOS = [
    ("2025 re-run (base)", "base", 0.5),
    ("2025 + by-election drift (updated)", "updated", 0.5),
    ("MRP + by-election + national bridge (mrp_national)", "mrp_national", 0.5),
]

# Parties in canonical output order
PARTIES = ["Labour", "Conservative", "Liberal_Democrats", "Green",
           "Reform_UK", "Independent", "Other"]
PARTY_DISPLAY = {
    "Labour": "Labour",
    "Conservative": "Conservative",
    "Liberal_Democrats": "Lib Dem",
    "Green": "Green",
    "Reform_UK": "Reform",
    "Independent": "Independent",
    "Other": "Other",
}
# Council-down output uses raw party names (spaces) — map back to underscore form
RAW_TO_MODEL = {
    "Labour": "Labour",
    "Conservative": "Conservative",
    "Liberal Democrats": "Liberal_Democrats",
    "Green": "Green",
    "Reform UK": "Reform_UK",
    "Independent": "Independent",
    "Other": "Other",
}


# ---------------------------------------------------------------------------
# Reconcile bottom-up + council-down projections
# ---------------------------------------------------------------------------
def load_bottom_up(model: str, delta: float) -> pd.DataFrame:
    """Load ward-level projection. Adds council_slug from ballot_paper_id."""
    path = CACHE_DIR / f"seat_projection_2026_{model}_delta_{delta:.3f}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"Bottom-up projection not found: {path}")
    df = pd.read_parquet(path)
    df["council_slug"] = df["ballot_paper_id"].str.extract(r"local\.([^.]+)", expand=False)
    return df


def load_council_down() -> pd.DataFrame:
    """Load reorg council projections."""
    path = CACHE_DIR / "seat_projection_reorg_councils.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    # Map raw party names to model names
    df["party"] = df["party"].map(RAW_TO_MODEL).fillna(df["party"])
    return df


def reconcile(bottom_up: pd.DataFrame, council_down: pd.DataFrame) -> pd.DataFrame:
    """
    Produce a single per-(council, party) seat count frame by combining:
      - Bottom-up seats for all NON-region_average wards
      - Council-down seats for the reorg councils

    Output columns:
      council_slug, party, seats, method, confidence
    """
    # Bottom-up: aggregate elected candidates per (council, party), EXCLUDING
    # region_average rows (those are replaced by council-down)
    bu_elected = bottom_up[
        bottom_up["elected"] & (bottom_up["match_source"] != "region_average")
    ]
    bu_seats = (
        bu_elected.groupby(["council_slug", "party"]).size()
        .reset_index(name="seats")
    )
    bu_seats["method"] = "bottom_up_ward"
    # Confidence derives from the match_sources present for that council's rows
    council_sources = (
        bu_elected.groupby("council_slug")["match_source"]
        .agg(lambda x: set(x.unique())).reset_index()
    )
    def _confidence(sources):
        if sources == {"scheduled"}:
            return "high"
        if sources <= {"scheduled", "boundary_substring"}:
            return "medium"
        return "medium-low"
    council_sources["confidence"] = council_sources["match_source"].apply(_confidence)
    bu_seats = bu_seats.merge(
        council_sources[["council_slug", "confidence"]], on="council_slug", how="left"
    )

    # Council-down: one row per (council, party) with seats_allocated
    if not council_down.empty:
        cd_seats = council_down[["council_slug", "party", "seats_allocated"]].rename(
            columns={"seats_allocated": "seats"}
        ).copy()
        cd_seats["method"] = "council_down_regional"
        cd_seats["confidence"] = "low"
    else:
        cd_seats = pd.DataFrame(columns=["council_slug", "party", "seats", "method", "confidence"])

    # Combined — bottom-up and council-down partition the council space cleanly
    # (reorg councils are ONLY in council-down; rest are ONLY in bottom-up)
    combined = pd.concat([bu_seats, cd_seats], ignore_index=True)
    return combined


# ---------------------------------------------------------------------------
# Summary builders
# ---------------------------------------------------------------------------
def national_totals(reconciled: pd.DataFrame) -> pd.DataFrame:
    """Aggregate to national-level party totals."""
    nat = (
        reconciled.groupby("party")["seats"].sum()
        .reindex(PARTIES, fill_value=0)
        .reset_index()
    )
    total = nat["seats"].sum()
    nat["pct"] = (nat["seats"] / total * 100).round(1) if total > 0 else 0
    nat = nat.sort_values("seats", ascending=False).reset_index(drop=True)
    return nat


def by_council_wide(reconciled: pd.DataFrame) -> pd.DataFrame:
    """Pivot reconciled long-format to wide (one row per council, columns per party)."""
    pivot = reconciled.pivot_table(
        index=["council_slug", "method", "confidence"],
        columns="party", values="seats", aggfunc="sum", fill_value=0,
    ).reset_index()
    # Ensure all party columns exist in canonical order
    for p in PARTIES:
        if p not in pivot.columns:
            pivot[p] = 0
    pivot["total_seats"] = pivot[PARTIES].sum(axis=1)
    # Winning party per council
    pivot["winner"] = pivot[PARTIES].idxmax(axis=1)
    # Overall control: majority (>50% of seats) or NOC
    max_seats = pivot[PARTIES].max(axis=1)
    pivot["control"] = pivot["winner"].where(max_seats > pivot["total_seats"] / 2, "NOC")
    cols = ["council_slug", "method", "confidence", "total_seats", "winner", "control"] + PARTIES
    return pivot[cols].sort_values("council_slug").reset_index(drop=True)


def confidence_summary(reconciled: pd.DataFrame) -> pd.DataFrame:
    """Total seats broken down by confidence tier."""
    return (
        reconciled.groupby(["confidence", "party"])["seats"].sum()
        .unstack(fill_value=0)
        .reindex(columns=PARTIES, fill_value=0)
        .reset_index()
    )


# ---------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------
def format_party_row(label: str, counts: dict, total: int) -> str:
    """One row of a party-count table in markdown."""
    parts = [f"{label:<20}"]
    for p in PARTIES:
        parts.append(f"{counts.get(p, 0):>6}")
    parts.append(f"{sum(counts.get(p, 0) for p in PARTIES):>6}")
    return " | ".join(parts)


def render_party_header() -> str:
    hdr = ["label"] + [PARTY_DISPLAY[p] for p in PARTIES] + ["Total"]
    sep = ["---"] * len(hdr)
    return "| " + " | ".join(hdr) + " |\n| " + " | ".join(sep) + " |"


def render_national_table(nat: pd.DataFrame) -> str:
    lines = ["| Party | Seats | % of seats |", "| --- | ---: | ---: |"]
    for _, row in nat.iterrows():
        lines.append(
            f"| {PARTY_DISPLAY.get(row['party'], row['party'])} "
            f"| {int(row['seats']):,} | {row['pct']:.1f}% |"
        )
    return "\n".join(lines)


def render_per_council_table(by_council: pd.DataFrame) -> str:
    """Council table — one row per council, columns per party."""
    hdr = ["Council", "Total", "Winner", "Control"] + [PARTY_DISPLAY[p] for p in PARTIES] + ["Method", "Confidence"]
    sep = ["---"] * len(hdr)
    lines = ["| " + " | ".join(hdr) + " |", "| " + " | ".join(sep) + " |"]
    for _, row in by_council.iterrows():
        control = PARTY_DISPLAY.get(row["control"], row["control"]) if row["control"] != "NOC" else "NOC"
        cells = [
            row["council_slug"],
            f"{int(row['total_seats']):,}",
            PARTY_DISPLAY.get(row["winner"], row["winner"]),
            control,
        ]
        for p in PARTIES:
            cells.append(f"{int(row[p]):,}")
        cells.append(row["method"].replace("_", " "))
        cells.append(row["confidence"])
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def render_confidence_table(conf: pd.DataFrame) -> str:
    lines = [
        "| Confidence | " + " | ".join(PARTY_DISPLAY[p] for p in PARTIES) + " | Total |",
        "| --- " + "| ---: " * (len(PARTIES) + 1) + "|",
    ]
    for _, row in conf.iterrows():
        total = sum(row.get(p, 0) for p in PARTIES)
        lines.append(
            "| " + row["confidence"] + " | "
            + " | ".join(f"{int(row.get(p, 0)):,}" for p in PARTIES)
            + f" | {int(total):,} |"
        )
    return "\n".join(lines)


def render_sensitivity(scenarios_results: list[tuple[str, pd.DataFrame]]) -> str:
    """Table showing national totals across scenarios."""
    lines = [
        "| Scenario | " + " | ".join(PARTY_DISPLAY[p] for p in PARTIES) + " | Total |",
        "| --- " + "| ---: " * (len(PARTIES) + 1) + "|",
    ]
    for label, nat in scenarios_results:
        seats = dict(zip(nat["party"], nat["seats"]))
        total = sum(seats.get(p, 0) for p in PARTIES)
        lines.append(
            f"| {label} | "
            + " | ".join(f"{int(seats.get(p, 0)):,}" for p in PARTIES)
            + f" | {int(total):,} |"
        )
    return "\n".join(lines)


def render_reorg_detail(council_down: pd.DataFrame) -> str:
    """Reorg council detail table — one row per (council, party) with source info."""
    if council_down.empty:
        return "_No reorg council projections available._"

    lines = [
        "| Council | Source county | Party | Vote share (est.) | Seat share (est.) | Seats |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for _, row in council_down.sort_values(
        ["council_slug", "seats_allocated"], ascending=[True, False]
    ).iterrows():
        lines.append(
            f"| {row['council_slug']} | {row['source_county']} "
            f"| {PARTY_DISPLAY.get(row['party'], row['party'])} "
            f"| {row['vote_share_estimated']:.1f}% "
            f"| {row['seat_share_estimated']:.1f}% "
            f"| {int(row['seats_allocated'])} |"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("Loading inputs...")
    headline_bu = load_bottom_up(HEADLINE_MODEL, HEADLINE_DELTA)
    council_down = load_council_down()

    print(f"  headline model: {HEADLINE_MODEL}, delta={HEADLINE_DELTA}")
    print(f"  bottom-up ward rows: {len(headline_bu):,}")
    print(f"  council-down projections: {len(council_down):,} rows "
          f"({council_down['council_slug'].nunique() if not council_down.empty else 0} councils)")

    # Reconcile
    reconciled = reconcile(headline_bu, council_down)
    nat = national_totals(reconciled)
    by_council = by_council_wide(reconciled)
    conf = confidence_summary(reconciled)

    # Run alternative scenarios
    print("\nRunning sensitivity scenarios...")
    scenarios_results = []
    for label, model, delta in SCENARIOS:
        try:
            s_bu = load_bottom_up(model, delta)
            s_reconciled = reconcile(s_bu, council_down)
            s_nat = national_totals(s_reconciled)
            scenarios_results.append((label, s_nat))
            print(f"  {label}: loaded OK")
        except FileNotFoundError:
            print(f"  {label}: missing — skipped")

    # -----------------------------------------------------------------
    # Save structured data
    # -----------------------------------------------------------------
    suffix = f"{HEADLINE_MODEL}_delta_{HEADLINE_DELTA:.3f}"
    nat_path = CACHE_DIR / f"report_2026_national_{suffix}.parquet"
    council_path = CACHE_DIR / f"report_2026_by_council_{suffix}.parquet"
    nat.to_parquet(nat_path)
    by_council.to_parquet(council_path)
    print(f"\nSaved structured outputs:")
    print(f"  {nat_path}")
    print(f"  {council_path}")

    # -----------------------------------------------------------------
    # Render markdown report
    # -----------------------------------------------------------------
    total = int(nat["seats"].sum())
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    md = f"""# UK 2026 Local Elections — Seat Projection

_Generated: {timestamp}_
_Headline scenario: **{HEADLINE_MODEL}** model (δ={HEADLINE_DELTA})_

## Headline

**Total seats projected: {total:,}** across {by_council['council_slug'].nunique():,} councils.

{render_national_table(nat)}

The headline uses a hybrid approach:
- **{(reconciled[reconciled['method'] == 'bottom_up_ward']['seats'].sum()):,} seats** from ward-level bottom-up projection
- **{(reconciled[reconciled['method'] == 'council_down_regional']['seats'].sum()):,} seats** from council-level top-down projection for 5 reorg councils (East Surrey, West Surrey, Essex, Norfolk, Suffolk) where ward boundaries for 2026 are not yet published

## Methodology

The pipeline combines two projection methods:

**Bottom-up ward-level projection (`{HEADLINE_MODEL}` model)**:
A LightGBM vote-share model is fit per party on historical scheduled local
elections (2021-2025 cycle). Features include 2022-era priors, demographic
aggregates from 2021 census, geographic categoricals, and area type.
Monotonic constraints ensure predictions respect own-party prior levels.
Predictions for 2026 are produced per (ward, party), then adjusted using
a by-election residual signal (national + regional drift since May 2025,
with α=0.5). Candidates are ranked with an empirical decay factor derived
from historical multi-seat contests (δ={HEADLINE_DELTA}, modest decay
allows split results in close races), and top N candidates win.

**Council-down projection (reorg councils)**:
For 5 councils undergoing 2026 local government reorganisation where ward
boundaries don't yet exist in ONS lookups, we aggregate at the council
level. We start with the source county's 2021 vote share (Surrey, Essex,
Norfolk, Suffolk), apply a 2021→2025 drift calibrated from counties that
had elections in both years, apply by-election drift since May 2025, and
convert to seat counts using an empirical vote-to-seat curve fit from
2025 county council results.

## Results by confidence tier

{render_confidence_table(conf)}

Confidence tiers:
- **high**: ward-level projection using scheduled priors and current boundaries
- **medium**: ward-level with some wards using boundary-substring fallback
  (2026 ward inheriting 2022 priors from predecessor ward via name match)
- **medium-low**: ward-level with some wards using LAD-average fallback
- **low**: council-down regional projection (reorg councils only)

## Per-council projections

{render_per_council_table(by_council)}

## Reorg councils — detail

These councils use the council-down method. Results should be treated as
approximate; they depend on the 2021 source vote share + estimated drift
+ empirical seat-share conversion rather than ward-level modelling. When
MRP data or provisional LSOA→2026 ward mappings become available, these
projections should be revisited.

{render_reorg_detail(council_down)}

## Sensitivity

{render_sensitivity(scenarios_results)}

## Notes and limitations

- **MRP enrichment pending**: The base and updated models rely on historical
  local election patterns and by-election drift. Adding constituency-level
  MRP polling data would allow calibration toward polling-grounded regional
  targets, especially valuable for reorg councils (low confidence).
- **Boundary review impact**: 131 wards (~2,500 seats) sit in councils that
  had boundary reviews for 2026. Where possible, 2022 priors were inherited
  from predecessor wards via name matching (boundary_substring tier). Where
  not possible, LAD-average demographics and priors were used (lad_average
  tier). See per-council table for affected councils.
- **Surrey reorg**: East Surrey and West Surrey receive identical projections
  under v1 because we lack data on which source districts map to which new
  council. Manual reconciliation when the final LGR boundaries are published
  will improve this.
- **Updater α=0.5**: by-election residuals are applied at half-strength to
  account for (a) by-elections' lower turnout vs scheduled, (b) protest-skew
  of by-election electorates, and (c) aggregation noise. This is tunable.
"""

    md_path = OUTPUT_DIR / "report_2026_projection.md"
    md_path.write_text(md, encoding="utf-8")
    print(f"  {md_path}")

    print("\n" + "=" * 70)
    print("NATIONAL HEADLINE")
    print("=" * 70)
    print(nat.to_string(index=False))


if __name__ == "__main__":
    main()