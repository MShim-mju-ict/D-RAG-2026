"""Path layout for the project. Every directory is derived from PROJECT_ROOT.

No I/O happens here — these helpers only build Path objects. Creation of
on-disk directories is the job of `process.setup_workspace`.
"""
from __future__ import annotations

from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
DATA_ROOT: Path = PROJECT_ROOT / "data"
PROMPTS_DIR: Path = DATA_ROOT / "prompts"
BASE_SOURCE_DIR: Path = DATA_ROOT / "base_source"
DEFAULT_JSON_XLSX: Path = BASE_SOURCE_DIR / "json.xlsx"
DEFAULT_QUERY_XLSX: Path = BASE_SOURCE_DIR / "queries.xlsx"

# Pre-created at workspace setup. Other subdirs are mkdir'd at use-time.
WORKSPACE_SUBDIRS: tuple[str, ...] = ("json", "query", "source")


def workspace_dir(name: str) -> Path:
    return DATA_ROOT / name


def json_dir(workspace: Path) -> Path:
    return workspace / "json"


def query_dir(workspace: Path) -> Path:
    return workspace / "query"


def meta_aug_dir(workspace: Path, prompt_version: str) -> Path:
    """Cached metadata-augmented docs, partitioned by prompt version."""
    return workspace / "meta-aug" / prompt_version


def query_aug_dir(workspace: Path, prompt_version: str) -> Path:
    """Cached query-augmented text, partitioned by prompt version."""
    return workspace / "query-aug" / prompt_version


def search_query_dir(workspace: Path, config_str: str) -> Path:
    """ES query JSON outputs, scoped to one config so concurrent runs don't collide."""
    return workspace / "search-query" / config_str


def search_result_dir(workspace: Path, config_str: str) -> Path:
    """Raw ES hit dumps, scoped to one config."""
    return workspace / "search_result" / config_str


def final_result_dir(workspace: Path, config_str: str) -> Path:
    """Final (possibly reranked) result rows, scoped to one config."""
    return workspace / "final_result" / config_str


def evaluation_dir(workspace: Path) -> Path:
    return workspace / "evaluation"


def evaluation_run_dir(workspace: Path, config_str: str) -> Path:
    return workspace / "evaluation" / config_str


def llm_log_dir(workspace: Path) -> Path:
    return workspace / "logs" / "llm"
