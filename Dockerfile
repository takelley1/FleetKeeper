# Path: Dockerfile
# Description: Build the hardened Simplectl Django server image with multi-stage best practices.
FROM python:3.12.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:${PATH}"

WORKDIR /build

RUN python -m venv "${VIRTUAL_ENV}"

COPY requirements.txt /build/requirements.txt

RUN apt-get update \
    && apt-get install --no-install-recommends -y build-essential \
    && pip install --no-cache-dir --no-compile -r /build/requirements.txt \
    && apt-get purge -y build-essential \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

FROM python:3.12.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:${PATH}" \
    DJANGO_SETTINGS_MODULE=simplectl.settings \
    PYTHONPATH=/app/simplectl \
    SIMPLECTL_SERVER_PORT=8000 \
    SIMPLECTL_GUNICORN_WORKERS=3

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv

RUN groupadd --system simplectl \
    && useradd --system --gid simplectl --create-home --home-dir /home/simplectl \
    --shell /usr/sbin/nologin simplectl

COPY deploy /app/deploy
COPY simplectl /app/simplectl
COPY scripts/simplectl_server_entrypoint.sh /usr/local/bin/simplectl_entrypoint.sh
RUN chmod +x /usr/local/bin/simplectl_entrypoint.sh

RUN mkdir -p /app/data \
    /app/simplectl/staticfiles \
    && chown -R simplectl:simplectl /app /home/simplectl

WORKDIR /app/simplectl

VOLUME ["/app/data", "/app/simplectl/staticfiles"]

EXPOSE 8000

USER simplectl

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["/opt/venv/bin/python", "/app/deploy/healthchecks/server.py"]

ENTRYPOINT ["/usr/local/bin/simplectl_entrypoint.sh"]
