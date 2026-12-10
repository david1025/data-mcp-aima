#!/usr/bin/env bash
set -euo pipefail
umask 077

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

case ${1:-} in
    '') apply=false ;;
    --apply) apply=true ;;
    --help)
        printf '%s\n' '用法：bash deploy/configure-database.sh [--apply]' \
            '默认将连接写入 .env。--apply 用于已有部署，先验证新连接，再重建 MCP 容器。' \
            '可用 DORIS_HOST、DORIS_PORT、DORIS_USER、DORIS_DATABASE 覆盖默认值。'
        exit 0 ;;
    *) printf '%s\n' '未知参数。用 --help 查看用法。' >&2; exit 2 ;;
esac
if (( $# > 1 )); then
    printf '%s\n' '最多接受一个参数。' >&2
    exit 2
fi

host=${DORIS_HOST:-192.168.16.53}
port=${DORIS_PORT:-9033}
username=${DORIS_USER:-funds_user}
database=${DORIS_DATABASE:-ods_lhzp}
if [[ ! $host =~ ^[a-zA-Z0-9][a-zA-Z0-9.-]*$ || ! $database =~ ^[a-zA-Z_][a-zA-Z0-9_]*$ ||
      ! $port =~ ^[0-9]{1,5}$ ]] || (( 10#$port < 1 || 10#$port > 65535 )); then
    printf '%s\n' '请检查 Doris 主机、端口和库名。' >&2
    exit 2
fi
port=$((10#$port))
if $apply && [[ ! -f .env ]]; then
    printf '%s\n' '首次配置先不带 --apply；填写 .env 后运行部署脚本。' >&2
    exit 1
fi

password=${DORIS_PASSWORD:-}
unset DORIS_PASSWORD
if [[ -z $password ]]; then
    if ! IFS= read -r -s -p "请输入 ${username}@${host}:${port} 的 Doris 口令：" password; then
        printf '\n%s\n' '无法读取口令。请在终端运行或由部署环境设置 DORIS_PASSWORD。' >&2
        exit 1
    fi
    printf '\n' >&2
fi
if [[ -z $password ]]; then
    printf '%s\n' 'Doris 口令不能为空。' >&2
    exit 2
fi

urlencode() {
    local LC_ALL=C value=$1 char index
    for ((index = 0; index < ${#value}; index++)); do
        char=${value:index:1}
        case $char in
            [a-zA-Z0-9.~_-]) printf '%s' "$char" ;;
            *) printf '%%%02X' "'$char" ;;
        esac
    done
}

# Docker Compose 环境变量优先于 .env。配置和试连统一使用本次填写的连接。
unset BUSINESS_DATABASE_URL BUSINESS_DIALECT BUSINESS_DATABASES
candidate=$(mktemp .env.doris.XXXXXX)
backup=''
cleanup() {
    [[ -z $candidate ]] || rm -f -- "$candidate"
    [[ -z $backup ]] || rm -f -- "$backup"
}
trap cleanup EXIT

source_file=.env
[[ -f $source_file ]] || source_file=deploy/production.env.example
awk '!/^[[:space:]]*(export[[:space:]]+)?BUSINESS_(DATABASE_URL|DIALECT|DATABASES)[[:space:]]*=/' "$source_file" > "$candidate"
{
    printf '\nBUSINESS_DIALECT=doris\nBUSINESS_DATABASES=cdm,ods_apd,ods_funds_test,ods_lhzp\n'
    printf "BUSINESS_DATABASE_URL='mysql+pymysql://%s:%s@%s:%s/%s?charset=utf8mb4&connect_timeout=5'\n" \
        "$(urlencode "$username")" "$(urlencode "$password")" "$host" "$port" "$database"
} >> "$candidate"
unset password

if $apply; then
    docker compose --env-file "$candidate" config --quiet
    docker compose --env-file "$candidate" run --rm --no-deps -T app python -c '
from wealth_mcp.business import business_engine, probe
from wealth_mcp.settings import Settings

settings = Settings.from_env()
probe(business_engine(settings.business_url, dialect_kind=settings.business_dialect, databases=settings.business_databases))
print("Doris 连接验证通过")
'
    backup=$(mktemp .env.previous.XXXXXX)
    cp -- .env "$backup"
fi

mv -f -- "$candidate" .env
candidate=''
if $apply; then
    if ! docker compose --env-file .env up -d --no-deps --force-recreate --wait app; then
        mv -f -- "$backup" .env
        backup=''
        printf '%s\n' '新配置启动失败，已恢复原 .env，正在恢复 MCP 服务。' >&2
        if ! docker compose --env-file .env up -d --no-deps --force-recreate --wait app; then
            printf '%s\n' '原服务未能恢复，请检查 docker compose logs app。' >&2
        fi
        exit 1
    fi
    printf '%s\n' 'MCP 已用新连接启动。'
else
    printf '已写入 .env（%s@%s:%s/%s）。\n' "$username" "$host" "$port" "$database"
fi
