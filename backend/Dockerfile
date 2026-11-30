FROM python:3.12-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /build
COPY requirements.txt ./requirements.txt
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install --upgrade 'setuptools>=78.1.1' \
    && /opt/venv/bin/pip install -r requirements.txt

FROM python:3.12-slim AS test
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-dev.txt ./requirements-dev.txt
COPY requirements.txt ./requirements.txt
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install -r requirements-dev.txt
COPY app ./app
COPY tests ./tests
COPY pyproject.toml ./pyproject.toml
CMD ["python", "-m", "pytest", "tests", "-v"]

FROM python:3.12-slim AS runtime-base

WORKDIR /app

RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends curl \
    && apt-get purge -y --auto-remove python3-setuptools \
    && /usr/local/bin/python -m pip install --no-cache-dir --upgrade 'setuptools>=78.1.1' \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system app \
    && useradd --system --gid app --home-dir /app --no-create-home app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=app:app app ./app
RUN find /usr/lib /usr/local/lib /opt/venv -iname '*setuptools*' -exec rm -rf {} + \
    && /usr/local/bin/python -c "import importlib.util; assert importlib.util.find_spec('setuptools') is None"

FROM scratch AS runtime
COPY --from=runtime-base / /

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000
WORKDIR /app
USER app
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=5s --start-period=30s --retries=5 \
  CMD curl --fail --silent http://127.0.0.1:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
