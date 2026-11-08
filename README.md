# NexusAI

**A self-hosted AI assistant with multi-user accounts, document Q&A (hybrid RAG), tool-using agents, and a VS Code extension.**

![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688)
![React](https://img.shields.io/badge/frontend-React%20%2B%20TypeScript-61DAFB)
![LangGraph](https://img.shields.io/badge/agents-LangGraph-orange)
![Qdrant](https://img.shields.io/badge/vector%20DB-Qdrant-red)
![Tests](https://img.shields.io/badge/tests-109-brightgreen)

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
    User([User prompt]) --> Auth{JWT auth}
    Auth --> Chat[Chat service]
    Chat --> Memory[(SQLite: users, conversations)]
    Chat --> Cache{User-scoped cache}
    Cache -- hit --> Stream([SSE stream to client])
    Cache -- miss --> Router[Model router]

    Router --> Tools[Tools: calculator, CSV, code search]
    Router --> RAG[Hybrid retrieval: Qdrant + BM25]
    RAG --> Rerank[Cross-encoder rerank]
    Router --> Direct[Direct prompt]

    Tools & Rerank & Direct --> Gateway[Model gateway]
    Gateway --> Ollama[Ollama, local]
    Gateway --> Cloud[Gemini / OpenAI]
    Gateway --> Mock[Mock fallback]

    Ollama & Cloud & Mock --> Stream
    Stream --> Telemetry[(TTFT and latency telemetry)]
```

---

## Tech stack

| Layer | Tools |
| --- | --- |
| Backend | Python 3.11+, FastAPI, Pydantic, Click CLI, SQLite |
| AI / RAG | LangGraph, Qdrant, BM25 (`rank-bm25`), FastEmbed (`BAAI/bge-small-en-v1.5`), cross-encoder reranker |
| Models | Ollama (`llama3.1:8b`), Google Gemini, OpenAI, deterministic mock |
| Frontend | React, TypeScript, Vite |
| Code intelligence | Tree-sitter |
| Auth | bcrypt, PyJWT |
| DevOps | Docker (multi-stage), Docker Compose, pytest, Ruff |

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

The suite has 109 tests across auth and multi-user isolation, deduplication, caching, ingestion, chunking, retrieval, routing, the RAG pipeline, tools, agents, evaluation, the developer API and code intelligence.

---

## Benchmark results

`nexusai benchmark` runs an 11-part evaluation and writes `benchmark_results.json`. Results from the included run (Apple Silicon, Python 3.11, in-memory vector store, 10 retrieval queries):

| Area | Metric | Result |
| --- | --- | --- |
| Retrieval | Hybrid Recall@3 | 95.0% |
| Retrieval | BM25 MRR | 1.00 |
| Answer quality | Mean faithfulness | 87.2% |
| Answer quality | Citation precision | 100% |
| Abstention | Out-of-domain questions correctly declined | 6 / 6 |
| Routing | Classification accuracy | 88.9% (8 / 9) |
| Tools | Tool tests passed | 7 / 7 |
| Security | Injection and path-traversal probes blocked | 5 / 5 |
| Resilience | Fallback on provider failure | Passed |
| Cost | Local Ollama, per 1,000 queries | $0.00 |

This is a small, controlled benchmark meant for regression checks, not a general accuracy claim.

---

## Project structure

```
nexusai/
├── src/nexusai/
│   ├── api/          # FastAPI app: chat, auth, admin, documents, OpenAI-compatible /v1
│   ├── auth/         # bcrypt + JWT, FastAPI dependencies, admin bootstrap
│   ├── chat/         # chat orchestration: routing, memory, retrieval, tools, streaming
│   ├── db/           # SQLite repository: users, documents, conversations, cache
│   ├── cache/        # user-scoped response cache
│   ├── ingestion/    # file loaders and ingestion pipeline
│   ├── chunking/     # chunking strategies with page metadata
│   ├── embeddings/   # FastEmbed, OpenAI and mock embeddings
│   ├── retrieval/    # Qdrant store, hybrid search, query rewriting, reranking
│   ├── rag/          # answer generation, citations, groundedness check
│   ├── models/       # model gateway and router
│   ├── tools/        # calculator, CSV analysis, document and codebase search
│   ├── agents/       # LangGraph ReAct agents
│   ├── code/         # Tree-sitter parsing, indexing, secret filter, patches
│   ├── evaluation/   # metrics and benchmark suite
│   ├── config.py     # settings from environment / .env
│   └── cli.py        # nexusai command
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

## Author

**Vinayak Bhat** · [GitHub](https://github.com/vinayakbhat19) · [LinkedIn](https://www.linkedin.com/in/vinayakbhat19)
