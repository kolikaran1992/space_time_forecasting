# Model Iterations

A running log of modelling iterations for the space-time intra-day demand forecast. Each entry records the approach, evaluation results, identified gaps, and the rationale for the next iteration.

---

## Iteration 1 — Ratio Model (Phase 1)

**Date:** 2026-03-19
**Backtest notebook:** `notebooks/03_ratio_model_backtest.ipynb`
**Artefacts:** `processed/ratio_model_late_mae.parquet`, `processed/ratio_model_mae_3d.parquet`

### Approach

A closed-form, no-training-required ratio model using empirical cumulative placement fractions per zone:

```
forecast(Z, S, H) = committed_so_far(Z, S, H) / fraction_matrix(Z, S, H, DOW)
```

- `committed_so_far(Z, S, H)`: orders already placed for zone Z, slot S, as of forecast hour H
- `fraction_matrix(Z, S, H, DOW)`: mean fraction of final count that has been placed by hour H, estimated from training history, stratified by zone × slot × forecast_hour × day-of-week
- Denominator floored at `MIN_FRACTION = 0.05` to prevent blowup at very early forecast hours
- Separate fraction matrices per zone (not pooled)
- Train/test split: last 28 days = test; fraction matrix computed on train only

**Test set:** 28 days, across 8 operational zones, slots 6–21.

---

### Evaluation Setup

**Key constraint discovered:** minimum lead time = 3h. All orders for slot S must be placed ≥3h in advance, so by `forecast_hour = S - 2`, `committed_so_far == final_count` for every row. MAE at H=S-1 and H=S-2 is trivially **zero** — the model has perfect information. This means:

| Forecast horizon | Character |
|---|---|
| H = S-1, S-2 | Trivially correct (all orders committed) |
| H = S-3 | First non-trivial horizon — 1h of uncertainty |
| H = S-4 to S-6 | Core operational window (3–6h before slot) |
| H = S-7 and earlier | High uncertainty, low-volume combos |

All meaningful analysis focuses on **H = S-3 to H = S-6**.

---

### Where it performs well

**Low-volume outer zones** — Muc_out_dachau (MAE=2.05), Muenchen_Region_Augsburg (MAE=2.99), Muc_out_15 (MAE=3.51). These zones have regular, low-volume demand patterns with little day-of-week variation; the historical mean fraction is a good predictor.

**Thursday** — nearly unbiased across zones (Muc_in_30 bias at H=S-4: **+0.86**). Thursday demand lands consistently with historical patterns; the fraction matrix is calibrated for it.

**Wednesday** — also approximately unbiased (Muc_in_30 bias at H=S-4: **-10.67**), second-best DOW.

**H = S-3 (1h before slot closes)** — short-horizon predictions are accurate for most zones once most orders have already been placed. Only Muc_in_30 shows meaningful error here (MAE=15.30).

---

### Where it performs poorly

**Muc_in_30 overall** — by far the hardest zone, MAE=**39.87** (next worst: Muc_out_s45=6.78). High absolute order volumes amplify any fractional error. The ratio model's single mean_fraction per DOW is insufficient for the within-DOW variance in this zone.

**Friday** — consistent, systematic under-prediction. At 2–4h before slot (H=S-2 to S-4):
- MAE = **28.98**, bias = **-20.29** (most negative DOW)
- Muc_in_30 bias at H=S-4 on Fridays: **-42.39 orders**
- Compared to Thursday (+0.86) and Wednesday (-10.67), Friday is an outlier

**Monday and Tuesday** — moderate under-prediction:
- Muc_in_30 bias at H=S-4: Mon=-31.42, Tue=-29.81
- Substantially worse than Thu/Wed but much better than Fri

**Saturday** — under-prediction but lower volume, less operationally impactful (Muc_in_30 bias at H=S-4: -20.10)

---

### Patterns in mistakes

#### 1. Friday placement timing shift

The root cause of Friday under-prediction is well-understood: **on Fridays, orders arrive later in the day relative to the slot than on other days**.

At `H = S-4`:
- Historical mean_fraction (across all DOW): **0.70–0.85**
- Actual fraction on Fridays: **0.50–0.65**

The ratio model divides committed_so_far by a fraction that is too high (history says 70% of orders are in by now; on Fridays only 50% are). It therefore under-estimates remaining volume. This gap is 15–30 percentage points — large enough to cause 20–42 order errors on a 100–200 order slot.

**Why does the current model fail here?** The fraction matrix is stratified by DOW, but the Friday mean_fraction is pulled up by weeks where Friday behaves normally. The model cannot distinguish "early-Friday" from "late-Friday" weeks in real time.

#### 2. Systematic under-prediction overall

Global bias = **-4.88** (fraction-floored rows). The model under-predicts more than it over-predicts. This is partly a Friday artefact (Friday days dominate the tail), but Mon/Tue also contribute. The fraction matrix tends to over-estimate how many orders are placed by time H on days when orders arrive late.

#### 3. High within-DOW variance at peak hours

For Muc_in_30, slot 18 at H=S-4: p25=0.32, p75=0.80 — the same DOW×slot×hour combination has wildly different committed fractions across training days. A single mean_fraction is a weak summary statistic here. The variance is structural (not just noise) and suggests intra-week or seasonal effects that the ratio model ignores.

#### 4. No interaction between zones

The ratio model treats each zone independently. In reality, zones compete for the same couriers and share placement events — a surge in Muc_in_30 often co-occurs with volume spikes in adjacent zones. The model has no cross-zone signal.

---

### What an ML model would immediately improve

The clearest wins for Phase 4 (ML model):

| Gap | Signal available | Expected gain |
|---|---|---|
| Friday late-placement pattern | recent_fraction_velocity (how fast fractions are climbing this session) | High — feature directly captures placement rate |
| Mon/Tue under-prediction | DOW × hour interactions, rolling fraction slope | Medium |
| Muc_in_30 high variance | Zone-specific features, order source mix, courier availability | High for the dominant zone |
| Within-DOW variance | Calendar features (week-of-year, holiday proximity) | Medium |

The single strongest feature to add: **fraction_velocity** = `(committed_fraction_now − committed_fraction_1h_ago)` — how fast orders are arriving this session. A fast-climbing fraction on a Friday signals an early-landing week; a slow-climbing fraction signals a late-landing week. This alone would address the root cause of the largest bias.

---

### Summary metrics

| Zone | MAE (all H) | Bias |
|---|---|---|
| Muc_in_30 | 39.87 | negative |
| Muc_out_s45 | 6.78 | mixed |
| muc_60_out_starnberg | 5.64 | mixed |
| Muc_out_45 | 5.09 | mixed |
| Muc_out_w45 | 4.52 | mixed |
| Muc_out_15 | 3.51 | small |
| Muenchen_Region_Augsburg | 2.99 | small |
| Muc_out_dachau | 2.05 | small |
| **Overall** | **10.25** | **-4.88** |

| DOW (Muc_in_30, H=S-4) | Bias |
|---|---|
| Friday | -42.39 |
| Monday | -31.42 |
| Tuesday | -29.81 |
| Saturday | -20.10 |
| Wednesday | -10.67 |
| Thursday | +0.86 |

---

### Deep-dive findings (parallel agent analysis)

These findings emerged from row-level analysis of `ratio_model_eval.parquet` and were not visible in the aggregated metrics above.

#### Saturday slot 10 — catastrophic over-forecast

The worst individual errors in the test set are **not** under-predictions but over-predictions:

| Date | Zone | Slot | H | Committed | Forecast | Actual | Error |
|---|---|---|---|---|---|---|---|
| 2026-03-07 (Sat) | Muc_in_30 | 10 | 5 | 53 | 819 | 78 | **+741** |
| 2026-03-07 (Sat) | Muc_in_30 | 10 | 4 | 49 | 784 | 78 | +706 |
| 2026-02-28 (Sat) | Muc_in_30 | 10 | 5 | 27 | 417 | 27 | +390 |

Root cause: `fraction_thin=True` (n_obs=9) + mean_fraction≈0.06 for Saturday×slot10. The model divides ~50 committed orders by 0.06 and outputs 800. Saturday morning slot 10 has very few training examples and an atypically late placement curve — orders arrive much later in the day for this combination than the thin training history suggests.

#### fraction_floored is the #1 error driver

| Flag | Mean abs_error |
|---|---|
| fraction_floored=False | 12.98 |
| fraction_floored=True | **32.18** (2.5×) |

When `committed_so_far=0` and the denominator hits the MIN_FRACTION=0.05 floor, the model either outputs zero (when committed=0) or amplifies any tiny committed count by 20×. The floor is too coarse.

#### Saturday is the worst DOW overall (abs_error), not Friday

| DOW | Mean abs_error | Mean bias |
|---|---|---|
| Saturday | **27.4** | -15.1 |
| Friday | 24.0 | **-19.3** (worst bias) |
| Monday | 21.7 | -19.1 |
| Thursday | 16.3 | -11.3 |

Saturday ranks worst by abs_error due to the catastrophic slot-10 over-forecasts. Friday has the worst *signed* bias (systematic under-prediction). These require different fixes: Saturday needs thin-cell and zero-committed-fraction handling; Friday needs a placement-rate velocity feature.

#### Muc_in_30 slots 12–21 stuck at ~18-20 MAE even at h=3

At the last non-trivial horizon (H=S-3), peak and near-peak slots still have ~18-20 orders error. The reduction from h=5→h=3 is only 60-75%, not the 90%+ seen in outer zones. A meaningful fraction of orders for these slots arrives in the final 3-hour window — which the mean_fraction matrix does not model.

#### Midday slots hardest across all zones at h=4

Slot 13 is the hardest slot overall (cross-zone mean MAE=15.6 at h=4), not the evening peak. This is counterintuitive: evening slots have higher absolute volume but the fraction matrix fits them more reliably. Midday placement timing is more dispersed — customers who order for a noon slot may place at 7am or 11am, creating high within-DOW variance.

#### No weekly trend — errors are structural, not seasonal

Mean abs_error is flat across weeks 8–12 (range 20.1–21.7) and nearly identical in Feb vs March (20.2 vs 21.2). The errors are driven by structural properties of the ratio model, not by seasonality in the test period.

---

### Next steps

- **Short term:** Deploy ratio model as the production baseline (Phase 1). It is zero-training, interpretable, and good enough for Thu/Wed and outer zones.
- **Next iteration:** Per-cell linear regression (Iteration 2 below) — a natural progression that fixes the ratio model's structural gaps without jumping to a full ML pipeline.
- **Monitoring:** Track Friday Muc_in_30 bias in Grafana daily. If |bias| > 30 orders on ≥2 consecutive Fridays, trigger re-evaluation.

---

## Iteration 2 — Per-cell Linear Regression (Level 1)

**Date:** 2026-03-19
**Status:** Implemented
**Notebooks:** `notebooks/05_lm_data_prep.ipynb`, `notebooks/06_lm_model.ipynb`
**Artefacts:** `processed/lm_train.parquet`, `processed/lm_test.parquet`, `processed/lm_eval.parquet`, `processed/lm_mae_3d.parquet`, `processed/lm_coefficients.parquet`
**Motivation:** The ratio model has two structural flaws that a linear regression directly fixes: (1) no intercept — outputs zero when `committed_so_far=0`; (2) single mean_fraction per DOW — cannot distinguish early-landing from late-landing days within a DOW.

### Approach

Train one `LinearRegression` per `(zone, slot_hour, forecast_hour)`. Features: `committed_so_far` + 5 DOW dummies. Each model pools across all DOWs (~120 training rows per model vs ~20 per DOW-stratified cell in the ratio model).

**Scaling progression** — each level is motivated by empirical gaps in the previous:

| Level | Scope | Training rows | Hypothesis tested |
|---|---|---|---|
| 1 | Independent per `(zone, slot_hour, forecast_hour)` | ~120 | Does a linear fit per cell beat the ratio model? |
| 2 | Joint across `forecast_hour` for a given `(zone, slot_hour)` | ~2,400 | Does sharing a placement curve across horizons help? |
| 3 | Joint across `(slot_hour, forecast_hour)` for a given zone | ~38,000 | Do cross-slot correlations add signal? |

Starting at Level 1 keeps per-cell behaviour inspectable and each failure mode at level N empirically motivates level N+1 — rather than jumping to a joint model and losing interpretability.

---

### Target variable: `remaining_orders = final_count − committed_so_far`

Both `remaining_orders` and `final_count` will be trained and evaluated, but `remaining_orders` is the primary target. Reasoning:

#### 1. The intercept captures the right quantity

The ratio model's core flaw is no intercept — it is a regression through the origin:
```
final_count = (1 / mean_fraction) × committed_so_far
```

When predicting `final_count`, adding an intercept gives a global volume baseline — not very useful because volume varies widely across days.

When predicting `remaining_orders`, the intercept captures: **"at this time of day for this slot, with zero orders committed yet, how many orders do we still expect to arrive?"** This is exactly the prior the model needs when the day has just started. It is calibrated per `(zone, slot_hour, forecast_hour)` and directly replaces the role of the MIN_FRACTION floor — without blowing up.

#### 2. Lower variance at the horizons that matter

At the operational window (H = S-3 to S-6), `committed_so_far` has already explained part of the variance in `final_count`:

```
Var(remaining) ≈ Var(final_count) − variance explained by committed_so_far
```

The closer H is to S, the more `committed_so_far` has already captured, so `Var(remaining)` shrinks. The model has less noise to fit and produces more stable coefficients — precisely at the horizons where forecast quality matters most. For `final_count`, the full variance is always present.

#### 3. DOW dummies capture the right effect

The Friday problem is a **remaining orders problem**: on Fridays, fewer orders have arrived by H=S-4, so *more are still remaining* than the fraction matrix expects. A DOW dummy in a `remaining` model captures this directly — it is a shift in the expected number of late-arriving orders.

In a `final_count` model, the Friday dummy conflates two separate effects: the late-arrival timing effect and any Friday total-volume level effect. These are distinct phenomena; conflating them in one coefficient produces a noisier, harder-to-interpret estimate.

#### 4. Graceful degradation at far horizons

At H = S-10, `committed_so_far ≈ 0` for most rows. In a `remaining` model the prediction collapses to `α + β_DOW × DOW_dummy` — a DOW-conditional base rate. That is the right answer when we have no intra-day signal yet. The ratio model at this horizon divides near-zero by near-zero and becomes unstable. The `remaining` regression has no such pathology.

#### 5. Coefficient interpretation

For `remaining` as target, the `committed_so_far` coefficient β ≈ `(1/f − 1)` where f is the committed fraction at horizon H. This is always ≥ 0 and shrinks toward 0 as H approaches S (more committed → less remaining to predict, approaching zero at H=S-2). The coefficient is bounded, interpretable, and monotonically decreasing with horizon — a useful diagnostic for whether each cell's model is behaving sensibly.

#### Summary

| | `remaining` (primary) | `final_count` (secondary) |
|---|---|---|
| Intercept meaning | Expected orders still to arrive when nothing committed | Global volume baseline (less useful) |
| Variance at H=S-3 to S-6 | Lower — committed_so_far explains part of final already | Full — always high |
| DOW coefficient meaning | Clean: shift in late-arriving orders | Mixed: timing + volume level effect |
| At far horizons (committed≈0) | Degrades to DOW base rate gracefully | Same, but coefficient can be unstable |
| Inference | `forecast = committed_so_far + ŷ` | Direct |

The only cost of `remaining` is one addition at inference time. The analytical clarity is worth it.

---

### Results (Level 1 — committed_so_far + DOW dummies)

**Test set:** 28 days (2026-02-18 → 2026-03-17), 8 zones, same split as ratio model backtest.
**Models trained:** 1,231 cells (64 skipped: n_train < 5). No-model fallback used for 44 test rows (0.2%).

#### Summary metrics

| Metric | LM (remaining) | Ratio model | Change |
|---|---|---|---|
| Overall MAE | **5.08** | 20.80 | **−75%** |
| Overall bias | **−1.55** | −15.62 | **−90%** |

#### Per-zone MAE

| Zone | LM MAE | Ratio MAE | Delta |
|---|---|---|---|
| Muc_in_30 | 17.34 | 85.22 | −67.88 |
| Muc_out_s45 | 3.79 | 12.97 | −9.18 |
| muc_60_out_starnberg | 4.58 | 9.09 | −4.51 |
| Muc_out_45 | 2.93 | 9.50 | −6.57 |
| Muc_out_w45 | 2.88 | 8.67 | −5.79 |
| Muc_out_15 | 2.12 | 6.21 | −4.09 |
| Muenchen_Region_Augsburg | 1.32 | 4.92 | −3.60 |
| Muc_out_dachau | 1.35 | 3.26 | −1.91 |

#### DOW improvement

| DOW | LM MAE | Ratio MAE | LM Bias | Ratio Bias |
|---|---|---|---|---|
| Monday | 5.33 | 21.74 | −2.62 | −19.10 |
| Tuesday | 4.27 | 18.55 | −2.51 | −16.33 |
| Wednesday | 4.08 | 17.07 | −0.54 | −12.67 |
| Thursday | 3.79 | 16.32 | −0.01 | −11.31 |
| Friday | 6.62 | 23.97 | −2.19 | −19.32 |
| Saturday | 6.45 | 27.41 | −1.47 | −15.09 |

LM wins on 81.8% of individual rows. At the cell level: 1,159/1,198 cells improve (96.7%); 30 regress with max delta = +0.89 — operationally negligible.

---

### Deep-dive findings (parallel agent analysis)

#### 1. Saturday slot 10 catastrophe is fixed

The ratio model's worst failure — +700-order over-forecasts on Saturday Muc_in_30 slot 10 (thin cell, fraction≈0.06) — is eliminated. LM MAE at the worst horizons (h=5–6): **11–12** vs ratio MAE: **70–78**. The intercept provides a data-grounded baseline that replaces the fraction-floor blowup.

#### 2. New failure mode: Saturday Muc_in_30 slot 11 at medium-to-long horizons

The single most persistent LM failure is **Saturday Muc_in_30 slot 11**, which the model systematically under-predicts:

| Horizon | LM MAE | LM Bias | Ratio MAE | Ratio Bias |
|---|---|---|---|---|
| h=11 | 30.4 | −24.2 | 76.6 | −76.6 |
| h=8 | 32.1 | −22.8 | 42.8 | −17.9 |
| h=6 | 31.9 | −21.9 | 40.8 | −18.6 |
| h=3 | 17.0 | −2.3 | 16.1 | −1.9 |

The LM has dramatically improved bias at h=11 (−24 vs −77) but introduced a persistent under-prediction of ~22 orders at medium horizons (h=5–8) where the ratio model's bias was −17 to −19. Root cause: Saturday Muc_in_30 slot 11 has unusually high demand — typically 130–175 orders — that is poorly explained by the Saturday DOW dummy alone. The model's intercept for this cell is calibrated on all Saturdays in training; the three outlier Saturdays in the test set (2026-02-28, 2026-03-07, 2026-03-14) are structurally high-volume. This is the same pattern as slot 10 but without the fraction catastrophe: structural under-estimation of Saturday volume in a high-demand slot.

At h=3, the error drops sharply to 17 (matching the ratio model), confirming that committed_so_far eventually provides the signal the model needs. The failure is limited to long-horizon forecasts of this specific slot×zone combination.

#### 3. Negative `committed_so_far` coefficient at short horizons — expected, not a bug

The `rem_coef_committed` is negative at all horizons 3–14 (mean: −0.13 at h=3, −0.75 at h=13), flipping positive at h=15+. This is counterintuitive given the ratio model intuition (β = 1/f − 1 > 0), but is correct for this model:

- At **short horizons** (h=3–6), a high `committed_so_far` typically means the slot is nearly full → few orders remain. The negative coefficient captures this "nearly done" effect. At these horizons, `committed_so_far ≈ final_count`, so `remaining ≈ 0` regardless of how many orders are in — and the model learns this.
- At **medium horizons** (h=7–14), the same mechanism operates: conditional on DOW, a day with more orders committed early has a placement curve that is further along → less remaining. The DOW dummies capture the volume level; the committed coefficient captures placement progress.
- At **long horizons** (h=15+), `committed_so_far ≈ 0` for most rows; the few rows with non-zero early committed counts genuinely predict higher totals, so the coefficient turns positive.

847 of 1,231 cells (69%) have a negative committed coefficient. This is not a pathology — the model is correctly learning that at typical operational horizons, a high committed count is a signal of placement completion, not of forthcoming volume.

#### 4. Friday DOW coefficient is positive — Friday is higher volume, not worse timing

`rem_coef_fri` is positive across all zones (Muc_in_30: +6.96 average). This seems to contradict the ratio model's Friday problem (Friday under-predicts → not enough remaining estimated). The resolution: **the remaining model's DOW dummy captures volume level, not timing**. Friday genuinely has more demand than Monday (the reference), so the positive coefficient correctly says "add ~7 orders to remaining on Fridays". The timing gap (Friday orders arrive later in the day) was the ratio model's problem; the LM implicitly handles timing through the `committed_so_far` coefficient interaction.

At very long horizons (h=15+) where committed≈0, the Friday coefficient rises to +28 for Muc_in_30 — the intercept-like base-rate adjustment for Friday volume is largest when the model has no intra-day signal.

#### 5. Thin cells — 75 cells with n_train < 10

75 cells (6.1%) have fewer than 10 training rows; these produce numerically degenerate coefficients (some at ±1e−16, ±3.56e−16) due to near-singular design matrices. These cells are concentrated in early morning slots (slot_hour=7) for outer zones, which have very low same-day demand. Performance on these cells is acceptable (low volume → low absolute error) but they are candidates for a minimum-data guard at Level 2.

---

### Gaps and motivations for Level 2

| Gap | Observation | Proposed fix at Level 2 |
|---|---|---|
| Saturday Muc_in_30 slot 11 bias | ~22 order systematic under-prediction at h=5–8 | Joint training across `forecast_hour` shares more data and may better calibrate the Saturday intercept |
| Thin cells (n_train < 10) | Degenerate coefficients at low-volume morning slots | Natural pooling across `forecast_hour` eliminates thin cells |
| Placement curve not encoded | Each cell is unaware of the trajectory across horizons | Horizon as a feature in a jointly-trained model encodes this |
| Muc_in_30 still 17.3 MAE | Much improved but still the dominant error source | Cross-slot signals (Level 3) or richer features needed |

---

## Iteration 3 — Per-cell Linear Regression + velocity feature

**Date:** 2026-03-19
**Status:** Implemented — negative result
**Notebooks:** `notebooks/07_lm_model_v2.ipynb`
**Artefacts:** `processed/lm3_eval.parquet`, `processed/lm3_mae_3d.parquet`, `processed/lm3_coefficients.parquet`
**Hypothesis:** Adding `velocity = committed_so_far[H] − committed_so_far[H−1]` (orders placed in the single prior hour) as a feature will help the model detect late-placement high-volume days, particularly Saturday Muc_in_30 slot 11.

### Feature definition

`velocity[H]` = orders placed in hour H−1, observable from two consecutive committed snapshots. At H=0, velocity=0. At the burst horizon (e.g. h=8 for slot 11 Saturday 2026-03-07: velocity=61 vs training mean ~6), this is a 10× elevated signal.

All other settings identical to Iteration 2 (same feature set + velocity, same per-cell LinearRegression, same train/test split).

---

### Results

**Overall: slight regression vs Iteration 2.**

| Metric | Iter 3 | Iter 2 | Delta |
|---|---|---|---|
| Overall MAE | 5.11 | 5.08 | **+0.03** |
| Overall bias | −1.46 | −1.55 | +0.09 |

**Cell-level coverage:** 492/1,198 cells improve (41%); 586 regress (49%). Max regression: +5.25 MAE (Muc_in_30 slot 12, h=3). This is a clear deterioration — the feature is harmful to more cells than it helps.

**Per-zone:** All zones essentially unchanged or marginally worse. Muc_in_30: 17.50 vs 17.34 (+0.16).

**Per-DOW:** Negligible changes everywhere. Friday: 6.61 vs 6.62 (−0.01). Saturday: 6.45 vs 6.45 (0.00).

---

### What velocity actually helped — and where it hurt

#### Helped: Muc_in_30 slot 11 Saturday h=8 (−8.5 MAE)

At h=8 on the bad Saturdays, velocity = 61 (orders placed in hour 7) — 10× the training mean of ~6. The model uses this burst signal effectively, reducing MAE from 25.5 → 16.9. This is the only case where the feature produces a large, clean signal.

At h=3–7 (earlier in the day), velocity for slot 11 is only 1–8 orders/hour — only 2–3× training mean. Not strong enough to overcome the ~100 order gap between predicted (~33) and actual (~133) volume. The worst rows are essentially unchanged.

#### Hurt: Muc_in_30 medium-to-long-horizon slots

The biggest regressions are all Muc_in_30 at medium horizons:

| Cell | Iter3 MAE | Iter2 MAE | Delta |
|---|---|---|---|
| slot 12, h=3 | 36.3 | 31.1 | +5.2 |
| slot 18, h=12 | 21.8 | 18.8 | +3.0 |
| slot 17, h=11 | 22.9 | 20.3 | +2.6 |
| slot 21, h=14 | 23.9 | 21.4 | +2.6 |
| slot 17, h=10 | 23.9 | 21.5 | +2.5 |

These are high-volume cells where velocity adds a noisy, weakly-correlated parameter. The model overfits to hourly placement counts that happen to be correlated with committed_so_far in training but not predictive in test.

The velocity coefficient is highly unstable across horizons (ranging from −1.67 at h=15 to +3.75 at h=21), with no coherent direction — confirming the feature is capturing noise rather than a robust signal.

---

### Why velocity doesn't fix the core problem

The Saturday slot 11 failure is a **distribution shift** problem: training mean final_count = 33.7, test final_count = 133–142. At the operationally relevant horizons (h=5–8), velocity for these days is 1–8 orders/hour — consistent with a 33-order day, not a 133-order day. The burst arrives at h=8 (61 orders in one hour), but by then the forecast horizon is already at the minimum (h=3) and most operational decisions are already made.

No per-slot feature observable by h=5–7 can distinguish a 133-order day from a 33-order day for this slot. The signal simply doesn't exist in the within-slot data until too late. This conclusively motivates **cross-slot features** (Level 2): at h=7, slot 12's committed count is 24–31 vs training mean 68 — a strong "below expectation" signal that *is* observable and *does* predict the high-volume day, but only if the model can see across slots.

---

### Conclusions

1. **Velocity is the wrong feature at this modelling scope.** It only produces a strong signal at the burst horizon (h=8), which is too late for operational use. At h=5–7, the signal is indistinguishable from noise.
2. **Adding a weakly-predictive feature to a per-cell model with ~100 training rows adds variance without enough bias reduction.** The net effect is negative for most cells.
3. **The Saturday slot 11 failure is confirmed as a distribution shift problem**, not a feature engineering problem. No single within-slot feature can solve it at the per-cell Level 1 scope.
4. **The path forward is Level 2 (cross-slot/cross-horizon)**, where joint training makes cross-slot committed signals available as features.

