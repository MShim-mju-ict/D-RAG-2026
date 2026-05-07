# D-RAG

Korean dataset retrieval pipeline: Elasticsearch indexing + LLM-driven metadata/query augmentation + reranking + IR-metric evaluation.

Supports three LLM providers out of the box: **OpenAI GPT**, **Anthropic Claude (Sonnet)**, and **Google Gemini**. Each provider is selected per-prompt via a `params.json` file — no code changes needed to switch models.

---

## Quick start

```bash
python main.py setup test0506              # uses data/base_source/{json,queries}.xlsx
python main.py run test0506
python main.py custom test0506 path/to/spec.json
python main.py compound test0506
```

To override the default source fixtures, pass two positional paths:
```bash
python main.py setup <name> path/to/json.xlsx path/to/queries.xlsx
```

Per-run execution logs land in `data/<workspace>/logs/<timestamp>.log`.
Raw LLM I/O logs land in `data/<workspace>/logs/llm/<model>_NNN.txt`.

---

## Directory map

```
config/           run-time settings: paths, prompts, secrets, logging
process/          orchestration of the 5-step pipeline + workspace setup
module/
  augmentation/   LLM augmenters (metadata, query, rerank) + JSON utilities
  connection/     ES + LLM clients, retry decorator
  data_setup/     workspace builder + Excel loaders
  evaluation/     grading + IR metrics
  index/          ES index lifecycle
  io/             file discovery + reranker output parser
  search/         ES query construction + execution
data/
  base_source/    canonical source xlsx files (json.xlsx, queries.xlsx)
  prompts/        <task>/<version>.{txt, params.json}  — see Prompt system below
  <name>/         per-experiment workspace (json/, query/, source/, logs/, …)
tests/            pytest unit tests (no ES, no network)
```

---

## Prompt system

Prompts live in `data/prompts/<task>/` where `task` ∈ `{metadata, query, rerank}`.

Each prompt version is a **pair of files**:

| File | Purpose |
|---|---|
| `<version>.txt` | System prompt text sent to the LLM |
| `<version>.params.json` | LLM call parameters (model, temperature, max\_tokens, provider, …) |

### Available prompt versions

| Version | Provider | Model | Notes |
|---|---|---|---|
| `gpt_v1` | `openai` | `gpt-4.1` | Default for all runs |
| `son_v1` | `claude` | `claude-sonnet-4-5` | Shares `gpt_v1` system prompt via `text_ref` |
| `gem_v1` | `gemini` | `gemini-2.5-flash` | Shares `gpt_v1` system prompt via `text_ref` |

### `text_ref` — shared system prompts

A `params.json` can include a `"text_ref": "<other_version>"` key. When present, the system prompt text is loaded from that other version's `.txt` file. This lets `son_v1` and `gem_v1` reuse the same Korean-language prompt as `gpt_v1` without duplication.

```json
{
  "provider": "claude",
  "model": "claude-sonnet-4-5",
  "temperature": 0.5,
  "max_tokens": 1000,
  "text_ref": "gpt_v1"
}
```

### Adding a new prompt version

1. Create `data/prompts/<task>/<version>.txt` (or omit + use `text_ref`).
2. Create `data/prompts/<task>/<version>.params.json` with at minimum `model` and `provider`.
3. Reference it in a custom spec or as a default override.

---

## Multi-provider LLM client

`module/connection/llm_client.py` dispatches all LLM calls. The `provider` field in `params.json` controls routing:

| `provider` value | SDK used | Auth key in `secrets.py` |
|---|---|---|
| `openai` (default) | `openai` | `OPENAI_API_KEY` |
| `claude` | `anthropic` | `ANTHROPIC_API_KEY` |
| `gemini` | `google-genai` | `GEMINI_API_KEY` |

All three providers normalise errors to `LLMClientError`. OpenAI and Anthropic have 3-attempt exponential-backoff retry on transient errors. Gemini errors wrap directly.

All providers return an object with `.choices[0].message.content` so augmenters are provider-agnostic.

OpenAI-specific fields (`response_format`, `presence_penalty`) are silently dropped for Claude and Gemini branches.

---

## LLM call logging

Every `chat_completion` call writes a structured log file when `configure_llm_logging()` is active (called automatically by `run_all` in the pipeline).

**Location:** `data/<workspace>/logs/llm/<model>_NNN.txt`

- Files are named `<model>_000.txt`, `<model>_001.txt`, … counting up per model across all runs in the workspace.
- Each file contains the full prompt (system + user), all call parameters, a `----` divider, and the raw LLM response.

Example file (`claude-sonnet-4-5_000.txt`):
```
Model: claude-sonnet-4-5
Temperature: 0.1
Max Tokens: 1500

[SYSTEM]
<system prompt text>

[USER]
<user message>

------------------------------------------------------------

{"ranked_results": [...]}
```

---

## Robust JSON extraction

LLMs (especially non-OpenAI models) sometimes wrap JSON in markdown fences or add a preamble. `module/augmentation/json_utils.extract_json(raw)` normalises these before parsing, attempting in order:

1. Strip markdown code fences (` ```json ... ``` `)
2. Direct `json.loads`
3. Boundary scan — find outermost `{ }` or `[ ]`

If none succeed it raises `ValueError` → `AugmentationError`, triggering the caller's existing fallback.

---

## Custom batch spec format

`python main.py custom <workspace> <spec.json>` accepts a JSON array:

```json
[
  {"index": "NONE",     "query": "NONE",     "result": "NONE",     "query_type": "exact"},
  {"index": "GENERATE", "query": "GENERATE", "result": "GENERATE", "query_type": "exact",
   "metadata_prompt": "gpt_v1", "query_prompt": "gpt_v1", "rerank_prompt": "gpt_v1"},
  {"index": "CACHED",   "query": "CACHED",   "result": "GENERATE", "query_type": "hybrid_ngram",
   "metadata_prompt": "son_v1", "query_prompt": "son_v1", "rerank_prompt": "son_v1"}
]
```

| Field | Values | Default |
|---|---|---|
| `index` / `query` / `result` | `"NONE"`, `"CACHED"`, `"GENERATE"` | required |
| `query_type` | `"exact"`, `"hybrid"`, `"ngram"`, `"hybrid_ngram"` | required |
| `metadata_prompt` / `query_prompt` / `rerank_prompt` | any version string in `data/prompts/` | `"gpt_v1"` |

---

## Function reference

### `main.py`

- **`main()`** — CLI dispatcher; parses argv and routes to the chosen subcommand.
- **`_parse_spec(subpath, spec_path)`** — input: workspace name + path to JSON spec; output: list of `RunConfig` to feed `pipeline.run_custom`.

### `config/`

#### `paths.py`
- **`workspace_dir(name)`** → `Path` for `data/<name>/`.
- **`json_dir(workspace)` / `query_dir(workspace)`** → workspace's input subdirs.
- **`meta_aug_dir(workspace, prompt_version)` / `query_aug_dir(workspace, prompt_version)`** → cached LLM-augmented data, partitioned by prompt version.
- **`search_query_dir(ws, config_str)` / `search_result_dir(...)` / `final_result_dir(...)`** → per-config output folders.
- **`evaluation_dir(workspace)` / `evaluation_run_dir(ws, config_str)`** → roots for grade/metric output.
- **`llm_log_dir(workspace)`** → `data/<workspace>/logs/llm/` — target for per-call LLM logs.

#### `prompts.py`
- **`load_prompt(task, version)`** — input: task name + version string; output: `PromptSpec` (system text + LLM params dict). Supports `text_ref` in params to load the system text from a different version.
- **`list_prompts(task)`** — input: task name; output: sorted list of available version strings.

#### `run_config.py`
- **`RunConfig`** dataclass; **`config_str`** property → unique per-run identifier embedding baseline modes, query type, and prompt versions. Defaults: `metadata_prompt="gpt_v1"`, `query_prompt="gpt_v1"`, `rerank_prompt="gpt_v1"`.

#### `logging_setup.py`
- **`attach_file_log(workspace)`** — mirrors INFO+ records to `<workspace>/logs/<timestamp>.log`.

#### `settings.py`
- Constants: `ES_URL`, `ES_INDEX_NAME`, `EVAL_TOP_K`, `EVAL_TOTAL_RELEVANT`, etc.

#### `secrets.py` / `secrets.example.py`
- `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, ES credentials. `secrets.py` is gitignored — copy from `secrets.example.py` and fill in real values.

### `process/`

#### `pipeline.py`
- **`run_all(config)`** — input: a `RunConfig`; runs the 5 pipeline steps, aborts on first failure. Calls `configure_llm_logging` so all LLM calls within the run are logged.
- **`run_experiment_grid(subpath)`** — input: workspace name; runs the legacy 33-config grid + compound.
- **`run_custom(subpath, configs)`** — input: workspace name + iterable of `RunConfig`; runs each config + compound.
- **`compound_results(subpath)`** — writes `evaluation/compounded_results.xlsx` aggregating all per-config Average rows.

#### `setup_workspace.py`
- **`create_and_populate(name, json_xlsx, query_xlsx, ...)`** — creates the workspace dir, copies sources, writes per-row `json/` and `query/` files.

#### `index_creation.py` (step 1)
- **`run(config)`** — (re)builds the ES index from `json/` documents, optionally LLM-augmenting metadata.

#### `query_creation.py` (step 2)
- **`run(config)`** — converts each `query/<id>.txt` into an ES bool-query JSON in `search-query/<config_str>/`.

#### `result_generation.py` (step 3)
- **`run(config)`** — executes saved queries, optionally LLM-reranks results, writes `final_result/<config_str>/<id>.xlsx`.

#### `evaluation.py` (step 4)
- **`run(config)`** — grades final results into `evaluation/<config_str>/graded.xlsx` and snapshots prompt versions used.

#### `metrics.py` (step 5)
- **`run(config)`** — computes per-query IR metrics into `evaluation/<config_str>/calculated_metrics.xlsx`.

### `module/connection/`

#### `llm_client.py`
- **`chat_completion(**kwargs)`** — central dispatcher; pops `provider` from kwargs and routes to the correct backend. Returns an object with `.choices[0].message.content`. Writes a log file to `logs/llm/` after each successful call.
- **`configure_llm_logging(log_dir)`** — input: `Path`; sets the directory for LLM I/O logs. Called once per `run_all`.
- **`LLMClientError`** — unified exception raised by all providers after retries; caught by augmenters and re-raised as `AugmentationError`.
- **`get_gpt_client()` / `get_anthropic_client()` / `get_gemini_client()`** — lazy singletons per provider.

#### `elasticsearch_client.py`
- **`get_es_client()`** — pinged `Elasticsearch` singleton.

#### `retry.py`
- **`with_retry(*, attempts, initial_wait, backoff, retryable)`** — decorator; retries on listed exceptions with exponential backoff.

### `module/augmentation/`

#### `metadata_augmenter.py`
- **`augment_document(data, prompt)`** — input: parsed JSON doc + `PromptSpec`; output: same dict with `augmeta` keyword list added.

#### `query_augmenter.py`
- **`augment_query(user_input, prompt)`** — input: multi-line user query + `PromptSpec`; output: expanded multi-line keyword string.

#### `result_reranker.py`
- **`rerank(user_query, search_result, prompt)`** — input: original query + raw ES dump + `PromptSpec`; output: legacy-format reranked text (`ID: ... Name: ... expl: ...`).

#### `json_utils.py`
- **`extract_json(raw)`** — input: raw LLM response string; output: parsed Python object. Handles markdown fences, text preambles, and trailing content via boundary scanning. Raises `ValueError` if no valid JSON found.

#### `exceptions.py`
- **`AugmentationError`** — sentinel raised by augmenters on any failure; callers apply fallback.

### `module/data_setup/`

- **`workspace_builder.create_workspace(name)`** — creates `data/<name>/` with required subdirs.
- **`json_loader.load_from_excel(workspace, excel_path, skip_header=True)`** — writes per-row files to `<workspace>/json/`.
- **`query_loader.load_from_excel(workspace, excel_path, skip_header=False)`** — writes `Q<id>.txt` files to `<workspace>/query/`.

### `module/evaluation/`

#### `grader.py`
- **`is_correct(result_id, query_id)`** — 1 if doc ID matches the `1<NN>1XX` ground-truth rule, else 0.
- **`compile_graded_results(folder, top_k=0)`** — DataFrame with columns `Query, ID1..IDk, R1..Rk`.

#### `metrics.py`
- **`calculate_metrics(graded_results, total_relevant, k)`** — dict with Accuracy/Recall/F1/RR/DCG/AP/nDCG.

### `module/index/elastic_index.py`
- **`setup_index(name, recreate=False)`** — ensures the index exists (drops first if `recreate`).
- **`index_document(name, doc_id, data)`** — indexes one document.
- **`refresh_index(name)`** — forces an ES refresh so new docs are immediately searchable.

### `module/io/`

#### `file_finder.py`
- **`find_files_by_extension(folder, ext, sort=True)`** — naturally-sorted list of absolute file paths.

#### `response_parser.py`
- **`parse_result_to_excel(content, save_dir, name)`** — parses reranker output text into an Excel file with columns ID, Name, URL, Explanation.

### `module/search/`

#### `query_builder.py`
- **`build_query(query_text, query_type, target_fields=None, size=None)`** — ES bool-query dict from keyword text + `QueryType`.

#### `search_executor.py`
- **`execute_and_save(index_name, query, output_name, save_dir)`** — executes query, returns hit dicts, writes `<name>.xlsx` and `<name>.txt`.

---

## Tests

Run `pytest` from the project root. All tests are unit-only (no ES, no network):

| File | Covers |
|---|---|
| `test_file_finder.py` | natural-sort behavior of file discovery |
| `test_grader.py` | the `1<NN>1XX` ground-truth rule |
| `test_metrics.py` | hand-checked Precision/Recall/F1/RR/DCG/AP/nDCG values |
| `test_query_builder.py` | structural shape of generated ES queries |
| `test_run_config.py` | `config_str` embeds prompt versions (no folder collisions) |