FROM python:3.14-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends build-essential pkg-config default-libmysqlclient-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY scripts/m0/django.txt scripts/m0/django.txt
COPY backend/requirements.txt backend/requirements.txt
RUN python -m pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
RUN useradd --create-home campus && install -d -m 0700 -o campus -g campus /var/lib/campus
USER campus
