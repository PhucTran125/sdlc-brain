#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
src="${1:?cách dùng: scripts/restore.sh <thư mục sao lưu>}"
compose=(docker compose -f deploy/docker-compose.yml --env-file deploy/.env)
(cd "$src" && sha256sum -c SHA256SUMS)
"${compose[@]}" stop api worker web
"${compose[@]}" exec -T db pg_restore -U sdlc -d sdlc --clean --if-exists < "$src/db.dump"
"${compose[@]}" run --rm -T --no-deps -v "$PWD/$src":/backup:ro api tar -C /data -xf /backup/raw.tar
"${compose[@]}" up -d
echo "Đã khôi phục từ $src"
