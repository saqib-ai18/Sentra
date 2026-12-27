FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV SENTRA_DB_PATH=/data/sentra.db

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY agentguard/ ./agentguard/

RUN useradd --system --uid 10001 --create-home appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data

USER appuser

EXPOSE 8000

VOLUME ["/data"]

CMD ["sh", "-c", "uvicorn agentguard.proxy:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]