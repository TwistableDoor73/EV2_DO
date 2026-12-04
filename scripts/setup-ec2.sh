#!/usr/bin/env bash
set -euo pipefail

# Bootstrap script for Ubuntu AWS EC2 instance (22.04 / 24.04 LTS)
echo "=== [1/4] Installing Docker Engine & Docker Compose plugin ==="
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg git lm-sensors
sudo install -m 0755 -d /etc/apt/keyrings
if [ ! -f /etc/apt/keyrings/docker.asc ]; then
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo tee /etc/apt/keyrings/docker.asc > /dev/null
  sudo chmod a+r /etc/apt/keyrings/docker.asc
fi

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"

echo "=== [2/4] Preparing .env configuration ==="
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example — review passwords and EC2_HOST_LABEL before production use."
fi

echo "=== [3/4] Starting OpenObserve, OTel Collector, and Application Stack ==="
sudo docker compose -f docker-compose.prod.yml up -d --build

echo "=== [4/4] Setup complete! ==="
echo "Frontend UI : http://$(curl -s ifconfig.me || echo 'EC2_PUBLIC_IP'):80"
echo "OpenObserve : http://$(curl -s ifconfig.me || echo 'EC2_PUBLIC_IP'):5080"
