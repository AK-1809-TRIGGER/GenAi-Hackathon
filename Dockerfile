# For a release, pin the reviewed base image digest as described in deploy/README.md.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/app \
    PORT=8080
WORKDIR /app
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --create-home --no-log-init app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY agents/ ./agents/
COPY data/claims_1_1.jsonl data/schema_1_1.json ./data/
COPY memory_system.py ./
COPY ui/app.py ./ui/
COPY .streamlit/config.toml ./.streamlit/
COPY deploy/start.py deploy/healthcheck.py ./deploy/
# Application files stay root owned; runtime only needs read access.
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD ["python", "deploy/healthcheck.py"]
CMD ["python", "deploy/start.py"]
