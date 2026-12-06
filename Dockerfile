FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/app/.cache/huggingface \
    DB_PATH=/app/var/grievancedesk.db \
    UPLOAD_DIR=/app/var/uploads \
    PORT=8000

# Hugging Face Spaces runs containers as uid 1000; use the same non-root user everywhere.
RUN useradd --create-home --uid 1000 appuser
WORKDIR /app

RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bake the multilingual embedding model into the image so start-up needs no download. Hosts too small for the
# model (EMBEDDINGS_ENABLED=false, passed as a build argument) skip it and use the TF-IDF fallback.
ARG EMBED_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
ARG EMBEDDINGS_ENABLED=true
RUN if [ "$EMBEDDINGS_ENABLED" = "true" ]; then \
      python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('${EMBED_MODEL}')"; \
    fi

COPY --chown=appuser:appuser . .
RUN mkdir -p /app/var/uploads /app/.cache && chown -R appuser:appuser /app/var /app/.cache

USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/api/health', timeout=4)"
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
