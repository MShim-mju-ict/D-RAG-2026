# D-RAG — Technical Index

> Optimized for LLM session pickup. Contains verified function signatures, data-flow contracts, and design rationale derived directly from the source code.

---

## System Overview

D-RAG is a 5-step retrieval pipeline for Korean datasets stored in Elasticsearch. Each run is controlled by a `RunConfig` that specifies whether each of three augmentation dimensions (index/metadata, query, result/rerank) should be skipped, loaded from cache, or freshly generated via LLM.

The full grid (`run` subcommand) executes 33 configs: one priming run to populate LLM caches, then 8 baseline permutations × 4 query types.

---

## Pipeline Steps

Each call to `pipeline.run_all(config)` executes these steps in order. If any step raises, the pipeline logs the error and aborts — remaining steps do not run.

| Step | Module | What it does |
|---|---|---|
| 1. Index creation | `process/index_creation.py` | (Re)builds the ES index from `json/` docs; optionally LLM-augments metadata → `augmeta` field |
| 2. Query creation | `process/query_creation.py` | Converts `query/<id>.txt` files into ES bool-query JSON in `search-query/<config_str>/` |
| 3. Result generation | `process/result_generation.py` | Executes saved queries; optionally LLM-reranks hits; writes `final_result/<config_str>/<id>.xlsx` |
| 4. Evaluation | `process/evaluation.py` | Grades final results into `evaluation/<config_str>/graded.xlsx`; snapshots prompt versions used |
| 5. Metrics | `process/metrics.py` | Computes Accuracy/Recall/F1/RR/DCG/AP/nDCG into `evaluation/<config_str>/calculated_metrics.xlsx` |

`pipeline.configure_llm_logging()` is called at the start of `run_all`, pointing all LLM I/O logs at `data/<workspace>/logs/llm/`.

---

## Core Types (`config/run_config.py`)

### `BaselineMode` (Enum)

```
NONE     = 0   → skip augmentation, use original data
CACHED   = 1   → load from a previously generated augmentation folder
GENERATE = 2   → call the LLM now and save the result
```

Controls three independent dimensions of a run: `index` (metadata aug), `query` (query aug), `result` (rerank).

### `QueryType` (Enum)

```
EXACT        = "exact"
HYBRID       = "hybrid"
NGRAM        = "ngram"
HYBRID_NGRAM = "hybrid_ngram"
```

Determines the Elasticsearch query structure. N-gram variants use phrase matching. Hybrid variants add a two-tier boosted query (see Query Builder section).

### `RunConfig` (frozen dataclass)

Fields: `index`, `query`, `result` (all `BaselineMode`), `query_type` (`QueryType`), `subpath` (str), `metadata_prompt`, `query_prompt`, `rerank_prompt` (all str, default `"gpt_v1"`).

### `config_str` property

Produces a unique folder-safe string identifying a run. Format:

```
{index.value}{query.value}{result.value}{query_type}[_m=<v>][_q=<v>][_r=<v>]
```

Prompt tags are only appended for dimensions that are not `NONE` (because NONE means no LLM was used). Examples:

```
NONE/NONE/NONE  + exact         → "000exact"
GEN/GEN/NONE    + exact         → "220exact_m=gpt_v1_q=gpt_v1"
CACHED/NONE/GEN + hybrid        → "102hybrid_m=gpt_v1_r=gpt_v1"
```

This string is used as the sub-folder name under `search-query/`, `search_result/`, `final_result/`, and `evaluation/`. Two runs with different prompt versions will never collide on disk.

---

## Experiment Grid (`process/pipeline.py`)

`run_experiment_grid(subpath)` replicates the legacy experiment design:

1. **Prime the cache**: one run with `(GENERATE, GENERATE, NONE)` + `EXACT` to populate `meta-aug/` and `query-aug/` caches.
2. **Grid**: for each of 4 query types, run these 8 baseline permutations using `CACHED` or `NONE` (not `GENERATE`):
   - (NONE, NONE, NONE)
   - (NONE, NONE, GENERATE)
   - (CACHED, NONE, NONE)
   - (CACHED, NONE, GENERATE)
   - (NONE, CACHED, NONE)
   - (NONE, CACHED, GENERATE)
   - (CACHED, CACHED, NONE)
   - (CACHED, CACHED, GENERATE)
3. **Compound**: calls `compound_results(subpath)` to aggregate all Average rows.

Total: 1 + (4 × 8) = **33 runs**.

`compound_results` reads every `evaluation/<config_str>/calculated_metrics.xlsx`, extracts the `"Average"` row from each, and writes `evaluation/compounded_results.xlsx` with a final `"Total Average"` row. Rows are sorted by query-type suffix then baseline prefix.

---

## Prompt System (`config/prompts.py`)

### File layout

```
data/prompts/<task>/<version>.txt           ← system prompt text
data/prompts/<task>/<version>.params.json   ← LLM call parameters
```

`task` is one of: `metadata`, `query`, `rerank`.

### `PromptSpec` (frozen dataclass)

```python
PromptSpec(task, version, system_prompt: str, params: dict)
```

`params` is the full `params.json` content **minus** any `text_ref` key (which is consumed during loading).

### `load_prompt(task, version) → PromptSpec`

1. Reads `<version>.params.json`.
2. Pops `text_ref` from params if present; uses it to find the `.txt` file from a *different* version.
3. Reads the `.txt` file and returns a `PromptSpec`.

This lets `son_v1` and `gem_v1` share the same Korean-language system prompt as `gpt_v1` without duplication.

### Existing prompt versions

Each version exists in all three task directories (`metadata/`, `query/`, `rerank/`).

| Version | Provider | Model | Notes |
|---|---|---|---|
| `gpt_v1` | `openai` | `gpt-4.1` | Standalone `.txt`; OpenAI-specific params (`response_format`, `presence_penalty`) |
| `son_v1` | `claude` | `claude-sonnet-4-5` | Standalone `.txt`; uses `tool_schema` for structured JSON output |
| `gem_v1` | `gemini` | `gemini-2.5-flash` | Standalone `.txt`; uses `response_schema` + `thinking_budget: 0` |
| `gem_v2` | `gemini` | `gemini-2.5-flash-lite` | Identical prompts to `gem_v1`; lighter/faster model for comparison |

### Adding a new prompt version

1. Create `data/prompts/<task>/<version>.params.json` with at minimum `model` and `provider`.
2. Either create a matching `<version>.txt`, or add `"text_ref": "<other_version>"` to reuse an existing prompt text.
3. Reference the version string in a custom spec or as the default override.

---

## Multi-Provider LLM Client (`module/connection/llm_client.py`)

### Dispatch

`chat_completion(**kwargs)` pops `provider` from kwargs (default `"openai"`) and routes to the correct backend. All three paths return an object with `.choices[0].message.content`.

### Provider-specific behavior

**OpenAI**
- Uses `openai.chat.completions.create(**kwargs)` unchanged.
- Retries on: `APIConnectionError`, `APITimeoutError`, `RateLimitError`, `InternalServerError`.
- Returns the native OpenAI response object directly.

**Claude (Anthropic)**
- Pops `messages`, `tool_schema`, `response_format` (silently dropped), `presence_penalty` (silently dropped).
- Splits system-role messages out of the message list; passes as top-level `system=` kwarg.
- If `tool_schema` is provided: calls with structured tool use (forces JSON schema output via `input_schema`).
- If no `tool_schema`: appends `{"role": "assistant", "content": "{"}` as an assistant prefill to coerce JSON output; prepends the recovered `{` to the raw text.
- Retries on: `APIConnectionError`, `APITimeoutError`, `RateLimitError`, `InternalServerError`.
- Wraps response in `_Response` duck-type to match OpenAI's `.choices[0].message.content` interface.

**Gemini**
- Uses `google.genai.Client.models.generate_content(...)` with a `GenerateContentConfig`.
- Defaults: `temperature=0.5`, `max_tokens=1000`, `response_mime_type="application/json"`, `thinking_budget=0`.
- `response_schema` (from params.json) is forwarded to `GenerateContentConfig` for SDK-level JSON schema enforcement — mirrors Claude's `tool_schema` approach.
- `thinking_budget=0` disables internal reasoning tokens, which on `gemini-2.5-flash` are enabled by default and share the same `max_output_tokens` budget as output tokens. Setting it to `0` ensures the full budget is available for output. Override per-task via `"thinking_budget"` in params.json (`-1` = automatic, positive int = cap).
- Automatic Function Calling (AFC) is explicitly disabled via `AutomaticFunctionCallingConfig(disable=True)`.
- After each call, checks `candidates[0].finish_reason`: if `MAX_TOKENS`, raises `LLMClientError` with a descriptive message rather than passing truncated text to the JSON parser.
- No retry; raises `LLMClientError` directly on any other exception.
- Wraps response in `_Response` duck-type.

### `LLMClientError`

Unified exception raised by all three branches after retries are exhausted. Augmenters catch it and re-raise as `AugmentationError`.

### LLM call logging

`configure_llm_logging(log_dir: Path)` sets a module-level directory (thread-safe). Every subsequent `chat_completion` call writes `<log_dir>/<model>_NNN.txt` containing: model name, call params, `[SYSTEM]` + `[USER]` message blocks, a `---` divider, and the raw response text. Counter is per-model, increments by reading existing files.

### Lazy singletons

`get_gpt_client()`, `get_anthropic_client()`, `get_gemini_client()` are `@lru_cache(maxsize=1)` — instantiated once per process.

### Retry decorator (`module/connection/retry.py`)

`@with_retry(attempts=3, initial_wait=2.0, backoff=2.0, retryable=(...))` — exponential backoff. Only retries exception types explicitly listed. Logs a WARNING on each failed attempt. Applied to `_openai_chat` and `_anthropic_inner`. Gemini calls are not retried.

---

## Augmenters (`module/augmentation/`)

All augmenters call `chat_completion` with `**prompt.params` (which includes `provider`, `model`, `temperature`, `max_tokens`, and provider-specific extras). All raise `AugmentationError` on any failure; callers apply their own fallback.

### Metadata augmenter (`metadata_augmenter.py`)

**`augment_document(data, prompt) → data`**

1. Extracts fields: `name`, `alternateName`, `description`, `keywords` from `data`.
2. JSON-encodes them; prepends a Korean instruction string asking for optimized search keywords.
3. Calls LLM; parses JSON response; reads `response["keywords"]` list.
4. Cleans and deduplicates: strips `"`, `\`, `/`, `\n`, `[`, `]`, `,` → spaces; collapses whitespace; `dict.fromkeys` deduplication.
5. Stores result as `data["augmeta"]` (a list of strings) and returns the modified `data` dict.

The Korean user prompt is hardcoded in `_user_message()` and asks the LLM to analyze the raw metadata JSON and produce optimized search keywords.

**Token budget note**: the metadata prompt instructs the model to generate exhaustively (5-10+ keywords per concept). Documents with many field names or rich descriptions can produce large outputs. Gemini `gem_v*` metadata params therefore use `max_tokens: 16384` — significantly higher than the query/rerank tasks — to prevent non-deterministic `MAX_TOKENS` truncation at lower values.

### Query augmenter (`module/augmentation/query_augmenter.py`)

**`augment_query(user_input, prompt) → str`**

Sends the raw multi-line query string to the LLM; returns the expanded multi-line keyword string. Raises `AugmentationError` on LLM error or bad JSON.

### Result reranker (`module/augmentation/result_reranker.py`)

**`rerank(user_query, search_result, prompt) → str`**

1. Builds user message: `"User Query:\n{query}\n\nCandidate Search Results:\n{result}"`.
2. Calls LLM; parses JSON `{"ranked_results": [{id, name, explanation}, ...]}`.
3. Returns a plain-text string of lines: `"ID: {id} Name: {name} expl: {explanation}"`.

This text format is consumed downstream by `module/io/response_parser.parse_result_to_excel`.

---

## ES Query Builder (`module/search/query_builder.py`)

**`build_query(query_text, query_type, target_fields=None, size=None) → dict`**

Default fields searched: `name`, `alternateName`, `description`, `keywords`, `augmeta`.
Default `_source` fields returned: `name`, `alternateName`, `description`, `keywords`.
Default size: 10.

### Query text parsing

Input is newline-delimited; each line is comma-split into keywords. Empty lines and empty keywords are ignored. Each non-empty line → one "row" of keyword alternatives.

### Query structure by type

**`exact` / `ngram`** — strict AND across rows:
```json
{"bool": {"must": [<row_clause>, <row_clause>, ...]}}
```

**`hybrid` / `hybrid_ngram`** — two-tier boosted:
```json
{
  "bool": {
    "should": [
      {"bool": {"must": [<all_row_clauses>], "boost": 10.0}},
      {"bool": {"should": [<all_individual_clauses>], "minimum_should_match": 1, "boost": 1.0}}
    ],
    "minimum_should_match": 1
  }
}
```
The strict tier (boost=10.0) rewards documents matching all rows. The loose tier (boost=1.0) ensures at least one keyword matches.

**N-gram variants** use `"type": "phrase"` on `multi_match` for keywords of 2+ characters. Single-character tokens fall back to standard `multi_match` to avoid noise.

Each row clause is `{"bool": {"should": [<multi_match>, ...], "minimum_should_match": 1}}`.

---

## Path Layout (`config/paths.py`)

All functions return `Path` objects only — no I/O. All constants are computed relative to `PROJECT_ROOT = Path(__file__).parent.parent`.

| Helper | Returns |
|---|---|
| `workspace_dir(name)` | `data/<name>/` |
| `json_dir(workspace)` | `<workspace>/json/` |
| `query_dir(workspace)` | `<workspace>/query/` |
| `meta_aug_dir(workspace, version)` | `<workspace>/meta-aug/<version>/` |
| `query_aug_dir(workspace, version)` | `<workspace>/query-aug/<version>/` |
| `search_query_dir(workspace, config_str)` | `<workspace>/search-query/<config_str>/` |
| `search_result_dir(workspace, config_str)` | `<workspace>/search_result/<config_str>/` |
| `final_result_dir(workspace, config_str)` | `<workspace>/final_result/<config_str>/` |
| `evaluation_dir(workspace)` | `<workspace>/evaluation/` |
| `evaluation_run_dir(workspace, config_str)` | `<workspace>/evaluation/<config_str>/` |
| `llm_log_dir(workspace)` | `<workspace>/logs/llm/` |

Constants: `BASE_SOURCE_DIR = data/base_source/`, `DEFAULT_JSON_XLSX`, `DEFAULT_QUERY_XLSX`.

`WORKSPACE_SUBDIRS = ("json", "query", "source")` — created at setup time. Other subdirs (`meta-aug/`, `search-query/`, etc.) are created on first use (`mkdir(parents=True, exist_ok=True)`).

---

## Workspace Setup (`process/setup_workspace.py`)

**`create_and_populate(name, json_xlsx, query_xlsx, json_has_header=False, query_has_header=False)`**

1. Creates `data/<name>/json/`, `data/<name>/query/`, `data/<name>/source/`.
2. Copies the two xlsx files into `source/`.
3. Calls `json_loader.load_from_excel` → writes one JSON file per row to `json/`.
4. Calls `query_loader.load_from_excel` → writes `Q<id>.txt` files to `query/`.
5. Attaches file logging after the workspace directory is created.

---

## Grading and Metrics (`module/evaluation/`)

### Ground-truth ID encoding rule

A 6-digit document ID is "correct" for query `N` if its first four digits equal `1{N:02d}1`. Example: query 5 expects IDs starting with `10511`. The rule is implemented in `grader.is_correct(result_id, query_id)`.

```python
expected_prefix = f"1{query_id:02d}1"
return 1 if str(int(result_id))[:4] == expected_prefix else 0
```

### `compile_graded_results(folder, top_k=0) → DataFrame`

Reads every `.xlsx` in `final_result/<config_str>/`, grades each row, returns a DataFrame with columns `Query, ID1..IDk, R1..Rk`. `top_k=0` auto-detects k from the longest file.

### `calculate_metrics(graded_results, total_relevant, k) → dict`

Config constants (in `config/settings.py`): `EVAL_TOP_K = 5`, `EVAL_TOTAL_RELEVANT = 3`.

Outputs: `Accuracy`, `Recall`, `F1`, `RR` (Reciprocal Rank), `DCG`, `AP` (Average Precision), `nDCG`.

---

## Response Parser (`module/io/response_parser.py`)

**`parse_result_to_excel(content, save_dir, name) → Path`**

Parses the reranker's text output with regex:
```
ID: <id> Name: <name> expl: <explanation>
```
For each match, performs an ES `get` call to retrieve the document's `url` field. Writes `<save_dir>/<name>.xlsx` with columns `ID, Name, URL, Explanation`. Always writes the file — headers only if no rows matched.

URL lookup failures are logged as WARNING and written as `"N/A"`. ES `get` calls are retried on `ConnectionError` / `ConnectionTimeout`.

---

## Settings (`config/settings.py`)

```python
ES_URL             = "http://localhost:9200"
ES_REQUEST_TIMEOUT = 30
ES_VERIFY_CERTS    = False
ES_INDEX_NAME      = "new-test01"
EVAL_TOP_K         = 5
EVAL_TOTAL_RELEVANT = 3
```

---

## Elasticsearch Index (`module/index/elastic_index.py`)

- **`setup_index(name, recreate=False)`** — ensures the index exists; if `recreate=True`, deletes first.
- **`index_document(name, doc_id, data)`** — indexes one document dict.
- **`refresh_index(name)`** — forces an ES refresh so newly indexed docs are immediately searchable.

ES client is a pinged singleton from `module/connection/elasticsearch_client.get_es_client()`.

---

## File Discovery (`module/io/file_finder.py`)

**`find_files_by_extension(folder, ext, sort=True) → list[Path]`**

Returns naturally-sorted absolute paths matching `*.{ext}` under `folder`. Natural sort handles numeric filenames correctly (e.g., `Q9.txt` before `Q10.txt`).

---

## Tests (`tests/`)

All tests are unit-only — no Elasticsearch, no network, no LLM calls.

| File | What it covers |
|---|---|
| `test_file_finder.py` | Natural-sort behavior of file discovery |
| `test_grader.py` | The `1<NN>1XX` ground-truth rule edge cases |
| `test_metrics.py` | Hand-checked Precision/Recall/F1/RR/DCG/AP/nDCG values |
| `test_query_builder.py` | Structural shape of generated ES bool queries |
| `test_run_config.py` | `config_str` encodes prompt versions; no folder collisions |
| `test_augmenters.py` | Augmenter behavior (mocked LLM responses) |
| `test_llm_client.py` | LLM client dispatch and error handling (mocked) |
| `test_prompts.py` | Prompt loading, `text_ref` resolution |

Run with: `pytest` from the project root.

**Diagnostic script** (`tests/diag_gemini_metadata.py`): not a pytest test — a standalone script that makes a real Gemini API call for a single document and prints `usage_metadata` (prompt/output/thoughts token counts) and `finish_reason`. Run with `python tests/diag_gemini_metadata.py` to investigate MAX_TOKENS issues without going through the full pipeline.

---

## Important Implementation Notes

- **`json_utils.py` does not exist.** The current augmenters (`metadata_augmenter.py`, `result_reranker.py`) call `json.loads(raw)` directly. If the LLM returns malformed JSON, they raise `AugmentationError` immediately rather than attempting boundary-scan recovery. Any future JSON normalization helper should be implemented and integrated at that point.

- **Augmentation caching is version-keyed.** `meta-aug/<version>/` and `query-aug/<version>/` partition cached augmentations by prompt version, so switching from `gpt_v1` to `son_v1` never reads stale cache.

- **`compound_results` is idempotent.** It reads existing `calculated_metrics.xlsx` files and rewrites `compounded_results.xlsx`. Running it multiple times on the same workspace is safe.

- **Claude assistant prefill.** When calling Claude without a `tool_schema`, the dispatcher appends `{"role": "assistant", "content": "{"}` to force JSON output. The recovered response prepends `{` to `raw.content[0].text`. This is fragile for responses that do not open with `{` — `tool_schema` mode is more reliable.

- **Gemini has no retry.** Unlike OpenAI and Claude which have 3-attempt exponential backoff, Gemini errors are caught and immediately re-raised as `LLMClientError`. `finish_reason=MAX_TOKENS` is also treated as an error so truncated JSON never reaches the parser — increase `max_tokens` in the relevant `params.json` if hit.

- **Gemini 2.5 Flash thinking tokens.** `gemini-2.5-flash` enables internal "thinking" by default, and those tokens count against the same `max_output_tokens` budget as visible output. All `gem_v*` params files explicitly set `"thinking_budget": 0` to prevent the model from silently consuming the output budget with reasoning steps on structured JSON tasks.
