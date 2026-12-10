# Documentary Studio AI v1.0.0 — Persistent-Disk Backend Container (Railway / Render / Fly.io)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DSAI_REMOTE_MODE=true \
    DSAI_STORAGE_ROOT=/data/storage \
    DSAI_DB_PATH=/data/documentary_studio.db \
    PORT=8742

# Install real media processing, OCR, local TTS, and fonts
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    tesseract-ocr \
    libsndfile1 \
    espeak-ng \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Run as non-root least-privilege user
RUN useradd -m -u 1000 dsai
WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY engines /app/engines
COPY licenses /app/licenses
COPY pytest.ini /app/pytest.ini

RUN mkdir -p /data/storage && chown -R dsai:dsai /app /data
USER dsai

VOLUME ["/data"]
EXPOSE 8742

# Apply SQLite WAL migrations then launch FastAPI (fails closed if DSAI_API_KEY is unset)
CMD ["sh", "-c", "python -m alembic -c backend/alembic.ini upgrade head && exec python -m uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8742}"]
