# UK 2026 Local Elections Seat Projector

Ward-level seat projections for the May 2026 English local elections, covering 5,050 seats across ~135 councils.

## Roadmap

- [ ] Add latest by-election results and re-run pipeline
- [ ] Refresh MRP data (MIC / Electoral Calculus / YouGov)
- [ ] Compare projections against other forecasters; enrich with any council-level MRP polls
- [ ] Build interactive webapp to explore per-council/ward results
- [ ] Election-night live updater (May 7th)
- [ ] Post-election: validate against actual results, tune parameters, write up methodology

## Projections

All scenarios use delta=0.5 seat allocation across 5,050 seats.

| Scenario | Reform | Lib Dem | Labour | Green | Con | Other | Ind |
|----------|-------:|--------:|-------:|------:|----:|------:|----:|
| 2025 re-run (base) | 1,346 | 1,076 | 1,283 | 315 | 469 | 288 | 273 |
| + by-election drift (updated) | 1,405 | 1,070 | 1,152 | 394 | 612 | 230 | 187 |
| **+ MRP + polling bridge (headline)** | **1,470** | **956** | **907** | **659** | **476** | **313** | **269** |

The headline uses `mrp_national`: LightGBM base predictions adjusted by MRP sub-national estimates (alpha_MRP=0.4) and a national polling swing bridge (alpha_bridge=0.666). Five reorg councils (East Surrey, West Surrey, Essex, Norfolk, Suffolk) use a council-level top-down overlay where ward boundaries are not yet published. Base and updated rows are ward-level only (no reorg overlay).

## Pipeline

The pipeline runs as a sequence of Python scripts writing to `cache/`. The final headline assembly is in `m01_final_first_model.ipynb`.

```
build_base_data.py            Raw Democracy Club CSV + ONS lookups
        |                         -> results, contest_party, ward demographics
        v
build_features.py             Prior matching (3-tier fallback) + census features
        |                         -> training_panel, prediction_panel
        v
patch_2026_boundaries.py      Recover ~300 wards with no GSS code
        |                         (boundary review / reorg councils)
        v
fit_base_model.py             LightGBM per-party vote-share model (2025 cycle)
        |                         -> base predictions + by-election residuals
        v
build_updater_signal.py       National + regional drift from by-election residuals
        |                         -> updater_signal (applied at alpha=0.5)
        v
fit_seat_projector.py         Empirical intra-party decay table from historical
        |                         multi-seat contests
        v
m01_final_first_model.ipynb   MRP adjustment (alpha=0.4) + national polling
        |                         bridge (alpha_bridge=0.666)
        |                         -> mrp_national_alpha_0.4_predictions_2026.parquet
        v
allocate_seats.py             Candidate-level seat allocation (delta=0.5)
        |                         -> seat_projection_2026_*.parquet for 4 model variants
        v
project_reorg_councils.py     Council-down projection for 5 reorg councils
        |                         -> seat_projection_reorg_councils.parquet
        v
m01_final_first_model.ipynb   Reorg overlay + final headline assembly
                                  -> final_headline_national_totals.parquet
```

`report_projection.py` generates a markdown report but is currently configured for an earlier headline (`updated` at delta=0.333). Needs updating to the current headline parameters.

Additional scripts:

- `fit_enriched_model.py` -- variant model that includes by-elections as weighted training rows
- `fit_base_model_2022.py` -- counterfactual 2018-2022-cycle model for diagnostics
- `backtest_delta_2022.py` -- backtest decay-delta parameter on 2022 out-of-fold predictions

## Data sources

| Source | Description | Location |
|--------|-------------|----------|
| Democracy Club | Candidate-level results for all English local elections | `election_results/` |
| ONS | LSOA-to-ward/CED lookups (2021--2025 vintages), census demographics | `lookup_files/` |
| Electoral Calculus / MIC | Constituency-level MRP estimates and polling data | `lookup_files/` |
| National polling | Poll averages and MRP-bridged sub-national estimates | `national_poll_ests/` |

## Key design decisions

- **One model per party**: each of 7 party models is trained only on contests where that party stood, avoiding a spurious "didn't stand = 0" signal.
- **Prior matching fallback**: three tiers (direct post_id -> slug match -> LSOA crosswalk) handle boundary changes across election cycles.
- **By-election updater at half-strength** (alpha=0.5): by-elections have lower turnout and more protest voting than scheduled elections, so drift is discounted.
- **MRP adjustment** (alpha_MRP=0.4): constituency-level MRP estimates from MIC/Electoral Calculus are bridged to ward level and blended with the base model predictions. Alpha calibrated via 2018-2022 Labour counterfactual analysis.
- **National polling bridge** (alpha_bridge=0.666): multiplicative adjustment aligning the MRP-adjusted predictions toward current national polling averages. Loosely anchored in the observed local-vs-national absorption ratio (~0.44), bumped to 2/3 for headline.
- **Decay-based seat allocation** (delta=0.5): in multi-seat wards, candidates from the same party receive diminishing vote shares based on empirical historical patterns. Backtest on 2022 showed accuracy flat from delta 0--0.8; locked at 0.5.
- **Council-down fallback**: reorg councils with no ward geography use 2021 county vote shares, estimated 2021-2025 drift, by-election drift, and an empirical vote-to-seat curve.

## Requirements

- Python 3.10+
- pandas
- numpy
- lightgbm
- scikit-learn

## Usage

Run scripts in order from the repo root:

```bash
python scripts/build_base_data.py
python scripts/build_features.py
python scripts/patch_2026_boundaries.py
python scripts/fit_base_model.py
python scripts/build_updater_signal.py
python scripts/fit_seat_projector.py
# Then run m01_final_first_model.ipynb (MRP + bridge + allocate + reorg overlay)
```

Output lands in `cache/` (parquet intermediates). The notebook produces `final_headline_national_totals.parquet` and per-model seat projections.

## Limitations

- **Reorg councils are low-confidence**: East Surrey, West Surrey, Essex, Norfolk, and Suffolk projections use council-level approximation rather than ward-level modelling.
- **Boundary review wards**: ~130 wards in councils with 2026 boundary reviews inherit priors via name-matching or LAD averages rather than direct prior lookup.
- **Surrey reorg split**: East Surrey and West Surrey receive identical per-party vote shares because district-to-new-council mapping data is not yet available.
- **No Green candidacy-supply dampener**: the model does not account for thin Green local organisation in some areas where MRP polling suggests higher Green support than local infrastructure can deliver.
- **No turnout modelling**: uniform turnout assumptions throughout.

## Licence

Not yet specified.
