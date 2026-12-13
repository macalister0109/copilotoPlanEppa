# Imagen de la app (producción y desarrollo con Docker). Corre con gunicorn y sin root.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_APP=wsgi.py

WORKDIR /srv/app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home --uid 10001 copiloto
COPY --chown=copiloto:copiloto . .
# El volumen de PDFs hereda este dueño la primera vez que se monta.
RUN mkdir -p uploads && chown copiloto:copiloto uploads
USER copiloto

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/salud', timeout=4).status == 200 else 1)"

# gthread: hilos para las respuestas en streaming (SSE) de la IA sin bloquear al resto.
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--worker-class", "gthread", "--workers", "2", \
     "--threads", "4", "--timeout", "120", "--access-logfile", "-", "wsgi:app"]
