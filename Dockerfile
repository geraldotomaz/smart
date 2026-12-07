# Versão moderna do Sistema Tutor Inteligente (a de 2013 fica em legado/).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    STI_BANCO=/dados/db.sqlite3 STI_EMBEDDINGS_CACHE=/dados/fastembed
WORKDIR /app

# BUSCA_SEMANTICA=1 instala o fastembed (busca pelo sentido nos materiais; ~150 MB a mais).
ARG BUSCA_SEMANTICA=0
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-producao.txt \
    && if [ "$BUSCA_SEMANTICA" = "1" ]; then pip install --no-cache-dir -r requirements-busca.txt; fi

COPY manage.py ./
COPY sti ./sti
COPY tutorinteligente ./tutorinteligente
RUN DJANGO_DEBUG=1 python manage.py collectstatic --noinput -v0

RUN useradd --create-home --uid 1000 sti && mkdir -p /dados && chown sti /dados
USER sti
VOLUME /dados
EXPOSE 8000

# Threads: o chat mantém a conexão aberta enquanto a resposta chega.
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn sti.wsgi:application --bind 0.0.0.0:8000 --worker-class gthread --workers 2 --threads 8 --timeout 120 --access-logfile -"]
