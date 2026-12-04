# ==============================================================================
# Stage 1: Build React TypeScript Frontend
# ==============================================================================
FROM node:20-alpine AS frontend-builder
WORKDIR /build

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# ==============================================================================
# Stage 2: Python 3.11 Application Runtime
# ==============================================================================
FROM python:3.11-slim AS runtime

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python package dependencies with source layout present for setuptools egg_info
COPY pyproject.toml README.md requirements-dev.txt ./
COPY src/ ./src/
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -e ".[dev,rag,agents,api,observability]" && \
    pip uninstall -y opencv-python && \
    pip install --no-cache-dir opencv-python-headless

# Copy migrations, benchmark snapshot, tests, and built frontend distribution
COPY alembic.ini ./
COPY alembic/ ./alembic/
COPY benchmark_results.json ./
COPY tests/ ./tests/
COPY --from=frontend-builder /build/dist ./frontend/dist

# Create persistent storage directories
RUN mkdir -p /app/data/qdrant /app/data/uploads

ENV ENVIRONMENT=production \
    APP_NAME=NexusAI \
    PYTHONUNBUFFERED=1 \
    VECTOR_STORE_PATH=/app/data/qdrant \
    API_HOST=0.0.0.0 \
    API_PORT=8000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

ENTRYPOINT ["sh", "-c", "alembic upgrade head && exec nexusai serve --host 0.0.0.0 --port 8000"]

