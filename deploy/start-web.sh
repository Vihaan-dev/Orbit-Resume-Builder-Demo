#!/bin/sh
set -eu
python manage.py migrate --noinput
python manage.py seed_templates
exec gunicorn --workers 1 --threads 4 --timeout 180 \
    --bind "0.0.0.0:${PORT:-10000}" resume_builder.wsgi
