# SymptomCheck-Mini backend (FastAPI). Build from the symptomcheck-mini/ directory:
#   docker build -t symptomcheck-backend .
#   docker run -d --env-file .env -p 127.0.0.1:8000:8000 symptomcheck-backend
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000 \
    # Trust X-Forwarded-For from the reverse proxy so rate limiting sees real client IPs.
    # Safe only while the container port is reachable by the proxy alone (bind to 127.0.0.1 as above).
    FORWARDED_ALLOW_IPS=*

WORKDIR /app

COPY requirements-backend.txt .
RUN pip install -r requirements-backend.txt

COPY backend/ ./backend/
# Data served by /api/cases and /api/results (.dockerignore keeps only these files;
# results.csv may be absent until the benchmark has run, and /api/results then returns 404).
COPY eval/ ./eval/

RUN useradd --create-home --uid 10001 app && chown -R app /app
USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=4)" || exit 1

# One worker: the rate limiter keeps its counters in process memory.
CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --workers 1"]
