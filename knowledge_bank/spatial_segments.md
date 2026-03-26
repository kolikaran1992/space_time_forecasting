# Spatial Segments — Findings & Open Gaps

**Status**: Phase 2 in progress. Admin-boundary and residential segments built; order mapping analysed. Redistribution model not yet started.

---

## 1. Segment sources (nb20 + nb21)

### nb20 — Admin-boundary segments (baseline)

Priority composite: Munich official Bezirksteile → OSM admin_level 10 → 9 → 8.

| Source | Count | Median area |
|---|---|---|
| Munich official Bezirksteile | 110 | 1.83 km² |
| OSM admin_level 10 (Ortsteil) | 101 | 0.17 km² |
| OSM admin_level 9 (Stadtbezirk) | 1 | 0.10 km² |
| OSM admin_level 8 (Gemeinde) | 195 | 12.90 km² |
| **Total** | **407** | **3.83 km²** |

These are too coarse for ghost order placement — Gemeinde segments in outer zones are 10–75 km².

### nb21 — Residential segments (operational)

Source: OSM `landuse=residential` + `retail` + `commercial` via Overpass API, queried per routing zone, clipped to study area. 65 admin-fallback segments added for zones with < 10% residential coverage (muc_60_out_starnberg, Muc_out_dachau).

| Landuse | Count | Median area |
|---|---|---|
| residential | 4,510 | 0.012 km² |
| commercial | 1,089 | 0.013 km² |
| retail | 338 | 0.011 km² |
| admin_fallback | 65 | 17.09 km² |
| **Total** | **6,002** | — |

**Granularity vs nb20**: 311× improvement in median residential segment area (0.012 km² vs 3.83 km²).

**Zone coverage** (% of zone area covered by residential/retail/commercial polygons):

| Zone | Coverage | n_segments | Median km² |
|---|---|---|---|
| Muc_in_30 | 45.0% | 1,806 | 0.015 |
| Muenchen_Region_Augsburg | 37.1% | 456 | 0.015 |
| Muc_out_s45 | 23.5% | 266 | 0.023 |
| Muc_out_15 | 15.4% | 382 | 0.009 |
| Muc_out_w45 | 12.8% | 1,344 | 0.010 |
| Muc_out_45 | 12.7% | 768 | 0.009 |
| muc_60_out_starnberg | 9.5% + 61 fallback | 883+61 | 0.013 |
| Muc_out_dachau | 1.8% + 4 fallback | 32+4 | 0.005 |

Low coverage in outer zones reflects rural/forest land, not missing OSM data — the residential polygons that exist are accurate.

**Saved**: `~/Data/SPACE_TIME_FORECASTING/segments/residential_segments.gpkg`
Layers: `residential_segments`, `routing_zones`.

---

## 2. Order → segment mapping (nb22)

**Dataset**: 585,099 orders (excluding micro-zones Schwindegg + Grafing). 304,463 same-day (52%).

### Overall mapping rate

| Category | Count | % of total |
|---|---|---|
| Mapped — residential | 560,950 | 95.9% |
| Mapped — commercial | 7,699 | 1.3% |
| Mapped — retail | 1,391 | 0.2% |
| Mapped — admin_fallback | 742 | 0.1% |
| **Total mapped** | **570,782** | **97.6%** |
| Unmapped | 14,317 | 2.4% |

Same-day mapping rate: 97.6% (identical to overall — same-day and scheduled orders have the same spatial distribution).

### Mapping rate by zone

| Zone | n_orders | mapped_pct |
|---|---|---|
| muc_60_out_starnberg | 17,293 | 99.5% |
| Muc_out_dachau | 8,322 | 99.3% |
| Muc_out_s45 | 49,531 | 98.4% |
| Muc_in_30 | 415,381 | 97.8% |
| Muc_out_15 | 19,182 | 96.4% |
| Muc_out_w45 | 29,799 | 95.3% |
| Muc_out_45 | 33,535 | 95.3% |
| Muenchen_Region_Augsburg | 12,056 | 95.3% |

Note: starnberg and dachau appear high because admin fallback segments cover most of their area.

### Segment demand concentration (Pareto)

- 46.9% of segments (2,812 of 6,002) have at least 1 order over the 5-month period
- 3,190 segments have zero orders — these are mostly tiny commercial/retail parcels or residential blocks at the study-area edge
- 50% of mapped orders come from the top ~9% of segments (~250 segments)
- 80% of mapped orders come from the top ~30% of segments (~850 segments)
- 90% of mapped orders come from the top ~50% of segments (~1,400 segments)
- Median orders per active segment over 5 months: 46

**Saved**: `~/Data/SPACE_TIME_FORECASTING/segments/order_segment_join.parquet`
Columns: `order_id`, `zone`, `is_same_day`, `lat`, `lng`, `seg_id`, `seg_name`, `landuse`, `zone_name`, `area_km2`, `mapped`.

---

## 3. Unmapped order distance analysis (nb22 §5.1)

### Distance distribution

| Percentile | Distance to nearest segment |
|---|---|
| P10 | 2.6 m |
| P25 | 6.6 m |
| P50 | 20.8 m |
| P75 | 61.1 m |
| P90 | 143.6 m |
| P95 | 211.9 m |
| P99 | 536.3 m |
| P100 (max) | 1,329.9 m |

| Threshold | Orders within | % of unmapped |
|---|---|---|
| ≤ 10 m | 5,298 | 37.0% |
| ≤ 25 m | 7,596 | 53.1% |
| ≤ 50 m | 10,047 | 70.2% |
| ≤ 100 m | 12,063 | 84.3% |
| ≤ 250 m | 13,703 | 95.7% |
| ≤ 500 m | 14,119 | 98.6% |

### Interpretation

The distance histogram (log x-axis) shows two distinct populations:

1. **Bump at 5–15 m** — OSM polygon digitization noise. Polygon edges are traced to ~5–20 m accuracy from aerial imagery. Deliveries to addresses just outside a polygon boundary are residential. This is ~37% of unmapped orders.

2. **Shoulder at 50–150 m** — Street-frontage geocoding. OSM `landuse=residential` covers the land parcel, not individual buildings. Address geocoders often snap to the street centreline, placing the coordinate 10–80 m outside the polygon behind it. Not a geocoding error per se — the coordinate is correct but lands in the road gap between segments.

3. **Tail beyond 200 m** — 4.3% of unmapped = ~620 orders total = **0.1% of all orders**. Genuinely untagged land (industrial, parks, commercial without OSM tag). True gaps.

### Per-zone pattern

| Zone | Median dist | % within 50m | Interpretation |
|---|---|---|---|
| Muc_in_30 | 12.3 m | 79.6% | Nearly all boundary artifacts — excellent OSM coverage |
| Muc_out_15 / Muc_out_w45 | ~16–17 m | 65–68% | Mostly artifacts, some suburban street gaps |
| Muc_out_s45 / Muc_out_dachau | ~31 m | 50–57% | Mixed — lower density, more street-frontage gaps |
| Muenchen_Region_Augsburg | 56.1 m | 44.3% | More genuine inter-parcel gaps in mixed-use towns |
| Muc_out_45 | 70.8 m | 39.7% | Genuine gaps start to dominate |
| **muc_60_out_starnberg** | **183.2 m** | **0%** | Real structural gap — rural Starnberg has sparse OSM residential tagging; admin fallback polygons are too coarse to produce near-boundary failures |

### Recommended fix

**Snap-to-nearest within 100 m**: assigns 12,063 currently-unmapped orders to their nearest segment. Raises effective mapping rate from 97.6% → **99.6%** with < 100 m spatial error (well within ghost order placement tolerance). The remaining 0.4% (mostly Muc_out_45 and muc_60_out_starnberg) fall back to zone-level placement.

---

## 4. Redistribution model approaches

### v1 — Static share redistribution (nb24 — BUILT)

**Formula:**
```
share(seg, slot_hour, DOW)      = mean fraction of zone orders in this segment
                                    computed over training days (delivery_date < 2026-02-18)

expected_count(seg, slot, H)    = pred_final(zone, slot, H) × share(seg, slot, DOW)
p75_count(seg, slot, H)         = pred_final_p75(zone, slot, H) × share(seg, slot, DOW)
```

**Fallback hierarchy** (when share is missing for a given (seg, slot, DOW)):
1. Pool across DOW: use mean share over all DOW for that (seg, slot)
2. Flat allocation: distribute remaining zone fraction uniformly across segments with zero historical share

**Motivation from nb23 sparsity analysis:**
- Median share CV% = 40% across (seg, slot, DOW) cells → static mean is viable
- 72% of cells have CV < 50%; 95.7% below CV 75%
- This formula is the natural baseline before adding any conditioning
- Covers all tiers; degrades gracefully for tier D (share ≈ 0)

**Limitation:** Sum of segment predictions ≈ 0.976 × pred_final (due to 2.4% unmapped orders excluded from share computation). Snap-to-nearest would close this to ~0.996.

---

### nb25 v2 evaluation results

**Test period**: same 24-day window as v1.
**Model**: joint LightGBM, 37 Tier A segments, 8 features, 178 best iterations.

**Feature importances**: `zone_context` (1810) >> `seg_id` (1161) >> `l2_cal7_mean` (734) >> `slot_hour` (581) >> `l1_cal7_mean` (464). Zone context dominates — the model mainly learns to scale by zone total.

**NaN issue**: ~50% of training rows dropped because `zone_context` (actual zone orders) is 0 on many (zone, slot, date) combos in the full Tier A grid. Should fill `zone_context=0` for absent rows rather than dropping. Reduced training to 40k/82k rows.

#### Results

| Metric | v1 | v2 (Tier A only) | Δ |
|---|---|---|---|
| Tier A MAE (actual>0) | 1.030 | 1.019 | **-1.1%** |
| Tier A Spearman rho | 0.325 | 0.375 | **+15%** |
| Full MAE (actual>0) | 0.530 | 0.528 | -0.4% |
| Full Spearman rho | 0.195 | 0.144 | **-26% (worse)** |

#### Key findings

1. **Tier A MAE barely changes** (−1.1%). The lookback features add little beyond the static share because Tier A shares are already very stable (low CV%).
2. **Within-Tier-A ranking improves** (rho 0.325 → 0.375, +15%), but only meaningful for Muc_in_30 (the only zone with multiple Tier A segments). Other zones each have ≤1 Tier A segment — rho undefined.
3. **Mixing v2 for Tier A with v1 for B/C/D hurts overall ranking** (rho 0.195 → 0.144, −26%). Replacing some segments' predictions with a different-scale model breaks the joint ranking within a zone. Static shares are naturally on a consistent scale; the mixed approach is not.
4. **Zone context is the dominant feature** — effectively the model learns `pred ≈ zone_total × historical_fraction`, which is what v1 already does. The lookbacks only add marginal adjustment.
5. **v2 is fh-independent** — same prediction for all forecast hours. This means the improvement over v1 is available at all fh, but v2 does not improve as the day progresses (no real-time signal).

#### Recommendation

Keep v1 as the production baseline. The path to meaningful improvement is:
- **Either**: extend the lookback model to ALL tiers simultaneously (not just Tier A) — this preserves joint ranking consistency while adding trend signal for all segments
- **Or**: add `committed_so_far` at segment level as a feature (real-time signal) — this would give the model actual intraday information and is the direct analogue of Iter6's main predictor

### v2 — Tier A direct models + DOW-conditioned shares (after v1 validated)

**Two-part model:**
1. **Tier A segments (40 segments, 30.1% of orders):** Train per-segment Iter6-style models using the same feature set (cal7, dow4, L1/L2 history). These segments meet the ≥10 active-day threshold for reliable lookback features. Use as direct (independent) predictions — **do not subtract from zone total.**
2. **Tier B/C/D segments:** Use v1 share formula with DOW conditioning enriched by `fh_bucket` (morning/afternoon/evening).

**Why not subtract tier A from zone total:** Propagates prediction errors from tier A models into the remaining pool (risk of negative remainder). Better to run as independent parallel outputs.

**Why defer fh conditioning to v2:** The share distribution changes with slot_hour and DOW but not meaningfully with forecast_hour — fh affects the zone-level count precision, not the within-zone allocation. Conditioning on fh_bucket adds dimension without signal at segment level.

**Expected improvement:** Tier A prediction error reduces from share noise + zone noise → only zone noise. Tier A covers 30% of orders.

---

### v3 — Geo-embedding enrichment (experimental, after v2 validated)

**Idea:** Replace static `zone_id` categorical feature in Iter6 with a learned segment embedding from `(centroid_lat, centroid_lng, area_km2, landuse_type)` → 16-dim embedding via MLP. Train a joint model across all tier A+B segments using segment embedding instead of zone encoding.

**Why not multinomial TS (the naive approach):** Iter11 MLP wide-format was 1.5× worse than Iter6 at zone level (8 zones). Segment-level (6k entities) under far worse sparsity is guaranteed to be worse. Ruled out.

**Why the embedding variant might work:** The geo-embedding captures spatial proximity and density information that static zone dummies cannot. Two adjacent segments in the same zone should have similar embeddings and similar demand dynamics.

**Risk:** Cold-start for inactive segments (tier D) — no training signal to calibrate the embedding. Need to evaluate whether the embedding generalises to zero-demand segments.

---

## 5. nb24 v1 evaluation results

**Test period**: 2026-02-18 → 2026-03-17 (24 days, Mon–Sat only, no Sunday).
**Training shares**: 2025-10-18 → 2026-02-17 (100 delivery days). 62,031 (seg × zone × slot × DOW) share cells.

### Key metrics

| Metric | Value |
|---|---|
| Segment-level MAE (cells with actual > 0) | **0.530** |
| Segment-level bias (cells with actual > 0) | **+0.051** (essentially unbiased) |
| Segment-level MAE (all cells) | 1.026 |
| Segment-level bias (all cells) | +0.949 |
| Zone-level Iter6 MAE | 4.69 (at row level), 12.12 (segment-weighted) |
| Pearson corr pred vs actual (actual > 0) | 0.47 |
| Spearman rank corr within zone/day (fh=0, slot 11) | ~0.08–0.12 (weak) |

**Why all-cells MAE ≠ actual>0 MAE:** 83.9% of (seg, date, slot, fh) cells have actual=0 but the model predicts a small positive value. This is expected and desirable for ghost order placement (we want to signal potential demand everywhere), but it inflates the naive MAE/bias metric. The correct evaluation is restricted to cells with actual > 0.

### Per-tier breakdown (cells with actual > 0)

| Tier | Segs | MAE | Bias | % of actual orders |
|---|---|---|---|---|
| A ≥10/day | 37 | 1.030 | +0.033 | 33.3% |
| B 2–10/day | 199 | 0.500 | +0.060 | 40.9% |
| C 0.5–2/day | 557 | 0.267 | +0.046 | 20.2% |
| D <0.5/day | 863 | 0.278 | +0.072 | 5.6% |

Tier A has the highest **absolute** MAE (1.030) because it handles the most orders — errors can be 5–50 per cell. Relative MAE is best for Tier A (vol >10/day: rel_mae ≈ 0.80).

### Worst zone: muc_60_out_starnberg

- Segment MAE 1.251 vs all-zone mean 1.026 (actual>0)
- Admin fallback segments get large shares (few residential segments in the zone) but sparse actuals
- **Schäftlarn (seg 5519)**: Tier D, bias=+2.08, pred=906 vs actual=321 — 3× over-prediction over the test period. Only high-volume over-prediction outlier found.

### Key patterns

1. **MAE is flat across forecast horizons (0.51–0.54)** — segment-level error does not worsen with longer forecast horizons. This is because the share is static; only the zone-level prediction quality changes with fh.
2. **Morning slots are hardest** — slot 8: MAE 1.12, slot 9: 1.06 vs afternoon slots 0.49–0.53. Matches zone-level difficulty (high horizon, few committed orders in AM).
3. **Weak within-zone rank ordering** — Spearman rho ~0.08. The model correctly scales segment predictions with zone-level demand, but does not reliably identify *which* segments will be busiest on a given day. This is the primary limitation of static shares.
4. **Coverage 88.2%** — 11.8% of test-period orders fall in segments with no training history (cold-start). These segments get no prediction.
5. **No under-prediction outliers** — no high-volume segment is systematically under-forecast.

### What v1 is good for

- Allocating zone-level forecasts proportionally to the right areas
- Scaling correctly with time-of-day and day-of-week patterns
- Getting within ~53% MAE of actual for cells where deliveries happen (actual>0)

### What v1 cannot do

- Rank segments correctly within a zone/day (rho ~0.08)
- Handle cold-start segments (11.8% of orders)
- Adapt to day-specific demand shifts (e.g., a promotional event concentrating demand in one area)

### Future consideration — segment activation forecasting

As the delivery service grows into new areas, segments that are currently inactive (zero historical orders) will progressively "go live". v1 and v2 cannot handle these segments — they have no training history, so shares are undefined and no lookback features exist.

Over time this gap widens: a segment active from 2027 will have no representation in a model trained on 2025–2026 data. A separate **segment activation model** will be needed to:

1. Predict which currently-inactive segments are likely to become active in the next N weeks, given growth signals (new housing developments, new customer sign-ups in an area, zone boundary expansions)
2. Bootstrap their initial share/demand estimate — e.g., using geo-features (area, residential density from OSM, proximity to active segments) to produce a "cold-start prior" allocation
3. Detect when a segment crosses a threshold of consistent activity (e.g., ≥5 orders in the last 14 days) and promote it from cold-start to the warm-start training pipeline

This is not needed immediately (11.8% cold-start in test period is manageable with zone-level fallback) but should be addressed as the network grows. The geo-embedding idea from v3 is directly relevant here — a segment embedding from area/location features provides a cold-start prior without any order history.

---

## 6. Segment lifecycle analysis (nb26)

**Goal**: Classify all segments by how well they can be served by the Beta prior, and quantify the cold-start/dormancy exposure in the test period.

**Thresholds used:**
- `DORMANCY_THRESH = 28 days` — segments whose last training order was > 28 days before TEST_START are classified dormant
- `MIN_ACTIVE_DAYS = 14` — segments with fewer training active days are thin_prior

**Classification logic:**
```
cold_start   → no training orders at all
dormant      → has training orders but last > 28 days before TEST_START
thin_prior   → has training orders, dormancy ≤ 28 days, but < 14 active training days
reliable     → has training orders, dormancy ≤ 28 days, ≥ 14 active training days
```

### Overall population (all 2,576 ever-active segments)

| Class | n_segs |
|---|---|
| reliable | 1,482 |
| thin_prior | 706 |
| dormant | 319 |
| cold_start | 69 |
| has training only (gone by test) | 381 |

Segments with test-period orders: 2,195 (of 2,576 ever-active).

### Test-period order coverage

| Class | Segs (test) | Test Orders | % Orders |
|---|---|---|---|
| **reliable** | **1,471** | **59,358** | **96.6%** |
| thin_prior | 524 | 1,737 | 2.8% |
| dormant | 131 | 233 | 0.4% |
| cold_start | 69 | 98 | 0.2% |

**Beta model coverage**: 96.6% of all test-period mapped orders fall in reliable segments. Only 3.4% need fallback (thin_prior + dormant + cold_start).

### Zone-level exposure

| Zone | Reliable% | Cold_start% | Notes |
|---|---|---|---|
| muc_60_out_starnberg | 44.2% | 4.0% | Worst zone — 55.8% fallback |
| Muc_out_w45 | 86.4% | 0.5% | |
| Muenchen_Region_Augsburg | 91.6% | 0.4% | |
| Muc_out_15 | 92.5% | 0.2% | |
| Muc_out_45 | 96.7% | 0.1% | |
| Muc_out_dachau | 98.1% | 0.0% | |
| Muc_in_30 | 98.6% | 0.0% | |
| Muc_out_s45 | 99.2% | 0.0% | |

Starnberg is the only zone with meaningful cold-start exposure (4.0%), concentrated in admin_fallback and newly-live residential segments.

### Reliable segment pool quality

- **1,482 reliable segments** covering 96.6% of test-period orders
- Mean active training days: **49.4** (median 43, std 27.8); minimum by definition = 14
- Median dormancy gap: **2 days** (P95 = 9 days) — almost all reliable segments received orders right up to TEST_START

| Tier | n_segs | test_orders | median_active_days | median_dormancy | pct_test_orders |
|---|---|---|---|---|---|
| A | 37 | 17,444 | 100 | 1 | 29.4% |
| B | 199 | 22,750 | 97 | 1 | 38.3% |
| C | 557 | 13,905 | 59 | 1 | 23.4% |
| D | 689 | 5,259 | 24 | 4 | 8.9% |

Tier A and B segments have near-complete training histories (median 97–100 active days out of 100 training days). Tier D segments are sparse (median 24 active days) and will need hierarchical shrinkage toward tier-level priors.

### Verdict on cold-start problem

**Not a blocker at this stage.** The Beta distribution model should proceed targeting the 96.6% reliable pool. Recommended fallback for the 3.4% non-reliable orders:
- thin_prior and dormant: use tier-level Beta prior (pooled across all tier-matched segments)
- cold_start: use zone-level flat allocation (identical to current v1 fallback)

This was already implicitly what v1 does (cold-start segments have no share → get zero prediction → fall back to zone-level ghost placement). The Beta model formalises the fallback hierarchy.

**Segment activation forecasting** (future, not urgent): as service grows into new areas, this 3.4% gap will widen. See §5 for the longer-term segment activation model idea.

---

## 7. Open gaps — work to be done

### Gap 1 — Segments crossing zone boundaries (not yet analysed)

**Problem**: The OSM landuse polygons were queried per routing zone, but OSM polygons follow natural/administrative boundaries that may not align with routing zone boundaries. A single `landuse=residential` polygon could straddle two routing zones (e.g. a housing estate on the Muc_in_30 / Muc_out_s45 boundary).

**Current handling**: Zone assignment uses dominant-area method (largest intersection wins). A segment that is 51% in zone A gets fully assigned to zone A, even if 49% of its area — and potentially a large fraction of its orders — belongs to zone B.

**Why it matters**: Ghost orders placed based on a mis-assigned segment will be attributed to the wrong zone in the routing engine, causing routing plan mismatches at zone boundaries.

**What needs to be done**:
1. For each segment, compute intersection area with *each* routing zone
2. Flag segments where the minority zone contains > X% of the area (e.g. > 20%)
3. For flagged segments: hard-split the polygon along the zone boundary using `shapely.ops.split` or `gpd.overlay(how='intersection')`, producing two child segments each fully within one zone
4. Re-run the order → segment join on the split segments

**Expected scale**: boundary zone segments are likely a small fraction of the 6,002 total — most OSM residential polygons are well inside a single zone.

---

### Gap 2 — Large segments need subdivision

**Problem**: 65 admin-fallback segments have a median area of 17 km² (max 64 km²). Even among residential segments, some are large — the top residential segment is 4.82 km² (Grünwald). These are too coarse for meaningful ghost order placement: placing one ghost order per segment loses spatial precision.

**Current scale of the problem**:
- All 65 admin_fallback segments are > 1 km² by definition (they are Gemeinde-level polygons)
- Among residential segments: the P95 is unknown but top-20 are 0.6–4.8 km²
- For ghost order placement, a segment > ~1–2 km² should be split into sub-segments

**Proposed approach — road-network subdivision**:
1. For each segment above an area threshold (e.g. 1 km²), download the road network within its bounding box via `osmnx.graph_from_polygon()`
2. Use road edges to subdivide the polygon (Voronoi on road intersections, or direct polygon cutting along road geometries)
3. Assign each sub-segment the parent segment's zone and landuse
4. Merge sub-segments smaller than a minimum area (e.g. 0.01 km²) back into neighbours

**Alternative approach — H3 grid subdivision**:
For very large admin-fallback polygons (the rural Starnberg / Dachau fallbacks), subdivide using H3 cells at resolution 10 (approx. 0.015 km² per cell) clipped to the polygon. This is simpler than road-network cutting and sufficient for low-density zones where precise street-level placement is less critical.

**Priority**: admin_fallback segments first (65, median 17 km²) — they are the most egregious. Large residential segments (> 1 km²) second — there are far fewer of these and they still have reasonable granularity relative to nb20.
