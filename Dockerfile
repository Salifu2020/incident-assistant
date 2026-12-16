# Single-container image: FastAPI backend + Streamlit UI.
# Built by Hugging Face Spaces (Docker SDK) and by Railway (see railway.docker.json).
# For the multi-container layout use docker-compose.yml (Dockerfile.docker = API only).
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app \
    HOME=/home/user \
    HF_HOME=/app/.cache/huggingface \
    EMBEDDING_MODEL=all-MiniLM-L6-v2 \
    DEMO_PRELOAD=1 \
    ENABLE_DEMO_LOGIN=1 \
    API_PORT=8000 \
    HOST=0.0.0.0 \
    STREAMLIT_SERVER_FILE_WATCHER_TYPE=none \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    STREAMLIT_SERVER_ENABLE_XSRF_PROTECTION=false \
    STREAMLIT_SERVER_ENABLE_CORS=false

# Hugging Face Spaces runs containers as uid 1000.
RUN useradd -m -u 1000 user && mkdir -p /app && chown user:user /app
WORKDIR /app

# Dependencies first so code edits reuse this layer. Every pin has a prebuilt wheel
# for Python 3.11 (verified with --only-binary), so no compiler is needed.
COPY requirements-api.txt .
RUN pip install -r requirements-api.txt

USER user

# Bake the embedding model into the image so the first request never waits on a download.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('${EMBEDDING_MODEL}')"

COPY --chown=user:user src/ ./src/
COPY --chown=user:user run.py ./
COPY --chown=user:user .streamlit/ ./.streamlit/
COPY --chown=user:user sample_docs/ ./sample_docs/
COPY --chown=user:user scripts/start_all.sh ./scripts/start_all.sh
RUN mkdir -p data logs .chromadb ingested_files source_files exports backups

# Public port: Spaces expects 7860 (app_port in the Space README). Railway injects PORT.
EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/_stcore/health' % os.environ.get('PORT','7860'), timeout=5)" || exit 1

CMD ["bash", "scripts/start_all.sh"]
