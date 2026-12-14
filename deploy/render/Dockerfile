# Render web service (free plan): one container runs the agent (public, on $PORT) and the mock
# tools (internal, 127.0.0.1:8081). Build context is the repo root; render.yaml points here.
# Secrets (LLM_API_KEY, LLM_FALLBACK2_API_KEY) are set in the Render dashboard, never in the repo.
FROM python:3.12-slim
RUN useradd -m -u 1000 user
WORKDIR /srv
COPY agent/requirements.txt agent/requirements.txt
COPY mock-tools/requirements.txt mock-tools/requirements.txt
RUN pip install --no-cache-dir -r agent/requirements.txt -r mock-tools/requirements.txt
COPY schema ./schema
COPY mock-tools/app.py mock-tools/app.py
COPY mock-tools/data mock-tools/data
COPY agent/app ./agent/app
COPY agent/web ./agent/web
COPY agent/data ./agent/data
COPY results.json ./results.json
COPY deploy/render/start.sh /srv/start.sh
ENV MOCK_TOOLS_URL=http://127.0.0.1:8081 DESK_DB=/tmp/desk.db PORT=10000 \
    LLM_PROVIDER=gemini LLM_MODEL=gemini-3.5-flash-lite \
    LLM_FALLBACK2_PROVIDER=gemini LLM_FALLBACK2_MODEL=gemini-3.5-flash-lite
USER user
EXPOSE 10000
CMD ["sh", "/srv/start.sh"]
