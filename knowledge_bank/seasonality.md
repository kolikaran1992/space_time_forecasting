# Demand Seasonality

Source: `notebooks/09_seasonality.ipynb`
Data: 304,463 same-day orders, 8 forecast zones, 2025-10-18 → 2026-03-17 (124 active days)

---

## 1. Day-of-week seasonality

### Daily demand by DOW

| DOW | Median | Mean | Std | CV% | Min | Max |
|-----|--------|------|-----|-----|-----|-----|
| Mon | 2,682 | 2,592 | 338 | 13.0% | 1,195 | 2,941 |
| Tue | 2,144 | 2,156 | 327 | 15.2% | 1,031 | 2,836 |
| Wed | 2,153 | 2,038 | 418 | 20.5% | 543 | 2,499 |
| Thu | 2,203 | 2,162 | 127 | 5.9% | 1,816 | 2,314 |
| Fri | 2,792 | 2,696 | 330 | 12.2% | 1,544 | 3,058 |
| Sat | 3,053 | 3,065 | 262 | 8.5% | 2,564 | 3,550 |

**Sunday = 0 (Muc_in_30 confirmed closed; no same-day orders across 5 months).**

Key DOW facts:
- Saturday is the highest-volume day (~18% above Monday, 42% above Wednesday).
- Monday is second highest — week-start buying behaviour.
- Wednesday is the lowest-mean and most volatile day (CV 20.5% vs Thursday's 5.9%).
- Thursday is the most predictable DOW (CV 5.9%, narrow 1,816–2,314 range).
- Friday and Saturday are high-volume but well-behaved (CV 8–12%).

### Within-DOW predictability (Muc_in_30 only)

| DOW | Mean | Std | CV% |
|-----|------|-----|-----|
| Mon | 1,905 | 244 | 12.8% |
| Tue | 1,585 | 248 | 15.6% |
| Wed | 1,476 | 297 | 20.1% |
| Thu | 1,573 | 86  | 5.5% |
| Fri | 1,983 | 231 | 11.6% |
| Sat | 2,300 | 181 | 7.9% |

Muc_in_30 mirrors the aggregate pattern. Wednesday is the hardest to predict; Thursday is the easiest.

---

## 2. Demand trend

Using full weeks only (W43–W51 2025 and W01–W11 2026, 20 weeks):

| Metric | Value |
|--------|-------|
| Slope  | +142 orders/week |
| R²     | 0.27 |
| p-value | 0.020 |
| Mean weekly total | 14,436 |

**Demand is growing at ~1% per week** (statistically significant, p=0.02). Growth explains ~27% of week-to-week variance — real but not dominant. The remainder is DOW composition noise and genuine volatility.

Weekly totals context:
- Oct 2025 ramp-up: weeks 42–44 are partial/low (new service or ramp)
- Dec 2025 peak: weeks 50–51 hit 15,600–15,800 (Christmas)
- Jan–Mar 2026: stable at 14,300–16,100 with a mild upward trend

**Forecasting implication**: a model trained in Oct–Dec 2025 will have a lower mean level than Feb–Mar 2026 reality. Recent weeks should be weighted more heavily, or a trend adjustment applied.

---

## 3. DOW profile by zone

All six core zones (Muc_in_30, Muc_out_15, Muc_out_45, Muc_out_dachau, Muc_out_s45, Muc_out_w45) share nearly identical DOW shapes. Normalised to Monday = 100:

| Zone | Mon | Tue | Wed | Thu | Fri | Sat |
|------|-----|-----|-----|-----|-----|-----|
| Muc_in_30 | 100 | 83 | 78 | 83 | 104 | 121 |
| Muc_out_15 | 100 | 88 | 82 | 86 | 104 | 120 |
| Muc_out_45 | 100 | 82 | 78 | 81 | 104 | 113 |
| Muc_out_dachau | 100 | 88 | 77 | 89 | 105 | 124 |
| Muc_out_s45 | 100 | 81 | 83 | 84 | 102 | 113 |
| Muc_out_w45 | 100 | 78 | 81 | 83 | 103 | 110 |
| Muenchen_Region_Augsburg | 100 | 84 | 94 | 92 | 106 | **61** ← anomaly |
| muc_60_out_starnberg | 100 | **125** | 104 | 101 | 111 | **84** ← anomaly |

The six core zones are well-behaved: trough mid-week (Tue–Thu), recover Friday, peak Saturday.

**Two anomalous outer zones:**
- `Muenchen_Region_Augsburg`: Saturday is the *weakest* day (61 vs Mon=100). Likely a different customer segment (B2B or scheduled pickup) concentrated on weekdays.
- `muc_60_out_starnberg`: Tuesday is the *peak* (125) and Saturday is below Monday (84). Pattern inconsistent with consumer demand — may reflect scheduled logistics runs.

**Forecasting implication**: DOW dummies must be fit per zone. A shared DOW effect will severely misestimate the two outer anomalous zones.

---

## 4. Hour-level placement seasonality

### Cumulative % of day's orders committed by hour

| DOW | by 7h | by 9h | by 10h | by 11h | by 12h | by 14h |
|-----|-------|-------|--------|--------|--------|--------|
| Mon | 16% | 39% | 52% | 64% | 74% | 89% |
| Tue | 17% | 39% | 51% | 62% | 72% | 87% |
| Wed | 18% | 40% | 52% | 63% | 74% | 90% |
| Thu | 17% | 39% | 51% | 62% | 73% | 89% |
| Fri | 18% | 41% | 52% | 63% | 72% | 88% |
| Sat | 14% | 35% | 49% | 62% | 73% | 90% |

**Saturday commits 4–6 pp less by 9am than weekdays.** By noon and beyond, curves converge (~73% by 12h for all DOW). The Saturday deficit is entirely a morning phenomenon.

### Placement mix: early vs late placers

| DOW | Before 9am | 9am–3pm | After 3pm |
|-----|-----------|---------|----------|
| Mon | 25.7% | 62.8% | 11.5% |
| Tue | 26.6% | 60.0% | 13.4% |
| Wed | 26.6% | 60.1% | 13.3% |
| Thu | 27.6% | 60.9% | 11.5% |
| Fri | 27.7% | 60.2% | 12.1% |
| Sat | **22.7%** | **67.1%** | **10.2%** |

Saturday has 4.1 pp fewer early-morning placers than the weekday average. Saturday customers place orders more evenly across the mid-day window — consistent with leisure/weekend browsing rather than pre-commute ordering.

**Forecasting implication**: Saturday's committed_so_far fraction at any given forecast hour H is systematically lower than a weekday with equal total demand. The per-cell model already handles this through DOW dummies, but a shared DOW effect must not be assumed.

---

## 5. Delivery slot demand by DOW

Mean orders per delivery slot per day:

| Slot | Mon | Tue | Wed | Thu | Fri | Sat |
|------|-----|-----|-----|-----|-----|-----|
| 9 | 25.9 | 23.5 | 25.7 | 22.9 | 20.5 | 15.9 |
| 10 | 36.8 | 41.9 | 46.1 | 51.4 | 35.0 | 35.4 |
| 11 | **98.2** | 75.7 | 82.1 | 86.3 | 82.8 | 64.2 |
| 12 | 170.9 | 128.7 | 135.8 | 136.5 | 159.2 | 162.7 |
| 13 | 210.1 | 163.3 | 168.7 | 166.8 | 213.4 | **268.2** |
| 14 | 223.4 | 181.5 | 199.1 | 179.2 | 241.8 | **289.1** |
| 15 | 239.4 | 213.1 | 198.7 | 190.2 | 263.6 | **302.2** |
| 16 | 261.0 | 223.4 | 230.0 | 233.8 | 277.3 | **318.4** |
| 17 | 301.2 | 262.4 | 239.5 | 259.7 | 305.4 | **324.7** |
| 18 | **344.0** | 280.3 | 272.2 | 281.2 | **337.2** | **362.1** |
| 19 | 325.5 | 251.3 | 254.3 | 246.1 | **333.6** | **372.3** |
| 20 | 229.0 | 190.2 | 191.1 | 182.3 | 271.0 | 339.0 |
| 21 | 129.3 | 116.0 | 110.1 | 108.1 | 150.0 | 214.1 |

Bold = particularly high cells.

Key observations:
- **Saturday late-slot dominance**: slots 13–21 are all higher on Saturday than any other DOW. Saturday has a strong late-delivery preference (customers ordering leisure/evening slots).
- **Friday evening peak**: slots 18–20 are the highest non-Saturday figures, suggesting end-of-week evening delivery demand.
- **Monday slot 11 spike**: 98.2 vs Tue–Sat range of 64–86 — anomalously high early-slot demand on Mondays, possibly week-start business deliveries.
- **Slot mix by DOW**:

| DOW | Early (9–12) | Mid (13–16) | Late (17–21) |
|-----|-------------|------------|-------------|
| Mon | 12.1% | 36.3% | 51.6% |
| Tue | 11.8% | 36.6% | 51.6% |
| Wed | 13.8% | 37.9% | 48.3% |
| Thu | 13.9% | 35.9% | 50.2% |
| Fri | 10.8% | 37.1% | 52.1% |
| Sat | **8.4%** | **38.7%** | **52.9%** |

Every DOW is late-heavy (48–53% in slots 17–21). Saturday has the lowest early share (8.4%) and highest late share (52.9%). Wednesday is the most balanced.

---

## 6. Saturday ramp detection

Saturday statistics over 21 Saturdays:
- Mean: 3,065 | Std: 262 | High-demand threshold (mean + 1.5σ): 3,458

Only 2 Saturdays breached the threshold: **2025-12-13 (3,513)** and **2025-12-20 (3,550)** — both pre-Christmas.

Post-January 2026 Saturdays are not classified as "high-demand" by this criterion, but show a gradual upward ramp: Feb 28 (3,261), Mar 7 (3,308), Mar 14 (3,440). The three most recent non-Christmas Saturdays are the highest values observed.

**The Saturday slot 11 failure in the model (training mean 33.7, test values 133–142) is NOT driven by total daily demand being unusually high.** The Feb–Mar 2026 Saturdays are elevated but within the historical range. The slot 11 spike is a within-day distribution shift — more of Saturday's demand is landing in early delivery slots than the training period showed — not a total volume anomaly.

---

## 7. Forecasting implications

1. **DOW is the strongest day-level predictor.** Saturday > Monday > Friday > Thu ≈ Tue ≈ Wed. Use 5 DOW dummies (Monday reference) in all per-cell models.

2. **Wednesday is the hardest DOW to predict** (CV 20.5% vs Thursday 5.9%). Thursday is the most stable. A model with higher uncertainty bounds for Wednesday is appropriate.

3. **DOW profile is consistent across the 6 core zones** — the relative ordering is the same. But `Muenchen_Region_Augsburg` and `muc_60_out_starnberg` break the pattern entirely (Saturday is their weakest or second-weakest day). Per-zone DOW effects are mandatory.

4. **Demand is growing at ~1%/week.** A model trained on Oct–Dec 2025 data will underestimate Feb–Mar 2026 demand. Recency weighting or periodic re-fitting is needed.

5. **Saturday's committed_so_far fraction is 4–6 pp lower at 9am than weekdays.** The per-cell models absorb this via DOW dummies on the intercept, but the slope on committed_so_far may also differ by DOW — worth testing as a feature interaction.

6. **Late-slot demand (17–21h) dominates all DOW.** Slot 18 is the peak. Errors in high-volume late slots (where absolute demand is 300–370 orders) will dominate MAE much more than errors in early slots (9–12h, 15–50 orders).

7. **Saturday delivery preference is late and heavier than weekdays.** The Friday/Saturday 18–21h slot demand (337–372) is substantially higher than mid-week (272–281). Fri/Sat late-slot models need larger training sets and wider uncertainty intervals.

8. **No Sunday forecasting needed.** Zero same-day orders on Sundays (all zones). Hard-code to zero.
