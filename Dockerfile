FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/

RUN mkdir -p /app/data/documents /app/data/vectors

ENV PYTHONPATH=/app
ENV APP_ENV=production

EXPOSE 8000

CMD ["python3", "src/workflows/ma_workflow_mcp.py"]
