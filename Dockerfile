
# -----------------------------------
# Stage 1: Build React frontend
# -----------------------------------

FROM node:22-bookworm-slim AS frontend-builder

WORKDIR /frontend

COPY frontend/package.json ./
COPY frontend/package-lock.json ./

RUN npm ci

COPY frontend/ ./

RUN npm run build


# -----------------------------------
# Stage 2: Python backend
# -----------------------------------

FROM python:3.12-slim-bookworm

COPY --from=frontend-builder /usr/local/bin/node /usr/local/bin/node

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1


# Install system dependencies

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ffmpeg \
        ca-certificates \
        fonts-dejavu-core \
        fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

RUN node --version
# Install Python dependencies

COPY requirements.txt ./

RUN pip install --no-cache-dir \
    -r requirements.txt


# Copy backend source code

COPY modules/ ./modules/

COPY api.py ./

COPY main.py ./


# Copy compiled frontend

COPY --from=frontend-builder \
    /frontend/dist \
    ./frontend/dist


# Create application directories

RUN mkdir -p \
    /app/input/uploads \
    /app/output/jobs


EXPOSE 8000


CMD ["python", "-m", "uvicorn", "api:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "1"]
