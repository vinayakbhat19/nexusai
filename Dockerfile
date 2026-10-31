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

# Install Python package dependencies
COPY pyproject.toml requirements-dev.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir ".[all]"

# Copy application source code and built frontend distribution
COPY src/ ./src/
COPY tests/ ./tests/
COPY --from=frontend-builder /build/dist ./frontend/dist

# Install editable application
RUN pip install --no-cache-dir -e .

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

ENTRYPOINT ["nexusai", "serve", "--host", "0.0.0.0", "--port", "8000"]

