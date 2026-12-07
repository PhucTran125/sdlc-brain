#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
dest="${1:-backups}/$(date +%Y%m%d-%H%M%S)"
compose=(docker compose -f deploy/docker-compose.yml --env-file deploy/.env)
mkdir -p "$dest"
"${compose[@]}" exec -T db pg_dump -U sdlc -d sdlc --format=custom > "$dest/db.dump"
"${compose[@]}" exec -T api tar -C /data -cf - raw > "$dest/raw.tar"
sha256sum "$dest"/* > "$dest/SHA256SUMS"
echo "Đã sao lưu vào $dest"
