# --- build the React UI ---
FROM node:22-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- Python orchestrator + built UI ---
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PORT=8080
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./backend/
RUN mkdir -p data
COPY data/eval_result[s].json ./data/
COPY --from=ui /ui/dist ./frontend/dist
CMD ["python", "backend/main.py", "serve"]
