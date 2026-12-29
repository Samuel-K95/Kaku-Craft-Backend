# Keku Craft API — Daphne ASGI for HTTP + WebSockets (Azure Container Apps).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
	PYTHONUNBUFFERED=1 \
	PIP_NO_CACHE_DIR=1 \
	PORT=8000 \
	DJANGO_SETTINGS_MODULE=config.settings

WORKDIR /app

RUN apt-get update \
	&& apt-get install -y --no-install-recommends libpq5 \
	&& rm -rf /var/lib/apt/lists/* \
	&& useradd --create-home --uid 10001 appuser

COPY requirements.txt .
RUN pip install --upgrade pip \
	&& pip install -r requirements.txt

COPY . .
RUN DJANGO_DEBUG=true DJANGO_SECRET_KEY=build-only-collectstatic \
	python manage.py collectstatic --noinput \
	&& sed -i 's/\r$//' /app/docker-entrypoint.sh \
	&& chmod +x /app/docker-entrypoint.sh \
	&& chown -R appuser:appuser /app

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
	CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health/' % os.environ.get('PORT','8000'), timeout=4)"

ENTRYPOINT ["/app/docker-entrypoint.sh"]
