FROM --platform=$BUILDPLATFORM node:22-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home app && mkdir /data && chown app:app /data
COPY backend/app backend/app
COPY --from=ui /ui/dist frontend/dist
ENV DATA_DIR=/data PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8800
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8800"]
