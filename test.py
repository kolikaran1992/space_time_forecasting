from pathlib import Path
from space_time_forecasting.omniconf import config, logger

logger.info("test")

Path(config.base_data_path).mkdir(exist_ok=True, parents=True)
