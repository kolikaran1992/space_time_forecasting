# Plan v0 — Space-Time Demand Forecasting for Same-Day Routing

## Problem statement

At day start the routing engine builds routes from orders placed on prior days for the current delivery date. Throughout the day, new same-day orders arrive and must be inserted into existing routes. The routing engine does not get enough wall-clock time to find optimal insertions, leading to time window breaches and infeasible routes.

**Core constraint**: each order has a 15-minute delivery window; a delivery executive takes 7–8 minutes per stop, leaving 7–8 minutes of slack. Every new insertion ripples through the route tail and can cascade into infeasibility.

**The actual objective**: create enough lead time for the routing engine to find feasible insertions *before* same-day orders are confirmed for delivery. Forecast accuracy matters only insofar as it produces useful pre-computed routes.

**Forecast structure**: at each hour H during the day, produce a forecast of how many same-day orders will be *delivered* in each remaining slot S by end of day, for each zone Z. Forecasts are updated hourly and improve as H approaches S — by the time H = S − 1, most orders in that slot are already placed and observable.

---

## Two forecasting approaches considered

### Approach 1 — Direct H3-level forecasting with intra-day state vector

A single model forecasts order count per H3 cell × hour, conditioned on a state vector of intra-day signals (delivery velocity, cumulative count so far, time-of-day progress) and zone-membership features.

**Pros**
- No two-stage error accumulation — optimises directly against the target
- Intra-day conditioning is natural via the state vector
- Can capture H3-specific demand patterns (proximity to transit, hospitals, etc.)
- Single inference step

**Cons**
- H3 resolution 11 cells are ~25 m² — most cells have 0–1 orders per hour (severe sparsity)
- Scales badly: thousands of active cells in Munich
- Cold-start problem for new or rare cells
- Zone capacity constraints must be enforced post-hoc (awkward)

### Approach 2 — Hierarchical: zone-level forecast + H3 redistribution

Forecast order count at zone × hour level, then redistribute to H3 cells using a spatial distribution model (originally framed as a Mixed Density Network).

**Pros**
- Zone-level counts are non-sparse and robust to train on
- Spatial redistribution (H3 share within zone) tends to be more stable than absolute counts
- Zone-level forecast naturally interfaces with capacity config (`max_daily_orders`, slot caps)
- Hierarchy consistency: H3 forecasts sum to zone forecast by construction

**Cons**
- Two-stage error accumulation
- MDNs are fragile (mode collapse, numerical instability, wrong output space — spatial redistribution is a simplex problem, better suited to Dirichlet or Logistic-Normal)
- Redistribution assumes spatial pattern is separable from total count (may not hold at peak hours)
- Harder to debug when H3 forecasts are wrong

---

## Decision: Approach 2 is clearly better given the routing context

The routing engine needs two things answered separately:
1. **How many** orders to expect per zone (load planning) → zone-level model
2. **Where** within the zone (waypoint placement for TWVRP insertion) → H3 redistribution

The MDN framing carries unnecessary risk. Replace it with **empirical share vectors** (H3 cell's historical fraction of zone orders by hour × day-of-week) as the v1 redistribution layer. Upgrade to a learned redistribution model only if static shares are measurably wrong in ways that cause routing failures.

---

## System architecture

```
DAY START
  └─ Routing engine builds initial routes from pre-booked orders

  ┌─ Rolling Demand Forecast (runs every hour H)
  │   Input:  committed_so_far(slot S, zone Z) — orders already placed for slot S
  │           committed_fraction(S, H, DOW)    — empirical: fraction of S's final count
  │                                               typically placed by hour H
  │   Output: forecast(S, Z, H) per remaining slot S, per zone Z
  │           = committed_so_far(S,Z) / committed_fraction(S,H,DOW)  [v1 ratio model]
  │           Forecast uncertainty shrinks as H → S
  │
  ├─ H3 Redistribution Layer
  │   Applies empirical H3 share vectors (H3 fraction of zone by slot × DOW)
  │   Output: expected order count per H3 × slot
  │
  ├─ Ghost Order Generator
  │   Uses P75–P90 of forecast distribution per (H3, slot)
  │   Each ghost: H3 centroid lat/lng + expected slot window + confidence
  │
  ├─ Routing Engine (pre-computation, triggered by hourly forecast update)
  │   Solves TWVRP with ghost orders included
  │   Stores candidate insertion plans: (h3_cell, slot_hour) → (route_id, position, feasibility)
  │
  └─ Real-time confirmation loop
      Real order arrives
        ├─ Ghost match found (same H3 + slot) → confirm in O(1), route already valid
        └─ No ghost match → fresh VRP insertion (expensive, the fallback we want to minimise)
```

---

## Ghost order protocol

Two options were considered:

**Option A — Sampled ghost orders**: N synthetic orders sampled from the forecast, each with a specific lat/lng and slot. Routing engine treats them as lower-priority real orders.
- Risk: unlucky spatial sample renders pre-computed routes useless.

**Option B — Zone-wide pre-insertion lookup** *(preferred)*: Routing engine pre-computes feasible insertion positions for each (H3 cell, slot hour) pair in a zone. Stores a lookup table. When a real order arrives, look up its (H3, slot) → retrieve pre-computed insertion → confirm in O(1).
- More compute upfront, but does not bet on a specific spatial sample.
- Better suited to tight 15-min windows because feasibility is verified ahead of time for all likely cells.

---

## Key design decisions

| Decision | Recommendation |
|---|---|
| Forecast update frequency | Hourly to start; every 30 min if order velocity shifts distribution materially |
| Forecast horizon | Focus on `[now + routing_lead_time, now + 2h]` — beyond 2h the engine has time anyway |
| Ghost order quantity | Use P75–P90 of forecast, not mean — cheaper to pre-compute extra ghosts than to miss a surge |
| Ghost expiry | Remove unconfirmed ghosts at `slot_start - (delivery_time + buffer)`; re-compact routes |
| Match tolerance | H3 res 11 for matching real orders to ghosts; consider res 10 if spatial uncertainty is high |

---

## Phased build plan

### Data-validated facts (Phase 0 findings)

- Minimum lead time is 3 hours (system-enforced). Median 5h. 90%+ of same-day orders have >4h lead time.
- 50% of same-day orders are placed by 10am. A 10am forecast covers most of the day's demand with 5–8h lead time for the peak delivery window.
- 74.3% of same-day demand lands in slots 15–20. The 18h slot is peak. Pattern consistent across all zones.
- Muc_in_30 is 73.6% of all same-day volume (224k of 304k). Model accuracy for this zone dominates overall forecast quality.
- Forecast targets: 8 operational zones. Schwindegg and Grafing excluded (negligible volume). Innen_45 excluded (decommissioned). Carrier zones excluded (never appear in orders data).

### Phase 0 — EDA and data prep ✅ COMPLETE
- `notebooks/01_eda_harsh_data.ipynb`: same-day filter, H3 assignment at res 11, point-in-polygon zone join
- `notebooks/02_phase0_data_prep.ipynb`: committed fraction matrix, same-day demand table
- `notebooks/04_fraction_matrix_audit.ipynb`: fraction matrix validation
- `notebooks/05_lm_data_prep.ipynb`: LM feature prep with DOW dummies

### Phase 1 — Ratio model (v1 intra-day forecast) ✅ + ML iterations IN PROGRESS

The simplest usable forecast: at hour H during the day, for each remaining slot S and zone Z:

```
forecast(S, Z, H) = committed_so_far(S, Z) / committed_fraction(S, H, DOW)
```

Where:
- `committed_so_far(S, Z)` = orders already placed today with delivery slot S, in zone Z (observable in real time)
- `committed_fraction(S, H, DOW)` = from the committed fraction matrix; e.g. if historically 40% of slot-18 orders are placed by 10am, then committed_fraction(18, 10, Monday) = 0.40

Early in the day (H far from S), the denominator is small → forecast is noisy but directionally useful. Late in the day (H ≈ S), committed_so_far ≈ final count → forecast becomes near-exact.

**Evaluation**: measure MAE per `(zone, slot_hour, forecast_hour)`. Plot a forecast improvement curve: MAE as a function of how many hours before the slot the forecast is made. This is the bar any ML model must beat.

**ML Model Iteration Results** (see `knowledge_bank/model_iterations.md` for full details):

| Model | MAE | Notes |
|---|---|---|
| Ratio | 20.80 | Division by committed_fraction |
| Iter2 (per-cell LM) | 5.0783 | 1,231 OLS models, DOW dummies |
| **Iter6 (GBM +L1+L2)** | **4.6904** | **Current best** |
| Iter9 (Iter6 +xslot) | 4.7936 | Cross-slot aggregates (hurt Muc_in_30) |

**Current best model**: Iter6 — joint LightGBM with L1 (zone×slot historical stats) + L2 (zone daily historical stats). -7.6% MAE vs Iter2.

### Phase 2 — H3 redistribution
- Apply empirical share vectors from Phase 0 to zone-level forecasts
- Output: expected order count per H3 × slot
- Interface contract to routing team: `(h3_cell, slot_hour, expected_count, confidence_interval)`
- Start building Option B pre-insertion lookup with routing engine team in parallel

### Phase 3 — Routing engine integration
- Define and implement the pre-insertion lookup store
- Build ghost expiry and route re-compaction logic
- Measure lead time gain: delta between "order placed" and "route updated" with vs without pre-computation
- Measure primary KPI: reduction in time window breach rate

### Phase 4 — Learned residual model (conditional)
- Only if Phase 1 ratio model has poor MAE for specific `(zone, slot_hour, forecast_hour)` combinations where it matters operationally (e.g. forecast made 3–4h before peak slots)
- Candidate: gradient boosted model trained on `(committed_so_far, H, DOW, zone, weather, events)` → final slot count
- Phase 1 ratio model is a strong baseline to beat; upgrade only with evidence

### Phase 5 — Learned redistribution (conditional)
- Only if Phase 2 empirical shares are measurably wrong in ways that cause routing failures
- Evidence needed: specific hour × zone combinations where static shares consistently mis-locate demand
- If needed: Dirichlet regression or Logistic-Normal over the H3 share simplex — not MDN (wrong output space)

---

## Open questions

- What is the current distribution of same-day order placement times? (Needed to quantify how much lead time the forecast actually creates.)
- What is the routing engine's current re-solve time for a fresh VRP insertion? (Sets the minimum lead time requirement.)
- Are there systematic patterns in same-day order spatial distribution that differ from pre-booked orders? (Determines whether a separate same-day model is needed or historical shares transfer.)
- What is the acceptable false-positive rate for ghost orders (i.e., ghosts that are never confirmed)? (Sets the P-level for ghost quantity — P75 vs P90.)
