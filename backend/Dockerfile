FROM docker.io/library/node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e AS frontend-build
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src src
RUN npm run build

FROM docker.io/library/python:3.14-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85 AS builder
RUN apt-get update && apt-get install -y --no-install-recommends build-essential pkg-config default-libmysqlclient-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY scripts/m0/django.txt scripts/m0/django.txt
COPY backend/requirements.txt backend/requirements.txt
COPY backend/requirements-runtime.txt backend/requirements-runtime.txt
RUN python -m pip wheel --no-cache-dir --wheel-dir /wheels -r backend/requirements.txt \
    && python -m pip wheel --no-cache-dir --wheel-dir /wheels-runtime -r backend/requirements-runtime.txt

FROM docker.io/library/python:3.14-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85 AS demo
ARG CAMPUS_UID=1000
ARG CAMPUS_GID=1000
RUN apt-get update && apt-get install -y --no-install-recommends libmariadb3 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY scripts/m0/django.txt scripts/m0/django.txt
COPY backend/requirements.txt backend/requirements.txt
COPY --from=builder /wheels /wheels
RUN python -m pip install --no-cache-dir --no-index --find-links /wheels -r backend/requirements.txt \
    && rm -rf /wheels
COPY backend backend
COPY scripts/supplement/live_http.py scripts/supplement/seed_demo.py scripts/supplement/
RUN groupadd --gid "${CAMPUS_GID}" campus \
    && useradd --uid "${CAMPUS_UID}" --gid "${CAMPUS_GID}" --create-home campus \
    && install -d -m 0700 -o "${CAMPUS_UID}" -g "${CAMPUS_GID}" /var/lib/campus
USER campus

FROM demo AS staging
USER root
COPY backend/requirements-runtime.txt backend/requirements-runtime.txt
COPY --from=builder /wheels-runtime /wheels-runtime
RUN python -m pip install --no-cache-dir --no-index --find-links /wheels-runtime -r backend/requirements-runtime.txt \
    && rm -rf /wheels-runtime
COPY --from=frontend-build /web/dist /app/frontend/dist
ENV CAMPUS_FRONTEND_DIST=/app/frontend/dist
RUN python backend/manage.py collectstatic --noinput \
    && chown -R campus:campus /app/backend/collected-static
USER campus
WORKDIR /app/backend

FROM docker.io/library/caddy:2.10-alpine@sha256:4c6e91c6ed0e2fa03efd5b44747b625fec79bc9cd06ac5235a779726618e530d AS edge
COPY --from=staging /app/backend/collected-static /srv/static
COPY deploy/Caddyfile /etc/caddy/Caddyfile

FROM demo AS default
