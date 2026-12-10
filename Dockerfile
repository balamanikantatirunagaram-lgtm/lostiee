FROM node:22-bookworm-slim

# Install Python 3.11+, curl, and uv
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-venv python3-pip curl ca-certificates \
  && rm -rf /var/lib/apt/lists/* \
  && curl -LsSf https://astral.sh/uv/install.sh | sh

ENV PATH="/root/.local/bin:${PATH}"

WORKDIR /app

# 1. Install backend dependencies
COPY backend/pyproject.toml backend/
RUN cd backend && uv sync --no-dev

# 2. Install & build root Next.js app
COPY package*.json ./
RUN npm ci
COPY next.config.ts tsconfig.json postcss.config.mjs ./
COPY src/ src/
RUN npm run build

# 3. Copy backend source & entrypoint
COPY backend/ backend/
COPY start.sh .
RUN chmod +x start.sh

ENV PORT=8080
EXPOSE 8080

CMD ["./start.sh"]
