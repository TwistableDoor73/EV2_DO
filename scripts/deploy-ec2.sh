#!/usr/bin/env bash
set -euo pipefail

echo "=== Deploying latest TaskFlow containers on AWS EC2 ==="

if [ ! -f .env ]; then
  cp .env.example .env
fi

docker compose -f docker-compose.prod.yml up -d --build --remove-orphans

echo "=== Waiting for Backend health check ==="
for i in $(seq 1 30); do
  if curl -fsS http://localhost:8080/health >/dev/null; then
    echo "Deployment healthy!"
    docker compose -f docker-compose.prod.yml ps
    exit 0
  fi
  sleep 2
done

echo "Health check failed after deployment!" >&2
docker compose -f docker-compose.prod.yml logs --tail=50 backend frontend
exit 1
