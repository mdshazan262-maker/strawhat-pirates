FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    PORT=8000

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg curl gosu \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./

RUN mkdir -p /app/storage/uploads/thumbs /app/storage/backups /data \
    && useradd --create-home --uid 1000 appuser \
    && chown -R appuser:appuser /app /data \
    && chmod +x /app/docker-entrypoint.sh

EXPOSE 8000

# The entrypoint starts as root only long enough to chown mounted volumes, then
# runs the app as the unprivileged appuser via gosu.
ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["gosu", "appuser", "sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-1} --threads ${WEB_THREADS:-8} --timeout 180 --access-logfile - wsgi:app"]
