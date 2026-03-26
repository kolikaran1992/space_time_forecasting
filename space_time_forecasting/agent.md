# Project Reference — space_time_forecasting

Space-time demand forecasting for last-mile delivery zones in Munich.
The goal is to forecast order volume per delivery zone × time slot using historical orders and zone geometry.

---

## Directory structure

```
space_time_forecasting/          ← repo root
│
├── pyproject.toml               ← Poetry deps and Python version constraint (>=3.11)
├── README.md                    ← Quick-start; points here for full context
│
├── docs/
│   └── knowledge_management.md  ← How to maintain working sessions and knowledge bank (linked from README)
│
├── knowledge_bank/              ← Stable reference documents on specific topics
│   └── plan_v0.md               ← Problem framing, forecasting approach decision, phased build plan
│   └── zone_info.md             ← Zone hierarchy, operational config, data-verified behaviour
│
├── working_sessions/            ← Chronological session logs (YYYY-MM-DD.md)
│   └── 2026-03-19.md            ← Exploration, zone analysis, config verification, open questions
│
├── notebooks/                   ← Jupyter analysis notebooks
│   └── 01_eda_harsh_data.ipynb  ← EDA: same-day filter, H3 assignment, zone PIP join
│
├── space_time_forecasting/      ← Main Python package
│   ├── omniconf.py              ← Config loader + global logger (import from here)
│   ├── agent.md                 ← This file
│   └── settings_file/
│       └── settings.toml        ← Default config values (Dynaconf + Jinja2)
│
└── tests/                       ← Unit tests (pytest)
```

---

## Data sources

All data lives under `config.base_data_path` → `~/Data/SPACE_TIME_FORECASTING/`.

### `harsh_base_data/munich_active_zone_capacity_config.csv`

Zone geometry and capacity rules. One row per **zone × day-of-week** (7 rows per zone, same polygon repeated).

| Column | Description |
|---|---|
| `zone_name` | Human-readable zone label (e.g. `Innen_45`) |
| `zone_unique_id` | Stable zone identifier (e.g. `5491_de`) |
| `delivery_time_mins` | Target delivery SLA in minutes |
| `min_order_price` | Minimum basket value in EUR |
| `day_name` / `dow` | Day of week (Mon=1 … Sun=7) |
| `first_open_hour` / `last_open_hour` / `window_hours` | Operating window |
| `max/min/avg_capacity_per_slot` | Orders allowed per slot |
| `max_daily_orders` | Hard daily cap |
| `pct_slots_full` | Historical slot utilisation rate |
| `polygon_wkt` | Zone boundary as WKT polygon (EPSG:4326, Munich ~48.1°N 11.5°E) |

To get one polygon per zone: `df.drop_duplicates(subset="zone_unique_id")`.

### `harsh_base_data/munich_orders_5months.csv`

Historical order-level demand (~585k rows, ~5 months).

| Column | Description |
|---|---|
| `order_id` / `customer_id` | Unique identifiers |
| `delivery_date` | Calendar date of delivery |
| `order_placed_at` | Timestamp when customer placed the order |
| `lat` / `lng` | Delivery coordinates |
| `slot_start` / `slot_end` / `slot_hour` | Delivery time slot |
| `h3_index` | H3 cell at resolution 7 (pre-computed) |
| `zone` | Zone label as recorded at order time |

**Same-day orders**: `delivery_date.date() == order_placed_at.date()` — used as the primary modelling subset.

---

## Config system

`omniconf.py` sets up a Dynaconf config object and a global logger. Import them at the top of any module or notebook:

```python
from space_time_forecasting.omniconf import config, logger
```

### Key config values (`settings.toml`)

| Key | Value | Notes |
|---|---|---|
| `base_data_path` | `~/Data/SPACE_TIME_FORECASTING` | Root for all data files |
| `processed_data_path` | `~/Data/SPACE_TIME_FORECASTING/processed` | Output directory for computed artefacts (parquet files) |
| `tz` | `Asia/Kolkata` | Timezone for logger and timestamp helpers |
| `logger_name` | `space_time_forecasting` | Python logger name |
| `loki_log_path` | `<base_data_path>/logs/loki_space_time_forecasting.log` | Loki file output path |

### Adding a new setting

Add a key under `[default]` in `settings_file/settings.toml`. Jinja2 expressions are supported:

```toml
[default]
my_output_path = "@jinja {{this.base_data_path}}/my_output"
```

Access it anywhere as `config.my_output_path`.

### Environment variable overrides

Any setting can be overridden at runtime using the prefix `SPACE_TIME_FORECASTING_`:

```bash
SPACE_TIME_FORECASTING_BASE_DATA_PATH=/tmp/data python myscript.py
```

### Per-module config files

Drop any additional `*.toml` file into `settings_file/` — it is picked up automatically (merged via Dynaconf's `merge_enabled=True`). The base `settings.toml` is always loaded first.

---

## Logging

```python
from space_time_forecasting.omniconf import logger

logger.info("message")
logger.warning("something odd")
```

### Optional Loki JSON logging

Loki is off by default. Enable it in scripts that run as jobs:

```python
from space_time_forecasting.omniconf import add_loki_handler

add_loki_handler()              # writes to loki_space_time_forecasting.log
add_loki_handler("ingestion")   # writes to loki_space_time_forecasting__ingestion.log
```

Log files land in `<base_data_path>/logs/`. The Loki catchall job picks up any file named `/tmp/loki_*.log` automatically (see global CLAUDE.md infra notes).

---

## Notebooks

Notebooks live in `notebooks/`. Run them with the project kernel:

```bash
# Register kernel once
python -m ipykernel install --user --name space_time_forecasting

# Launch
jupyter notebook notebooks/
```

### Existing notebooks

| Notebook | Purpose |
|---|---|
| `01_eda_harsh_data.ipynb` | Filters same-day orders, assigns H3 hex ID (res configurable at top of notebook), point-in-polygon zone join with multi-polygon overlap flag |
| `02_phase0_data_prep.ipynb` | Computes three Phase 0 artefacts: same-day demand table (zero-filled), committed fraction matrix per zone, H3 share vectors with Laplace smoothing. Outputs to `config.processed_data_path`. |
| `03_ratio_model_backtest.ipynb` | Backtests the v1 ratio model on last-4-weeks test set. Recomputes fraction matrix from train-only. Outputs MAE by (zone, slot_hour, forecast_hour), improvement curves, and worst-case zone×slot pairs. |

### Adding a new notebook

1. Create `notebooks/NN_description.ipynb`
2. Add `sys.path.insert(0, "..")` in the first cell so the package is importable
3. Import config and logger from `space_time_forecasting.omniconf`
4. Add a row to the table above

---

## Extending the project

| Task | Where |
|---|---|
| New analysis / EDA | `notebooks/` |
| New reusable module | `space_time_forecasting/<module>.py` |
| New config key | `settings_file/settings.toml` |
| New dependency | `poetry add <package>` |
| New test | `tests/test_<module>.py` |
| Design decisions / findings | `knowledge_bank/` |

## Knowledge bank

`knowledge_bank/` contains design decisions and planning documents. Read these before starting new work — they record decisions already made and the reasoning behind them.

| File | Contents |
|---|---|
| `plan_v0.md` | Problem framing, comparison of forecasting approaches, ghost-order routing protocol, phased build plan, open questions |
| `zone_info.md` | Zone hierarchy (carrier vs operational vs extended), per-zone operational config, DOW schedule variations, overlap analysis, forecasting implications per zone |
