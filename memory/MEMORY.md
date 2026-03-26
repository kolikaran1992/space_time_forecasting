# Project Memory — space_time_forecasting

## Phase status
- **Phase 1 (demand model)**: COMPLETE — frozen at Iter6 (MAE 4.6904)
- **Phase 2 (spatial redistribution)**: IN PROGRESS — nb20 + nb21 built

## Key files
- `knowledge_bank/demand_model.md` — comprehensive Iter6 spec + all iteration findings
- `knowledge_bank/model_iterations.md` — MAE table for all 13 iterations
- `knowledge_bank/zone_info.md` — 8 routing zones, operational constraints
- `working_sessions/2026-03-20.md` — phase 2 pickup notes
- `notebooks/gbm_iter6_eval.parquet` — Iter6 eval (mae_fin, err_fin, pred_remaining, pred_final)
- `notebooks/20_locality_segments.ipynb` — admin-boundary segments (407 polygons, cached in segments/)
- `notebooks/21_residential_segments.ipynb` — residential segments via OSM landuse (ready to run)
- `~/Data/SPACE_TIME_FORECASTING/segments/segments.gpkg` — nb20 output
- `~/Data/SPACE_TIME_FORECASTING/segments/residential_segments.gpkg` — nb21 output (after run)

## Iter6 frozen spec
Joint LightGBM, 46 features: 6 base + 20 L1 (zone×slot history) + 20 L2 (zone daily history).
LGB params: regression_l1, num_leaves=63, lr=0.05, feature_fraction=0.8, bagging 0.8/freq5, seed=42.
Train: up to 2026-02-02. Val: Feb 03–16. Test: Feb 17 → Mar 17.

## Eval column convention
`gbm_iter6_eval.parquet` uses: `mae_fin`, `err_fin`, `pred_remaining`, `pred_final`.
Notebooks 14+ use `ae`, `pred`, `signed_error` — convert when comparing to Iter6.

## Key knowledge bank files
- `knowledge_bank/spatial_segments.md` — segment extraction, order mapping, distance analysis, open gaps

## nb24/25/26 redistribution results (key numbers)
- v1 MAE on actual>0 cells: 0.530 | Spearman rho (Tier A only): 0.325 | overall rho: 0.195
- v2 Tier-A LGB: MAE 1.019 vs v1 1.030 (-1.1%) | Tier-A rho: 0.375 (+15%)
- Mixing v2(Tier A) + v1(rest) HURTS overall rho (0.195→0.144) — scale inconsistency
- Zone context is dominant feature (importance 1810 vs l1_cal7 464) — model≈v1
- Correct eval metric: actual>0 cells only (83.9% of cells are zero — inflates naive MAE)
- Starnberg worst zone (admin fallback); cold-start exposure 4.0% there, negligible elsewhere

## off_days_slots.json (saved: 2026-03-22)
- Location: `~/Data/SPACE_TIME_FORECASTING/off_days_slots.json`
- 27 off_days: all 23 Sundays + 2025-11-01, 2025-12-25/26, 2026-01-01, 2026-01-06
- 6 off_slots: [0,1,2,3,4,23]; 18 active_slots: 5–22
- Off slots naturally absent from seg_train_slots; filter base on off_days only

## nb27 v2 (retrained without off days: 2026-03-22)
- Filter applied in cell 9rqam4v0e6 (off days/slots) + o82h1c7nus (base filter)
- Base: 648,148 rows (vs 789,277), 124 dates (vs 151), Train/Val/Test: 454,749/67,951/125,448
- Overall MAE: 0.5730 (↑ vs 0.4952 — Sunday trivial rows removed, expected)
- MAE (final_count > 0): 0.7669 (↓ vs 0.7861, slight real improvement)
- L2 NaN rate dropped from 18.5% → 0.8% (Sundays no longer polluting window start)
- Top features: slot_hour, horizon, fh, committed_so_far, l2_dow4_std

## nb28 Tier A eval analysis (built: 2026-03-22)
- Loads nb27_eval.parquet + nb27_tier_a.parquet
- Cells: summary tables, per-seg widget (fh×slot MAE + signed_err), daily ranking, worst/best zone matrices, aggregate zone matrices
- Saves: nb28_daily_mae.png, nb28_aggregate_zone_matrices.png, nb28_{WORST/BEST}_YYYY-MM-DD.png
- After off-day filter: 24 test days, overall MAE=0.5730, bias=-0.255
- Worst 5: 2026-03-14 (Sat), 2026-03-16 (Mon), 2026-03-06 (Fri), 2026-03-07 (Sat), 2026-02-28 (Sat)
- Best 5: 2026-02-19 (Thu), 2026-02-18 (Wed), 2026-02-20 (Fri), 2026-03-12 (Thu), 2026-02-24 (Tue)

## nb27 Tier A segment models (built: 2026-03-22)
- 37 individual LGB models (one per Tier A segment), target = remaining = final_count − committed_so_far
- 35 features: 5 base + 2 intraday cross-slot + 4 D-1/D-2 lags + 4 WTD slot-group totals + 20 zone L2
- WTD totals: `wtd_g6_10/g10_14/g14_18/g18_22` = orders from Mon of week to D-1, per 4h slot group
- SLOT_GROUPS = [(6,10,'g6_10'),(10,14,'g10_14'),(14,18,'g14_18'),(18,22,'g18_22')]  ← underscore labels
- cum_long trick: rename cumsum col h → h+1 so col fh = orders placed before hour fh (committed_so_far)
- WTD cumsum: group by (seg, week_start), cumsum().shift(1).fillna(0) within group; needs full date grid
- LGB params: num_leaves=31, min_data_in_leaf=5, same lr/bagging as Iter6
- slot_fc defined in cell 4 (lagged), reused in cell 5 (WTD)

## nb26 lifecycle findings (run: 2026-03-21)
- reliable: 1471 segs | 59,358 test orders (96.6%) — Beta model targets this pool
- thin_prior: 524 segs | 2.8%; dormant: 131 segs | 0.4%; cold_start: 69 segs | 0.2%
- Tier A/B: median 97-100 active training days, median dormancy 1 day — solid priors
- Tier D: median 24 active days — will need hierarchical shrinkage
- Cold-start is NOT a blocker — proceed to Beta distribution model targeting 96.6%

## Phase 2 segment strategy
- nb20: admin boundaries (Bezirksteile 110 + OSM L10/9/8) — 407 polygons, median ~8 km²
- nb21: OSM `landuse=residential` + retail/commercial — expected 2,000–6,000 polygons, median ~0.1–0.3 km²
- No osmium-tool on Mac; use osmnx Overpass per zone (timeout=300s, cached per zone to SEG_DIR)
- nb21 pattern: query → cleanup (buffer(0), clip, dedup by osmid) → name enrichment via sjoin with nb20 → zone assignment → coverage analysis → fallback for sparse zones → ipywidgets explorer

## nb29 grouped segment models (built: 2026-03-22)
- 242 candidates (Tier B + high-C ≥1.5 aod, reliable, target 4 zones)
- 100m buffer adjacency graph → 35 groups (85 segs grouped, 157 ungrouped/v1 fallback)
- Groups: 27 Muc_in_30, 5 Muc_out_s45, 2 Muc_out_45, 1 Muc_out_15; avg 2.4 members, avg combined aod 12.25
- Coverage: Tier A 32.3% + Groups 19.8% = **52.1% combined** (vs 32.3% Tier A alone)
- Test MAE: overall 0.4699 (vs nb27 0.5730), MAE (fc>0): 0.6733 (vs nb27 0.7669)
- Groups **outperform** Tier A segs — higher combined aod = richer training signal, smoother demand
- Saved: nb29_eval.parquet, nb29_groups.parquet, segments/segment_groups.parquet

## nb30 joint model results (built: 2026-03-23)
- 74 entities (39 Tier A + 35 groups), 36 features (35 numeric + entity_name categorical)
- Best iter: 609 | Train MAE: 0.4580 | Val MAE: 0.4547
- Top features: entity_name (gain 1.3M), slot_hour (1.0M), horizon (0.98M)
- Test MAE: 0.5105 | MAE(fc>0): 0.6929 | Bias: -0.2152
- By entity type: groups MAE=0.4553, tier_a MAE=0.5598
- Joint model SLIGHTLY BETTER than separate models (nb27 0.5730, nb29 0.4699 overall)
- Zone-level comparison: nb30 zone-agg MAE=7.06, Iter6 entity-scaled MAE=4.16, Iter6 full-zone MAE=6.49
- Entity coverage: avg 42.6% of zone orders (Muc_in_30: 54.2%, Muc_out_15: 26.9%)
- Saved: nb30_eval.parquet, nb30_mae_matrices.png, nb30_bias_matrices.png, nb30_summary_bars.png

## nb31 extended + catch-all groups (built: 2026-03-23)
- Extended groups: threshold=5, max_size=12, no area cap → 109 groups (424 segs), +28.6% coverage
- Catch-all: 4 zone-level groups from 601 ungrouped segs → +17.0% coverage
- Final coverage: TierA 32.3% + nb29 19.8% + nb31_ext 28.6% + nb31_ca 17.0% = **97.8%**
- Only 2.2% uncovered (unmapped orders — no residential segment matched)
- MAE by tier: TierA=0.573, nb29=0.470, nb31_ext=0.405, nb31_ca=1.782 (expected — 446-seg Muc_in_30 catchall)
- NOTE: nb31 uses 45 features (L2 uses dow1/2/4/8 vs nb27/nb29 dow4/8 → 30 vs 20 L2 cols) — minor inconsistency
- Saved: nb31_eval.parquet, nb31_groups.parquet, nb31_ca_eval.parquet, nb31_ca_groups.parquet
- segment_groups_combined.parquet: 1110 total mappings (85 nb29 + 424 nb31_ext + 601 nb31_ca)
- segment_groups.parquet: kept as nb29-only (85 rows) — canonical reference; combined is separate

## Phase 2 completion condition — ALL DONE ✅
1. ✅ nb29: geographic segment grouping + group-level LGB models
2. ✅ nb30: joint model (74 entities) + Iter6 comparison
3. ✅ knowledge_bank/grouping_motivation.md written
4. ✅ nb31: extended groups for remaining segments (97.8% combined coverage)
5. ✅ nb32: comprehensive error analysis notebook (executed, all cells clean)

## nb32 error analysis (built + executed: 2026-03-22)
- Loads all 4 eval layers: nb27 (39), nb29 (35), nb31_ext (109), nb31_ca (4) = 187 entities
- MAE tier breakdown: 64 Excellent, 105 Good, 14 OK, 3 Poor, 1 Bad
- Worst entities: all Tier A (A_5, A_505, A_20 — individual Muc_in_30 segs, MAE ~0.9)
- Best entities: all nb31_ext groups (ext_021, ext_095 — MAE ~0.30)
- nb31_ext outperforms nb29_grp outperforms tier_a (as expected: more pooling = better signal)
- Catch-all MAE: Muc_in_30=3.61 (446 segs), others 1.06–1.29
- Saved: nb32_fh_sh_matrices.png, nb32_mae_tier_map.png, nb32_mae_by_tier.png, nb32_seg_tier_model_heatmap.png
- Map: 4853 unmapped segs (non-target zones + uncovered in target zones) — expected
- Interactive widget: SelectMultiple MAE tier + seg tier + model type → filtered entity dropdown

## What failed
- Iter7 (L3 history), Iter8 (deviation ratio), Iter9/10 (cross-slot), Iter11 (MLP wide), Iter12 (intraday traj), Iter13 (trend_day) — all worse than Iter6. Details in demand_model.md.
- Folium map (nb20 Section 8) did not render segments — replaced with ipywidgets + matplotlib.

## Segment explorer pattern (ipywidgets)
- `_batch` flag suppresses per-tick redraws during Select All / Clear All
- `spatially_sorted()`: lat bucket desc (north first), lon bucket asc (west first) — 0.05° bands
- `seg_box.children` rebuilt on zone/landuse change; `cb._seg_id` attribute stores seg_id
