FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
COPY langgraph ./langgraph
COPY backend ./backend
RUN uv sync --frozen --all-packages --no-dev
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
CMD exec gunicorn talent_scout_backend.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 1 --worker-class gthread --threads 4 --timeout 120 --graceful-timeout 120
