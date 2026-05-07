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


def test_none_modes_omit_prompt_tags():
    cfg = _cfg()
    assert cfg.config_str == "000hybrid"


def test_different_prompts_produce_different_config_str():
    """Changing a prompt version must change the folder name when that dimension is active."""
    a = _cfg(index=BaselineMode.GENERATE, metadata_prompt="v1")
    b = _cfg(index=BaselineMode.GENERATE, metadata_prompt="v2")
    assert a.config_str != b.config_str


def test_each_prompt_field_independent():
    base = _cfg(index=BaselineMode.GENERATE, query=BaselineMode.GENERATE,
                result=BaselineMode.GENERATE).config_str
    assert _cfg(index=BaselineMode.GENERATE, query=BaselineMode.GENERATE,
                result=BaselineMode.GENERATE, metadata_prompt="v2").config_str != base
    assert _cfg(index=BaselineMode.GENERATE, query=BaselineMode.GENERATE,
                result=BaselineMode.GENERATE, query_prompt="v2").config_str != base
    assert _cfg(index=BaselineMode.GENERATE, query=BaselineMode.GENERATE,
                result=BaselineMode.GENERATE, rerank_prompt="v2").config_str != base


def test_partial_none_only_includes_active_prompt_tags():
    cfg = _cfg(index=BaselineMode.CACHED, query=BaselineMode.NONE, result=BaselineMode.GENERATE)
    s = cfg.config_str
    assert "m=" in s
    assert "r=" in s
    assert "q=" not in s
