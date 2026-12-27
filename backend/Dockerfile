FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Create non-root user for container safety
RUN adduser --disabled-password --gecos "" relayvault

COPY pyproject.toml ./
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY mock_mcp_servers ./mock_mcp_servers

RUN pip install --upgrade pip && pip install ".[cloud]" && chown -R relayvault:relayvault /app

USER relayvault

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
