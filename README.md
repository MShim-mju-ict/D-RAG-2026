# D-RAG 2026

Korean dataset retrieval pipeline: Elasticsearch indexing + LLM-driven augmentation + reranking + IR-metric evaluation.

Supports **OpenAI GPT**, **Anthropic Claude**, and **Google Gemini** out of the box. Provider is selected per-prompt via `params.json` — no code changes needed to switch.

---

## Prerequisites

1. **Python 3.9+** with dependencies installed:
   ```bash
   pip install -r requirements.txt
   ```

2. **Elasticsearch** running locally at `http://localhost:9200` (configured in `config/settings.py`).

3. **API keys** — copy and fill in:
   ```bash
   cp config/secrets.example.py config/secrets.py
   # then edit config/secrets.py with your real keys
   ```

---

## Quick start

```bash
# 1. Create a workspace and load data from the default source fixtures
python main.py setup myrun

# 2. Run the full experiment grid (33 configs) + aggregate results
python main.py run myrun

# 3. Or run a specific set of configs from a JSON spec
python main.py custom myrun path/to/spec.json

# 4. Re-aggregate already-computed results without re-running
python main.py compound myrun
```

### Using custom Excel files

```bash
python main.py setup myrun path/to/json.xlsx path/to/queries.xlsx

# If your Excel files have a header row:
python main.py setup myrun path/to/json.xlsx path/to/queries.xlsx --json-header --query-header
```

### Writing a custom spec

Create a JSON array and pass it to `custom`. Each object is one pipeline run:

```json
[
  {
    "index": "NONE",
    "query": "NONE",
    "result": "NONE",
    "query_type": "exact"
  },
  {
    "index": "GENERATE",
    "query": "GENERATE",
    "result": "GENERATE",
    "query_type": "hybrid_ngram",
    "metadata_prompt": "son_v1",
    "query_prompt": "son_v1",
    "rerank_prompt": "son_v1"
  }
]
```

| Field | Options | Notes |
|---|---|---|
| `index` / `query` / `result` | `NONE`, `CACHED`, `GENERATE` | Required |
| `query_type` | `exact`, `hybrid`, `ngram`, `hybrid_ngram` | Required |
| `metadata_prompt` / `query_prompt` / `rerank_prompt` | any version in `data/prompts/` | Defaults to `gpt_v1` |

---

## Switching LLM providers

Provider is set in each prompt's `params.json`. No code changes needed.

| Provider | Value | Key in `secrets.py` |
|---|---|---|
| OpenAI GPT-4.1 (default) | `"provider": "openai"` | `OPENAI_API_KEY` |
| Anthropic Claude | `"provider": "claude"` | `ANTHROPIC_API_KEY` |
| Google Gemini | `"provider": "gemini"` | `GEMINI_API_KEY` |

Existing prompt versions: `gpt_v1`, `son_v1`, `gem_v1`, `gem_v2` — available for all three tasks (`metadata`, `query`, `rerank`).

To add a new prompt version, see the full prompt system details in [INDEX.md](INDEX.md#prompt-system).

---

## Logs and outputs

| Output | Location |
|---|---|
| Run log | `data/<workspace>/logs/<timestamp>.log` |
| LLM I/O (per call) | `data/<workspace>/logs/llm/<model>_NNN.txt` |
| Graded results | `data/<workspace>/evaluation/<config>/graded.xlsx` |
| IR metrics | `data/<workspace>/evaluation/<config>/calculated_metrics.xlsx` |
| All-run summary | `data/<workspace>/evaluation/compounded_results.xlsx` |

---

## Directory overview

```
config/         settings, path helpers, prompt loader, secrets
process/        pipeline orchestration and workspace setup
module/
  augmentation/ LLM augmenters (metadata, query, rerank)
  connection/   ES client, LLM dispatcher, retry decorator
  data_setup/   workspace builder and Excel loaders
  evaluation/   grading and IR metrics
  index/        ES index lifecycle
  io/           file discovery and reranker output parser
  search/       ES query builder and executor
data/
  base_source/  canonical source xlsx files (read-only)
  prompts/      prompt bundles: <task>/<version>.txt + <version>.params.json
  <name>/       per-experiment workspace (created by setup)
tests/          pytest unit tests (no ES, no network required)
```

For in-depth technical details on every module, function signatures, data flow, and design decisions, see [INDEX.md](INDEX.md).

---

## Running tests

```bash
pytest
```

All tests are unit-only — no Elasticsearch or network connection needed.
