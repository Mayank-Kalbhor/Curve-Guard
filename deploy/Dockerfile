FROM node:22-bookworm-slim AS web
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN VITE_RENDER_DEMO=true npm run build

FROM python:3.11-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
COPY deploy/requirements.txt deploy/
RUN pip install --no-cache-dir -r deploy/requirements.txt && useradd -m operator && chown operator /app
COPY --chown=operator backend/ backend/
COPY src/ src/
COPY configs/georisk/ configs/georisk/
COPY --chown=operator outputs/ outputs/
COPY --from=web /ui/dist/ frontend/dist/
USER operator
CMD ["sh","-c","exec python -m uvicorn backend.hosted:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1 --no-proxy-headers"]
