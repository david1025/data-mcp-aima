#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

if [[ ${1:-} == --help ]]; then
    printf '%s\n' '用法：bash deploy/deploy.sh' '升级时将 COMPOSE_PROJECT_NAME 设为原项目名。'
    exit 0
fi
if (( $# != 0 )); then
    printf '%s\n' '未知参数。用 --help 查看用法。' >&2
    exit 2
fi
if [[ ! -f .env ]]; then
    printf '%s\n' '缺少 .env。先运行 bash deploy/configure-database.sh，再填写平台库口令和访问地址。' >&2
    exit 1
fi

unset BUSINESS_DATABASE_URL BUSINESS_DIALECT BUSINESS_DATABASES
compose=(docker compose --env-file .env)
"${compose[@]}" config --quiet
"${compose[@]}" build app
"${compose[@]}" up -d --wait platform-db
"${compose[@]}" run --rm --no-deps app python deploy/init_platform.py
"${compose[@]}" up -d --wait app
"${compose[@]}" ps
