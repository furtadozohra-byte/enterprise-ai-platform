FROM python:3.12-slim

WORKDIR /app

# Every package is installed only if its hash matches requirements.lock (7 Dec 2026).
COPY requirements.lock .
RUN pip install --no-cache-dir --require-hashes -r requirements.lock
# OCR language data for the page check (src/diligence/page_check.py), from Debian's signed archive
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*

COPY src/ ./src/

RUN mkdir -p /app/data/documents /app/data/vectors

ENV PYTHONPATH=/app
ENV APP_ENV=production

CMD ["python3", "src/workflows/ma_workflow_mcp.py"]
