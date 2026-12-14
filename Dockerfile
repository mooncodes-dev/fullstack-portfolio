# ── ReserveFlow AI — production image ─────────────────────────────────────────
FROM node:20-slim AS base
RUN apt-get update && apt-get install -y --no-install-recommends openssl ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app

# Install dependencies (cached layer) — the Prisma schema is needed for the
# postinstall `prisma generate` step.
COPY package.json package-lock.json ./
COPY prisma ./prisma
RUN npm ci

# Build
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npx prisma generate && npm run build

ENV NODE_ENV=production
ENV PORT=3000
EXPOSE 3000

RUN chmod +x docker-entrypoint.sh
CMD ["./docker-entrypoint.sh"]
