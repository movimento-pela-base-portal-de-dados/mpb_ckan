# shellcheck shell=bash
# Funções comuns de bin/deploy, bin/backup e bin/restore. Use com `source`.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE=${MPB_ENV_FILE:-${ROOT}/.env}
# shellcheck disable=SC2034
STATE_DIR=${MPB_STATE_DIR:-/var/lib/mpb-ckan}
# shellcheck disable=SC2034
LAST_GOOD=${STATE_DIR}/last-good
# shellcheck disable=SC2034
PREDEPLOY_DIR=${STATE_DIR}/predeploy
TMP_DIR=${MPB_TMP_DIR:-/var/tmp}
LOG_PREFIX=${LOG_PREFIX:-$(basename "$0")}

log() {
  echo "[${LOG_PREFIX}] $*"
}

die() {
  echo "[${LOG_PREFIX}] erro: $*" >&2
  exit 1
}

region() {
  if [[ -z "${AWS_REGION:-}" ]]; then
    local token
    token=$(curl -fsS -X PUT http://169.254.169.254/latest/api/token \
      -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
    AWS_REGION=$(curl -fsS -H "X-aws-ec2-metadata-token: ${token}" \
      http://169.254.169.254/latest/meta-data/placement/region)
  fi
  export AWS_REGION
}

# Uma operação por vez entre bin/deploy, bin/backup e bin/restore.
# Com MPB_LOCKED=1, o lock já é de quem chamou (o Release ou o bin/deploy do rollback).
lock() {
  [[ -n ${MPB_LOCKED:-} ]] && return 0
  mkdir -p "${STATE_DIR}"
  exec 9> "${STATE_DIR}/lock"
  log "esperando outras operações (deploy, backup, restore)"
  flock -w 900 9 || die "outra operação ainda em andamento em ${STATE_DIR}/lock"
  export MPB_LOCKED=1
}

# Diretório de trabalho no disco, apagado ao sair.
work_dir() {
  WORK=$(mktemp -d "${TMP_DIR}/mpb-${LOG_PREFIX}.XXXXXX")
  trap 'rm -rf "${WORK}"' EXIT
}

# Diretório do volume ckan_storage no host.
storage_dir() {
  docker volume inspect -f '{{.Mountpoint}}' mpb_ckan_ckan_storage
}

compose() {
  docker compose -p mpb_ckan --project-directory "${ROOT}" --env-file "${ENV_FILE}" \
    -f "${ROOT}/docker-compose.yml" -f "${ROOT}/docker-compose.aws.yml" "$@"
}

# Valor de uma chave do .env gerado pelo bin/deploy, sem as aspas simples.
env_value() {
  local value
  [[ -s ${ENV_FILE} ]] || die "${ENV_FILE} não existe; rode o bin/deploy antes"
  value=$(grep -E "^$1=" "${ENV_FILE}" | tail -n 1 | cut -d= -f2-)
  value=${value#\'}
  echo "${value%\'}"
}
