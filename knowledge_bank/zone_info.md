# Zone Information & Operational Analysis

Source files: `harsh_base_data/munich_active_zone_capacity_config.csv` and `munich_orders_5months.csv`
Analysis notebook: `notebooks/01_eda_harsh_data.ipynb` (Section 6)

**Scope**: all volume figures, capacity analysis, and demand patterns are for **same-day orders only** (order placed and delivered on the same calendar date, 304k of 585k total orders). Analysis on all orders is noted explicitly where used.

---

## Zone hierarchy

The 13 zones are not a flat set of routing areas. They form a deliberate three-layer hierarchy serving distinct operational purposes.

### Layer 1 — Partner / carrier coverage (2 zones)

| zone_name | zone_unique_id |
|---|---|
| MUC_amazon | 5559_de |
| MUC_wolt | 5420_de |

These are not routing zones. They encode which logistics partner (Amazon Logistics, Wolt) is *eligible* to fulfil an order at a given location. Confirmed by:
- **0% exclusive orders** — every order inside them is also inside at least one Layer 2 zone
- **62–78% mutual overlap** between the two — operationally normal for competing carriers, impossible for routing zones
- **Capacity config is a ceiling, not a real constraint**: 1000 orders/slot, 64–80k orders/day; `pct_slots_full = 0.0` across all days

**Forecasting implication**: exclude from demand forecast targets. They are eligibility filters, not routing demand signals. Confirmed by orders data — neither MUC_amazon nor MUC_wolt ever appear as a `zone` label in the orders CSV.

### Layer 2 — Operational routing zones (8 zones)

These are the actual zones the routing engine works on. The `zone` column in `munich_orders_5months.csv` uses exactly these names. Only these 10 zone labels appear in orders (MUC_amazon, MUC_wolt, Innen_45 never appear).

| zone_name | zone_unique_id | delivery_time_mins | min_order_price | config slot cap | same-day max/slot | same-day p99/slot | cap breached (same-day)? | same-day orders | % of same-day total |
|---|---|---|---|---|---|---|---|---|---|
| Muc_in_30 | 5415_de | 135 | €49 | 150 | **329** | 290 | **Yes — 2.2× at max** | 224,026 | 73.6% |
| Muc_out_s45 | 5547_de | 135 | €49 | 50 | 49 | 38 | No — at cap | 26,583 | 8.7% |
| Muc_out_45 | 5549_de | 135 | €46 | 50 | 37 | 28 | No — 74% of cap | 17,572 | 5.8% |
| Muc_out_w45 | 5558_de | 135 | €49 | 50 | 31 | 25 | No — 62% of cap | 15,618 | 5.1% |
| Muc_out_15 | 5417_de | 135 | €49 | 50 | 21 | 17 | No — 42% of cap | 10,443 | 3.4% |
| Muc_out_dachau | 5426_de | 135 | €49 | 50 | 13 | 9 | No — 26% of cap | 4,013 | 1.3% |
| ~~Innen_45~~ | ~~5491_de~~ | ~~135~~ | ~~€49~~ | ~~50~~ | — | — | Decommissioned | 0 | 0% |

**`Innen_45` (5491_de) is decommissioned.** Zero orders across the full 5-month dataset. Exclude from all analysis and modelling.

**`pct_slots_full = 0.0` is unreliable for Muc_in_30.** Same-day orders alone hit 329/slot against a config cap of 150 — the cap is not enforced or not tracked. For the five outer Layer 2 zones, same-day demand stays within the config cap (max 49/slot for s45 vs cap of 50). The cap is not a useful constraint for Muc_in_30 but may be informative for outer zones — pending operational team confirmation.

### Layer 3 — Extended outer zones (4 zones)

Low-volume zones serving areas well outside Munich city. These have **binding capacity constraints** (`pct_slots_full > 0`).

| zone_name | zone_unique_id | delivery_time_mins | config slot cap | same-day max/slot | same-day orders | actual operating window |
|---|---|---|---|---|---|---|
| Muenchen_Region_Augsburg | 5500_de | 165 | 2–6 | 20 | 3,857 | Morning (8–11) and evening (16–19) |
| muc_60_out_starnberg | 5532_de | 165 | 7–8 | 29 | 2,351 | Morning (9–11) and afternoon (15–17) |
| Muc_60_out_schwindegg | 5504_de | 195 | 1 | 2 | 18 | Narrow morning only (10–12), Tue–Thu |
| Muc_out_60_grafing | 5482_de | 135 | 1 | 1 | 15 | Narrow morning only (9–11), Tue–Thu |

**The config slot caps for Layer 3 zones (1, 4, 7) are placeholder values.** Observed same-day demand is 2–4× above them. Do not use for modelling.

The real operational pattern is **two scheduled delivery runs per day** for the larger zones (morning + afternoon/evening), and a **morning-only run Tue–Thu** for Schwindegg and Grafing. Schwindegg and Grafing have negligible same-day volume (18 and 15 orders over 5 months) — exclude from the forecast model entirely.

---

## Overlap analysis (from EDA)

31 of 78 possible zone pairs overlap geometrically. 5 pairs are full containment relationships.

### Key containment relationships

| Smaller zone | Contained by | pct of smaller covered |
|---|---|---|
| Innen_45 | MUC_amazon | 100% |
| Innen_45 | Muc_in_30 | 100% |
| Innen_45 | MUC_wolt | 100% |
| Muc_in_30 | MUC_wolt | 100% |
| Muc_out_15 | MUC_amazon | 100% |

### Notable lateral overlap

`Muc_out_dachau` is **91% geometrically inside `Muc_out_w45`**. This is the only meaningful lateral overlap between two Layer 2 routing zones. Dachau lies in the north-west of Munich and was carved out of the western outer zone as a separate operational sub-zone. Orders there should be forecast and routed under `Muc_out_dachau` specifically (the `zone` column in orders confirms this assignment is consistent).

### Order overlap distribution (same-day orders)

| Zones matched | Orders | % |
|---|---|---|
| 1 | 1,629 | 0.5% |
| 2 | 17,755 | 5.8% |
| 3 | 280,812 | 92.2% |
| 4 | 4,300 | 1.4% |

The canonical triple (92.2%) is always `[MUC_amazon, MUC_wolt, <Layer 2 zone>]`. This is not a routing conflict — it reflects one Layer 2 zone sitting inside both carrier coverage areas simultaneously.

---

## Operational differences between zones

### Delivery SLA tiers

| SLA | Zones |
|---|---|
| 120 min | MUC_amazon, MUC_wolt (carrier zones — not real delivery SLAs) |
| 135 min | All core Layer 2 zones |
| 165 min | Muenchen_Region_Augsburg, muc_60_out_starnberg |
| 195 min | Muc_60_out_schwindegg |

### Minimum order value

| MOV | Zones |
|---|---|
| €1 | MUC_amazon, MUC_wolt (carriers accept essentially any order) |
| €46 | Muc_out_45, Muc_out_60_grafing, Muc_60_out_schwindegg |
| €49 | All other Layer 2 and Layer 3 zones |

### Slot capacity

`Muc_in_30` stands out at **150 orders/slot** vs 50 for all other Layer 2 outer zones. This reflects higher inner-city density — more orders can be batched per slot.

Layer 3 zones have very low slot capacity (1–8), indicating they operate more like scheduled runs than continuous delivery windows.

### Day-of-week operating schedule

Most parameters (`delivery_time_mins`, `min_order_price`, capacity) are constant across days. However, **operating hours and daily order caps vary meaningfully by DOW** for several zones.

#### Muc_in_30 — fully closed on Sunday (data-confirmed)

| DOW | Config open hours | Observed orders |
|---|---|---|
| Sun | 23:00–23:00 (1h) | **Zero orders** across 5 months |
| Mon–Sat | 06:00–21:00 (16h) | Normal operation |

Zero Sunday orders confirmed in orders data. The 23:00 config slot is a placeholder, not an operating slot. **Hard-code Sunday = 0 for this zone at forecast time.** No model required.

#### Muc_out_w45, Muc_out_s45, Muc_out_45 — config closing hours not enforced

The config specifies earlier closing on Tuesdays (19:00 for w45, 20:00 for s45/45). **Orders data does not confirm this.** Observed last slot_hour on Tuesdays is as late as 22:00 for w45 and s45 — identical to or later than other weekdays. Config closing hours are aspirational or stale; actual operations run until the same time regardless of DOW for these zones.

| Zone | Config last hour (Tue) | Observed last order hour (Tue) |
|---|---|---|
| Muc_out_w45 | 19:00 | **22:00** |
| Muc_out_s45 | 20:00 | **22:00** |
| Muc_out_45 | 20:00 | 20:00 (consistent) |

**Do not use config closing hours as forecast truncation points for Muc_out_w45 and Muc_out_s45.** Use observed last order hour by zone × DOW from the orders data instead.

#### Layer 3 zones — actual operating windows from orders

Config windows are inaccurate (caps are placeholders). Observed operating pattern from orders:

| Zone | Active slot hours | Active days |
|---|---|---|
| Muenchen_Region_Augsburg | 8–11 and 16–19 | Mon–Sat |
| muc_60_out_starnberg | 9–11 and 15–17 | Mon–Sat |
| Muc_60_out_schwindegg | 10–12 | Tue–Thu only |
| Muc_out_60_grafing | 9–11 | Tue–Thu only |

These are scheduled delivery runs, not continuous demand windows. Use the observed slot-hour patterns as operating constraints for these zones.

---

## Same-day demand patterns

These are structural properties of same-day orders that directly shape the forecast problem.

### Order placement timing

| Metric | Value |
|---|---|
| P25 placement hour | 8h |
| Median placement hour | 10h |
| P75 placement hour | 13h |
| 50% of orders placed by | 10:00 |
| 73% of orders placed by | 12:00 |
| Orders placed after 19:00 | < 0.1% |

Same-day orders are a morning phenomenon. Half the day's same-day demand is committed by 10am, and three-quarters by noon. A forecast made at 9–10am covers the majority of the day's same-day load with 5–8 hours of lead time for the dominant 15–20h delivery slots.

### Lead time (slot_hour − placement_hour)

| Metric | Value |
|---|---|
| Minimum | 3h (system-enforced) |
| P25 | 4h |
| Median | 5h |
| P75 | 7h |
| Orders with >4h lead | **90.8%** |
| Orders with <2h lead | 0% |

The system enforces a minimum 3-hour buffer. 90% of same-day orders have 4+ hours of lead time. **This validates the routing approach**: a forecast available by 10am gives the routing engine 5–8 hours to pre-compute insertions for the 15–20h peak window.

### Delivery slot concentration

74.3% of same-day demand falls in slots 15–20. Same-day delivery is primarily a late-afternoon/early-evening service.

| Rank | Slot | Share of same-day total |
|---|---|---|
| 1 | 18h | 12.6% |
| 2 | 19h | 12.0% |
| 3 | 17h | 11.4% |
| 4 | 16h | 10.0% |
| 5 | 15h | 9.5% |

The evening peak at 18h appears in every major zone — time-of-day features will dominate any zone-level model.

### Observed operating hours for same-day orders

Use these, not the config `last_open_hour`. Wednesday is the consistent early-close day (not Tuesday as the config suggested).

| Zone | Mon | Tue | Wed | Thu | Fri | Sat |
|---|---|---|---|---|---|---|
| Muc_in_30 | 22 | 22 | 21 | 22 | 22 | 22 |
| Muc_out_s45 | 22 | 22 | 21 | 21 | 22 | 21 |
| Muc_out_w45 | 22 | 22 | 20 | 20 | 20 | 22 |
| Muc_out_45 | 20 | 20 | 20 | 20 | 20 | 20 |
| Muc_out_dachau | 20 | 20 | 20 | 20 | 20 | 20 |
| Muc_out_15 | 22 | 22 | 21 | 22 | 22 | 22 |
| Muenchen_Region_Augsburg | 19 | 19 | 19 | 19 | 19 | 19 |
| muc_60_out_starnberg | 17 | 17 | 17 | 17 | 17 | 17 |

---

## Forecasting implications

1. **Forecast targets**: the 10 zones that appear in the `zone` column of orders. Exclude MUC_amazon, MUC_wolt (never appear in orders), and Innen_45 (decommissioned, zero orders). Data-confirmed.

2. **Slot cap treatment differs by zone for same-day forecasting.** Muc_in_30 same-day demand alone hits 219% of its config cap — treat as unconstrained. The five outer Layer 2 zones stay within their 50/slot config cap on same-day orders (max 49, p99 38 for the busiest outer zone). The cap may be a usable soft constraint for outer zones pending operational confirmation.

3. **Sunday = 0 for Muc_in_30.** Hard-code, no model needed. Zero Sunday orders confirmed across 5 months.

4. **Do not use config closing hours as inference-time caps for Muc_out_w45 and Muc_out_s45.** Orders extend well past the configured last_open_hour on Tuesdays and other days. Derive valid operating windows from observed last order hour per zone × DOW in the orders data.

5. **Muc_out_dachau assignment is clean despite geometric overlap with Muc_out_w45.** Only 5 boundary H3 cells show mixed assignment; each is dominated by one zone (86–96%). Use the `zone` label from orders as ground truth — do not re-derive from geometry.

6. **Layer 3 zone config caps are placeholders — ignore them.** Model against observed slot-hour patterns (two runs per day for Augsburg/Starnberg, morning-only Tue–Thu for Schwindegg/Grafing). Schwindegg and Grafing have negligible same-day volume (18 and 15 orders over 5 months) — exclude from the forecast model.

7. **Volume hierarchy**: Muc_in_30 is 73.6% of all same-day orders (224k of 304k). The model must get Muc_in_30 right — errors there dominate overall forecast error. Any shared model needs zone-specific intercepts or embeddings.

8. **Time-of-day is the dominant feature.** 74.3% of same-day orders land in slots 15–20, with an 18h peak consistent across all zones. The intra-day curve shape will explain more variance than any other feature.

9. **A 10am forecast is sufficient for most of the day's same-day demand.** 50% of orders are placed by 10am; 90%+ have >4h lead time. A single daily forecast refresh at ~10am gives the routing engine 5–8 hours for the peak window.

---

## Feature reliability for Phase 1 modelling

### Use these

| Feature | Source | Why reliable |
|---|---|---|
| Historical order volume (zone × slot_hour × DOW) | Orders CSV | Ground truth — what actually happened |
| DOW and slot_hour | Derived from orders dates | Actual signal, not config-dependent |
| `zone` label | Orders CSV | Consistent routing-engine assignment, confirmed clean |
| `delivery_time_mins` | Config | Constant within zone, no data contradiction |
| `min_order_price` | Config | Constant within zone, no data contradiction |
| Polygon area and centroid lat/lng | Geometry | Stable, spatial context for shared model |
| Observed `first_open_hour` per zone × DOW | Derived from orders | Config value is mostly accurate but derive from data to be safe |
| Observed `last_open_hour` per zone × DOW | Derived from orders | Config is stale/aspirational for w45 and s45 — must use data |
| Sunday = 0 for Muc_in_30 | Data-confirmed | Hard-code; five months of zero Sunday orders |

### Do not use these

| Feature | Source | Why unreliable |
|---|---|---|
| `last_open_hour` from config | Config | Orders extend 2–3h past config close for w45 and s45 |
| `max_capacity_per_slot` | Config | Breached regularly for 4 of 6 Layer 2 zones; 2–3× breach for Muc_in_30 |
| `max_daily_orders` | Config | Arithmetic of a bad slot cap — inherits the same problem |
| `pct_slots_full` | Config | Zero for all Layer 2 despite regular breaches; not tracked |
| `window_hours` / `open_hour_count` | Config | Derived from unreliable last_open_hour |
| Config DOW close-time variations (w45, s45, 45) | Config | Tuesday early-close absent in same-day data; Wednesday is the actual early-close day |
| Layer 3 slot caps | Config | Placeholder values — 4–28× below real demand on every active date |
| Zone membership derived from polygon PIP | Geometry | Dachau/w45 boundary ambiguous; use zone label from orders instead |
