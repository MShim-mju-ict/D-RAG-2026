# D-RAG

Korean dataset retrieval pipeline: Elasticsearch indexing + LLM-driven metadata/query augmentation + reranking + IR-metric evaluation.

## Quick start

```bash
python main.py setup test0506              # uses data/base_source/{json,queries}.xlsx
python main.py run test0506
python main.py custom test0506 path/to/spec.json
python main.py compound test0506
```

To override the default fixtures, pass two positional paths:
`python main.py setup <name> path/to/json.xlsx path/to/queries.xlsx`.

Per-run logs land in `data/<workspace>/logs/<timestamp>.log`.

## Directory map

```
config/           run-time settings: paths, prompts, secrets, logging
process/          orchestration of the 5-step pipeline + workspace setup
module/
  augmentation/   LLM augmenters (metadata, query, rerank)
  connection/     ES + LLM clients, retry decorator
  data_setup/     workspace + Excel loaders
  evaluation/     grading + IR metrics
  index/          ES index lifecycle
  io/             file discovery + reranker output parser
  search/         ES query construction + execution
data/
  base_source/    canonical source xlsx files (json.xlsx, queries.xlsx) used as setup defaults
  prompts/        <task>/<version>.{txt, params.json}
  <name>/         per-experiment workspace (json/, query/, source/, logs/, …)
tests/            pytest unit tests
```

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

#### `prompts.py`
- **`load_prompt(task, version)`** — input: task name + version string; output: `PromptSpec` (system text + LLM params).
- **`list_prompts(task)`** — input: task name; output: sorted list of available version strings.

#### `run_config.py`
- **`RunConfig`** dataclass; **`config_str`** property → unique per-run identifier embedding baseline modes, query type, and prompt versions.

#### `logging_setup.py`
- **`attach_file_log(workspace)`** — input: workspace path; output: log file path; mirrors INFO+ records to `<workspace>/logs/<timestamp>.log`.

#### `settings.py`
- Constants: `ES_URL`, `ES_INDEX_NAME`, `EVAL_TOP_K`, `EVAL_TOTAL_RELEVANT`, etc.

#### `secrets.py` / `secrets.example.py`
- API keys (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`) and ES credentials. `secrets.py` is gitignored.

### `process/`

#### `pipeline.py`
- **`run_all(config)`** — input: a `RunConfig`; output: none; runs the 5 pipeline steps and aborts on first failure.
- **`run_experiment_grid(subpath)`** — input: workspace name; output: none; runs the legacy 33-config grid + compound.
- **`run_custom(subpath, configs)`** — input: workspace name + iterable of `RunConfig`; output: none; runs each config + compound.
- **`compound_results(subpath)`** — input: workspace name; output: none; writes `evaluation/compounded_results.xlsx` aggregating all per-config Average rows.

#### `setup_workspace.py`
- **`create_and_populate(name, json_xlsx, query_xlsx, json_has_header=True, query_has_header=False)`** — input: workspace name + two Excel paths; output: workspace `Path`; creates the dir, copies sources, writes per-row `json/` and `query/` files.

#### `index_creation.py` (step 1)
- **`run(config)`** — input: `RunConfig`; output: none; (re)builds the ES index from `json/` documents, optionally LLM-augmenting metadata.

#### `query_creation.py` (step 2)
- **`run(config)`** — input: `RunConfig`; output: none; converts each `query/<id>.txt` into an ES bool-query JSON in `search-query/<config_str>/`.

#### `result_generation.py` (step 3)
- **`run(config)`** — input: `RunConfig`; output: none; executes the saved queries, optionally LLM-reranks results, writes `final_result/<config_str>/<id>.xlsx`.

#### `evaluation.py` (step 4)
- **`run(config)`** — input: `RunConfig`; output: none; grades final results into `evaluation/<config_str>/graded.xlsx` and snapshots prompt versions.

#### `metrics.py` (step 5)
- **`run(config)`** — input: `RunConfig`; output: none; computes per-query IR metrics into `evaluation/<config_str>/calculated_metrics.xlsx`.

### `module/connection/`

#### `elasticsearch_client.py`
- **`get_es_client()`** — input: none; output: a pinged `Elasticsearch` singleton.

#### `llm_client.py`
- **`chat_completion(**kwargs)`** — input: chat-completion kwargs (incl. optional `provider`); output: provider's response object; dispatches to OpenAI today, stubs Gemini/Claude for future.
- **`get_gpt_client()`** — input: none; output: OpenAI client singleton.

#### `retry.py`
- **`with_retry(*, attempts, initial_wait, backoff, retryable)`** — input: retry policy; output: decorator that retries the wrapped fn on the listed exceptions with exponential backoff.

### `module/augmentation/`

#### `metadata_augmenter.py`
- **`augment_document(data, prompt)`** — input: a parsed JSON doc + `PromptSpec`; output: same dict with an `augmeta` keyword list added.

#### `query_augmenter.py`
- **`augment_query(user_input, prompt)`** — input: multi-line user query + `PromptSpec`; output: expanded multi-line keyword string.

#### `result_reranker.py`
- **`rerank(user_query, search_result, prompt)`** — input: original query + raw ES dump + `PromptSpec`; output: legacy-format reranked text (`ID: ... Name: ... expl: ...`).

#### `exceptions.py`
- **`AugmentationError`** — sentinel raised by augmenters on any failure.

### `module/data_setup/`

- **`workspace_builder.create_workspace(name)`** — input: workspace name; output: workspace `Path`; creates `data/<name>/` with the required subdirs (errors if it exists).
- **`json_loader.load_from_excel(workspace, excel_path, skip_header=True)`** — input: workspace + Excel path; output: count of files written to `<workspace>/json/`.
- **`query_loader.load_from_excel(workspace, excel_path, skip_header=False)`** — input: workspace + Excel path; output: count of `Q<id>.txt` files written to `<workspace>/query/`.

### `module/evaluation/`

#### `grader.py`
- **`is_correct(result_id, query_id)`** — input: doc ID + query number; output: 1 if doc ID matches the `1<NN>1XX` ground-truth rule, else 0.
- **`compile_graded_results(folder, top_k=0)`** — input: `final_result/<config>/`; output: DataFrame with columns `Query, ID1..IDk, R1..Rk`.

#### `metrics.py`
- **`calculate_metrics(graded_results, total_relevant, k)`** — input: list of 0/1 grades + relevance count + cutoff; output: dict with Accuracy/Recall/F1/RR/DCG/AP/nDCG.
- **`calculate_idcg(total_relevant, k)`** — input: relevance count + cutoff; output: ideal DCG value.

### `module/index/elastic_index.py`
- **`setup_index(name, recreate=False)`** — input: ES index name + recreate flag; output: none; ensures the index exists (drops first if `recreate`).
- **`index_document(name, doc_id, data)`** — input: index name + doc id + payload; output: none.
- **`refresh_index(name)`** — input: index name; output: none; forces a refresh so new docs are searchable.

### `module/io/`

#### `file_finder.py`
- **`find_files_by_extension(folder, ext, sort=True)`** — input: folder + extension; output: naturally-sorted list of absolute file paths.

#### `response_parser.py`
- **`parse_result_to_excel(content, save_dir, name)`** — input: reranker output text + dest dir + base name; output: written Excel path with columns ID, Name, URL, Explanation.

### `module/search/`

#### `query_builder.py`
- **`build_query(query_text, query_type, target_fields=None, size=None)`** — input: keyword text + `QueryType`; output: ES bool-query dict.

#### `search_executor.py`
- **`execute_and_save(index_name, query, output_name, save_dir)`** — input: index + query dict + output name + folder; output: list of hit dicts (also writes `<name>.xlsx` and `<name>.txt`).

## Tests

Run `pytest` from the project root. Tests are unit-only (no ES, no network):

| File | Pins |
|------|------|
| `test_file_finder.py` | natural-sort behavior of file discovery |
| `test_grader.py` | the `1<NN>1XX` ground-truth rule |
| `test_metrics.py` | hand-checked Precision/Recall/F1/RR/DCG/AP/nDCG values |
| `test_query_builder.py` | structural shape of generated ES queries |
| `test_run_config.py` | `config_str` includes prompt versions (no folder collisions) |

## Custom batch spec format

`python main.py custom <workspace> <spec.json>` accepts a JSON array:

```json
[
  {"index": "GENERATE", "query": "GENERATE", "result": "NONE", "query_type": "exact"},
  {"index": "CACHED",   "query": "NONE",     "result": "GENERATE", "query_type": "hybrid",
   "metadata_prompt": "v1", "query_prompt": "v2", "rerank_prompt": "v1"}
]
```

`index`/`query`/`result` ∈ `{"NONE", "CACHED", "GENERATE"}`, `query_type` ∈ `{"exact", "hybrid", "ngram", "hybrid_ngram"}`, prompt fields default to `"v1"`.

## Adding a new LLM provider

1. Drop the API key into `config/secrets.py`.
2. Implement the branch in `module/connection/llm_client.chat_completion` (replace the `NotImplementedError`).
3. Set `"provider": "gemini"` (or `"claude"`) in the relevant `data/prompts/<task>/<version>.params.json`.
