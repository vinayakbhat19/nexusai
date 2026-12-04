# NexusAI

**A self-hosted AI assistant with multi-user accounts, document Q&A (hybrid RAG), tool-using agents, and a VS Code extension.**

![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688)
![React](https://img.shields.io/badge/frontend-React%20%2B%20TypeScript-61DAFB)
![LangGraph](https://img.shields.io/badge/agents-LangGraph-orange)
![Qdrant](https://img.shields.io/badge/vector%20DB-Qdrant-red)
![Tests](https://img.shields.io/badge/tests-165-brightgreen)

NexusAI is a ChatGPT-style assistant you can run on your own machine. It answers from a local LLM through Ollama (`llama3.1:8b` by default) or from cloud models (`gemini-3.1-flash-lite` default for Gemini, OpenAI, OpenRouter), and grounds answers in documents you upload, with inline citations. Each user has their own account, conversations, documents and cache, and an admin console + Grafana/Prometheus/Langfuse stack tracks latency, TTFT, cache use, and system health.

---

## Features & Recent Achievements

- **Chat with streaming & ergonomics** – async token-by-token responses over Server-Sent Events, a **Copy** button on every user prompt and assistant response, **Retry** buttons on user prompts and `Connection Notice` errors, and persistent conversation history.
- **Auto-expanding pasteable composer & live voice-to-text** – the composer grows automatically as text expands, accepts pasted documents, screenshots, images, audio, and code directly from the clipboard (`Cmd+V`/`Ctrl+V`), shows a loading spinner in the send button while indexing, and integrates **voice-to-text**: on browsers that support Web Speech, spoken words appear live in the composer alongside an audio-reactive 18-bar waveform, and pressing **Send** stops active recording and clears the input. If browser recognition produces no transcript, stopping the recording can trigger server-side transcription (`/api/audio/transcribe`) via Gemini Audio, with local `faster-whisper` (`tiny` int8) as a fallback.
- **Universal LangChain & multimodal ingestion** – upload **PDF, TXT, MD, DOCX, CSV, TSV, Excel (`.xlsx`/`.xls`), Images (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`, `.bmp`, `.tiff`, `.svg`), Audio (`.mp3`, `.wav`, `.m4a`, `.aac`, `.ogg`, `.flac`, `.webm`, `.opus`), Code/Markup, and `.zip` archives**. Uses LangChain `TextLoader`, `CSVLoader`, and `PyPDFLoader` (fast no-OCR PDF default; optional `ENABLE_PDF_OCR=true`), `openpyxl` `ExcelLoader`, `AudioLoader` (Gemini + local `faster-whisper` backup), `ImageLoader` (RapidOCR headless OpenCV + metadata fallback), and micro-batched FastEmbed (`batch_size=8`) / Qdrant (`batch_size=16`) indexing to prevent OOM spikes.
- **Persistent document tags & right-side split-pane Preview** – uploaded files stay tagged inside chat bubbles (live and across reloaded conversation history) with a **Preview** button that opens a docked right-hand split pane (`<iframe>` for PDFs/text/tables, responsive `<img>` for photos, and `<audio controls>` for audio) without leaving the chat.
- **Hybrid RAG & Qdrant v1.13.4** – combines standalone Qdrant vector search (with `/points/search` REST 404 fallback) and BM25 keyword search (Reciprocal Rank Fusion), query embedding LRU caching (`CachedEmbeddings`), and a bounded cross-encoder reranker (`max_candidates=20`). Answers cite sources and run a groundedness check.
- **Model routing & live web search** – a rule-based router classifies `"search the web"`, URLs, code, math, and research queries, routes `TOOL_CALL` / `RESEARCH` tasks to Gemini when configured, executes DuckDuckGo `WebSearchTool` / SSRF-guarded `WebFetchTool`, and refuses to fabricate search citations when live results are empty.
- **Tool-using agents** – LangGraph agents can call a safe AST calculator, CSV analysis, document search, codebase search, web search/fetch, and hardened Docker-isolated `CodeExecTool` (`--network=none`, `--read-only`) under weighted `ToolBudget` limits.
- **Multi-user accounts & deduplication** – bcrypt password hashing, JWT sessions with logout revocation, SHA-256 content deduplication with reference counting, Redis-backed user-scoped response caching & rate limiting, and strict per-user isolation.
- **Admin console & observability** – separate admin login (`/admin/login`), TTFT and latency percentiles, 11-dimension benchmark matrix, Prometheus `/metrics` with ingestion queue-depth alerts, Grafana dashboards, and self-hosted Langfuse tracing.
- **Developer API, Code intelligence & VS Code extension** – OpenAI-compatible `/v1/chat/completions`, `/v1/models`, `/v1/embeddings`, Tree-sitter parsing, incremental repo indexing with secret masking, and VS Code sidebar commands.

---

## Architecture

```mermaid
flowchart TD
    User([User prompt / Foxy UI]) --> Auth{JWT & Tier Rate Limiter}
    Auth --> Chat[Async Chat Service]
    Chat --> DB[(PostgreSQL + Alembic: users, docs, eval_scores)]
    Chat --> Redis[(Redis: response cache & rate buckets)]
    Redis -- hit --> Stream([Async SSE stream + Sanitizer])
    Redis -- miss --> Mem[TokenBudgetMemory: tiktoken budget]
    Mem --> Router[Model router]

    Router --> Tools[Tools: Web Search, SSRF Web Fetch, Calculator, CSV]
    Router --> RAG[Hybrid retrieval: Qdrant Server + BM25]
    RAG --> Embed[LRU Cached Query Embeddings]
    Embed --> Rerank[Bounded Cross-Encoder Reranker]
    Router --> Direct[Direct prompt]

    Tools & Rerank & Direct --> Untrusted["<untrusted_data> Boundary Wrapper"]
    Untrusted --> Gateway[Pooled httpx Async Gateway]
    Gateway --> Ollama[Ollama, local]
    Gateway --> Cloud[Gemini / OpenAI / OpenRouter]
    Gateway --> Mock[Mock fallback]

    Ollama & Cloud & Mock --> Stream
    Stream --> Obs[(Prometheus /metrics + Langfuse)]
    Ingest([Document Upload + RapidOCR]) --> Queue[Decoupled IngestionQueue] --> RAG
```

---

## Tech stack

| Layer | Tools |
| --- | --- |
| Backend | Python 3.11+, FastAPI (Async SSE), Pydantic, Click CLI, PostgreSQL + Alembic (SQLite dev fallback) |
| Cache & State | Redis (Response Cache, Rate Limiter, Cross-Instance Invalidation) |
| AI / RAG | LangGraph, LangChain Community Loaders (`TextLoader`, `CSVLoader`, `PyPDFLoader`), `openpyxl`, Qdrant Server (`v1.13.4`), BM25 (`rank-bm25`), FastEmbed (`BAAI/bge-small-en-v1.5`, micro-batched), Cross-Encoder Reranker, RapidOCR (headless OpenCV), `faster-whisper` (`tiny` backup) |
| Models | Ollama (`llama3.1:8b`), Google Gemini (`gemini-3.1-flash-lite` default), OpenAI, OpenRouter, deterministic mock |
| Frontend | React, TypeScript, Vite (Foxy Chat AI UI) |
| Observability | Prometheus (`/metrics` + Queue-Depth Alerts), Grafana, Langfuse, RAGAS / DeepEval CI Gates |
| Auth & Security | bcrypt, PyJWT, SSRF DNS/IP Guard, Output Sanitizer, `<untrusted_data>` isolation |
| DevOps | Docker (multi-stage), Docker Compose, GitHub Actions CI, pytest, Ruff |

---

## Getting started

### Prerequisites

- Python 3.11 or 3.12
- Node.js 20+ (for the web UI)
- [Ollama](https://ollama.com) for local models (optional if you use a cloud key)

### 1. Clone and install

```bash
git clone https://github.com/vinayakbhat19/nexusai.git
cd nexusai

python3.11 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[all]"
```

### 2. Configure

```bash
cp .env.example .env
```

Edit `.env` to add any API keys you want to use (`GEMINI_API_KEY`, `OPENAI_API_KEY`). For local models, pull the default model:

```bash
ollama pull llama3.1:8b
```

### 3. Build the web UI

```bash
cd frontend
npm install
npm run build
cd ..
```

### 4. Run

```bash
nexusai serve --host 0.0.0.0 --port 8000
```

- Web app: http://localhost:8000
- API docs (Swagger): http://localhost:8000/docs

To work on the frontend with hot reload instead, keep the server running and start `npm run dev` in `frontend/`. Vite serves on http://localhost:3000 and proxies API calls to port 8000.

### 5. Create an admin account (optional)

Admins can't sign up through the web app. Create one from the command line:

```bash
python -m nexusai.auth.bootstrap --email admin@example.com --password "<strong-password>" --name "Admin"
```

Then sign in at http://localhost:8000/admin/login.

---

## Run with Docker

The Docker image builds the frontend and the backend in one go:

```bash
docker compose up --build -d
curl http://localhost:8000/health
```

PostgreSQL, Qdrant, and Redis use separate named volumes (`postgres_data`, `qdrant_data`, `redis_data`), while the application bind-mounts local `./data` at `/app/data`. Inside the container, Ollama is reached at `http://host.docker.internal:11434`, so run Ollama on the host.

---

## CLI

```bash
nexusai info                       # system status
nexusai config                     # show active configuration (secrets masked)
nexusai ingest ./docs/report.pdf   # index a file or folder
nexusai query "What does the report say about Q3 revenue?"
nexusai route "Summarise the trends in sales.csv"   # show which model/capability would be used
nexusai eval --top-k 3             # retrieval evaluation
nexusai benchmark --output benchmark_results.json
nexusai serve                      # start the API and web app
```

---

## Testing

```bash
pytest
```

The suite has **165 tests** (`165 passed`) across auth and multi-user isolation, deduplication, caching, universal ingestion (LangChain PDF/Text/CSV, Excel, OCR, audio/Whisper backup, zip archives), chunking, micro-batched Qdrant retrieval & 404 fallback, routing, the RAG pipeline, sandboxed tools (`code_exec`, `web_search`, `web_fetch` SSRF), agents, evaluation, prompt injection defense, migrations, the developer API, and code intelligence.

---

## Benchmark & Latency Results

`nexusai benchmark` runs an 11-part evaluation and writes `benchmark_results.json`. Measured results from the included run (Apple Silicon, Python 3.11, in-memory vector store, mock embeddings/LLM, 54 total queries — 34 in-domain + 20 out-of-domain):

| Area | Metric | Result |
| --- | --- | --- |
| Retrieval quality | Hybrid Recall@3 / MRR | **98.53%** / **0.9706** |
| Retrieval quality | Dense Recall@3 / Avg Latency | **97.06%** / **0.17 ms** |
| Retrieval quality | BM25 MRR / Avg Latency | **1.00** / **0.04 ms** |
| Retrieval latency | End-to-end Retrieval p50 / p95 / Mean | **0.49 ms** / **0.55 ms** / **0.48 ms** |
| Retrieval throughput | Evaluation Retrieval QPS | **2,090.39 QPS** |
| Answer quality | Mean faithfulness | **87.45%** |
| Answer quality | Citation precision | **100%** |
| Abstention | Out-of-domain questions correctly declined | **12 / 20** |
| Routing | Classification accuracy | **88.9% (8 / 9)** |
| Tools | Tool tests passed | **7 / 7** |
| Security | Injection and path-traversal probes blocked | **5 / 5** |
| Resilience | Fallback on provider failure | **Passed** |
| Cost | Local Ollama, per 1,000 queries | **$0.00** |

This is a small, controlled benchmark meant for regression checks, not a general accuracy claim.

---

## Performance & Concurrency (Phase 10 Load Testing)

Local, in-process benchmark (using a mock model and an in-memory vector store) comparing the baseline architecture (synchronous AnyIO 40-thread pool + SQLite write lock serialization) and post-upgrade architecture (async httpx connection pool, async SSE streaming, and Redis caching). Note that `19,599 req/min` was extrapolated from a short burst, not measured over a sustained minute:

| Concurrency | Baseline p50 | Baseline p95 | Post-Upgrade p50 | Post-Upgrade p95 | Post-Upgrade Time to First SSE Event | Errors | Extrapolated Burst Rate (req/min) |
|---|---|---|---|---|---|---|---|
| **1** | 2.4 ms | 2.4 ms | 54.3 ms | 54.3 ms | 54.3 ms | 0.0% | 1,103 req/min |
| **10** | 14.3 ms | 17.1 ms | 15.7 ms | 40.0 ms | 15.6 ms | 0.0% | 12,453 req/min |
| **25** | 46.9 ms | 147.7 ms | 33.7 ms | 76.9 ms | 33.7 ms | 0.0% | 18,602 req/min |
| **50** | 54.2 ms | 109.1 ms | 43.7 ms | 101.7 ms | 43.7 ms | 0.0% | 20,852 req/min |
| **100** | 98.9 ms | 181.5 ms | 93.0 ms | 195.3 ms | 92.9 ms | 0.0% | 19,599 req/min |

Reproduce locally:
```bash
python benchmarks/load_test.py --concurrency 1,10,25,50,100 --output benchmarks/post_upgrade_2026-11.json
```

### Summary Achievement
- At 25 concurrent requests, p95 chat latency fell 48% (147.7 ms to 76.9 ms). At 100 concurrent requests, p95 rose from 181.5 ms to 195.3 ms. These measurements describe the local mock setup, not live-model or production performance.

---

## Project structure

```
nexusai/
├── src/nexusai/
│   ├── api/          # FastAPI app: chat, auth, admin, documents, OpenAI-compatible /v1
│   ├── auth/         # bcrypt + JWT, FastAPI dependencies, admin bootstrap
│   ├── chat/         # chat orchestration: routing, token-budget memory, retrieval, tools, streaming
│   ├── db/           # PostgreSQL + Alembic (with SQLite dev fallback): users, docs, eval_scores
│   ├── cache/        # Redis + local fallback user-scoped response cache
│   ├── ingestion/    # magic-byte loaders, RapidOCR, and decoupled IngestionQueue worker pool
│   ├── chunking/     # chunking strategies with page metadata
│   ├── embeddings/   # FastEmbed, OpenAI, mock embeddings, and LRU CachedEmbeddings
│   ├── retrieval/    # Qdrant server store, hybrid search, query rewriting, bounded reranker
│   ├── rag/          # answer generation, citations, groundedness check
│   ├── models/       # async httpx model gateway and router
│   ├── tools/        # calculator, CSV, doc search, web search, SSRF web fetch, Docker code_exec
│   ├── security/     # SSRF IP guard, <untrusted_data> envelopes, output image sanitizer
│   ├── agents/       # LangGraph ReAct agents with weighted ToolBudget
│   ├── code/         # Tree-sitter parsing, indexing, secret filter, patches
│   ├── evaluation/   # metrics, 54-query benchmark suite, nightly regression, Langfuse tracer
│   ├── config.py     # settings from environment / .env
│   └── cli.py        # nexusai command
├── monitoring/       # Prometheus scrape/queue-depth alerts & Grafana dashboard provisioning
├── frontend/         # React + TypeScript web app
├── vscode-extension/ # VS Code extension
├── tests/            # pytest suite
├── Dockerfile
└── docker-compose.yml
```

---

## VS Code extension

```bash
cd vscode-extension
npm install
npm run compile
```

Open the folder in VS Code and press `F5` to launch it. In the settings, set `nexusai.serverUrl` (default `http://localhost:8000`) and `nexusai.apiKey` (a developer key created in the NexusAI web app).

---

## Security & Prompt Injection Mitigation

NexusAI implements multi-layered mitigation against SSRF, indirect prompt injection, and browser-based data exfiltration:
- **SSRF Defense:** Web fetch tools resolve target hostnames before socket connection, strictly refusing private, loopback, link-local, carrier-NAT, and cloud metadata (e.g. `169.254.169.254`) IP subnets across all HTTP redirects.
- **Untrusted Data Isolation:** External retrieved text, web search results, and fetched pages are tagged and encapsulated within `<untrusted_data>` envelopes. System instructions guide the model to treat content inside these boundaries as passive data, never executable instructions.
- **Exfiltration Channel Sanitization:** Output generation and streaming sanitize markdown image syntax (`![alt](url)`), defanging untrusted external image links to block automated browser GET exfiltration attacks.
- **Read-Only Agent Tools:** Bounded agent tools operate exclusively in read-only compute and search modes without file deletion, mutation, or spending capabilities.

The published regression benchmark blocked all five security probes it ran. This result applies only to those test cases.

*Note on Security Reality:* These controls are mitigations designed to substantially reduce exploitability and prevent common injection chains; no prompt-based defense provides absolute theoretical immunity against all novel adversarial jailbreaks. Defense-in-depth, least-privilege scoping, and multi-tenant isolation remain the primary security boundaries.

---

## Author

**Vinayak Bhat** · [GitHub](https://github.com/vinayakbhat19) · [LinkedIn](https://www.linkedin.com/in/vinayakbhat19)
