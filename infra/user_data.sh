#!/bin/bash
set -euxo pipefail

if [ ! -f /swapfile ]; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y docker.io docker-compose-v2 git
systemctl enable --now docker
usermod -aG docker ubuntu

REPO_DIR=/home/ubuntu/ai-fast-track-v12
if [ ! -d "$REPO_DIR/.git" ]; then
  sudo -u ubuntu git clone --branch "${repo_branch}" --single-branch "${repo_url}" "$REPO_DIR"
fi

install -d -o ubuntu -g ubuntu /home/ubuntu/bin
cat > /usr/local/bin/w7-up <<'EOF'
#!/bin/bash
set -euo pipefail
REPO_DIR=/home/ubuntu/ai-fast-track-v12
if [ ! -f "$REPO_DIR/.env" ]; then
  echo "Missing $REPO_DIR/.env" >&2
  exit 1
fi
cd "$REPO_DIR"
docker compose -f practice/week07/docker-compose.yml up -d --build
EOF
chmod 755 /usr/local/bin/w7-up

echo "W7 staging bootstrap done. Copy .env then run: sudo w7-up" > /var/log/w7-bootstrap.log
chown ubuntu:ubuntu /var/log/w7-bootstrap.log
