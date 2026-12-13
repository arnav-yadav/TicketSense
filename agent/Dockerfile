# Build context is the repo root (see docker-compose.yml) so the schema is copied in,
# keeping <root>/agent/app and <root>/schema in the same relative layout as in the repo.
FROM python:3.12-slim
WORKDIR /srv
COPY agent/requirements.txt agent/requirements.txt
RUN pip install --no-cache-dir -r agent/requirements.txt
COPY schema ./schema
COPY agent/app ./agent/app
COPY agent/web ./agent/web
COPY agent/data ./agent/data
COPY results.json ./results.json
WORKDIR /srv/agent
ENV PORT=8000
EXPOSE 8000
# Single worker on purpose: the LLM rate limiter is process-wide.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
