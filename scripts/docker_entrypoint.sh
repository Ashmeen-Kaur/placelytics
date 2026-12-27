#!/bin/sh
# Container start-up: migrate DB, generate data + train model if needed, seed if empty, serve API.
set -e
cd /srv
echo "[entrypoint] applying migrations"
for i in 1 2 3 4 5 6 7 8 9 10; do
  alembic upgrade head && break || { echo "[entrypoint] database not ready, retrying ($i)"; sleep 3; }
done
if [ ! -f ml/data/placement_dataset.csv ] || [ ! -f data/synthetic/students.csv ]; then
  echo "[entrypoint] generating SYNTHETIC DEMO DATA"
  python -m scripts.generate_synthetic_data
fi
if [ ! -f ml/models/placement_model.joblib ]; then
  echo "[entrypoint] training model"
  python -m ml.training.train
fi
python -m scripts.seed_db --if-empty
cd /srv/backend
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
