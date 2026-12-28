#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ ! -x .venv/bin/gunicorn || ! -f client/dist/index.html ]]; then
    echo "Install the dependencies and build the client using README.demo.md." >&2
    exit 1
fi
if ! command -v pdflatex >/dev/null && [[ -x /Library/TeX/texbin/pdflatex ]]; then
    export PATH="/Library/TeX/texbin:$PATH"
fi
command -v pdflatex >/dev/null || { echo "Install a full TeX distribution (MacTeX on macOS)."; exit 1; }
export DJANGO_SETTINGS_MODULE=resume_builder.demo_settings
if [[ -z "${DJANGO_SECRET_KEY:-}" ]]; then
    DJANGO_SECRET_KEY="$(.venv/bin/python - <<'PYSECRET'
import os
from pathlib import Path
from secrets import token_urlsafe

path = Path(".venv/.orbit-demo-secret")
try:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    pass
else:
    with os.fdopen(fd, "w") as file:
        file.write(token_urlsafe(50))
print(path.read_text().strip())
PYSECRET
)"
    export DJANGO_SECRET_KEY
fi
export ORBIT_DEMO_HTTPS=false ORBIT_LOCAL_TEX=true
if [[ -f "$PWD/.texlive/pdflatex.fmt" ]]; then
    export ORBIT_LOCAL_TEX_TREE="$PWD/.texlive"
fi
cd server
../.venv/bin/python manage.py migrate --noinput
../.venv/bin/python manage.py seed_templates
exec ../.venv/bin/gunicorn --workers 1 --threads 4 --timeout 180 \
    --bind "127.0.0.1:${ORBIT_DEMO_PORT:-8765}" resume_builder.wsgi
