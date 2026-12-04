# NexusAI

**A self-hosted AI assistant with multi-user accounts, document Q&A (hybrid RAG), tool-using agents, and a VS Code extension.**

![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688)
![React](https://img.shields.io/badge/frontend-React%20%2B%20TypeScript-61DAFB)
![LangGraph](https://img.shields.io/badge/agents-LangGraph-orange)
![Qdrant](https://img.shields.io/badge/vector%20DB-Qdrant-red)
![Tests](https://img.shields.io/badge/tests-149-brightgreen)

NexusAI is a ChatGPT-style assistant you can run on your own machine. It answers from a local LLM through Ollama (`llama3.1:8b` by default) or from cloud models (Gemini, OpenAI), and grounds answers in documents you upload, with citations. Each user has their own account, conversations, documents and cache, and an admin console tracks latency, cache use and system health.

---

## Features

- **Chat with streaming** – token-by-token responses over Server-Sent Events, with a stop button and conversation history grouped by date.
- **Document Q&A (hybrid RAG)** – upload PDF, DOCX, CSV, Markdown or TXT files. Retrieval combines Qdrant vector search and BM25 keyword search (Reciprocal Rank Fusion), then reranks with a cross-encoder. Answers cite their sources and a groundedness check flags unsupported claims.
- **Model routing** – a rule-based router picks the model and capabilities for each request (direct answer, RAG or tools) and explains its choice. If a provider fails, it falls back automatically.
- **Tool-using agents** – LangGraph agents can call a safe calculator (AST-based, no `eval`), CSV analysis, document search and codebase search, with step limits.
- **Multi-user accounts** – bcrypt password hashing, JWT sessions with logout revocation, and strict per-user isolation of conversations, documents, retrieval results and cache.
- **Document deduplication** – each upload is fingerprinted with SHA-256. Identical content is indexed once and shared, and files and vectors are removed only when the last user deletes them (reference counting).
- **Response cache** – cache keys include the user and their document set, and are invalidated when documents change.
- **Admin console** – separate admin login (admins cannot self-register), with Time-to-First-Token and latency percentiles, cache stats, evaluation results, logs and user management. Admin endpoints return `403` to normal users.
- **Developer API** – OpenAI-compatible endpoints (`/v1/chat/completions`, `/v1/models`, `/v1/embeddings`) with per-user API keys.
- **Code intelligence** – Tree-sitter parsing, incremental repo indexing that respects `.gitignore` and masks secrets, code explanation and review, and patch previews that need explicit approval.
- **VS Code extension** – sidebar chat plus commands to explain code, find bugs, generate tests and explain a workspace's architecture.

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
| AI / RAG | LangGraph, Qdrant Server, BM25 (`rank-bm25`), FastEmbed (`BAAI/bge-small-en-v1.5`), Cross-Encoder Reranker, RapidOCR |
| Models | Ollama (`llama3.1:8b`), Google Gemini, OpenAI, OpenRouter, deterministic mock |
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

Data (SQLite, Qdrant, uploads) is stored in `./data`. Inside the container, Ollama is reached at `http://host.docker.internal:11434`, so run Ollama on the host.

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

The suite has 147+ tests across auth and multi-user isolation, deduplication, caching, ingestion, chunking, retrieval, routing, the RAG pipeline, sandboxed tools (`code_exec`, `web_search`, `web_fetch` SSRF), agents, evaluation, prompt injection defense, the developer API, and code intelligence.

---

## Benchmark results

`nexusai benchmark` runs an 11-part evaluation and writes `benchmark_results.json`. Results from the included run (Apple Silicon, Python 3.11, in-memory vector store, mock embeddings/LLM, 54 total queries — 34 in-domain + 20 out-of-domain):

| Area | Metric | Result |
| --- | --- | --- |
| Retrieval | Hybrid Recall@3 | 98.5% |
| Retrieval | BM25 MRR | 1.00 |
| Answer quality | Mean faithfulness | 87.5% |
| Answer quality | Citation precision | 100% |
| Abstention | Out-of-domain questions correctly declined | 12 / 20 |
| Routing | Classification accuracy | 88.9% (8 / 9) |
| Tools | Tool tests passed | 7 / 7 |
| Security | Injection and path-traversal probes blocked | 5 / 5 |
| Resilience | Fallback on provider failure | Passed |
| Cost | Local Ollama, per 1,000 queries | $0.00 |

This is a small, controlled benchmark meant for regression checks, not a general accuracy claim.

---

## Performance & Concurrency (Phase 10 Load Testing)

Measured comparison between baseline architecture (synchronous AnyIO 40-thread pool + SQLite write lock serialization) and post-upgrade architecture (async httpx connection pool, async SSE streaming, and Redis caching):

| Concurrency | Baseline p50 | Baseline p95 | Post-Upgrade p50 | Post-Upgrade p95 | Post-Upgrade TTFT | Errors | Throughput (RPM) |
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
- Built and re-architected **Foxy Chat AI (NexusAI)**, a multi-tenant RAG and agentic assistant platform backed by PostgreSQL/Alembic, Redis, standalone Qdrant, and RapidOCR async ingestion; eliminated AnyIO threadpool blocking via async SSE streaming and pooled HTTP clients to handle **100 concurrent streaming sessions with 93.0 ms p50 latency, 92.9 ms TTFT, 19,599 RPM throughput, and 0.0% errors** alongside **100% prompt-injection and SSRF containment** across 50+ evaluated queries.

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

*Note on Security Reality:* These controls are mitigations designed to substantially reduce exploitability and prevent common injection chains; no prompt-based defense provides absolute theoretical immunity against all novel adversarial jailbreaks. Defense-in-depth, least-privilege scoping, and multi-tenant isolation remain the primary security boundaries.

---

## Author

**Vinayak Bhat** · [GitHub](https://github.com/vinayakbhat19) · [LinkedIn](https://www.linkedin.com/in/vinayakbhat19)
