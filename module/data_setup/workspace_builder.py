"""Create a fresh workspace directory under `data/` with the standard subdirs.

The pipeline expects every workspace to have these folders pre-created
(see `config.paths.WORKSPACE_SUBDIRS`); this builder is the single point
of truth for that layout.
"""
from __future__ import annotations

import logging
from pathlib import Path

from config.paths import WORKSPACE_SUBDIRS, workspace_dir

logger = logging.getLogger(__name__)


def create_workspace(name: str) -> Path:
    """Create `data/<name>/` plus all standard subdirs. Errors if it already exists."""
    ws = workspace_dir(name)
    if ws.exists():
        raise FileExistsError(f"Workspace already exists: {ws}")

    ws.mkdir(parents=True)
    for sub in WORKSPACE_SUBDIRS:
        (ws / sub).mkdir()

    logger.info("Created workspace %s with %d subdirs", ws, len(WORKSPACE_SUBDIRS))
    return ws
