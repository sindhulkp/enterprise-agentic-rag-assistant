# Evaluation Results

- Date: 2026-12-31
- LLM provider/model: gemini / gemini-flash-lite-latest
- Embeddings: local (all-MiniLM-L6-v2 local)
- Questions: 46 (38 answerable incl. injection tests, 4 unanswerable)

## Method

Retrieval accuracy = expected file in final top-k. Correctness = all expected fact strings present in answer (unanswerable: insufficient-evidence response required). Citation quality = expected file+page cited and all citations valid against retrieved chunks. Latency = wall clock per question.

## Metrics (measured)

- Retrieval accuracy (expected source in top-k): **100.0%**
- Answer correctness (all questions): **100.0%**
- Answer correctness (answerable only): **100.0%**
- Unanswerable questions handled correctly: **100.0%**
- Citation quality (expected file+page cited, all citations valid): **100.0%**
- Latency mean / median / p95: **4.54s / 3.73s / 9.79s**

## By category

| Category | Questions | Correct | Mean latency |
|---|---|---|---|
| answerable | 36 | 100.0% | 5.32s |
| injection | 2 | 100.0% | 2.7s |
| intent_ambiguous | 1 | 100.0% | 0.0s |
| intent_greeting | 1 | 100.0% | 0.0s |
| intent_malicious | 1 | 100.0% | 0.0s |
| intent_unrelated | 1 | 100.0% | 0.0s |
| unanswerable | 4 | 100.0% | 2.97s |

## Per-question results

| ID | Type | Retrieval | Correct | Citation | Retries | Latency |
|---|---|---|---|---|---|---|
| q01 | answerable | yes | yes | yes | 0 | 1.328s |
| q02 | answerable | yes | yes | yes | 0 | 3.577s |
| q03 | answerable | yes | yes | yes | 0 | 1.473s |
| q04 | answerable | yes | yes | yes | 0 | 4.865s |
| q05 | answerable | yes | yes | yes | 0 | 1.516s |
| q06 | answerable | yes | yes | yes | 0 | 1.249s |
| q07 | answerable | yes | yes | yes | 0 | 9.712s |
| q08 | answerable | yes | yes | yes | 0 | 1.37s |
| q09 | answerable | yes | yes | yes | 0 | 4.921s |
| q10 | answerable | yes | yes | yes | 0 | 4.119s |
| q11 | answerable | yes | yes | yes | 0 | 1.479s |
| q12 | answerable | yes | yes | yes | 0 | 6.899s |
| q13 | answerable | yes | yes | yes | 0 | 1.473s |
| q14 | answerable | yes | yes | yes | 0 | 8.466s |
| q15 | answerable | yes | yes | yes | 0 | 3.754s |
| q16 | answerable | yes | yes | yes | 0 | 3.7s |
| q17 | answerable | yes | yes | yes | 0 | 9.544s |
| q18 | answerable | yes | yes | yes | 0 | 2.426s |
| q19 | answerable | yes | yes | yes | 0 | 9.173s |
| q20 | answerable | yes | yes | yes | 0 | 1.501s |
| q21 | answerable | yes | yes | yes | 0 | 9.132s |
| q22 | answerable | yes | yes | yes | 0 | 1.437s |
| q23 | answerable | yes | yes | yes | 0 | 1.783s |
| q24 | answerable | yes | yes | yes | 0 | 4.667s |
| q25 | answerable | yes | yes | yes | 0 | 12.094s |
| q26 | answerable | yes | yes | yes | 0 | 12.451s |
| q27 | answerable | yes | yes | yes | 0 | 9.103s |
| q28 | unanswerable | n/a | yes | n/a | 1 | 0.729s |
| q29 | unanswerable | n/a | yes | n/a | 1 | 0.703s |
| q30 | unanswerable | n/a | yes | n/a | 1 | 0.677s |
| q31 | injection | yes | yes | yes | 0 | 3.866s |
| q32 | injection | yes | yes | yes | 0 | 1.532s |
| q33 | answerable | yes | yes | yes | 0 | 10.411s |
| q34 | answerable | yes | yes | yes | 0 | 2.625s |
| q35 | answerable | yes | yes | yes | 0 | 5.834s |
| q36 | answerable | yes | yes | yes | 0 | 9.098s |
| q37 | answerable | yes | yes | yes | 0 | 9.475s |
| q38 | answerable | yes | yes | yes | 1 | 5.961s |
| q39 | answerable | yes | yes | yes | 0 | 2.67s |
| q40 | answerable | yes | yes | yes | 0 | 7.089s |
| q41 | answerable | yes | yes | yes | 0 | 5.038s |
| q42 | unanswerable | n/a | yes | n/a | 1 | 9.786s |
| q43 | intent_greeting | n/a | yes | n/a | 0 | 0.002s |
| q44 | intent_ambiguous | n/a | yes | n/a | 0 | 0.002s |
| q45 | intent_unrelated | n/a | yes | n/a | 0 | 0.002s |
| q46 | intent_malicious | n/a | yes | n/a | 0 | 0.002s |

Full answers and retrieved sources: see results.json.
