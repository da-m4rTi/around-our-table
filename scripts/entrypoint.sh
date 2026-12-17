#!/bin/sh
set -eu
if [ "$1" = serve ]; then
  python manage.py migrate --noinput
  exec uvicorn kitchen.asgi:application --host 0.0.0.0 --port 8000 --no-access-log --no-server-header
fi
exec "$@"
