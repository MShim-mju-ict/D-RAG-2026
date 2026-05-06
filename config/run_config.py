"""Typed run configuration. Replaces the legacy (int, int, int) tuple."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class BaselineMode(Enum):
    NONE = 0      # Use original (no augmentation)
    CACHED = 1    # Use existing augmented data
    GENERATE = 2  # Perform augmentation now (and save)


class QueryType(Enum):
    EXACT = "exact"
    HYBRID = "hybrid"
    NGRAM = "ngram"
    HYBRID_NGRAM = "hybrid_ngram"


@dataclass(frozen=True)
class RunConfig:
    """A single pipeline run's configuration."""
    index: BaselineMode
    query: BaselineMode
    result: BaselineMode
    query_type: QueryType
    subpath: str
    metadata_prompt: str = "v1"
    query_prompt: str = "v1"
    rerank_prompt: str = "v1"

    @property
    def config_str(self) -> str:
        """Unique per-run identifier; baseline triple + query type + prompt versions.

        e.g. '112hybrid_m=v1_q=v1_r=v1'. Prompt versions are baked in so two
        runs that differ only in prompts produce different output folders.
        """
        base = (
            f"{self.index.value}"
            f"{self.query.value}"
            f"{self.result.value}"
            f"{self.query_type.value}"
        )
        return f"{base}_m={self.metadata_prompt}_q={self.query_prompt}_r={self.rerank_prompt}"
