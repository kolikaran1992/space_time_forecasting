# Space-Time Forecasting — Project Overview

**Goal**: predict same-day grocery delivery demand at sub-zone (residential segment) level, per delivery slot and forecast hour, to allow the routing engine to pre-place ghost orders.

---

## 1. The Problem

At each forecast hour H during a delivery day, produce a prediction of `final_count` — total same-day orders for each `(zone, slot_hour)` — and then redistribute that count spatially to individual residential segments.

**Dataset**: 585k orders across 5 months (2025-10-18 → 2026-03-17), Munich same-day delivery. 304k (52%) are same-day (order placed and delivered same calendar date). Only same-day orders are forecast targets.

**Key temporal facts**:
- 50% of same-day orders are placed by 10am; 73% by noon
- 90%+ have ≥ 4h lead time (system-enforced minimum: 3h)
- 74% of demand falls in slots 15–20; peak at slot 18 (12.6%)
- A 10am forecast gives routing 5–8h of lead time for the afternoon peak

---

## 2. Routing Zones

There are 13 configured zones. Most are carrier-eligibility zones or decommissioned — only **8 operational routing zones** are forecast targets (the `zone` field in orders uses exactly these names):

| Zone | Same-day orders | % total | Notes |
|---|---|---|---|
| Muc_in_30 | 224k | **73.6%** | Inner Munich, 135 min SLA. Closed Sundays (hard-code 0). Config cap of 150/slot routinely breached (observed max 329). |
| Muc_out_s45 | 26.6k | 8.7% | South outer, 135 min SLA |
| Muc_out_45 | 17.6k | 5.8% | Outer ring, 135 min SLA |
| Muc_out_w45 | 15.6k | 5.1% | West outer, 135 min SLA |
| Muc_out_15 | 10.4k | 3.4% | Inner ring, 135 min SLA |
| Muc_out_dachau | 4.0k | 1.3% | 91% geometrically inside Muc_out_w45; zone assignment from orders is clean |
| Muenchen_Region_Augsburg | 3.9k | 1.3% | 165 min SLA, two scheduled runs/day (8–11, 16–19) |
| muc_60_out_starnberg | 2.4k | 0.8% | 165 min SLA, two scheduled runs/day (9–11, 15–17) |

**Excluded from modelling**: `Muc_60_out_schwindegg` (18 orders/5 months), `Muc_out_60_grafing` (15 orders), `Innen_45` (decommissioned), `MUC_amazon`/`MUC_wolt` (carrier eligibility zones, never appear in orders).

**Active forecast zones for Phase 2**: Muc_in_30, Muc_out_15, Muc_out_45, Muc_out_s45 (these 4 have sufficient residential segment density).

---

## 3. Phase 1 — Zone-Level Demand Model (Iter6, FROZEN)

A single joint LightGBM model trained on `(delivery_date, zone, slot_hour, forecast_hour)` rows, predicting `final_count` (total orders in that slot for that zone on that day).

**Train**: up to 2026-02-02 | **Val**: Feb 03–16 | **Test**: Feb 17 → Mar 17

**46 features**:
- **6 base**: `committed_so_far`, `horizon` (= slot_hour − forecast_hour), `zone_id`, `slot_hour`, `forecast_hour`, `dow`
- **20 L1**: `(zone × slot_hour)` rolling history — last 7/14 calendar days + last 4/8 same-DOW; mean/std/median/p25/p75
- **20 L2**: `(zone)` total daily orders — same windows/stats

**LGB params**: `regression_l1`, `num_leaves=63`, `lr=0.05`, `feature_fraction/bagging=0.8`, `seed=42`

**Test MAE: 4.6904** (row-level). 13 iterations tried; all post-Iter6 variants were worse.

---

## 4. Segment Extraction

To redistribute zone-level forecasts spatially, we need sub-zone polygons that capture where customers actually live.

### 4a. Admin-boundary segments (nb20) — baseline, too coarse

Priority composite: Munich official Bezirksteile → OSM `admin_level` 10/9/8.

| Source | Count | Median area |
|---|---|---|
| Munich Bezirksteile | 110 | 1.83 km² |
| OSM admin_level 10 (Ortsteil) | 101 | 0.17 km² |
| OSM admin_level 8 (Gemeinde) | 195 | **12.90 km²** |
| **Total** | **407** | 3.83 km² |

Outer-zone Gemeinde polygons are 10–75 km² — too coarse for ghost order placement.

### 4b. Residential segments (nb21) — operational layer

Source: OSM `landuse=residential` + `retail` + `commercial`, queried per routing zone via Overpass API, clipped and deduplicated. 65 admin-fallback polygons added for sparse zones (Starnberg, Dachau).

| Landuse | Count | Median area |
|---|---|---|
| residential | 4,510 | 0.012 km² |
| commercial | 1,089 | 0.013 km² |
| retail | 338 | 0.011 km² |
| admin_fallback | 65 | 17.09 km² |
| **Total** | **6,002** | — |

**311× finer** than nb20 (median 0.012 km² vs 3.83 km²). Saved to `segments/residential_segments.gpkg`.

**Zone coverage** (fraction of zone area covered by OSM polygons):

| Zone | Coverage | Segments |
|---|---|---|
| Muc_in_30 | 45.0% | 1,806 |
| Muc_out_s45 | 23.5% | 266 |
| Muc_out_15 | 15.4% | 382 |
| Muc_out_45 | 12.7% | 768 |

Low outer-zone coverage reflects rural/forest land, not missing OSM data.

### 4c. Order → segment mapping (nb22)

Each order's delivery lat/lng is spatially joined to the nearest residential segment. **97.6% mapping rate** overall (same-day: identical). The 2.4% unmapped are mostly boundary artifacts (P50 distance to nearest segment: 21 m) — a 100 m snap would raise this to 99.6%.

---

## 5. Phase 2 — Spatial Redistribution

The redistribution model predicts `remaining = final_count − committed_so_far` at segment/group level, for each `(segment, slot_hour, forecast_hour)`.

### Segment lifecycle classification (nb26)

Segments are classified on their training-period history (train end: 2026-02-02):

| Class | Segments | Test-period orders | % orders |
|---|---|---|---|
| reliable (≥14 active days, dormancy ≤28d) | 1,471 | 59,358 | **96.6%** |
| thin_prior | 524 | 1,737 | 2.8% |
| dormant | 131 | 233 | 0.4% |
| cold_start | 69 | 98 | 0.2% |

Within reliable segments, **demand tiers** by avg orders/day during training:

| Tier | Threshold | Segments | % test orders |
|---|---|---|---|
| A | ≥ 10/day | 39 | 29.4% |
| B | 2–10/day | 199 | 38.3% |
| C | 0.5–2/day | 557 | 23.4% |
| D | < 0.5/day | 689 | 8.9% |

### Grouping strategy

Individual LGB models for Tier B/C fail — too sparse (400 training targets for 35 features). Geographically adjacent segments share demand dynamics, so we pool them.

**Grouping algorithm**: UTM projection → 100 m buffer adjacency → greedy seed-grow (highest-aod seed → expand to unassigned neighbours in same zone until combined aod threshold met or size/area cap hit).

Three grouping passes, each building on the previous:

| Layer | Notebook | Threshold | Max size | Segments grouped | Coverage |
|---|---|---|---|---|---|
| Tier A individual | nb27 | n/a (aod ≥ 10) | 1 | 39 segs | 32.3% |
| Primary groups | nb29 | aod ≥ 10 | 5, area ≤ 3 km² | 85 segs → 35 groups | +19.8% |
| Extended groups | nb31 | aod ≥ 5 | 12, no area cap | 424 segs → 109 groups | +28.6% |
| Catch-all | nb31 | n/a | 1 per zone | 601 remaining segs → 4 groups | +17.0% |
| **Total** | | | | **1,149 segs** | **97.8%** |

Only 2.2% of orders are unmapped (no residential segment matched at all).

### Models

Each entity (individual segment or group) is modelled with its own LightGBM trained on 35 features:
- 5 base: `slot_hour`, `horizon`, `fh`, `dow`, `committed_so_far`
- 2 intraday cross-slot: cumulative committed in adjacent slots
- 4 D−1/D−2 lags + 4 WTD slot-group totals (Mon–D−1 cumulative by 4h group)
- 20 zone L2 history features (from Iter6)

**Test MAE by layer** (Feb 17 → Mar 17, off days/slots excluded):

| Layer | Entities | MAE | MAE(fc>0) | Bias |
|---|---|---|---|---|
| nb27 Tier A | 39 | 0.573 | 0.767 | −0.255 |
| nb29 primary groups | 35 | 0.470 | 0.673 | −0.244 |
| nb31 extended groups | 109 | **0.405** | 1.123 | −0.361 |
| nb31 catch-all | 4 | 1.782 | 2.139 | −0.400 |

Extended groups outperform Tier A individual segments — more pooling = smoother demand signal. The catch-all Muc_in_30 group (446 segments) has MAE 3.6 as expected for a near-zone-level model.

---

## 6. Error Analysis (nb32)

187 entities across all 4 layers. MAE tier distribution:

| Tier | Threshold | Entities |
|---|---|---|
| Excellent | < 0.4 | 64 |
| Good | 0.4–0.6 | 105 |
| OK | 0.6–1.0 | 14 |
| Poor | 1.0–2.0 | 3 |
| Bad | > 2.0 | 1 |

**Worst entities**: all Tier A individual segments in Muc_in_30 (MAE 0.65–0.90). **Best entities**: all nb31_ext groups (MAE 0.30–0.34).

Outputs: fh×sh MAE matrices per zone, interactive segment-level explorer, MAE tier map (segments colored green→red by performance), seg tier × model type heatmap.
