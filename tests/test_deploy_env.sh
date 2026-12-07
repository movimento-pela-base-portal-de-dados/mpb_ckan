#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK=$(mktemp -d)
trap 'rm -rf "${WORK}"' EXIT

mkdir -p "${WORK}/bin"
cat > "${WORK}/bin/aws" <<'AWS'
#!/usr/bin/env bash
if [[ -n ${FAKE_SSM_ERROR:-} ]]; then
  echo "${FAKE_SSM_ERROR}" >&2
  exit 254
fi
names=()
while [[ $# -gt 0 ]]; do
  if [[ $1 == --names ]]; then
    shift
    while [[ $# -gt 0 && $1 != --* ]]; do names+=("$1"); shift; done
  else
    shift
  fi
done
jq -n --argjson ssm "${FAKE_SSM}" '$ARGS.positional as $names
  | {Parameters: [$names[] | select($ssm[.] != null) | {Name: ., Value: $ssm[.]}]}' --args "${names[@]}"
AWS
chmod +x "${WORK}/bin/aws"

secrets='{
  "/mpb/ckan/CKAN_DOMAIN": "pesquisas.example.org",
  "/mpb/ckan/CKAN_SITE_URL": "https://pesquisas.example.org",
  "/mpb/ckan/NGINX_SSLPORT_HOST": "443",
  "/mpb/ckan/POSTGRES_PASSWORD": "pg secret#1",
  "/mpb/ckan/CKAN_DB_PASSWORD": "db",
  "/mpb/ckan/DATASTORE_READONLY_PASSWORD": "ro",
  "/mpb/ckan/CKAN_SQLALCHEMY_URL": "postgresql://ckandbuser:db@db/ckandb",
  "/mpb/ckan/CKAN_DATASTORE_WRITE_URL": "postgresql://ckandbuser:db@db/datastore",
  "/mpb/ckan/CKAN_DATASTORE_READ_URL": "postgresql://datastore_ro:ro@db/datastore",
  "/mpb/ckan/CKAN___BEAKER__SESSION__SECRET": "beaker",
  "/mpb/ckan/CKAN___API_TOKEN__JWT__ENCODE__SECRET": "string:jwt",
  "/mpb/ckan/CKAN___API_TOKEN__JWT__DECODE__SECRET": "string:jwt",
  "/mpb/ckan/CKAN_SYSADMIN_PASSWORD": "admin",
  "/mpb/ckan/CKAN_SYSADMIN_EMAIL": "admin@movimentopelabase.org.br",
  "/mpb/ckan/CKAN__DATAPUSHER__API_TOKEN": "CHANGE_ME",
  "/mpb/ckan/MPB_DATA_BUCKET": "mpb-portal-dados-prod"
}'

run() {
  PATH="${WORK}/bin:${PATH}" AWS_REGION=us-east-1 FAKE_SSM="$1" MPB_ENV_FILE="${WORK}/.env" \
    "${ROOT}/bin/deploy" --env-only 123.dkr.ecr.us-east-1.amazonaws.com/mpb-ckan sha-abc
}

fail() {
  echo "test_deploy_env: $*" >&2
  exit 1
}

run "${secrets}" > /dev/null
env_file="${WORK}/.env"
grep -qx "REGISTRY=123.dkr.ecr.us-east-1.amazonaws.com/mpb-ckan" "${env_file}" || fail "REGISTRY"
grep -qx "IMAGE_TAG=sha-abc" "${env_file}" || fail "IMAGE_TAG"
grep -qx "CKAN_DOMAIN='pesquisas.example.org'" "${env_file}" || fail "CKAN_DOMAIN"
grep -qx "POSTGRES_PASSWORD='pg secret#1'" "${env_file}" || fail "valor com espaço e #"
grep -q "^TEST_" "${env_file}" && fail "chaves TEST_ no .env de produção"
grep -q "^CKAN__DATAPUSHER__API_TOKEN=" "${env_file}" && fail "token do DataPusher CHANGE_ME no .env"
grep -qx "MPB_DATA_BUCKET='mpb-portal-dados-prod'" "${env_file}" || fail "MPB_DATA_BUCKET"
[[ $(stat -c %a "${env_file}") == 600 ]] || fail "permissão do .env"
docker compose --env-file "${env_file}" -f "${ROOT}/docker-compose.yml" -f "${ROOT}/docker-compose.aws.yml" \
  config > /dev/null 2>&1 || fail ".env inválido para o Compose"

with_token=$(jq '.["/mpb/ckan/CKAN__DATAPUSHER__API_TOKEN"] = "tok"' <<< "${secrets}")
run "${with_token}" > /dev/null
grep -qx "CKAN__DATAPUSHER__API_TOKEN='tok'" "${env_file}" || fail "token do DataPusher"

missing=$(jq 'del(.["/mpb/ckan/CKAN_DB_PASSWORD"])' <<< "${secrets}")
rm -f "${env_file}"
if run "${missing}" > /dev/null 2>&1; then
  fail "aceitou CHANGE_ME"
fi
[[ ! -e ${env_file} ]] || fail "gravou o .env mesmo com CHANGE_ME"

for case in \
  '.["/mpb/ckan/CKAN___API_TOKEN__JWT__ENCODE__SECRET"] = "jwt"' \
  '.["/mpb/ckan/CKAN_SITE_URL"] = "http://pesquisas.example.org"' \
  'del(.["/mpb/ckan/NGINX_SSLPORT_HOST"])'; do
  if run "$(jq "${case}" <<< "${secrets}")" > /dev/null 2>&1; then
    fail "aceitou ${case}"
  fi
done

output=$(FAKE_SSM_ERROR="AccessDeniedException: ssm:GetParameters" run "${secrets}" 2>&1) &&
  fail "seguiu com o SSM falhando"
[[ ${output} == *AccessDeniedException* && ${output} != *CHANGE_ME* ]] ||
  fail "erro do SSM escondido: ${output}"

echo "Deploy env checks passed."
