#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [ ! -f .env ]; then
    (umask 077; printf 'POSTGRES_PASSWORD=%s\n' "$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')" > .env)
fi
docker compose -p xsentinel_teacher_20261122 up -d --build --wait --wait-timeout 120
printf 'Web: http://localhost:8501 | API: http://localhost:8000/docs\n'
