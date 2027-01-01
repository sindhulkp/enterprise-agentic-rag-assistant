# Enterprise Agentic RAG Assistant

Employees waste time searching hundreds of company policy documents, manuals
and internal knowledge articles. This assistant retrieves the right
information, answers with source citations, and — importantly — recognises
when it does **not** have enough information instead of guessing.

**Author:** Sindhuja Lakkapally

## What it does

- **Accounts and private workspaces:** sign up / log in (passwords hashed
  with PBKDF2 + salt, SQLite storage). Each user's uploaded documents,
  search index and chat history are private to that user. A clearly
  **Try the demo** button gives every visitor a fresh, private demo
  session (its own documents, index and chats, deleted on log-out or
  after 24 hours) with sample policies auto-loaded — visitors never see
  each other's conversations or uploads.
- **Separate admin dashboard:** evaluation results, security log, user
  feedback and system settings are visible only to administrators
  (see Admin setup). Regular users see a clean dashboard with no model
  names, chunk counts or other technical details.
- **Intent routing first:** greetings ("Hi", "Good morning"), general
  conversation ("What can you do?"), ambiguous, unrelated and malicious
  messages are handled naturally without a document search — even with
  no documents uploaded. Only document questions enter the RAG workflow.
- **Conversation memory:** follow-up questions ("What about part-time
  employees?") use previous turns for context; answers stay grounded
  and cited. Chat history can be reopened, renamed and deleted;
  **New chat** starts fresh without deleting documents.
- Upload PDF / .txt / .md documents (limits: 5 files, 10 MB each); text is
  extracted with page numbers (PyMuPDF), split into overlapping chunks, and
  stored with metadata (filename, page, chunk ID) in ChromaDB. Document
  list shows names, upload dates and processing status, with
  select-and-delete.
- **Hybrid retrieval:** semantic search over embeddings (ChromaDB) plus
  keyword search (BM25), merged and ranked with reciprocal rank fusion.
- **Agentic workflow (LangGraph):** intent → retrieve → evidence check →
  answer with inline citations like `[leave_policy.pdf, p.1]`, or an
  explicit "not enough information" response instead of guessing.
- **Citations you can verify:** each cited source can render the exact
  supporting PDF page as an image, including for uploaded documents.
- **Suggested questions** are generated from your indexed documents and
  refresh when documents change.
- **Clean answers:** short heading, concise paragraphs, and short
  clickable sources below the answer (e.g. *Leave Policy · Page 1*)
  showing only the supporting paragraph, with the full page on request.
  Compact icon actions (copy, regenerate, thumbs up/down, PDF) with
  hover tooltips; whole-conversation PDF export too.
- **Partial-information reasoning:** personal questions such as *"Can I
  take leave tomorrow?"* explain the policy with citations and clearly
  state what cannot be verified (personal balance, manager approval),
  with a practical next step — never a bare refusal or an assumption.
- **Light/dark mode** toggle (saved per user), responsive layout for
  laptops, tablets and phones, and plain-language loading messages.
- **Prompt-injection protection:** retrieved text is untrusted data.
  Instruction-like sentences are detected, quarantined (removed before the
  text reaches the LLM), redacted in the user UI, and recorded in the
  admin-only security log. Upload/query rate limits protect the demo.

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

Click **Try the demo** (sample policies load automatically into your
private session) or log in, then ask, for example, *"How many annual
leave days do I get?"* Follow-ups work too: *"What about part-time
employees?"* and *"Can I take leave tomorrow?"* Attach documents with
the paperclip in the chat box; Shift+Enter adds a new line.

## Admin setup

The admin dashboard (evaluation, security log, feedback, system
settings, user list) is enabled only when an admin password is set in
the environment — it is never committed to this repo:

```bash
ADMIN_USERNAME=admin
ADMIN_PASSWORD=<choose-a-strong-password>
```

On Render: service → **Environment** → add `ADMIN_PASSWORD` → Save
(the service redeploys). Then log in as `admin` with that password and
open **Admin dashboard** in the sidebar. Without `ADMIN_PASSWORD`,
admin login is disabled. There is no shared demo account: each
**Try the demo** click creates an isolated ephemeral demo workspace.

Forgot password is admin-assisted because this deployment has no email
service: the user requests a reset on the login page, the one-time
token (24-hour expiry, single use) appears in the admin dashboard's
**Password resets** tab, and the admin hands it to the user through a
trusted channel. No email is sent.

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

Measured on the fictional sample corpus in `sample_data/` with 50 questions
(answerable, unanswerable, injection, intent-routing, follow-up and
partial-information tests). Full method, per-question
results and the provider/model used are in [eval/RESULTS.md](eval/RESULTS.md);
raw answers are in `eval/results.json`.

<!-- METRICS:START -->
| Metric | Measured result |
|---|---|
| Retrieval accuracy (expected source in top-k) | 100.0% |
| Answer correctness (all 50 questions) | 100.0% |
| Unanswerable questions handled correctly | 100.0% |
| Citation quality (expected file+page, all citations valid) | 100.0% |
| Latency mean / median / p95 | 1.78s / 1.54s / 4.21s |

Run on 2026-12-31 with Gemini (`gemini-flash-lite-latest`) as the LLM
provider and local embeddings, because the OpenAI account used during
development had no API credits; OpenAI (`gpt-4o-mini`) is the default
configured provider and the same code path. The 50 questions include
answerable, unanswerable, injection, intent-routing, follow-up and
partial-information cases. The sample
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
- Authentication is demo-grade (hashed passwords + roles in SQLite), not
  enterprise SSO/OAuth, and there is no email verification; password
  reset is admin-assisted (one-time token shown in the admin dashboard,
  no email sent). Stop-generating uses Streamlit's native stop control
  plus a cancellation check between agent steps; an LLM call already in
  flight finishes server-side but its answer is discarded. On free-tier hosting without a persistent disk, accounts, chat
  history, uploaded files and indexes reset when the service restarts or
  redeploys.
- Score thresholds are tuned on the sample corpus; re-tune them on real
  documents before trusting the judge-skipping paths.

## Project structure

```
app.py                  Streamlit UI (user + admin dashboards)
src/rag/accounts.py     Accounts, per-user docs/chats/feedback (SQLite)
src/rag/suggestions.py  Suggested questions from indexed documents
src/rag/export.py       Conversation/response PDF export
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
eval/                   50 questions, runner, measured results
tests/                  Pytest suite (offline, mock LLM)
docs/                   Architecture diagram + generator
```
