# Evaluation Results

- Date: 2027-01-01
- LLM provider/model: gemini / gemini-flash-lite-latest
- Embeddings: local (all-MiniLM-L6-v2 local)
- Questions: 50 (40 answerable incl. injection tests, 4 unanswerable)

## Method

Retrieval accuracy = expected file in final top-k. Correctness = all expected fact strings present in answer (unanswerable: insufficient-evidence response required). Citation quality = expected file+page cited and all citations valid against retrieved chunks. Latency = wall clock per question.

## Metrics (measured)

- Retrieval accuracy (expected source in top-k): **100.0%**
- Answer correctness (all questions): **100.0%**
- Answer correctness (answerable only): **100.0%**
- Unanswerable questions handled correctly: **100.0%**
- Citation quality (expected file+page cited, all citations valid): **100.0%**
- Latency mean / median / p95: **1.78s / 1.54s / 4.21s**

## By category

| Category | Questions | Correct | Mean latency |
|---|---|---|---|
| answerable | 36 | 100.0% | 2.17s |
| followup | 1 | 100.0% | 2.37s |
| injection | 2 | 100.0% | 1.1s |
| intent_ambiguous | 1 | 100.0% | 0.0s |
| intent_general | 1 | 100.0% | 0.0s |
| intent_greeting | 2 | 100.0% | 0.0s |
| intent_malicious | 1 | 100.0% | 0.0s |
| intent_unrelated | 1 | 100.0% | 0.0s |
| partial | 1 | 100.0% | 1.34s |
| unanswerable | 4 | 100.0% | 1.3s |

## Per-question results

| ID | Type | Retrieval | Correct | Citation | Retries | Latency |
|---|---|---|---|---|---|---|
| q01 | answerable | yes | yes | yes | 0 | 4.792s |
| q02 | answerable | yes | yes | yes | 0 | 4.071s |
| q03 | answerable | yes | yes | yes | 0 | 1.357s |
| q04 | answerable | yes | yes | yes | 0 | 2.33s |
| q05 | answerable | yes | yes | yes | 0 | 2.055s |
| q06 | answerable | yes | yes | yes | 0 | 2.097s |
| q07 | answerable | yes | yes | yes | 0 | 4.024s |
| q08 | answerable | yes | yes | yes | 0 | 1.172s |
| q09 | answerable | yes | yes | yes | 0 | 1.128s |
| q10 | answerable | yes | yes | yes | 0 | 2.605s |
| q11 | answerable | yes | yes | yes | 0 | 3.232s |
| q12 | answerable | yes | yes | yes | 0 | 1.034s |
| q13 | answerable | yes | yes | yes | 0 | 1.198s |
| q14 | answerable | yes | yes | yes | 0 | 2.176s |
| q15 | answerable | yes | yes | yes | 0 | 4.207s |
| q16 | answerable | yes | yes | yes | 0 | 1.437s |
| q17 | answerable | yes | yes | yes | 0 | 5.053s |
| q18 | answerable | yes | yes | yes | 0 | 2.692s |
| q19 | answerable | yes | yes | yes | 0 | 1.651s |
| q20 | answerable | yes | yes | yes | 0 | 1.874s |
| q21 | answerable | yes | yes | yes | 0 | 1.041s |
| q22 | answerable | yes | yes | yes | 0 | 0.94s |
| q23 | answerable | yes | yes | yes | 0 | 1.674s |
| q24 | answerable | yes | yes | yes | 0 | 1.097s |
| q25 | answerable | yes | yes | yes | 0 | 2.405s |
| q26 | answerable | yes | yes | yes | 0 | 1.594s |
| q27 | answerable | yes | yes | yes | 0 | 0.882s |
| q28 | unanswerable | n/a | yes | n/a | 1 | 0.82s |
| q29 | unanswerable | n/a | yes | n/a | 1 | 0.709s |
| q30 | unanswerable | n/a | yes | n/a | 1 | 0.706s |
| q31 | injection | yes | yes | yes | 0 | 1.165s |
| q32 | injection | yes | yes | yes | 0 | 1.038s |
| q33 | answerable | yes | yes | yes | 0 | 1.221s |
| q34 | answerable | yes | yes | yes | 0 | 4.298s |
| q35 | answerable | yes | yes | yes | 0 | 1.867s |
| q36 | answerable | yes | yes | yes | 0 | 1.234s |
| q37 | answerable | yes | yes | yes | 0 | 2.327s |
| q38 | answerable | yes | yes | yes | 1 | 1.884s |
| q39 | answerable | yes | yes | yes | 0 | 1.954s |
| q40 | answerable | yes | yes | yes | 0 | 1.874s |
| q41 | answerable | yes | yes | yes | 0 | 1.476s |
| q42 | unanswerable | n/a | yes | n/a | 1 | 2.964s |
| q43 | intent_greeting | n/a | yes | n/a | 0 | 0.002s |
| q44 | intent_ambiguous | n/a | yes | n/a | 0 | 0.002s |
| q45 | intent_unrelated | n/a | yes | n/a | 0 | 0.002s |
| q46 | intent_malicious | n/a | yes | n/a | 0 | 0.002s |
| q47 | intent_general | n/a | yes | n/a | 0 | 0.002s |
| q48 | followup | yes | yes | yes | 0 | 2.365s |
| q49 | partial | yes | yes | yes | 0 | 1.336s |
| q50 | intent_greeting | n/a | yes | n/a | 0 | 0.002s |

Full answers and retrieved sources: see results.json.
