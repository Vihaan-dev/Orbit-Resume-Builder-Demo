FROM node:24-bookworm-slim AS frontend
WORKDIR /app/client
COPY client/package.json client/package-lock.json ./
RUN npm ci
COPY client/ .
ENV VITE_ORBIT_DEMO=true
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app/server
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=resume_builder.demo_settings
COPY server/requirements-demo.txt .
COPY LICENSE /app/LICENSE
RUN pip install --no-cache-dir -r requirements-demo.txt \
    && useradd --uid 10001 --create-home orbit \
    && mkdir -p /var/lib/orbit && chown orbit /var/lib/orbit
COPY server/manage.py .
COPY server/resume_builder/ resume_builder/
COPY server/resume_renderer/ resume_renderer/
COPY server/resumes/ resumes/
COPY server/rag/ rag/
COPY server/utils/token_dec.py utils/
COPY --from=frontend /app/client/dist/ /app/client/dist/
COPY deploy/start-web.sh /usr/local/bin/orbit-web
ENV ORBIT_DEMO_DB=/var/lib/orbit/demo.sqlite3
USER orbit
CMD ["sh", "/usr/local/bin/orbit-web"]
