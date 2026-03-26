# space_time_forecasting

Space-time demand forecasting for last-mile delivery zones in Munich.
Models order volume per delivery zone and time slot using historical order data and zone geometry.

---

## Quick start

```bash
poetry install          # resolves deps for your platform
poetry shell            # or prefix commands with: poetry run
```

To use notebooks, register the venv as a Jupyter kernel:

```bash
python -m ipykernel install --user --name space_time_forecasting
```

Data lives at `~/Data/SPACE_TIME_FORECASTING/` (set via `config.base_data_path`).

---

## Navigation and extension

See [`space_time_forecasting/agent.md`](space_time_forecasting/agent.md) for:

- Full project structure and what each file does
- Data sources: schemas and domain meaning
- How to add settings, modules, and notebooks
- Config system and logging patterns

## Keeping notes up to date

See [`docs/knowledge_management.md`](docs/knowledge_management.md) for how to maintain working sessions, the knowledge bank, and the project guide — what goes where, when to update, and how to handle corrections.
