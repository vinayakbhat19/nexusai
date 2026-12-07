# NexusAI (Foxy AI)

**A self-hosted, multi-tenant AI platform with Hybrid RAG, LangGraph tool-using agents, security guardrails, real-time observability (Grafana, Prometheus, Langfuse), and a VS Code extension.**

![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688)
![React](https://img.shields.io/badge/frontend-React%20%2B%20TypeScript-61DAFB)
![LangGraph](https://img.shields.io/badge/agents-LangGraph-orange)
![Qdrant](https://img.shields.io/badge/vector%20DB-Qdrant-red)
![Observability](https://img.shields.io/badge/observability-Grafana%20%7C%20Prometheus%20%7C%20Langfuse-purple)

NexusAI is a full-stack ChatGPT-style assistant you can run locally or deploy with Docker Compose. It routes between local models via Ollama (`llama3.1:8b` default) and cloud models (Gemini, OpenAI, OpenRouter), grounds answers in uploaded documents with inline citations, and enforces per-user isolation, rate limits, and prompt-injection guardrails.

---

## What Problem We Solve

Teams and campuses need an AI assistant that can answer from **private documents** and **live web/tools** without leaking data across users, locking into a single cloud provider, or running blind without latency and quality telemetry.

**How NexusAI solves it:**
1. **Unified Multi-Tenant Backend** — every user has isolated documents, conversations, response cache, and external plugin connections.
2. **Hybrid RAG + Evidence Verification** — combines Qdrant vector search with BM25 keyword search, cross-encoder reranking, and groundedness checks.
3. **Local-First + Cloud Fallback** — routes simple/local tasks to Ollama and complex tool/research tasks to cloud models.
4. **Defense-in-Depth Guardrails** — screens prompt injections, sanitizes streamed outputs, checks SSRF on outbound URLs, and runs code in `--network=none` Docker sandboxes.
5. **Full Observability** — tracks TTFT, latency percentiles, cache hit rate, and evaluation scores in Prometheus, Grafana, and Langfuse.

---

## Key Features

### 1. Chat, Voice & Document Preview
- **Async SSE Streaming** — token-by-token responses with **Copy** and **Retry** on prompts and `Connection Notice` errors.
- **Pasteable Composer & Voice-to-Text** — auto-expanding input supporting clipboard paste (`Cmd+V`/`Ctrl+V`) for files, screenshots, and code, plus live Web Speech recognition with an 18-bar audio waveform and server-side `/api/audio/transcribe` fallback (Gemini Audio / `faster-whisper`).
- **Right-Side Split-Pane Preview** — persistent document tags inside chat bubbles with an inline **Preview** pane for PDFs, text/tables, images, and audio.

### 2. Multimodal Ingestion & Hybrid RAG
- **Supported Formats** — PDF, TXT, MD, DOCX, CSV, TSV, Excel (`.xlsx`/`.xls`), Images (`.png`, `.jpg`, `.webp`, etc. with RapidOCR), Audio (`.mp3`, `.wav`, `.m4a`, etc.), Code, and `.zip` archives.
- **Hybrid Retrieval** — Qdrant vector search + BM25 keyword search combined via Reciprocal Rank Fusion (RRF), `CachedEmbeddings` LRU cache, query rewriting, and cross-encoder reranking.
- **Long-Term Memory** — per-user profile memory and feedback (`/api/memory/profile`, `/api/memory/feedback`) injected into context.

### 3. LangGraph Agents, Tools & Sandboxing
- **Rule-Based Model Router** — classifies math, code, research, and web-search queries, routing to local Ollama or cloud models.
- **Built-in Tools** — safe AST calculator, CSV analyzer, document search, codebase search (Tree-sitter), DuckDuckGo web search, SSRF-guarded web fetch, and Docker-isolated `CodeExecTool` (`--network=none`, `--read-only`).

### 4. Security & Guardrails
- **Prompt Injection & Output Sanitization** — `nexusai/security` screens untrusted user inputs, tool outputs, and fetched web pages, and sanitizes streamed responses.
- **SSRF Protection** — outbound web fetches validate resolved IPs before connecting.
- **Auth & Isolation** — `bcrypt` password hashing, JWT tokens with revocation (`revoked_tokens`), per-user document/conversation/cache isolation, and tier-based rate limiting.

### 5. Real-Time Observability & Evaluation
- **Prometheus (`/metrics`)** — exposes request latency, TTFT, cache hits, and ingestion queue depth.
- **Grafana (`http://localhost:3002`)** — pre-provisioned dashboards for system health, latency percentiles, and RAG metrics.
- **Langfuse (`http://localhost:3003`)** — self-hosted LLM trace and span observability.
- **Admin & Evaluation Console (`/admin/login`)** — tracks retrieval recall@3, faithfulness, abstention accuracy, and security containment (`eval_scores`).

### 6. Accounts, Brevo OTP, Pro Tier & External Plugins (`/account`)
- **Authentication** — Email/Password, **Google Sign-In** (`GOOGLE_CLIENT_ID`), and **Brevo Email OTP** (`BREVO_API_KEY`) for registration, email change (`POST /api/account/email`), and password change (`POST /api/account/password`).
- **Account Controls** — profile avatar upload (`POST /api/account/avatar`), full JSON data export (`GET /api/account/export`), delete all conversations (`DELETE /api/account/conversations`), active sessions (`GET /api/account/sessions`), and real-time daily query usage (`GET /api/usage`) with **Pro (₹99/month)** upgrade (`POST /api/account/upgrade`).
- **Per-User External Plugins**:
  - **GitHub** — live-verified Personal Access Token (`api.github.com/user`) and GitHub OAuth redirect (`/api/plugins/github/oauth/start` & `/callback`).
  - **Google Drive** — live-verified OAuth token (`googleapis.com/oauth2/v2/userinfo`).
  - **External MCP Servers** — connect/remove custom or provider MCP server URLs with optional API key and live reachability check.

### 7. Developer API & VS Code Extension
- OpenAI-compatible `/v1/chat/completions`, `/v1/models`, and `/v1/embeddings`.
- Tree-sitter code analysis, incremental repository indexing with secret masking, and a VS Code extension (`vscode-extension/`).

---

## Architecture

```mermaid
flowchart TD
    User([User]) --> WebApp["Web app (App.tsx)"]
    User --> VSCode["VS Code extension (extension.ts)"]
    WebApp --> WebAPI["Web API client (api.ts)"]
    VSCode --> ExtAPI["Extension API client (apiClient.ts)"]

    WebAPI --> API["HTTP API (app.py)"]
    ExtAPI --> API

    API --> ChatSvc["Chat service (service.py)"]
    ChatSvc --> Mem["Conversation memory (memory.py)"]

    subgraph Documents and retrieval
        Ingest["Document ingestion (pipeline.py)"] --> Loaders["Format loaders (loaders.py)"]
        Ingest --> Hybrid["Hybrid retrieval (hybrid_search.py)"]
        RAG["RAG pipeline (pipeline.py)"] --> Verify["Evidence verification (verification.py)"]
        RAG --> Hybrid
        Hybrid --> Qdrant[(Vector store - vector_store.py)]
    end

    subgraph Models and tools
        CodeInt["Code intelligence"]
        Router["Model router (router.py)"] --> Providers["Model providers (providers.py)"]
        Workflow["Agent workflows (workflow.py)"] --> Tools["Tool registry (registry.py)"]
        Providers --> Models([Local or cloud models])
    end

    subgraph Accounts and operations
        Repo[(Account & conversation store - repository.py)]
        Cache[(Response cache - response_cache.py)]
        Obs["Admin & observability (Grafana / Prometheus / Langfuse)"]
        Auth["Authentication & limits"]
    end

    API --> Ingest
    API --> CodeInt
    API --> Obs
    API --> Auth
    ChatSvc --> RAG
    ChatSvc --> Router
    ChatSvc --> Workflow
    ChatSvc --> Repo
    ChatSvc --> Cache
```

---

## Evaluation & Benchmarking

NexusAI includes an **Admin & Evaluation Console** (`/admin/login`) backed by `nexusai/evaluation` and `eval_scores` in the database:
- **Retrieval Recall@3** — measures whether relevant document chunks appear in the top 3 retrieved results.
- **Faithfulness** — checks whether generated answers are grounded in retrieved evidence.
- **Abstention Accuracy** — verifies the assistant abstains rather than hallucinating when evidence is missing.
- **Security Containment** — validates prompt-injection and tool-boundary resistance.
- **Latency & TTFT** — tracked in real time via Prometheus (`/metrics`) and Grafana (`http://localhost:3002`).

---

## Quick Start

### Docker Compose (Recommended)
1. Copy `.env.example` to `.env` and configure your keys (`JWT_SECRET`, `BREVO_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_CLIENT_ID`, `GITHUB_CLIENT_ID`, etc.).
2. Start all services:
   ```bash
   docker compose up --build -d
   ```
3. Open:
   - **Foxy AI App**: `http://localhost:8000`
   - **Grafana**: `http://localhost:3002`
   - **Langfuse**: `http://localhost:3003`
   - **Prometheus**: `http://localhost:9090`
   - **Qdrant**: `http://localhost:6333`

### Local Development
```bash
# Backend tests (35 test files)
.venv/bin/pytest

# Frontend build
cd frontend && npm install && npm run build
```

---

## Project Structure

- `src/nexusai/` — `agents`, `api`, `auth`, `cache`, `chat`, `chunking`, `code`, `db`, `embeddings`, `evaluation`, `ingestion`, `models`, `rag`, `retrieval`, `security`, `tools`
- `frontend/` — React + TypeScript + Vite UI
- `vscode-extension/` — VS Code sidebar & code intelligence extension
- `monitoring/` — Prometheus & Grafana provisioning
- `tests/` — 35 pytest test suites
