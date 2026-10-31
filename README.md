# NexusAI
## Multi-Model RAG, Intelligent Routing, and Tool-Calling Platform

[![Python Version](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests Status](https://img.shields.io/badge/tests-67%20passing-brightgreen.svg)](#-test-suite)
[![Code Style: Ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)
[![Architecture: LangGraph](https://img.shields.io/badge/orchestration-LangGraph-orange.svg)](https://github.com/langchain-ai/langgraph)
[![Vector DB: Qdrant](https://img.shields.io/badge/vector%20db-Qdrant-red.svg)](https://qdrant.tech/)

NexusAI is a production-oriented, document-grounded AI system combining **Hybrid Retrieval-Augmented Generation (RAG)**, multiple local & cloud LLM providers, an **explainable model router**, application-governed **tool calling**, and **bounded LangGraph multi-step agent workflows**.

---

## 🏛️ Architecture Overview

The system isolates document processing, retrieval, model execution, tool calling, and evaluation:

```mermaid
flowchart TD
    User([User Request / Query]) --> Router[Intelligent Model Router]
    User --> RAG[RAG Pipeline Engine]

    subgraph "Ingestion & Indexing"
        Docs[PDF, TXT, MD, DOCX, CSV] --> Loader[Document Loader Factory]
        Loader --> Chunker[Hierarchical Chunker]
        Chunker --> Embeddings[Local FastEmbed / BGE-small]
        Embeddings --> Qdrant[(Persistent Qdrant Vector DB)]
        Chunker --> BM25[(BM25 Keyword Index)]
    end

    subgraph "Hybrid Retrieval"
        RAG --> Dense[Dense Vector Search]
        RAG --> Sparse[BM25 Keyword Search]
        Dense & Sparse --> RRF[Reciprocal Rank Fusion - RRF]
        RRF --> Rerank[Cross-Encoder Reranker]
    end

    subgraph "Generation & Verification"
        Rerank --> Context[Context Builder & Citation Mapper]
        Context --> Gateway[Multi-Model Gateway]
        Gateway --> LocalLLM[Ollama (Local)]
        Gateway --> CloudLLM[Gemini / OpenAI (Cloud)]
        Gateway --> MockLLM[Mock Provider (Test/Offline)]
        Gateway --> Verifier[Evidence Verifier]
        Verifier --> Response([Evidence-Grounded RAG Response])
    end

    subgraph "Bounded LangGraph Agent"
        Agent[Agent Workflow] --> ToolRegistry[Controlled Tool Registry]
        ToolRegistry --> Calc[Safe Calculator]
        ToolRegistry --> DocSearch[Knowledge Search]
        ToolRegistry --> CSVTool[Deterministic CSV Analysis]
        ToolRegistry --> CodeSearch[Restricted Codebase Search]
        ToolRegistry --> Verifier
    end
```

---

## 📂 Verified Project Structure

```
nexusai/
├── Dockerfile                  # Multi-stage production container build
├── docker-compose.yml          # Containerized deployment & volume persistence
├── pyproject.toml              # Modern dependency configuration and tooling
├── requirements-dev.txt        # Development dependencies
├── .env.example                # Environment variable configuration template
│
├── src/nexusai/
│   ├── __init__.py             # Package exports & versioning
│   ├── config.py               # Validated Pydantic BaseSettings with .env overrides
│   ├── schemas.py              # Domain data contracts (Document, Chunk, SearchResult, RAGResponse)
│   ├── cli.py                  # Click CLI (info, config, ingest, query, route, eval, serve)
│   ├── ingestion/
│   │   ├── loaders.py          # PDF (pypdf), DOCX, CSV, Markdown, and TXT loaders
│   │   └── pipeline.py         # Ingestion orchestration and vector store sync
│   ├── chunking/
│   │   └── chunker.py          # Hierarchical boundary chunker preserving metadata & pages
│   ├── embeddings/
│   │   ├── base.py             # BaseEmbeddings abstract contract
│   │   └── providers.py        # Local FastEmbed (BGE-small), OpenAI, & deterministic Mock
│   ├── retrieval/
│   │   ├── vector_store.py     # Qdrant client (local persistent disk & in-memory modes)
│   │   ├── hybrid_search.py    # Reciprocal Rank Fusion (RRF) combining dense + BM25
│   │   ├── query_rewriter.py   # Multi-query expansion & comparative query decomposition
│   │   └── reranker.py         # Configurable cross-encoder precision reranker
│   ├── models/
│   │   ├── providers.py        # Gateway supporting Ollama, Gemini, OpenAI, & Mock with fallback
│   │   └── router.py           # Explainable rule-based routing policy & capability checks
│   ├── rag/
│   │   ├── pipeline.py         # Query preparation, context assembly, generation & citations
│   │   └── verification.py     # Token-level claim groundedness checking and hallucination detection
│   ├── tools/
│   │   ├── registry.py         # Tool registry, JSON schema export, and execution limits
│   │   ├── calculator.py       # Safe AST mathematical expression evaluator (no eval)
│   │   ├── document_search.py  # Knowledge base search tool
│   │   ├── csv_analysis.py     # Deterministic CSV summaries, stats, filters & aggregations
│   │   └── codebase_search.py  # Path-contained code search, grep, and file inspection
│   ├── agents/
│   │   └── workflow.py         # Bounded LangGraph multi-step reasoning workflow
│   ├── evaluation/
│   │   └── metrics.py          # Recall@K, Precision@K, Faithfulness, Abstention, & Benchmark runner
│   └── api/
│       └── app.py              # FastAPI REST backend with SSE streaming & React frontend mount
│
├── frontend/                   # React + TypeScript + Vite modern web UI
│   ├── package.json
│   ├── vite.config.ts
│   ├── index.html
│   └── src/
│       ├── App.tsx             # Interactive dashboard (RAG, Docs, Agent, Routing, Benchmark)
│       ├── api.ts              # Typed API client with document management & SSE stream support
│       └── types.ts            # Frontend schema contracts
│
└── tests/                      # 67 Automated tests across all milestones
    ├── conftest.py             # Pytest configuration and isolation fixtures
    ├── test_config.py          # Settings validation & secret masking tests
    ├── test_schemas.py         # Pydantic schema validation tests
    ├── test_cli.py             # Click CLI execution tests
    ├── test_ingestion.py       # PDF, DOCX, CSV, TXT loaders & size limits
    ├── test_chunking.py        # Text splitting & page metadata preservation
    ├── test_retrieval.py       # Qdrant persistent storage, search & idempotency
    ├── test_router.py          # Model routing classification & policy tests
    ├── test_rag_pipeline.py    # Citations, groundedness, & abstention tests
    ├── test_tools.py           # Calculator, CSV, Codebase tools & safety bounds
    ├── test_agents.py          # LangGraph multi-step loops & step limits
    ├── test_evaluation.py      # Recall@K, Faithfulness, and benchmark runner
    └── test_api.py             # FastAPI REST endpoints, SSE streams & document management
```

---

## ⚡ Quickstart

### 1. Local Environment Setup

Requires Python 3.11 or 3.12:

```bash
cd nexusai

# Create virtual environment
python3.11 -m venv .venv
source .venv/bin/activate

# Install package with all dependencies
pip install -e ".[all]"
```

### 2. Environment Configuration

```bash
cp .env.example .env
# Edit .env with your keys (e.g. GEMINI_API_KEY, OPENAI_API_KEY, OLLAMA_BASE_URL)
```

### 3. Run Automated Tests

```bash
pytest tests/ -v
# Verified result: 67 passed in < 3.0s
```

### 4. Start the Application Server

```bash
nexusai serve --host 0.0.0.0 --port 8000
```
Open **http://localhost:8000** in your browser to interact with the full web interface, or visit **http://localhost:8000/docs** for the OpenAPI documentation.

---

## 💻 CLI Usage

NexusAI includes a built-in CLI:

```bash
# Display system status and configuration
nexusai info
nexusai config

# Ingest documents from a file or folder
nexusai ingest ./data/sample.pdf

# Query document evidence with citations and verification
nexusai query "What are the security requirements for tools?"

# Evaluate routing decision for a given task
nexusai route "Compare quarterly financial performance in the CSV"

# Run repeatable benchmark evaluation
nexusai eval --top-k 3
```

---

## 📊 Evaluation & Verification Results

NexusAI includes an evaluation runner measuring retrieval and generation quality:

- **Recall@K & Precision@K**: Evaluates whether relevant parent documents appear in top-k retrieved passages.
- **Abstention Accuracy**: Validates that out-of-domain queries correctly abstain rather than hallucinating unsupported facts.
- **Faithfulness Score**: Measures token-level groundedness of claims against retrieved source evidence.
- **Latency Observability**: Tracks retrieval, reranking, and generation latency in milliseconds.

To run the benchmark:
```bash
nexusai eval
```

---

## 🐳 Docker Deployment

Deploy with Docker Compose:

```bash
# Build and run containerized platform
docker compose up --build -d

# Check service health
docker compose ps
curl http://localhost:8000/health
```

---

## 🔒 Security & Safe Execution Safeguards

- **Path Traversal Protection**: `CSVAnalysisTool` and `CodebaseSearchTool` enforce boundary containment against directory traversal (`..`) using `path.relative_to()`.
- **AST-based Safe Calculator**: Mathematical expressions are parsed strictly through Python's `ast` module against an operator whitelist; unrestricted `eval()` is strictly prohibited.
- **Bounded Agent Workflows**: LangGraph transitions enforce `max_iterations` limits and skip duplicate consecutive tool calls to prevent infinite execution loops.
- **Credential Protection**: Configuration dictionary methods automatically mask sensitive API keys (`sk-...`, `AIza...`) in logs, CLI output, and REST responses.

---

## 📝 Verified Portfolio Resume Bullets

Based on verified capabilities and test-verified code:

- **Engineered an enterprise-grade Multi-Model RAG & Agent platform** in Python 3.11 with FastAPI, LangGraph, and React/TypeScript, supporting PDF, DOCX, CSV, and Markdown ingestion.
- **Implemented Hybrid Search with Reciprocal Rank Fusion (RRF)** combining dense Qdrant vector retrieval (local embedded & persistent storage) with sparse BM25 keyword matching and cross-encoder reranking.
- **Architected an explainable Model Router and Gateway** orchestrating local Ollama models and cloud LLMs (Gemini/OpenAI) with automatic error fallback and latency tracking.
- **Designed a bounded LangGraph agent workflow** with strict AST-governed tool calling (Calculator, Codebase Search, CSV Analysis), preventing infinite loops, path traversal attacks, and arbitrary code execution.
- **Built an automated evidence verification and evaluation harness** tracking Recall@K, groundedness faithfulness, and abstention accuracy, validated by 67 automated unit/integration tests running in < 3s.
