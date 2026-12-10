FROM node:22-bookworm-slim

COPY --from=ghcr.io/astral-sh/uv:0.11.28 /uv /uvx /bin/

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-venv curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/pyproject.toml backend/uv.lock backend/
RUN cd backend && uv sync --locked --no-dev --python /usr/bin/python3

COPY package.json package-lock.json ./
RUN npm ci --no-audit
COPY next.config.ts tsconfig.json postcss.config.mjs next-env.d.ts ./
COPY src/ src/
RUN npm run build

COPY backend/app/ backend/app/
COPY start.sh .
RUN mkdir -p /app/backend/data && chown -R node:node /app/.next /app/backend/data

USER node
ENV APP_ENV=production PORT=8080 DATA_DIR=/app/backend/data
EXPOSE 8080
CMD ["./start.sh"]
