FROM python:3.12-slim-bookworm
RUN apt-get update \
    && apt-get install -y --no-install-recommends lmodern tex-gyre \
        texlive-latex-base texlive-latex-recommended texlive-latex-extra \
        texlive-fonts-recommended texlive-fonts-extra util-linux \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir 'gunicorn>=23,<28' \
    && useradd --uid 10001 --create-home tex
WORKDIR /tex
COPY deploy/tex_service.py .
COPY LICENSE /tex/LICENSE
COPY server/resume_builder/local_tex.py .
COPY server/resume_renderer/iitb-logo.png server/resume_renderer/iitb-logo.jpeg ./
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER tex
CMD ["sh", "-c", "exec gunicorn --workers 1 --backlog 8 --timeout 45 --bind 0.0.0.0:${PORT:-10000} tex_service:application"]
