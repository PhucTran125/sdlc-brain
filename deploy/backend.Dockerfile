FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
COPY backend/src ./src
RUN uv sync --frozen --no-dev

FROM python:3.13-slim
RUN useradd --create-home --uid 10001 kb
WORKDIR /app/backend
COPY --from=build /app/backend /app/backend
COPY backend/alembic.ini ./alembic.ini
COPY backend/migrations ./migrations
COPY config /app/config
COPY samples/synthetic /app/samples/synthetic
ENV PATH="/app/backend/.venv/bin:$PATH" \
    KB_LLM_CONFIG=/app/config/llm.yaml \
    KB_GUARD_CONFIG=/app/config/guard.yaml \
    KB_RAW_STORE_DIR=/data/raw \
    KB_IN_CONTAINER=true \
    PYTHONUNBUFFERED=1
RUN mkdir -p /data/raw && chown -R kb /data
USER kb
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz')" || exit 1
CMD ["python", "-m", "sdlc_brain", "api", "--host", "0.0.0.0", "--port", "8000"]
