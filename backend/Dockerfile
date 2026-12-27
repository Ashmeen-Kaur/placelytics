# Build context is the repository root (see docker-compose.yml)
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/srv:/srv/backend
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 gcc libpq-dev && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY ml ml
COPY scripts scripts
COPY alembic alembic
COPY data/knowledge data/knowledge
COPY data/eval data/eval
COPY alembic.ini pytest.ini ./
RUN chmod +x scripts/docker_entrypoint.sh
WORKDIR /srv/backend
EXPOSE 8000
CMD ["/srv/scripts/docker_entrypoint.sh"]
