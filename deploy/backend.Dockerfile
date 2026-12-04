# Adrian backend image: the API, the worker and the migration step all run from it.
#
# Big picture: Python 3.12 with the locked dependencies (uv.lock), plus Chromium and the
# system libraries it needs, because the worker opens scanned sites in a real browser.
# It runs as an unprivileged user; screenshots go to /data/media (a Docker volume).

FROM python:3.12-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:0.11.17 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    PATH="/app/.venv/bin:$PATH"

# Dependencies first, so code-only changes rebuild in seconds.
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY backend/ ./
RUN uv sync --frozen --no-dev

# Chromium and its system libraries, readable by every user. Playwright's bundled Node
# needs libatomic, which the slim image leaves out.
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && playwright install --with-deps chromium && chmod -R a+rX /ms-playwright \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home adrian && mkdir -p /data/media && chown adrian /data/media
USER adrian
