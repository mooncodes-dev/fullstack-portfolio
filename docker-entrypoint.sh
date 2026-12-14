#!/bin/sh
set -e

echo "▸ ReserveFlow AI starting…"
mkdir -p /app/data

# Keep the schema in sync (safe, idempotent for SQLite demo volumes).
npx prisma db push --skip-generate

# Seed demo data once per volume.
if [ "${SEED_DEMO:-true}" = "true" ] && [ ! -f /app/data/.seeded ]; then
  echo "▸ Seeding demo stores (first boot)…"
  npx tsx prisma/seed.ts && touch /app/data/.seeded || echo "⚠ seed failed — continuing with an empty database"
fi

echo "▸ Ready on http://0.0.0.0:${PORT:-3000}"
exec npx next start -p "${PORT:-3000}" -H 0.0.0.0
