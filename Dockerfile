FROM node:22-slim AS web
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html admin.html tsconfig.json vite.config.ts ./
COPY src ./src
COPY public ./public
RUN npx vite build

FROM python:3.13-slim
RUN useradd --create-home --uid 10001 synaptik
WORKDIR /srv
COPY server/requirements.txt .
# Add "brian2" here to let people check simulations on the server. It makes the image about 300 MB larger.
RUN pip install --no-cache-dir -r requirements.txt
COPY server/synaptik_server ./synaptik_server
COPY server/migrations ./migrations
COPY --from=web /app/dist ./static
ENV STATIC_DIR=/srv/static HOST=0.0.0.0 PORT=8000 PYTHONUNBUFFERED=1
USER synaptik
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]
CMD ["python", "-m", "synaptik_server"]
