"""Workspace setup: create a fresh data/<name>/ tree and populate it from Excel."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

from config.logging_setup import attach_file_log
from module.data_setup import json_loader, query_loader
from module.data_setup.workspace_builder import create_workspace

logger = logging.getLogger(__name__)


def create_and_populate(
    name: str,
    json_xlsx: Path,
    query_xlsx: Path,
    json_has_header: bool = False,
    query_has_header: bool = False,
) -> Path:
    """Create `data/<name>/`, copy source Excel files into `source/`, populate `json/` and `query/`."""
    workspace = create_workspace(name)
    attach_file_log(workspace)

    source_dir = workspace / "source"
    source_dir.mkdir(exist_ok=True)
    shutil.copy(json_xlsx, source_dir / json_xlsx.name)
    shutil.copy(query_xlsx, source_dir / query_xlsx.name)

    json_count = json_loader.load_from_excel(workspace, json_xlsx, skip_header=json_has_header)
    query_count = query_loader.load_from_excel(workspace, query_xlsx, skip_header=query_has_header)

    logger.info(
        "Workspace %s ready: %d documents, %d queries",
        workspace, json_count, query_count,
    )
    return workspace
