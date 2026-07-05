FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# hot-news-spotlight: route apt through the Tsinghua mirror so the
# build container (which can't always reach deb.debian.org directly)
# can install the playwright system dependencies. The python:3.11-slim
# base image is built on trixie, so we point at the matching suite.
RUN sed -i 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g; s|security.debian.org|mirrors.tuna.tsinghua.edu.cn|g' \
        /etc/apt/sources.list.d/debian.sources 2>/dev/null || true

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        gcc \
        default-libmysqlclient-dev \
        pkg-config \
        curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN pip install --upgrade pip && pip install .

# hot-news-spotlight: install the chromium runtime used by the lazy
# playwright fallback fetcher. `--with-deps` pulls the system libs
# (libnss3, libatk, fonts) chromium needs; without them the browser
# silently fails to launch when fallback fires. The apt source switch
# above keeps `playwright install --with-deps` reachable from the
# build sandbox.
RUN playwright install chromium --with-deps

COPY . .

# Create data directory for INITIAL_PASSWORD
RUN mkdir -p /app/data && chmod 700 /app/data

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -fsS http://localhost:8000/api/v1/healthz || exit 1

# Run alembic migrations on startup, then uvicorn.
# Single alembic attempt; docker-compose depends_on ensures MySQL is healthy.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]