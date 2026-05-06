"""Tests for RunConfig.config_str — must include prompt versions to prevent collision."""
from __future__ import annotations

from config.run_config import BaselineMode, QueryType, RunConfig


def _cfg(**kwargs) -> RunConfig:
    base = dict(
        index=BaselineMode.NONE,
        query=BaselineMode.NONE,
        result=BaselineMode.NONE,
        query_type=QueryType.HYBRID,
        subpath="ws",
    )
    base.update(kwargs)
    return RunConfig(**base)


def test_baseline_and_type_in_config_str():
    cfg = _cfg(index=BaselineMode.CACHED, query=BaselineMode.CACHED, result=BaselineMode.GENERATE,
               query_type=QueryType.HYBRID)
    assert cfg.config_str.startswith("112hybrid")


def test_default_prompts_baked_in():
    cfg = _cfg()
    assert cfg.config_str == "000hybrid_m=v1_q=v1_r=v1"


def test_different_prompts_produce_different_config_str():
    """The whole point: changing a prompt version must change the folder name."""
    a = _cfg(metadata_prompt="v1")
    b = _cfg(metadata_prompt="v2")
    assert a.config_str != b.config_str


def test_each_prompt_field_independent():
    base = _cfg().config_str
    assert _cfg(metadata_prompt="v2").config_str != base
    assert _cfg(query_prompt="v2").config_str != base
    assert _cfg(rerank_prompt="v2").config_str != base
