# Demand Forecasting Model — Findings & Status

**Status**: Phase 1 complete. Model frozen at **Iter6 (MAE 4.6904)**. Next phase: spatial redistribution (H3-level forecasting).

---

## 1. Problem Statement

At each forecast hour H during a delivery day, produce a forecast of how many same-day orders will be delivered in each remaining slot S, for each zone Z. Forecasts update hourly and improve as H → S.

**Why this matters**: the routing engine needs lead time to pre-compute feasible insertions for ghost orders before same-day orders arrive. Every hour of extra lead time = fewer live VRP insertions = fewer time window breaches.

**Forecast unit**: `(delivery_date, zone, slot_hour, forecast_hour)` → `final_count` (total orders delivered in that slot for that zone on that day).

**Input at inference time**: `committed_so_far(S, Z, H)` — orders already placed for slot S in zone Z by forecast hour H.

---

## 2. Data Characteristics

### Dataset
- 304,463 same-day orders (order placed and delivered same day), out of 585k total
- Date range: 2025-10-18 → 2026-03-17 (124 active delivery days)
- 8 forecast zones (see section 3)

### Order placement timing
| Metric | Value |
|---|---|
| 50% of orders placed by | 10:00 |
| 73% of orders placed by | 12:00 |
| 90.8% have lead time > 4h | (system min: 3h) |
| Orders placed after 19:00 | < 0.1% |

A forecast at 10am covers most same-day demand with 5–8h lead time for the 15–20h peak window.

### Delivery slot concentration
74.3% of same-day demand falls in slots 15–20. Slot 18 is the day peak (12.6% of total).

### Demand trend
- Growing at ~+142 orders/week (~1%/week, p=0.02, R²=0.27)
- A model trained Oct–Dec 2025 systematically underestimates Feb–Mar 2026 demand
- Full resolution requires rolling retraining (16-week window recommended)

### Day-of-week seasonality
| DOW | Relative demand | CV% |
|---|---|---|
| Saturday | 121 | 8.5% |
| Monday | 100 | 13.0% |
| Friday | 104 | 12.2% |
| Thursday | 83 | 5.9% (most stable) |
| Tuesday | 83 | 15.2% |
| Wednesday | 78 | 20.5% (hardest to predict) |
| Sunday | 0 | — (Muc_in_30 closed, hard-code) |

DOW profile is consistent across the 6 core Layer 2 zones. `Muenchen_Region_Augsburg` and `muc_60_out_starnberg` break the pattern (their Saturday is weak — likely scheduled B2B runs, not consumer demand).

---

## 3. Zones

### Forecast targets: 8 zones

| Zone | Same-day orders | % total | Notes |
|---|---|---|---|
| Muc_in_30 | 224,026 | **73.6%** | Dominates overall MAE. Config cap breached regularly (329 observed vs 150 cap). Sunday = 0. |
| Muc_out_s45 | 26,583 | 8.7% | |
| Muc_out_45 | 17,572 | 5.8% | |
| Muc_out_w45 | 15,618 | 5.1% | |
| Muc_out_15 | 10,443 | 3.4% | |
| Muc_out_dachau | 4,013 | 1.3% | 91% geometrically inside Muc_out_w45 but orders assignment is clean — use zone label from orders |
| Muenchen_Region_Augsburg | 3,857 | 1.3% | Two runs/day (8–11, 16–19). Anomalous DOW: Saturday is weakest day. |
| muc_60_out_starnberg | 2,351 | 0.8% | Two runs/day (9–11, 15–17). Tuesday is peak (anomalous). |

**Excluded**: Innen_45 (decommissioned, 0 orders), MUC_amazon / MUC_wolt (carrier eligibility zones, never in orders), Muc_60_out_schwindegg (18 orders over 5 months), Muc_out_60_grafing (15 orders).

### Operational notes
- `last_open_hour` from config is **stale** for Muc_out_w45 and Muc_out_s45 (orders extend 2–3h past config close on Tuesdays). Use observed last order hour from data.
- Layer 3 zone slot caps are placeholder values — ignore them.

---

## 4. Model Iterations

### Performance summary

| Model | MAE | vs Iter2 | Notes |
|---|---|---|---|
| Ratio | 20.80 | — | `committed_so_far / committed_fraction(H, DOW)` |
| Iter2 | 5.0783 | baseline | Per-cell OLS (1,231 models), DOW dummies |
| Iter3 | ~5.0 | −0.08 | Velocity features on LM |
| Iter4 | 5.0908 | +0.0125 | Joint LightGBM, base features only |
| Iter5 | 4.7164 | −0.3619 | Iter4 + L1 history |
| **Iter6** | **4.6904** | **−0.3879** | **Iter5 + L2 history — FROZEN BEST** |
| Iter7 | 4.7169 | −0.3614 | Iter6 + L3 history (hurt — too granular) |
| Iter8 | 4.7458 | −0.3325 | Iter6 + committed deviation ratio (hurt) |
| Iter9 | 4.7936 | −0.2847 | Iter6 + cross-slot aggregates mixed (hurt Muc_in_30) |
| Iter10 | 4.7713 | −0.3070 | Iter6 + cross-slot split open/closed (still worse) |
| Iter11B | 6.7210 | +1.64 | MLP wide remaining-orders (1.5× worse than Iter6) |
| Iter12B | 4.7095 | +0.019 | Iter6 + intraday traj n=5 lags (marginal hurt) |
| Iter13 | 4.9232 | +0.233 | Iter6 + trend_day + traj_dev_ratio + committed_pace (worse) |

---

## 5. Frozen Model: Iter6

### Architecture
Joint LightGBM (single model, all zones+slots together), trained on `(delivery_date, zone, slot_hour, forecast_hour)` rows.

**Train**: up to 2026-02-02 (all available days before 2-week val split).
**Val**: 2026-02-03 → 2026-02-16 (early stopping, patience=50).
**Test**: 2026-02-17 → 2026-03-17 (4 weeks).

### LightGBM hyperparameters
```python
LGB_PARAMS = {
    "objective": "regression_l1",  # MAE-optimal
    "metric": "mae",
    "num_leaves": 63,
    "learning_rate": 0.05,
    "min_data_in_leaf": 20,
    "feature_fraction": 0.8,
    "bagging_fraction": 0.8,
    "bagging_freq": 5,
    "verbose": -1,
    "n_jobs": -1,
    "seed": 42,
}
# num_boost_round=1000, early_stopping_rounds=50
```

Categorical features (`zone_id`, `slot_hour`, `forecast_hour`, `dow`) are cast to `pd.Categorical` before passing to LightGBM.

### Feature set (46 features)

| Family | Features | Count | Gain importance |
|---|---|---|---|
| L1 history | `l1_{window}_{stat}` | 20 | **58.9%** |
| Base | `committed_so_far`, `horizon`, `zone_id`, `slot_hour`, `forecast_hour`, `dow` | 6 | 23.0% |
| L2 history | `l2_{window}_{stat}` | 20 | 18.1% |

**L1 history** — group: `(zone, slot_hour)`, value: `final_count`, windows: `cal7`, `cal14`, `dow4`, `dow8`, stats: `mean`, `std`, `median`, `p25`, `p75` → 20 features. Top individual features: `l1_cal7_mean` (12.35%), `l1_cal14_mean` (10.31%).

**L2 history** — group: `(zone)`, value: total daily orders, same windows/stats → 20 features.

**Base**: `horizon = slot_hour − forecast_hour` (10.92% importance), `committed_so_far`, and 4 categorical IDs.

### Rolling lookback function
```python
def rolling_lookback_stats(src_df, group_cols, value_col, date_col, dow_col,
                            n_cal_list, n_dow_list, prefix):
    # For each group, iterates days strictly back (delivery_date < D)
    # Calendar: last n calendar days
    # DOW: last n occurrences of same day-of-week
```
Timing on full dataset: L1 ~2s, L2 ~0.2s.

### Eval parquet columns
Output eval files (`gbm_iter6_eval.parquet`) use:
- `mae_fin` — mean absolute error of final count prediction
- `err_fin` — signed error (pred_final − final_count)
- `pred_remaining` — predicted remaining orders
- `pred_final` — predicted final count (committed_so_far + pred_remaining)

---

## 6. What Was Tried and Didn't Work

### L3 history (Iter7)
Group `(zone, slot_hour, forecast_hour)` → stats of `committed_so_far`. Too granular — very few data points per lookback window per triplet. Model already derives equivalent info from L1+L2. MAE +0.026.

### Committed deviation ratio (Iter8)
`committed_so_far / l3_window_mean`. 24–33% NaN rate at fh=0 (committed=0, mean=0 → undefined). Model already learns this implicitly from raw features. MAE +0.055.

### Cross-slot aggregates (Iter9/10)
For each `(D, Z, H)`, aggregate current_value across all slots: open slots → `committed_so_far`, closed slots → `final_count`. Tested mixed (Iter9) and split open/closed (Iter10). Both hurt: 69.6% NaN rate for `xslot_closed` in training; signal already captured by L1/L2 history; big regressions in Muc_in_30 slots 13–21 fh 9–15 (over 100 regression cells). **Key finding**: closed-slot ground truth adds almost nothing beyond what historical L1/L2 provides.

### MLP wide-format (Iter11)
One row per `(D, Z, H)`, predict vector of 18 slot remaining orders simultaneously. Correct target: `final_count(S) − committed_so_far(S, H−1)`. Result: 1.5× worse than Iter6 (6.72 vs 4.69). Root cause: wide format conflates different prediction difficulties in a single row — Iter6 conditions each prediction on its own `horizon` and `committed_so_far`. Zone+DOW embeddings HURT (+0.14 MAE) because L1/L2 history already encodes these patterns.

### Intraday trajectory features (Iter12)
Same-day committed_so_far at H−1, H−2, ..., H−n (raw lags) + expanding mean/std (`traj_mean_all`, `traj_std_all`). Best model: n=5 lags (Iter12B), MAE 4.7095 (+0.019 vs Iter6). Overall worse due to: high NaN rates for deep lags (cs_lag8: 60% NaN), noise on normal days where L1/L2 already well-calibrated. **BUT** helps significantly on surge Saturdays: slot 11 MAE 36.99 vs Iter6's 42.98 (−14%). Signal only valuable on anomalous days, drowned out on average days.

### Trend + ratio + pace features (Iter13)
- `trend_day` = `(delivery_date − MIN_DATE).days` → 5.045 MAE (+0.355). **Fundamental failure**: LightGBM trees don't extrapolate beyond training range; test dates exceed training range for this feature.
- `traj_dev_ratio` = `traj_mean_all / l1_cal7_mean` → 4.771 (+0.081) alone. Diluted: traj_mean averages over all fh 0..H−1 including near-zero early hours. Surge Saturday actually shows LOWER ratio than normal (counterintuitive).
- `committed_pace` = `committed_so_far / max(horizon, 1)` → 4.717 (+0.027). Marginal improvement alone, but in combination: 4.923 combined. Trend_day is the main culprit.

**Lesson**: within-distribution trend is better captured by `l1_dow4_mean / l1_dow8_mean` (ratio of recent same-DOW to older same-DOW) rather than a raw date integer.

---

## 7. Known Remaining Failure Modes

### 1. Saturday slot 11 distribution shift (partially resolved)
- Training mean: ~34 orders. Test Saturdays (Feb–Mar 2026): 106–142 orders (3–4× jump).
- Iter6 MAE for this cell: 42.98 (vs Iter2: 67.98 — already much better).
- This is a **within-day distribution shift** (more early-slot demand), not a total volume anomaly.
- First high-demand Saturday (Feb 28) hits before L1 lookback has high-demand Saturdays — model has no signal.
- Trajectory features (Iter12A) reduce this to 36.99 but hurt overall MAE.

### 2. Temporal drift
- Demand growing ~1%/week. Iter6 bias drifts from −0.34 (week 8) to −2.43 (week 12).
- L1/L2 history partially compensates (vs Iter2's −3.76 at week 12) but doesn't eliminate it.
- **Correct fix**: rolling retraining on a 16-week window. This is a pipeline change, not a model change.

### 3. Muc_in_30 regression cells (slots 13–21, fh 9–15)
- 113 cells where Iter6 is worse than Iter2 by >0.5 MAE. Concentrated in Muc_in_30.
- Joint model underfits specific cell patterns that per-cell Iter2 models fit exactly.
- Cross-slot features did not fix this and added new regressions.

---

## 8. What Would Actually Improve Iter6 (Future Work)

In priority order:

1. **Rolling retraining** — highest leverage, lowest complexity. Retrain Iter6 weekly on a rolling 16-week window. Eliminates temporal drift and naturally handles demand growth. Pipeline change only.

2. **Surge detection + conditional trajectory features** — `committed_so_far / l1_dow4_mean` ratio at fh ≥ 4 as a deviation flag. Only activate trajectory lags when this ratio exceeds 1.5×. Avoids polluting normal days with noisy lags.

3. **MVMH-TS architecture (future, requires more data)** — Temporal Fusion Transformer over (zone, slot_hour) variables with forecast_hours as the time axis. Would naturally capture cross-slot attention (what Iter9/10 failed at with static features). Requires 6+ months of data to outshine GBM at 17-step series length. Not recommended before rolling retraining is in place.

---

## 9. Evaluation Infrastructure

**Notebooks**:
| Notebook | Content |
|---|---|
| 06, 07 | Iter2 per-cell LM training and eval |
| 10 | Iter4 joint GBM baseline |
| 11 | Iter5, Iter6, Iter7 (L1/L2/L3 ablation) |
| 12 | Iter8 deviation ratio |
| 14 | Iter9 cross-slot mixed |
| 15 | Iter10 cross-slot split |
| 16 | Iter11 MLP wide-format |
| 17 | Iter12 intraday trajectory |
| 18 | Iter13 ablations (trend + ratio + pace) |
| 08 | Iter2 vs Iter6 comparison (reference structure) |
| 19 | Iter6 vs Iter13 comparison |

**Saved eval parquets** (all in `notebooks/`):
- `lm_eval.parquet` — Iter2
- `gbm_iter6_eval.parquet` — Iter6 (primary reference)
- `gbm_iter13_eval.parquet` — Iter13

**Column convention** (for `lm_eval` and `gbm_iter6_eval`): `mae_fin`, `err_fin`, `pred_remaining`, `pred_final`. Newer notebooks (14+) use `ae`, `pred`, `signed_error` — convert when comparing.

---

## 10. Next Phase: Spatial Redistribution (H3-Level)

The demand model produces forecasts at `(zone, slot_hour, forecast_hour)`. The routing engine needs forecasts at H3 cell level for ghost order placement.

**Approach (v1 — empirical share vectors)**:
1. For each `(zone, slot_hour, DOW)`, compute each H3 cell's historical fraction of zone orders.
2. Apply: `expected_count(h3, slot, H) = forecast_zone(zone, slot, H) × share(h3, slot, DOW)`
3. Output contract to routing team: `(h3_cell, slot_hour, expected_count, confidence_interval)`

**Key open questions for Phase 2**:
- Are H3 shares stable across days / weeks? (stability analysis needed before building)
- Do shares vary meaningfully by `forecast_hour` or only by `slot_hour × DOW`?
- How sparse are H3 cells? (resolution 11 = ~25 m² — many cells will have 0–1 orders/slot)
- Should shares be computed at resolution 10 for stability then disaggregated to res 11?
- Is there a within-day spatial shift? (e.g. early-slot orders cluster differently than late-slot)

**Learned redistribution (Phase 5, conditional)**:
Only if v1 empirical shares are measurably wrong in ways that cause routing failures. Candidate: Dirichlet regression or Logistic-Normal over the H3 share simplex — not MDN (wrong output space, mode collapse risk).
