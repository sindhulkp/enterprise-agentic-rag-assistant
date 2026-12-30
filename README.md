# Enterprise Agentic RAG Assistant

Employees waste time searching hundreds of company policy documents, manuals
and internal knowledge articles. This assistant retrieves the right
information, answers with source citations, and — importantly — recognises
when it does **not** have enough information instead of guessing.

**Author:** Sindhuja Lakkapally

## What it does

- Upload PDF / .txt / .md documents; text is extracted with page numbers
  (PyMuPDF), split into overlapping chunks, and stored with metadata
  (filename, page, chunk ID) in ChromaDB.
- **Hybrid retrieval:** semantic search over embeddings (ChromaDB) plus
  keyword search (BM25), merged and ranked with reciprocal rank fusion.
  Both scores are shown for every result.
- **Agentic workflow (LangGraph):** retrieve → an LLM evidence judge decides
  whether the retrieved text actually answers the question → if not, the
  query is rewritten and retrieval retries (max 2 retries) → answer with
  inline citations like `[leave_policy.pdf, p.1]`, or an explicit
  "not enough information" response.
- **Prompt-injection protection:** retrieved text is treated as untrusted
  data — instruction-like text in chunks is detected and flagged, chunks are
  delimited as `<untrusted_document>` in prompts, and system rules forbid
  following document instructions. The assistant has no tools or actions to
  trigger, so injected text cannot cause an action.
- **Streamlit UI:** upload/index documents, one-click sample data, chat Q&A,
  expandable sources with scores, and a full agent trace panel.
- **Measured evaluation:** 32 test questions (answerable, unanswerable and
  injection tests) scored for retrieval accuracy, answer correctness,
  citation quality and latency. See [eval/RESULTS.md](eval/RESULTS.md).

## Architecture

![Architecture diagram](docs/architecture.png)

```mermaid
flowchart TD
    A[Documents PDF/txt/md] --> B[Ingestion: PyMuPDF extract, chunk + metadata]
    B --> C[Embeddings]
    C --> D[(ChromaDB)]
    Q[Employee question] --> R[Hybrid retrieval: semantic + BM25, RRF merge]
    D --> R
    R --> E{Evidence judge: sufficient?}
    E -- yes --> G[Generate answer with citations]
    E -- "no, retries left" --> W[Rewrite query]
    W --> R
    E -- "no, retries exhausted" --> I[Insufficient-evidence reply]
```

## Tech stack

| Technology | Why |
|---|---|
| Python | Backend |
| Streamlit | Web interface |
| PyMuPDF | PDF text + page extraction |
| OpenAI API (primary) | Answer generation + evidence judging |
| Google Gemini (alternative) | Free-tier provider via OpenAI-compatible endpoint |
| ChromaDB | Vector storage + semantic search |
| BM25 (rank-bm25) | Keyword search |
| LangChain (core) | Document representation |
| LangGraph | Agent workflow and routing |
| Pytest | Automated tests |

## Installation

```bash
git clone <this-repo>
cd enterprise-agentic-rag-assistant
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then edit .env and add your API key
```

In `.env`, set `LLM_PROVIDER=openai` with `OPENAI_API_KEY=...`, or
`LLM_PROVIDER=gemini` with `GEMINI_API_KEY=...` for the free tier.
Embeddings run locally by default (all-MiniLM-L6-v2, downloaded once);
set `EMBEDDING_PROVIDER=openai` to use OpenAI embeddings instead.

## Usage

Web UI:

```bash
streamlit run app.py
```

Then click **Load sample company policies** in the sidebar and ask, for
example, *"How many annual leave days do I get?"*

Command line:

```bash
PYTHONPATH=src python -m rag.cli ingest sample_data
PYTHONPATH=src python -m rag.cli ask "How many annual leave days do I get?" --trace
PYTHONPATH=src python -m rag.cli status
```

Tests and evaluation:

```bash
python -m pytest tests -q
python eval/run_eval.py     # writes eval/results.json and eval/RESULTS.md
```

## Live demo deployment

A `render.yaml` Blueprint deploys this repo as one free Render web
service (`enterprise-agentic-rag-assistant`): in Render, choose
**New + -> Blueprint** and connect this repo. The deployment runs the
Gemini provider; set `GEMINI_API_KEY` in the Render dashboard
(Environment) to enable live answers - the page loads and documents
can be indexed without it, but questions need the key. Free-tier
notes: the service sleeps after about 15 minutes idle and takes a
short while to wake, and the ChromaDB index is not persistent, so
use **Load sample company policies** again after a restart.

## Evaluation results

Measured on the fictional sample corpus in `sample_data/` with 32 questions
(29 answerable, 3 unanswerable, 2 injection tests). Full method, per-question
results and the provider/model used are in [eval/RESULTS.md](eval/RESULTS.md);
raw answers are in `eval/results.json`.

<!-- METRICS:START -->
| Metric | Measured result |
|---|---|
| Retrieval accuracy (expected source in top-k) | 100.0% |
| Answer correctness (all 32 questions) | 100.0% |
| Unanswerable questions handled correctly | 100.0% (3/3) |
| Citation quality (expected file+page, all citations valid) | 100.0% |
| Latency mean / median / p95 | 6.65s / 5.15s / 11.62s |

Run on 2026-12-30 with Gemini (`gemini-flash-lite-latest`) as the LLM
provider and local embeddings, because the OpenAI account used during
development had no API credits; OpenAI (`gpt-4o-mini`) is the default
configured provider and the same code path. The sample corpus is small
(7 fictional documents, 13 chunks), so treat these numbers as a pipeline
correctness check, not a production benchmark.
<!-- METRICS:END -->

## Technical decisions

- **Hybrid retrieval over semantic-only:** embeddings match meaning
  ("vacation days" → "annual leave"), while BM25 matches exact terms, policy
  IDs and numbers. Reciprocal rank fusion merges both rankings without
  needing score normalisation.
- **Evidence judge + bounded retries:** basic RAG always answers from
  whatever it retrieved. Here an LLM judge checks the excerpts contain the
  actual answer; weak evidence triggers a query rewrite and a new search,
  capped at 2 retries to bound latency and API cost. A cheap score
  pre-filter skips the judge call when retrieval is clearly empty.
- **Citations verified, not just requested:** generated citations are parsed
  and checked against the retrieved chunks; the trace records any invalid
  citation.
- **Local embeddings by default:** free, offline after first download, and
  document text stays on the machine. OpenAI embeddings are a config switch.
- **Provider abstraction:** OpenAI is the primary provider; Gemini works
  through its OpenAI-compatible endpoint for free-tier demos. A clearly
  labelled deterministic `mock` provider exists only so tests run offline.
- **Security in depth:** injection detection/flagging, untrusted-data
  delimiting, system-rule hierarchy, and no tool/action surface. A sample
  document containing a real injection attempt is included for testing.

## Known limitations

- Sample corpus is small and fictional; metrics will differ on real,
  messier document collections.
- Answer correctness in evaluation uses expected-fact string matching, not a
  human or LLM judge; paraphrased correct answers can be under-credited.
- The evidence judge is an LLM: it can occasionally accept weak evidence or
  reject good evidence. The retry cap bounds the damage, not eliminates it.
- Chunking is character-based with boundary heuristics; tables and scanned
  (image-only) PDFs are not handled — OCR is out of scope.
- BM25 index is rebuilt in memory from ChromaDB contents; fine at this
  scale, not a design for millions of chunks.
- Prompt-injection defenses reduce risk; they do not guarantee protection.
- No authentication, per-user permissions or document access control —
  required before any real internal deployment.

## Project structure

```
app.py                  Streamlit UI
src/rag/
  config.py             Environment-based settings
  ingest.py             PDF/txt/md loading with page numbers
  chunking.py           Overlapping chunking + metadata
  store.py              ChromaDB persistent store
  retrieval.py          Semantic + BM25 hybrid search (RRF)
  security.py           Injection detection + untrusted-data wrapping
  llm.py                OpenAI / Gemini / mock provider abstraction
  agent.py              LangGraph retrieve-judge-rewrite-answer workflow
  citations.py          Citation formatting and verification
  cli.py                Command-line interface
sample_data/            Fictional sample policies (+ injection test doc)
scripts/                Sample-data generator
eval/                   32 questions, runner, measured results
tests/                  Pytest suite (offline, mock LLM)
docs/                   Architecture diagram + generator
```
