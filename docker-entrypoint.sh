#!/bin/sh
set -e

PORT="${PORT:-8000}"

python manage.py migrate --noinput

if [ "$#" -gt 0 ]; then
	exec "$@"
fi

exec daphne -b 0.0.0.0 -p "$PORT" config.asgi:application
