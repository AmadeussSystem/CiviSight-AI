FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    EASYOCR_MODULE_PATH=/app/data/models/easyocr \
    YOLO_CONFIG_DIR=/tmp/Ultralytics

# System libraries required by opencv-python (non-headless) and PyTorch/OpenMP
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Non-root UID 1000 user (compatible with both local Docker and Hugging Face Spaces)
RUN useradd -m -u 1000 appuser

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Ensure persistent mount directories exist (mount /app/data via Docker volume for
# data/sample_videos, data/models, data/evidence, and SQLite DB via DATABASE_URL)
RUN mkdir -p /app/data/sample_videos /app/data/models/easyocr /app/data/evidence \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 7860

# PORT defaults to 7860 (Hugging Face Spaces); docker-compose sets PORT=8000
CMD ["sh", "-c", "python scripts/init_db.py && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
