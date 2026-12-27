FROM node:22-bookworm-slim AS frontend-build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    PYTHONPATH=/app/backend
WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/app ./backend/app
COPY --from=frontend-build /app/frontend/dist/resume-screening/browser /app/frontend/dist/resume-screening/browser
EXPOSE 10000
CMD ["sh", "-c", "python -m app.seed_admin && exec uvicorn app.main:app --no-proxy-headers --host 0.0.0.0 --port ${PORT:-10000}"]
