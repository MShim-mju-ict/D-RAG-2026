"""D-RAG pipeline CLI.

Subcommands:
  setup     create a fresh workspace and populate it from Excel
  run       run the full experiment grid (33 configs) + compound results
  custom    run a user-specified batch from a JSON spec + compound results
  compound  re-aggregate already-computed evaluation results

Examples:
  python main.py setup 0401                                  # uses data/base_source/{json,queries}.xlsx
  python main.py setup 0401 path/to/json.xlsx path/to/queries.xlsx
  python main.py run 0401
  python main.py custom 0401 path/to/spec.json
  python main.py compound 0401

Custom spec JSON format:
  [
    {"index": "GENERATE", "query": "GENERATE", "result": "NONE",
     "query_type": "exact", "metadata_prompt": "gpt_v1",
     "query_prompt": "gpt_v1", "rerank_prompt": "gpt_v1"},
    {"index": "CACHED", "query": "NONE", "result": "GENERATE",
     "query_type": "hybrid"}
  ]
"""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from config import paths
from config.logging_setup import attach_file_log
from config.run_config import BaselineMode, QueryType, RunConfig
from process import pipeline, setup_workspace


def _parse_spec(subpath: str, spec_path: Path) -> list[RunConfig]:
    raw = json.loads(spec_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Custom spec must be a JSON array of run objects")

    configs: list[RunConfig] = []
    for entry in raw:
        configs.append(RunConfig(
            index=BaselineMode[entry["index"]],
            query=BaselineMode[entry["query"]],
            result=BaselineMode[entry["result"]],
            query_type=QueryType(entry["query_type"]),
            subpath=subpath,
            metadata_prompt=entry.get("metadata_prompt", "gpt_v1"),
            query_prompt=entry.get("query_prompt", "gpt_v1"),
            rerank_prompt=entry.get("rerank_prompt", "gpt_v1"),
        ))
    return configs


def main() -> None:
    parser = argparse.ArgumentParser(prog="d-rag", description="D-RAG pipeline")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_setup = sub.add_parser("setup", help="Create + populate a fresh workspace from Excel")
    p_setup.add_argument("name", help="Workspace name (becomes data/<name>/)")
    p_setup.add_argument("json_xlsx", type=Path, nargs="?", default=paths.DEFAULT_JSON_XLSX,
                         help=f"Path to the document Excel file (default: {paths.DEFAULT_JSON_XLSX})")
    p_setup.add_argument("query_xlsx", type=Path, nargs="?", default=paths.DEFAULT_QUERY_XLSX,
                         help=f"Path to the query Excel file (default: {paths.DEFAULT_QUERY_XLSX})")
    p_setup.add_argument("--json-header", action="store_true",
                         help="Document Excel has a header row to skip (default: no header — base_source/json.xlsx has none)")
    p_setup.add_argument("--query-header", action="store_true",
                         help="Query Excel has a header row to skip")

    p_run = sub.add_parser("run", help="Run the full experiment grid + compound results")
    p_run.add_argument("subpath", help="Workspace name to operate on")

    p_custom = sub.add_parser("custom", help="Run a JSON-specified batch + compound results")
    p_custom.add_argument("subpath", help="Workspace name to operate on")
    p_custom.add_argument("spec", type=Path, help="Path to the custom-batch JSON spec")

    p_compound = sub.add_parser("compound", help="Re-aggregate existing evaluation results")
    p_compound.add_argument("subpath", help="Workspace name to compound")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.cmd == "setup":
        # File handler is attached inside setup_workspace once the dir exists.
        setup_workspace.create_and_populate(
            args.name,
            args.json_xlsx.resolve(),
            args.query_xlsx.resolve(),
            json_has_header=args.json_header,
            query_has_header=args.query_header,
        )
    elif args.cmd == "run":
        attach_file_log(paths.workspace_dir(args.subpath))
        pipeline.run_experiment_grid(args.subpath)
    elif args.cmd == "custom":
        attach_file_log(paths.workspace_dir(args.subpath))
        configs = _parse_spec(args.subpath, args.spec.resolve())
        pipeline.run_custom(args.subpath, configs)
    elif args.cmd == "compound":
        attach_file_log(paths.workspace_dir(args.subpath))
        pipeline.compound_results(args.subpath)


if __name__ == "__main__":
    main()
