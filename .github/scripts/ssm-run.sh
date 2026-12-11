#!/usr/bin/env bash
# Executa um comando na EC2 do CKAN por SSM Run Command, espera o fim, mostra a saída
# e sai com o status do comando.
# Uso: CKAN_INSTANCE_ID=... AWS_REGION=... ssm-run.sh DESCRICAO COMANDO
set -euo pipefail

description=${1:?informe a descrição}
command=${2:?informe o comando}
: "${CKAN_INSTANCE_ID:?defina CKAN_INSTANCE_ID}"
timeout_seconds=${SSM_TIMEOUT_SECONDS:-3600}

parameters=$(jq -n --arg command "export HOME=/root; set -e; ${command}" \
  --arg timeout "${timeout_seconds}" \
  '{commands: [$command], executionTimeout: [$timeout]}')

command_id=$(aws ssm send-command \
  --instance-ids "${CKAN_INSTANCE_ID}" \
  --document-name AWS-RunShellScript \
  --comment "mpb-ckan: ${description}" \
  --parameters "${parameters}" \
  --query Command.CommandId --output text)
echo "SSM command ${command_id} (${description})"

deadline=$((SECONDS + timeout_seconds + 60))
status=Pending
while [[ ${SECONDS} -lt ${deadline} ]]; do
  sleep 10
  if ! status=$(aws ssm get-command-invocation \
    --command-id "${command_id}" --instance-id "${CKAN_INSTANCE_ID}" \
    --query Status --output text 2>&1); then
    [[ ${status} == *InvocationDoesNotExist* ]] && continue
    echo "${status}" >&2
    exit 1
  fi
  case ${status} in
    Pending | InProgress | Delayed) continue ;;
    *) break ;;
  esac
done

aws ssm get-command-invocation \
  --command-id "${command_id}" --instance-id "${CKAN_INSTANCE_ID}" \
  --query '[StandardOutputContent, StandardErrorContent]' --output text || true

echo "status: ${status}"
[[ ${status} == Success ]]
