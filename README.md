# Enterprise Agentic RAG Assistant

Employees waste time searching hundreds of company policy documents, manuals
and internal knowledge articles. This assistant retrieves the right
information, answers with source citations, and — importantly — recognises
when it does **not** have enough information instead of guessing.

**Author:** Sindhuja Lakkapally

## What it does

- **Intent routing first:** greetings, ambiguous, unrelated and malicious
  messages are handled without a document search or LLM call. Only
  document questions enter the RAG workflow — this is a company knowledge
  assistant, not a general chatbot.
- Upload PDF / .txt / .md documents (limits: 5 files, 10 MB each); text is
  extracted with page numbers (PyMuPDF), split into overlapping chunks, and
  stored with metadata (filename, page, chunk ID) in ChromaDB. Each browser
  session gets its own isolated collection.
- **Hybrid retrieval:** semantic search over embeddings (ChromaDB) plus
  keyword search (BM25), merged and ranked with reciprocal rank fusion.
  Semantic, keyword and fused scores are shown for every result.
- **Agentic workflow (LangGraph):** intent → retrieve → evidence check →
  answer with inline citations like `[leave_policy.pdf, p.1]`, or an
  explicit "not enough information" response. Weak evidence triggers a
  rule-based query rewrite and one retry; borderline evidence goes to an
  LLM evidence judge. Every step is timed and shown as a readable workflow
  timeline (raw JSON available under "Advanced").
- **Citations you can verify:** "Answer citations" (only sources actually
  cited) are separated from "Retrieved documents" (all results + scores),
  and each citation can render the exact supporting PDF page as an image.
- **Prompt-injection protection:** retrieved text is untrusted data.
  Instruction-like sentences are detected, quarantined (removed before the
  text reaches the LLM), redacted in the employee UI, and recorded in a
  separate metadata-only security log. Upload/query rate limits protect the
  public demo. The assistant has no tools or actions to trigger.
- **Streamlit UI:** dark professional theme, document/chunk/index stat
  cards, clickable suggested questions, new-chat button, document
  management (remove/clear), evaluation dashboard and security log tabs.
- **Measured evaluation:** 46 test questions (answerable, unanswerable,
  injection and intent-routing tests) scored for retrieval accuracy, answer
  correctness, citation quality and latency, with per-category breakdowns
  in the in-app dashboard. See [eval/RESULTS.md](eval/RESULTS.md).

## Architecture

![Architecture diagram](docs/architecture.png)

```mermaid
flowchart TD
    A[Documents PDF/txt/md] --> B[Ingestion: PyMuPDF extract, chunk + metadata]
    B --> C[Embeddings]
    C --> D[(ChromaDB)]
    Q[Employee question] --> T{Intent routing}
    T -- greeting/ambiguous/unrelated/malicious --> S[Direct reply, no search]
    T -- document question --> R[Hybrid retrieval: semantic + BM25, RRF merge]
    D --> R
    R --> X[Quarantine flagged chunks]
    X --> E{Evidence sufficient? thresholds + judge}
    E -- yes --> G[Generate answer with citations]
    E -- "no, retry left" --> W[Rule rewrite, retry once]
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

Measured on the fictional sample corpus in `sample_data/` with 46 questions
(answerable, unanswerable, injection and intent-routing tests). Full method, per-question
results and the provider/model used are in [eval/RESULTS.md](eval/RESULTS.md);
raw answers are in `eval/results.json`.

<!-- METRICS:START -->
| Metric | Measured result |
|---|---|
| Retrieval accuracy (expected source in top-k) | 100.0% |
| Answer correctness (all 46 questions) | 100.0% |
| Unanswerable questions handled correctly | 100.0% |
| Citation quality (expected file+page, all citations valid) | 100.0% |
| Latency mean / median / p95 | 4.54s / 3.73s / 9.79s |

Run on 2026-12-31 with Gemini (`gemini-flash-lite-latest`) as the LLM
provider and local embeddings, because the OpenAI account used during
development had no API credits; OpenAI (`gpt-4o-mini`) is the default
configured provider and the same code path. The 46 questions include
answerable, unanswerable, injection and intent-routing cases. The sample
corpus is small (7 fictional documents, 13 chunks), so treat these numbers
as a pipeline correctness check, not a production benchmark.
<!-- METRICS:END -->

## Performance

Target: unsupported questions under 15s (was ~33s worst case live) and
supported mean under 8s. Optimisations: intent routing (no search/LLM for
greetings etc.), documented score thresholds (weak semantic < 0.35 =
irrelevant, no judge call; strong semantic >= 0.45 with keyword >= 4.0 =
sufficient, no judge call; LLM judge only for borderline evidence — on the
eval corpus answerable questions score >= 0.41 semantic and unanswerable
<= 0.31), rule-based first rewrite, one retry on the weak path, cached
query embeddings + retrieval results, shared embedding model across
sessions, 20s LLM timeouts with bounded retries, and per-step timing in
the trace. Streaming is implemented in the LLM client (`chat_stream`) but
the UI shows the completed answer so citations can be verified before
display.

Measured before/after on the same 5 questions (Gemini
`gemini-flash-lite-latest`, local embeddings): supported mean 7.64s ->
4.35s; unsupported mean 20.0s -> 0.79s; greeting 25.3s -> 0.002s.

## Technical decisions

- **Hybrid retrieval over semantic-only:** embeddings match meaning
  ("vacation days" → "annual leave"), while BM25 matches exact terms, policy
  IDs and numbers. Reciprocal rank fusion merges both rankings without
  needing score normalisation.
- **Evidence judge + bounded retries:** basic RAG always answers from
  whatever it retrieved. Here an LLM judge checks the excerpts contain the
  actual answer; weak evidence triggers a query rewrite and a new search,
  capped retries to bound latency and API cost. Measured score thresholds
  skip the judge call when evidence is clearly strong or clearly irrelevant;
  the LLM judge handles only borderline evidence.
- **Citations verified, not just requested:** generated citations are parsed
  and checked against the retrieved chunks; the trace records any invalid
  citation.
- **Local embeddings by default:** free, offline after first download, and
  document text stays on the machine. OpenAI embeddings are a config switch.
- **Provider abstraction:** OpenAI is the primary provider; Gemini works
  through its OpenAI-compatible endpoint for free-tier demos. A clearly
  labelled deterministic `mock` provider exists only so tests run offline.
- **Security in depth:** injection detection across multiple patterns
  (ignore-instructions, role override, prompt leak, fake authority/citation,
  data exfiltration), quarantine + redaction, untrusted-data delimiting,
  system-rule hierarchy, rate/upload limits, per-session isolation, and no
  tool/action surface. A sample document containing a real injection
  attempt is included for testing.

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
- No authentication or per-user permissions. Sessions are isolated by
  collection, but Streamlit session isolation is not a security boundary —
  real auth/access control is required before any internal deployment.
- Score thresholds are tuned on the sample corpus; re-tune them on real
  documents before trusting the judge-skipping paths.

## Project structure

```
app.py                  Streamlit UI
src/rag/
  intent.py             Intent routing before retrieval
  pageview.py           PDF page rendering for citations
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
eval/                   46 questions, runner, measured results
tests/                  Pytest suite (offline, mock LLM)
docs/                   Architecture diagram + generator
```
