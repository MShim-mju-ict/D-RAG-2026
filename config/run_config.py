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
    metadata_prompt: str = "gpt_v1"
    query_prompt: str = "gpt_v1"
    rerank_prompt: str = "gpt_v1"

    @property
    def config_str(self) -> str:
        """Unique per-run identifier: baseline triple + query type + prompt versions.

        Prompt tags are only appended for the dimension that uses them (CACHED or
        GENERATE). NONE dimensions carry no prompt tag because no LLM was involved
        and no augmentation folder is keyed on a version.

        Examples:
          NONE/NONE/NONE  + exact   → '000exact'
          GEN/GEN/NONE    + exact   → '220exact_m=gpt_v1_q=gpt_v1'
          CACHED/NONE/GEN + hybrid  → '102hybrid_m=gpt_v1_r=gpt_v1'
        """
        base = (
            f"{self.index.value}"
            f"{self.query.value}"
            f"{self.result.value}"
            f"{self.query_type.value}"
        )
        parts = [base]
        if self.index != BaselineMode.NONE:
            parts.append(f"m={self.metadata_prompt}")
        if self.query != BaselineMode.NONE:
            parts.append(f"q={self.query_prompt}")
        if self.result != BaselineMode.NONE:
            parts.append(f"r={self.rerank_prompt}")
        return "_".join(parts)
