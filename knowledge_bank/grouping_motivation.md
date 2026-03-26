# Motivation: Geographic Segment Grouping

**Date written**: 2026-03-23
**Author**: Phase 2 spatial redistribution analysis

---

## 1. Why individual segment models fail for Tier B/C

After nb26 lifecycle analysis:

| Tier | Segments | Avg orders/day | Training days (median) |
|---|---|---|---|
| A (reliable, aod ≥ 10) | 39 | ~15 | 97–100 |
| B (reliable, aod 3–10) | 197 | ~4.4 | 97–100 |
| C (reliable, aod < 3) | 545 | ~0.98 | varies |
| D (thin_prior) | 524 | low | ~24 |

Tier B and C have real, consistent demand — they are **geographically active micro-segments**. However, training a LightGBM model on a segment with avg 4 orders/day gives only ~400 training targets over 100 days. With 35 features and time-series patterns (DOW effects, slot interactions, WTD signals), this is insufficient signal for a reliable model.

Individual LGB models on sub-Tier-A segments overfit noise, produce high-variance predictions, and cannot learn reliable intraday temporal patterns from sparse targets.

---

## 2. Why zone-level proportional (v1) is too coarse

nb24/nb25 v1 approach: allocate zone-level forecast to segments proportionally to each segment's historical share of zone orders.

**Problem**: this approach treats the segment purely as a fixed fraction of the zone. It:
- Loses **spatial heterogeneity** — segments in different parts of a zone have distinct DOW patterns, slot preferences, and temporal trends that a zone-level model cannot capture
- Produces flat allocation regardless of real intra-zone variation
- Spearman rho on Tier A only: 0.325 → shows weak correlation to actual spatial distribution

The v1 approach conflates all intra-zone variation into a single proportional constant. Real demand has locality structure: residential areas in the south of a zone have different temporal profiles than mixed-use areas in the north.

---

## 3. Why geographic grouping is the right middle ground

**Core insight**: geographically adjacent segments share demand dynamics. Customers in neighbouring residential zones share commuting patterns, delivery windows, and demographics. Pooling spatially adjacent segments:

1. **Increases training density** — a group of 2–5 adjacent segments with combined aod ≥ 10 now has the same data density as a Tier A segment
2. **Preserves spatial locality** — groups never span zone boundaries; they stay within a ~1–2 km radius
3. **Enables direct LGB model reuse** — the same 35-feature model framework (horizon, fh, slot_hour, DOW, intraday cross-slot, D-1/D-2 lags, WTD totals, zone L2 history) applies to the group as a pseudo-segment
4. **Reduces cold-start risk** — groups meet reliability criteria (MIN_ACTIVE_DAYS ≥ 14, DORMANCY_GAP ≤ 28)

This is the middle ground: **more granular than zone-level** (preserves spatial sub-structure) and **more data-dense than individual Tier B/C** (pooled demand reaches model-trainable levels).

---

## 4. Grouping criteria

**Candidate pool**: Tier B/C reliable segments with avg_orders_day ≥ 1.5, in the 4 target zones (Muc_in_30, Muc_out_15, Muc_out_45, Muc_out_s45). Total: **242 candidates**.

**Spatial adjacency**: computed via UTM projection (EPSG:32632) + 100m buffer `sjoin(intersects)`. Two segments are "neighbours" if their 100m buffers overlap.

**Greedy seed-grow algorithm**:
1. Sort candidates by avg_orders_day descending (highest-density seeds first)
2. For each unassigned seed, expand a frontier by greedily adding the highest-aod unassigned neighbour in the same zone
3. Stop when: combined aod ≥ 10, OR group size = 5, OR area > 3 km², OR no more neighbours
4. Only form a group if the combined aod threshold is met

**Constraints**:
- `MAX_GROUP_SIZE = 5` — keeps spatial coherence
- `MAX_GROUP_AREA_KM2 = 3.0` — prevents geographically sprawling groups
- Zone boundary respected — never merge across zones
- Reliability criteria from nb26 still apply

---

## 5. Results and coverage impact

| Metric | Value |
|---|---|
| Candidate segments | 242 |
| Groups formed | 35 |
| Segments grouped | 85 (35% of candidates) |
| Ungrouped (v1 fallback) | 157 |

**Coverage progression**:

| Model | Entities | Test-period order coverage |
|---|---|---|
| nb27 (Tier A individual) | 39 | 32.3% |
| nb29 (Groups individual) | 35 | 19.8% |
| **Combined** | **74** | **52.1%** |

---

## 6. Model performance

Evaluated on test period (Feb 17 – Mar 17, 2026), off days/slots filtered:

| Model | Entities | MAE | MAE (fc>0) | Bias |
|---|---|---|---|---|
| nb27 — Tier A separate | 39 | 0.5730 | 0.7669 | −0.255 |
| nb29 — Groups separate | 35 | 0.4699 | 0.6733 | −0.244 |
| **nb30 — Joint single model** | **74** | **0.5105** | **0.6929** | **−0.215** |

**Key finding**: Groups systematically **outperform** individual Tier A segments (0.4553 vs 0.5598 MAE in nb30). This is because groups have higher combined avg_orders_day (~12 vs ~10), meaning richer and smoother demand signal. The group-level demand curve is less noisy than any single member.

The joint single-model approach (nb30, one LGB with `entity_name` as a categorical feature) achieves **near-parity with separate per-entity models** while requiring only 1 model, eliminating 73 separate training pipelines.

---

## 7. Iter6 comparison

Iter6 (zone-level LGB, MAE=4.69 at zone level) is evaluated against nb30 zone-aggregate predictions on the entity subset of orders:

| Model | Zone-agg MAE (vs entity subset) | Entity coverage |
|---|---|---|
| Iter6 (full zone) | 6.49 | — |
| Iter6 (scaled to entity subset) | 4.16 | 42.6% |
| nb30 zone-aggregate | 7.06 | 42.6% |

**Interpretation**: The zone-aggregate comparison shows that nb30 entity-sum predictions have higher MAE vs the entity subset (7.06) than Iter6 scaled predictions (4.16). This is expected and not a contradiction:
- Iter6 is trained at zone level on ALL zone orders — its predictions are calibrated to the full zone total
- nb30 is trained at entity level — it optimises entity-level MAE, not zone-aggregate totals
- The 42.6% coverage means 57.4% of zone orders (Tier C/D segments, cold-start) remain allocated via v1 (proportional share)

The correct interpretation is that **nb30 improves spatial resolution** (predicts at segment/group level with good entity-level accuracy) at the cost of zone-aggregate calibration. Full zone-level calibration can be restored by applying a post-hoc zone-level scaling factor.

---

## 8. Next steps (after Phase 2 completion)

1. **Post-hoc calibration**: apply zone×date×slot scaling factor to align nb30 entity-sum with Iter6 zone totals
2. **Tier C/D coverage**: extend grouping to lower-density segments (aod < 1.5) or use hierarchical shrinkage priors
3. **Temporal drift correction**: worst performing days are late March (demand growth) — suggest adding a rolling trend feature or using a recency-weighted training window
