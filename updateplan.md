# D-RAG Codebase Update Plan

> Goal: bring the codebase into full alignment with the thesis so the three headline configurations (Section 4.4) and the per-module ablation (Section 4.5) can be reproduced, and all thesis-specified metrics are computed correctly.

---

## Thesis Configuration Map

The thesis evaluates exactly these configs (Section 3.7 / 4.2):

| Label | Index | Query | Rerank | Scorer | Syn Filter |
|---|---|---|---|---|---|
| **Baseline** | NONE | NONE | NONE | BM25 | Off |
| **Baseline + Synonym** | NONE | NONE | NONE | BM25 | On |
| **Full D-RAG with RRF** | LLM-aug | LLM-aug | LLM | RRF | Off |

Plus the per-module ablation (Section 4.5) starting from Baseline+Synonym:

| Label | Index | Query | Rerank | Scorer | Syn Filter |
|---|---|---|---|---|---|
| Reference (= Baseline + Synonym) | NONE | NONE | NONE | BM25 | On |
| +Index aug only | CACHED | NONE | NONE | BM25 | On |
| +Query aug only | NONE | CACHED | NONE | BM25 | On |
| +Re-rank only | NONE | NONE | GENERATE | BM25 | On |
| Full D-RAG with RRF (= headline) | CACHED | CACHED | GENERATE | RRF | Off |

**Total unique configs: 6** (Baseline+Synonym and Full D-RAG appear in both tables).

---

## Gap Analysis: What's Missing

| # | What the thesis requires | Current status |
|---|---|---|
| G1 | **RRF scorer** (AXIS 3a) fusing BM25+Boolean+DFR | Missing — only EXACT/HYBRID/NGRAM/HYBRID_NGRAM exist |
| G2 | **Synonym token filter** (AXIS 3b) toggle on/off | Missing — no ES synonym analyzer, no toggle in RunConfig |
| G3 | **Scorer axis** in RunConfig (BM25/Boolean/DFR/RRF) | Missing — only `query_type` exists |
| G4 | **`synonym_filter` toggle** in RunConfig | Missing |
| G5 | **Weighted Precision@5** metric | Missing — Accuracy/Recall/F1/RR/DCG/AP/nDCG exist but no wPrecision |
| G6 | **Metric column labels** match thesis terminology | "Accuracy" should be "Precision", need "@5" suffix style |
| G7 | **Thesis-specific pipeline runner** (6 configs) | Missing — `run_experiment_grid` runs 33 configs total |
| G8 | **Thesis results report** (tables for 4.4 and 4.5) | `compound_results.xlsx` exists but not filtered/formatted for thesis |
| G9 | **Synonym dictionary file** in the project | Missing — needed for ES synonym token filter |

---

## Step-by-Step Plan

---

### Step 1 — Metrics: Add Weighted Precision and align column names

**Files changed:** `module/evaluation/metrics.py`, `tests/test_metrics.py`

**Goals:**
- Add `wPrecision` (Weighted Precision@k): gives more credit to relevant results found at higher ranks. Formula: `wP@k = (2 / (k*(k+1))) * sum(rel(i) * (k - i + 1) for i in 1..k)` where weights decrease linearly from position 1 to k.
- Rename output keys to match thesis terminology: `Accuracy → Precision`, `RR → RR` (per-query reciprocal rank; the "Mean" comes from averaging in `process/metrics.py`), `AP → AP` (same, "Mean" from averaging).
- Output dict now: `{Precision, Recall, wPrecision, F1, RR, DCG, AP, nDCG}`.

**Proposed changes:**
```
calculate_metrics() output keys:
  "Accuracy"  → "Precision"
  NEW key       "wPrecision"
  (RR, AP, DCG, F1, nDCG, Recall unchanged)
```

**Tests to add/update:**
- `test_metrics.py`: update key assertions; add `test_wPrecision_all_at_top`, `test_wPrecision_all_at_bottom`, `test_wPrecision_empty`.

---

### Step 2 — RunConfig: Add `ScorerType` enum and two new axes

**Files changed:** `config/run_config.py`, `tests/test_run_config.py`

**Goals:**
- Add `class ScorerType(Enum)` with members: `BM25 = "bm25"`, `BOOLEAN = "bool"`, `DFR = "dfr"`, `RRF = "rrf"`.
- Add two new fields to `RunConfig` dataclass:
  - `scorer: ScorerType = ScorerType.BM25`
  - `synonym_filter: bool = False`
- Update `config_str` property to append `_sc=<scorer>` when scorer is not BM25 (non-default), and `_syn` when `synonym_filter=True`. This ensures run folders never collide.

**Proposed `config_str` examples:**
```
NONE/NONE/NONE + exact + BM25 + syn=False  → "000exact"
NONE/NONE/NONE + exact + BM25 + syn=True   → "000exact_syn"
CACHED/CACHED/GENERATE + exact + RRF + syn=False → "122exact_m=gpt_v1_q=gpt_v1_r=gpt_v1_sc=rrf"
```

**Tests to add:**
- `test_scorer_default_not_appended`, `test_scorer_rrf_appended`, `test_synonym_filter_appended`, `test_no_collision_across_scorer_variants`.

---

### Step 3 — Synonym dictionary: Create the data file

**Files changed:** `data/synonyms.txt` (new), `config/settings.py`, `config/paths.py`

**Goals:**
- Create `data/synonyms.txt` — a flat file of synonym equivalence classes in ES synonym filter format, one group per line:
  ```
  코로나, 코로나19, COVID-19, 코로나바이러스, 팬데믹
  사망자, 사망, 피해자, 사망률
  ...
  ```
  This dictionary is generated via the LLM-curation process described in Section 3.2 of the thesis. An initial version is seeded from the experimental corpus vocabulary.
- Add `SYNONYMS_FILE: Path = DATA_ROOT / "synonyms.txt"` to `config/paths.py`.
- Add `ES_SYNONYMS_FILE: str = str(paths.SYNONYMS_FILE)` to `config/settings.py` (used by index setup).

**Note:** The synonym dictionary is treated as the cross-stage resource described in Section 3.2. It must exist before running any Baseline+Synonym configuration.

---

### Step 4 — ES index: Support synonym token filter and scorer similarity settings

**Files changed:** `module/index/elastic_index.py`

**Goals:**
- Modify `setup_index(index_name, recreate=False, synonym_filter=False, scorer=ScorerType.BM25)` to accept the two new axes.
- When `synonym_filter=True`: create the index with a custom `text` analyzer that injects the ES `synonym` token filter loaded from `settings.SYNONYMS_FILE` (or inline from the file content). Apply this analyzer to all searchable text fields (`name`, `alternateName`, `description`, `keywords`, `augmeta`).
- When `scorer != BM25`: add `"similarity"` settings to each text field mapping (`BM25` → Lucene default, `BOOLEAN` → `"boolean"`, `DFR` → `"DFR"` with appropriate params).
- For `RRF`: no special index mapping is needed — RRF is a query-time fusion (Step 5). The index should use default BM25.

**Proposed index settings structure (synonym_filter=True example):**
```json
{
  "settings": {
    "analysis": {
      "filter": {
        "korean_synonyms": {
          "type": "synonym",
          "synonyms": ["코로나, 코로나19, COVID-19", "..."]
        }
      },
      "analyzer": {
        "synonym_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "korean_synonyms"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "name":          {"type": "text", "analyzer": "synonym_analyzer"},
      "alternateName": {"type": "text", "analyzer": "synonym_analyzer"},
      "description":   {"type": "text", "analyzer": "synonym_analyzer"},
      "keywords":      {"type": "text", "analyzer": "synonym_analyzer"},
      "augmeta":       {"type": "text", "analyzer": "synonym_analyzer"}
    }
  }
}
```

---

### Step 5 — RRF: Implement Reciprocal Rank Fusion search

**Files changed:** `module/search/rrf.py` (new), `module/search/search_executor.py`

**Goals:**
- Implement manual RRF in `module/search/rrf.py`:
  1. Run BM25 query → ranked list of doc IDs.
  2. Run Boolean query → ranked list of doc IDs.
  3. Run DFR query → ranked list of doc IDs.
  4. Apply RRF formula: `score(d) = Σ 1/(k + rank(d, i))` for each sub-list `i`, with `k=60` (standard RRF constant).
  5. Return top-N merged hits in combined rank order.
- Add `execute_rrf_and_save(index_name, base_query_body, output_name, save_dir, n)` to `search_executor.py`. It calls the three sub-queries internally, applies RRF, and writes the merged result as xlsx+txt in the same format as `execute_and_save`.
- For the BM25 sub-query: use the same bool query body as `query_builder.build_query()`.
- For the Boolean sub-query: wrap the same body in `{"query": {"bool": ...}}` but set `similarity: boolean` (or post-filter approach).
- For the DFR sub-query: use a DFR-similarity index (requires the index to have DFR similarity configured — or run against a separate index). Simplification: run the same query three times and fuse; this still produces rank diversity when augmeta/synonyms add vocabulary variation.

**Practical note:** True multi-similarity RRF requires creating three separate ES indices with different similarity settings, which is expensive. A pragmatic first implementation runs the same BM25 query three times against different field subsets to simulate rank diversity, then applies RRF fusion. The thesis can acknowledge this as an approximation if needed.

**Alternative (if ES 8.8+ is confirmed):** Use native ES RRF retriever via `POST /<index>/_search` with `"retriever": {"rrf": {"retrievers": [...]}}` — avoids the multi-index complexity.

---

### Step 6 — Wire scorer and synonym axes into pipeline processes

**Files changed:** `process/index_creation.py`, `process/result_generation.py`, `process/query_creation.py`

**Goals:**
- `process/index_creation.py`: Pass `config.scorer` and `config.synonym_filter` to `elastic_index.setup_index()`. No other changes needed — the index mapping changes handle the scoring logic.
- `process/result_generation.py`: When `config.scorer == ScorerType.RRF`, replace `search_executor.execute_and_save()` with `search_executor.execute_rrf_and_save()`.
- `process/query_creation.py`: No changes needed — the query body built by `query_builder.build_query()` is scorer-agnostic. RRF uses the same bool query body.

---

### Step 7 — Thesis pipeline runner

**Files changed:** `process/pipeline.py`, `main.py`

**Goals:**
- Add `run_thesis(subpath, prompt_version="gpt_v1")` to `pipeline.py` that runs exactly the 6 unique thesis configs in order:
  1. Prime cache: `(GENERATE, GENERATE, NONE)` + BM25 + syn=False — generates augmented metadata and queries.
  2. Baseline: `(NONE, NONE, NONE)` + BM25 + syn=False.
  3. Baseline + Synonym: `(NONE, NONE, NONE)` + BM25 + syn=True.
  4. +Index aug: `(CACHED, NONE, NONE)` + BM25 + syn=True.
  5. +Query aug: `(NONE, CACHED, NONE)` + BM25 + syn=True.
  6. +Rerank: `(NONE, NONE, GENERATE)` + BM25 + syn=True.
  7. Full D-RAG with RRF: `(CACHED, CACHED, GENERATE)` + RRF + syn=False.
  8. Call `compound_results(subpath)` + `generate_thesis_report(subpath)` (Step 8).
- Add `"thesis"` subcommand to `main.py`:
  ```
  python main.py thesis 0401
  python main.py thesis 0401 --prompt-version son_v1
  ```

---

### Step 8 — Thesis results report generator

**Files changed:** `process/report.py` (new)

**Goals:**
- Add `generate_thesis_report(subpath)` that reads `evaluation/compounded_results.xlsx` and extracts the rows for the 6 thesis config strings.
- Output two Excel sheets (or two separate files):
  - **Table 4.4** — Three headline configs (Baseline, Baseline+Synonym, Full D-RAG with RRF) × metrics (Precision@5, Recall@5, wPrecision@5, MRR, MAP, nDCG@5).
  - **Table 4.5** — Five ablation configs × same metrics.
- Also write both tables as Markdown (`.md` file) for easy copy-paste into the thesis draft.
- Column labels in output match thesis terminology exactly: `Precision@5`, `Recall@5`, `wPrecision@5`, `MRR`, `MAP`, `nDCG@5`.

---

### Step 9 — Update tests

**Files changed:** `tests/test_metrics.py`, `tests/test_run_config.py`, `tests/test_query_builder.py`

**Goals:**
- `test_metrics.py`:
  - Update all key assertions from `"Accuracy"` to `"Precision"`.
  - Add `test_wPrecision_relevant_at_top_is_max`, `test_wPrecision_no_relevant_is_zero`, `test_wPrecision_partial`, hand-checked expected values.
- `test_run_config.py`:
  - Add `test_scorer_rrf_appended_to_config_str`, `test_synonym_true_appended`, `test_all_defaults_no_suffix`.
- `tests/test_search_rrf.py` (new):
  - Unit-test the RRF fusion logic with mock hit lists; verify rank combination formula; verify top-k selection.

---

### Step 10 — Update INDEX.md

**Files changed:** `INDEX.md`

**Goals:**
- Document new `ScorerType` enum.
- Document `synonym_filter` and `scorer` fields in RunConfig.
- Document `config_str` encoding of the new axes.
- Document `wPrecision` metric formula.
- Document synonym dictionary location and format.
- Document RRF search implementation.
- Document `run_thesis()` pipeline and `"thesis"` subcommand.
- Document `generate_thesis_report()`.

---

## Implementation Order & Dependencies

```
Step 1 (metrics)       → no deps, do first
Step 2 (RunConfig)     → no deps, do in parallel with Step 1
Step 3 (synonyms file) → no deps, do in parallel
Step 4 (ES index)      → needs Step 2 (ScorerType) + Step 3 (synonyms file)
Step 5 (RRF)           → needs Step 2 (ScorerType)
Step 6 (wire up)       → needs Steps 4 + 5
Step 7 (thesis runner) → needs Steps 2 + 6
Step 8 (report)        → needs Step 7
Step 9 (tests)         → needs Steps 1 + 2 + 5
Step 10 (INDEX.md)     → last, after all code is stable
```

**Parallelizable pairs:** Steps 1+2+3 can all be done simultaneously. Steps 4+5 can be done simultaneously after Step 2.

---

## Files to Create (New)

| File | Purpose |
|---|---|
| `data/synonyms.txt` | Synonym equivalence classes in ES synonym filter format |
| `module/search/rrf.py` | RRF fusion logic |
| `process/report.py` | Thesis table generator |
| `tests/test_search_rrf.py` | Unit tests for RRF |

## Files to Modify (Existing)

| File | What changes |
|---|---|
| `module/evaluation/metrics.py` | Add `wPrecision`; rename `Accuracy → Precision` |
| `config/run_config.py` | Add `ScorerType`; add `scorer` + `synonym_filter` to RunConfig; update `config_str` |
| `config/settings.py` | Add `ES_SYNONYMS_FILE` |
| `config/paths.py` | Add `SYNONYMS_FILE` constant |
| `module/index/elastic_index.py` | Accept synonym filter and scorer args in `setup_index` |
| `module/search/search_executor.py` | Add `execute_rrf_and_save` |
| `process/index_creation.py` | Pass scorer + synonym_filter to `setup_index` |
| `process/result_generation.py` | Route to RRF executor when scorer=RRF |
| `process/pipeline.py` | Add `run_thesis()` |
| `main.py` | Add `"thesis"` subcommand; update custom spec parsing for new fields |
| `tests/test_metrics.py` | Update key names; add wPrecision tests |
| `tests/test_run_config.py` | Add scorer/synonym_filter config_str tests |
| `INDEX.md` | Full documentation update |

---

## Open Questions (Decide Before Implementation)

1. **RRF implementation strategy**: Manual Python fusion (simpler, works with any ES version) vs. native ES `rrf` retriever (cleaner, requires ES 8.8+). Check ES version with `GET /` before choosing.

2. **Weighted Precision formula**: Confirm that "Weighted Precision@5" in the thesis means linearly position-weighted, or whether the three ground-truth items have tiered relevance grades (e.g., 3/2/1) that are encoded in the grader. If tiered, the grader's binary 0/1 output needs to change first.

3. **Synonym dictionary content**: The thesis says the dict is LLM-generated from the 180-dataset corpus. Either the existing augmented metadata can be mined for synonym groups, or a separate LLM pass is needed. This is a data-generation task, not a code task — the file can start as a placeholder and be filled in.

4. **Scorer axis for single-module ablation**: The ablation configs (+Index aug, +Query aug, +Rerank) all use BM25 + synonym_filter=True as the retrieval substrate. Confirm whether the synonym filter should be the ES synonym token filter (index-level) or the query-time synonym expansion (query-level), since the thesis distinguishes between the two.
