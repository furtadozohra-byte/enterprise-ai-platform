FROM python:3.12-slim

WORKDIR /app

# Every package is installed only if its hash matches requirements.lock (7 Dec 2026).
COPY requirements.lock .
RUN pip install --no-cache-dir --require-hashes -r requirements.lock

COPY src/ ./src/

RUN mkdir -p /app/data/documents /app/data/vectors

ENV PYTHONPATH=/app
ENV APP_ENV=production

CMD ["python3", "src/workflows/ma_workflow_mcp.py"]
