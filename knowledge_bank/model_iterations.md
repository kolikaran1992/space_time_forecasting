# Model Iterations — Space-Time Demand Forecasting

## Performance Summary

| Iteration | Notebook | Description | MAE | Delta vs Iter2 |
|---|---|---|---|---|
| Ratio | 03 | Committed / committed_fraction ratio | 20.80 | — |
| Iter2 | 06/07 | Per-cell Linear Regression (1,231 models) | 5.0783 | baseline |
| Iter3 | — | Velocity features on LM | ~5.0 | minor |
| Iter4 | 10 | Joint LightGBM (base only) | 5.0908 | +0.0125 |
| Iter5 | 11 | Iter4 + L1 history | 4.7164 | -0.3619 |
| **Iter6** | **11** | **Iter4 + L1 + L2 history** | **4.6904** | **-0.3879** |
| Iter7 | 11 | Iter4 + L1 + L2 + L3 history | 4.7169 | -0.3614 |
| Iter8 | 12 | Iter6 + committed deviation ratio | 4.7458 | -0.3325 |
| Iter9 | 14 | Iter6 + cross-slot aggregates (mixed open+closed) | 4.7936 | -0.2847 |
| Iter10 | 15 | Iter6 + cross-slot split (open vs closed separately) | 4.7713 | -0.3070 |

| Iter11A | 16 | MLP 256→128, remaining targets (wide), +zone/dow embs | 6.8598 | +1.7815 |
| Iter11B | 16 | MLP 256→128, remaining targets (wide), fh-emb only | 6.7210 | +1.6427 |
| Iter12A | 17 | Iter6 + intraday traj (summary + 3 raw lags) | 4.7974 | +0.1071 |
| Iter12B | 17 | Iter6 + intraday traj (summary + 5 raw lags) | 4.7095 | +0.0192 |
| Iter12C | 17 | Iter6 + intraday traj (summary + 8 raw lags) | 4.7223 | +0.0320 |
| Iter13  | 18 | Iter6 + trend_day + traj_dev_ratio + committed_pace | 4.9232 | +0.2328 |

**Current best: Iter6 (MAE 4.6904)**

---

## Feature Engineering History

### Base Features (Iter4)
- `committed_so_far` — orders already placed for this slot at this forecast hour
- `horizon` — numeric (slot_hour - forecast_hour), distance to slot
- `zone_id` — categorical integer mapping of zone name
- `slot_hour` — categorical (delivery slot hour)
- `forecast_hour` — categorical (hour at which forecast is made)
- `dow` — categorical day-of-week

### L1 History Features (Iter5 +)
Group: `(zone, slot_hour)` → stats of `final_count` over last N calendar/DOW days

Windows: `cal7`, `cal14`, `dow4`, `dow8`
Stats per window: `mean`, `std`, `median`, `p25`, `p75` → 20 features

Naming: `l1_cal7_mean`, `l1_cal7_std`, ..., `l1_dow8_p75`

**Why L1 helps**: captures per-slot historical demand for this zone. Most important family (58-60% gain importance). Acts as a self-correcting intercept for growing demand trend — avoids the static intercept problem of Iter2.

### L2 History Features (Iter6 +)
Group: `(zone)` → stats of total daily orders over last N calendar/DOW days

Naming: `l2_cal7_mean`, ..., `l2_dow8_p75` → 20 features

**Why L2 helps**: day-level demand signal. Captures full-day demand growth independent of slot. 18% gain importance in Iter6. Together with L1, reduces temporal bias from -3.76 (Iter2) to -2.43 (Iter6) in week 12.

### L3 History Features (Iter7, did not improve)
Group: `(zone, slot_hour, forecast_hour)` → stats of `committed_so_far` over last N days

Naming: `l3_cal7_mean`, ..., `l3_dow8_p75` → 20 features

**Why L3 hurt**: too granular. Each (zone, slot, fh) triplet has very few data points per lookback window. The model can derive equivalent information from L1+L2. Dropped from Iter6 (the current best).

### Deviation Features (Iter8, did not improve)
- `l3_ratio_{window}` = `committed_so_far / l3_{window}_mean` (clipped [0,10], NaN when mean=0)
- `l3_diff_{window}` = `committed_so_far - l3_{window}_mean`

Windows: `cal7`, `cal14`, `dow4`, `dow8` → 8 features

**Why it hurt**: NaN rate 24-33% (at fh=0, committed=0 → mean=0 → ratio is NaN). Model already learns the implicit ratio from seeing both `committed_so_far` and `l3_mean` as raw features. Explicit ratio adds noise at long horizons.

### Cross-Slot Features — Mixed (Iter9) and Split (Iter10, did not improve overall)
For each row `(D, Z, S, H)`, aggregate `current_value` across ALL slots at the same `(D, Z, H)`:
- **Open slot** `(slot_hour > H)`: `current_value = committed_so_far`
- **Closed slot** `(slot_hour <= H)`: `current_value = final_count` (ground truth)

Features: `xslot_mean`, `xslot_std`, `xslot_min`, `xslot_max` → 4 features

**Sanity check (confirmed correct)**:
- At fh=10, Muc_in_30: normal Wed xslot_mean=7.3, high-demand Sat xslot_mean=66.8 (9× difference at fh=6)
- Closed slots correctly contribute final_count; open slots contribute committed_so_far
- NaN rate: 0% (mean/min/max), 0.2% (std, when zone has exactly 1 slot)
- High-demand Saturdays correctly show elevated xslot_mean vs normal Saturdays

**Iter9 (mixed)**: xslot importance 1.4%. Big regressions in Muc_in_30 (slot 12 fh=8: +13.6) because mixed mean blends noisy early-fh open-slot signal with ground-truth closed-slot signal. 112 regression cells, 87 improvement cells.

**Iter10 (split)**: Separated into `xslot_open_*` (1.8%) and `xslot_closed_*` (0.4%). Improvement over Iter9: 87 regression cells (vs 112), but still overall worse than Iter6.

Key finding: `xslot_closed` has 69.6% NaN rate in training (early fh rows have no closed slots since min slot_hour=5). The NaN pattern is fully captured by `forecast_hour`/`horizon` already. Closed-slot ground truth adds almost nothing beyond what L1/L2 history already provides (they encode the same demand level information, historically).

**Per-zone result for Iter10**:
- Muc_in_30: +0.468 (regressed, less than Iter9's +0.748)
- Outer zones: mostly improved (-0.077 Muc_out_s45, -0.057 muc_60_out_starnberg)

**Saturday slot 11 (Iter10)**: best yet — fh=0: -9.21, fh=1: -7.45, fh=7: -3.96, fh=8: -3.74
The open-slot cross signal at fh=0-8 correctly distinguishes high-demand Saturdays.

**No data leakage** (verified in notebook 15): at fh=16, slot 16 is "closed" and uses final_count=222. This is not future data — all slot-16 orders committed by 13:00 (3h minimum lead time). The data has zero rows with forecast_hour >= slot_hour by construction.

---

## Data Pipeline

### Rolling Lookback Stats Function
```python
def rolling_lookback_stats(src_df, group_cols, value_col, date_col, dow_col,
                            n_cal_list, n_dow_list, prefix):
```
- For each group, iterates days and looks strictly back (`delivery_date < D`)
- Calendar lookback: last `n` calendar days
- DOW lookback: last `n` occurrences of same day-of-week

Timing on full dataset: L1 ~2s, L2 ~0.2s, L3 ~26s

### Cross-Slot Feature Construction
```python
# Cross-join (D,Z,H) × all slots for (D,Z), then:
# - Open: committed_so_far from data rows
# - Closed: final_count from slot-level dedup
# Aggregate per (D,Z,H) → xslot_mean/std/min/max
```

---

## Known Remaining Issues

### 1. Saturday Slot 11 Distribution Shift (partially resolved)
- Training mean: 34 orders. Test Saturdays: 106–142 orders (3× jump starting Feb 28)
- L1 history partially fixes: takes recent Saturdays into account
- Iter6 MAE for slot 11 Saturday: 42.98 (vs Iter2: 67.98)
- Iter9 MAE for slot 11 Saturday: 36.5 (vs Iter6: 42.98) — cross-slot helps here
- Remaining challenge: first high-demand Saturday (Feb 28) has low L1 signals since prior Saturdays were low demand

### 2. Temporal Drift (partially resolved)
- Demand growing ~1%/week. Static Iter2 intercepts drift from +1.19 to -3.76 over test weeks
- L1/L2 history reduces to -2.43 in week 12 (Iter6)
- Cross-slot features (Iter9) don't further improve: week 12 bias = -2.40 (similar)
- Full resolution requires rolling retraining or online learning

### 3. Regression Cells in Muc_in_30 (slots 13–21, fh 9–15)
- 113 cells where Iter6 regresses vs Iter2 by >0.5 MAE
- Concentrated in Muc_in_30, slots 13–21, fh 9–15
- Hypothesis: joint model underfits these specific cell patterns vs per-cell Iter2
- Cross-slot features (Iter9) don't fix these; instead add 112 new regression cells

### 5. Iter11 MLP Wide-Format Architecture — Gap vs Iter6

**Architecture:** one row per (D, Z, H), predict vector of `remaining_slot_S = final_count(S) - committed_so_far(S, H-1)` for all 18 slots simultaneously.
**Wide-format MAE (direct, test set):** Iter11A=5.66, Iter11B=5.50.
**Long-format MAE (after melt to (D,Z,S,H)):** Iter11A=6.86, Iter11B=6.72 — 1.5× worse than Iter6 (4.69).

**Root cause of gap:** wide format conflates different prediction difficulties in one row. For a given (D,Z,H), remaining is trivially 0 for past/closed slots and large for far-future slots. In Iter6 each row has its own `horizon` and `committed_so_far` as primary conditioning — the problem is well-posed per slot. In Iter11 the model must simultaneously regress 18 different scale targets from a shared representation.

**Embedding ablation (corrected):** zone+dow embs HURT by +0.14 MAE (Iter11B=6.72 is better than Iter11A=6.86). L1/L2 history already captures zone+dow patterns, so explicit embeddings add noise rather than signal.

**Temporal bias:** Iter11 OVERpredicts early (W8=+4.85, W9=+2.30) and trends toward 0 by W12. Opposite of Iter6's gradual negative drift. The MLP is regressing toward the training mean without fully adapting to demand growth trend.

**Saturday slot 11 (corrected):** Iter11A=43.19 (similar to Iter6=42.98), Iter11B=40.42 (slightly better). The advantage seen with delta targets (32.93) was an artifact of the oracle-cumsum rollup evaluation, not real.

**Key lesson:** wide-format multi-output MLP with remaining_orders target is the right formulation (no error accumulation), but 1.5× worse than Iter6. Possible improvements:
- Per-slot normalization before target (predict remaining / l1_cal7_mean → scale back)
- More capacity or slot-specific output heads
- Transformer / attention over the slot dimension to learn slot–slot dependencies
- Larger training set / more regularization (MLP early-stopped at only 55–87 epochs)

### 6. Intraday Trajectory Features — Help on Surges, Hurt Overall (Iter12)

**Features:** `traj_mean_all`, `traj_std_all` (expanding mean/std over all previous fh on same day) + `cs_lag{k}` for k=1..n (same-day committed_so_far at H-k).

**Overall MAE:** all three models worse than Iter6 (Iter12B closest: +0.019).
**Feature importance:** traj summary 1.6–1.7%, raw lags 1.3–1.5% — very low. L1 remains dominant at 58–59%.

**Key finding — Saturday slot 11 MAE:**
- Iter6: 42.98 → Iter12A: 36.99 (-14% improvement)
- The trajectory features detect the demand surge early (actual committed count is running far above historical baseline). By fh=1–2, the trajectory already shows elevated counts, so prediction improves by 7–8 orders vs Iter6.

**Why overall MAE hurts:** high NaN rates for deep lags (cs_lag8: 60% NaN in train). On normal days, L1/L2 history is already well-calibrated — adding noisy same-day lags adds variance. The signal is only valuable on anomalous days (surges/drops). Average-day majority drowns out the surge-day benefit.

**Potential fix:** condition trajectory features on a "deviation flag" (e.g. today's committed / l1_cal7_mean > threshold), or combine with cs_ratio features so trajectory signal only activates when today is meaningfully different from history.

### 4. Cross-Slot Feature Needs Conditioning
- xslot features hurt at early fh (all slots open, signal noisy) but help at late fh (closed slots give ground truth)
- Potential fix: add `horizon / slot_hour` ratio feature so model knows "how late in the day" it is when interpreting xslot features
- Or: compute xslot_mean separately for open vs closed slots (open_mean, closed_mean)

---

## LightGBM Configuration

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
# num_boost_round=1000, early_stopping=50 on last-2-weeks validation
```

Categorical features: `zone_id`, `slot_hour`, `forecast_hour`, `dow` — all cast to `pd.Categorical` before passing to LightGBM.

---

## Eval Parquet Column Convention

**Existing parquets** (`gbm_iter6_eval.parquet`, `lm_eval.parquet`, etc.) use:
- `mae_fin` — mean absolute error of final count prediction
- `err_fin` — signed error (pred_final - final_count)
- `pred_remaining` — predicted remaining orders
- `pred_final` — predicted final count (committed_so_far + pred_remaining)

**Not** `ae`, `pred`, `signed_error` — these are naming conventions I used in notebooks 14+.

To compare against existing evals: use `iter6['mae_fin']` and `iter6['err_fin']`.

---

## Feature Importance (Iter6 — current best)

| Family | % Gain |
|---|---|
| L1 (zone, slot) history | 58.9% |
| Base (committed, horizon, categoricals) | 23.0% |
| L2 (zone daily) history | 18.1% |

Top individual features: `l1_cal7_mean` (12.35%), `horizon` (10.92%), `l1_cal14_mean` (10.31%)
