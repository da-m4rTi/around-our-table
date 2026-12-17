FROM node:24-alpine AS frontend
WORKDIR /app/web
COPY web/package*.json ./
RUN npm ci --no-fund --no-audit
COPY web/index.html web/tsconfig.json web/vite.config.ts ./
COPY web/public public
COPY web/src src
RUN npm run build

FROM python:3.13-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=kitchen.settings
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir -p /data/media /app/static && chown -R 10001:10001 /data
COPY kitchen kitchen
COPY manage.py .
COPY --from=frontend /app/web/dist web/dist
COPY scripts/entrypoint.sh /entrypoint.sh
USER 10001:10001

FROM base AS tests
USER root
COPY requirements-test.txt .
RUN pip install --no-cache-dir -r requirements-test.txt
USER 10001:10001
COPY tests tests
ENV AOT_TEST=1
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS production
ENTRYPOINT ["sh","/entrypoint.sh"]
CMD ["serve"]
