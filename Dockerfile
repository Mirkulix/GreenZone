# ─── GreenZone Multi-Stage Build ─────────────────────────────────────────────
# Stage 1: Frontend Build
FROM node:20-alpine AS frontend-build
WORKDIR /build

# Dashboard
COPY dashboard-react/package.json dashboard-react/package-lock.json ./dashboard-react/
RUN cd dashboard-react && npm ci --silent

COPY dashboard-react/ ./dashboard-react/
RUN cd dashboard-react && npx vite build

# Mobile
COPY frontend/package.json frontend/package-lock.json ./frontend/
RUN cd frontend && npm ci --silent

COPY frontend/ ./frontend/
RUN cd frontend && npx vite build

# ─── Stage 2: Production Image ──────────────────────────────────────────────
FROM python:3.13-slim

WORKDIR /app

# System-Dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    nginx curl && \
    rm -rf /var/lib/apt/lists/*

# Python Dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Backend
COPY backend/ ./backend/

# Frontend Builds aus Stage 1
COPY --from=frontend-build /build/dashboard-react/dist ./dashboard-react/dist
COPY --from=frontend-build /build/frontend/dist ./frontend/dist

# Static files (PWA)
COPY frontend/public/ ./frontend/public/

# Scripts
COPY scripts/ ./scripts/
RUN chmod +x scripts/*.sh 2>/dev/null || true

# Nginx Config
COPY docker/nginx.conf /etc/nginx/nginx.conf

# Start-Script
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Non-root User für Backend-Prozess
RUN groupadd -r appuser && useradd -r -g appuser -d /app appuser

# Volumes für persistente Daten
VOLUME ["/app/data", "/app/uploads", "/app/backups"]

# Ports
EXPOSE 80

# Healthcheck
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl -f http://localhost:8510/api/healthcheck || exit 1

ENTRYPOINT ["/entrypoint.sh"]
