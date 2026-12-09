FROM node:22-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml README.md ./
COPY wealth_mcp ./wealth_mcp
RUN pip install --no-cache-dir .
COPY --from=web /web/dist ./web/dist
EXPOSE 8080
CMD ["python", "-m", "wealth_mcp"]
