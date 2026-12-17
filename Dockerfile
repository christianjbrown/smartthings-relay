FROM python:3.15-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
# The app's own Python comes first, so "python -m smartthings_relay..." works in docker compose run.
ENV PATH="/app/.venv/bin:$PATH"

WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev

# The volume for the tado° sign-in starts out owned by the user the relay runs as.
RUN mkdir /data && chown nobody /data
USER nobody
CMD ["/app/.venv/bin/python", "-m", "smartthings_relay"]
