# ── Build stage ───────────────────────────────────────────────────────────
# Compilers and pip are confined to this stage; only the finished virtual
# environment is copied into the runtime image.
FROM python:3.11-slim AS builder

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential && \
    rm -rf /var/lib/apt/lists/*

RUN python -m venv --without-pip /opt/venv

COPY pyproject.toml README.md LICENSE ./
COPY src/ src/

# Editable install: the environment refers to /app/src, which the runtime stage
# provides at the same path.
RUN pip --python /opt/venv/bin/python install --no-cache-dir -e "."

# ── Runtime stage ─────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

WORKDIR /app

# Apply Debian security updates published since the base image was built, and
# remove the base image's packaging tools, which nothing uses at runtime.
# ensurepip is included because it bundles its own copies of pip and setuptools.
RUN apt-get update && apt-get upgrade -y --no-install-recommends && \
    rm -rf /var/lib/apt/lists/* && \
    pip uninstall -y --root-user-action=ignore setuptools wheel packaging pip && \
    rm -rf /usr/local/lib/python3*/ensurepip

COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY pyproject.toml README.md LICENSE ./
COPY src/ src/
COPY configs/ configs/
COPY data/samples/ data/samples/
# Bootstrap scripts (RBAC seed + initial admin) must be runnable inside the
# container so they use the same DATABASE_URL and PASSWORD_PEPPER as the server.
COPY scripts/ scripts/

EXPOSE 8000

CMD ["affectlog", "serve", "--host", "0.0.0.0", "--port", "8000"]
