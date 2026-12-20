FROM node:22-bookworm-slim AS frontend
WORKDIR /src
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.11-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATABASE_URL=sqlite:////data/runs.sqlite3
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && \
    groupadd -r candidate && useradd -r -g candidate candidate && \
    mkdir /data && chown candidate:candidate /data
COPY candidate101 ./candidate101
COPY --from=frontend /src/dist ./web/dist
USER candidate
EXPOSE 8000
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT', '8000') + '/api/health', timeout=2)"
CMD ["sh", "-c", "exec uvicorn candidate101.api:app --host 0.0.0.0 --port \"${PORT:-8000}\""]
