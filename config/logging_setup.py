"""Attach a per-run FileHandler to the root logger inside a workspace's logs/ dir."""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path


def attach_file_log(workspace: Path) -> Path:
    """Create `<workspace>/logs/<timestamp>.log` and mirror INFO+ records to it."""
    log_dir = workspace / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(name)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S",
    ))
    logging.getLogger().addHandler(handler)
    logging.getLogger(__name__).info("Logging to %s", log_path)
    return log_path
