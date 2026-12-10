# The modern version of smart (the 2013 one lives in legacy/).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    SMART_DB=/data/db.sqlite3 SMART_EMBEDDINGS_CACHE=/data/fastembed
WORKDIR /app

# SEMANTIC_SEARCH=1 installs fastembed (search by meaning in the materials; ~150 MB more).
ARG SEMANTIC_SEARCH=0
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-production.txt \
    && if [ "$SEMANTIC_SEARCH" = "1" ]; then pip install --no-cache-dir -r requirements-search.txt; fi

COPY manage.py ./
COPY config ./config
COPY tutor ./tutor
RUN DJANGO_DEBUG=1 python manage.py collectstatic --noinput -v0

RUN useradd --create-home --uid 1000 smart && mkdir -p /data && chown smart /data
USER smart
VOLUME /data
EXPOSE 8000

# upgrade_legacy_db: databases from before the English rename (it does nothing on new ones).
# Threads: the chat keeps the connection open while the answer arrives.
CMD ["sh", "-c", "python manage.py upgrade_legacy_db && python manage.py migrate --noinput && exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --worker-class gthread --workers 2 --threads 8 --timeout 120 --access-logfile -"]
