#!/bin/bash
set -euo pipefail

echo "Starting backend container entrypoint"

# Wait for DB to be reachable using SQLAlchemy
echo "Waiting for database to be available..."
until python - <<PY
import sys
from sqlalchemy import create_engine
from app.core.config import settings
try:
    engine = create_engine(settings.DATABASE_URL)
    conn = engine.connect()
    conn.close()
    sys.exit(0)
except Exception:
    sys.exit(1)
PY
do
  echo "Database not ready, sleeping 2s..."
  sleep 2
done

echo "Database is available, running migrations..."
python -m alembic upgrade head

echo "Running demo seed scripts (reset/seed)..."
cd /app
python ../scripts/reset_demo.py || true
python ../scripts/seed_demo.py || true

echo "Starting uvicorn..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
