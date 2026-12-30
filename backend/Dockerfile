FROM docker.io/library/node:22-bookworm-slim AS frontend-build
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src src
RUN npm run build

FROM docker.io/library/python:3.14-slim-bookworm AS demo
RUN apt-get update && apt-get install -y --no-install-recommends build-essential pkg-config default-libmysqlclient-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY scripts/m0/django.txt scripts/m0/django.txt
COPY backend/requirements.txt backend/requirements.txt
RUN python -m pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY scripts/supplement/live_http.py scripts/supplement/seed_demo.py scripts/supplement/
RUN useradd --uid 1000 --create-home campus && install -d -m 0700 -o campus -g campus /var/lib/campus
USER campus

FROM demo AS staging
USER root
COPY backend/requirements-runtime.txt backend/requirements-runtime.txt
RUN python -m pip install --no-cache-dir -r backend/requirements-runtime.txt
COPY --from=frontend-build /web/dist /app/frontend/dist
ENV CAMPUS_FRONTEND_DIST=/app/frontend/dist
RUN python backend/manage.py collectstatic --noinput
USER campus
WORKDIR /app/backend

FROM docker.io/library/caddy:2.10-alpine AS edge
COPY --from=staging /app/backend/collected-static /srv/static
COPY deploy/Caddyfile /etc/caddy/Caddyfile

FROM demo AS default
