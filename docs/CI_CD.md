# CI e CD

## CI

Pull Requests validam arquivos Compose e scripts, geram o `.env` de produção com um SSM falso
(`tests/test_deploy_env.sh`), executam testes da extensão, constroem as imagens sem publicá-las e
podem executar o smoke test da stack de desenvolvimento. Os workflows de CI só leem o conteúdo e não
usam credenciais de cloud.

## CD (`.github/workflows/release.yml`)

Quando o `CKAN CI` de um push na `main` termina com sucesso, ou manualmente com um commit, branch ou
tag que esteja na `main`:

1. **Imagens**: `ckan`, `db` e `nginx` são construídas e enviadas ao ECR com a tag `sha-<commit>`.
   Se as três já existem com essa tag, o build é pulado.
2. **Deploy**: por SSM Run Command, a EC2 faz checkout do commit em `/opt/mpb_ckan` e roda
   `bin/deploy`, que gera o `.env`, emite o certificado na primeira vez, faz dump do PostgreSQL,
   sobe as imagens e confere o portal pelo Nginx. Se falhar, volta à última versão que passou
   (`/var/lib/mpb-ckan/last-good`). Um deploy por vez na EC2: o próximo espera o lock
   `/var/lib/mpb-ckan/lock`, mesmo que o job anterior tenha sido cancelado no GitHub.

A autenticação na AWS é por OIDC, sem chaves fixas. A role confia só na `main` e em tags do
repositório, por isso os jobs não usam `environment`: com ele, o token do GitHub muda de formato e
a role recusa.

## Configuração no GitHub

Variáveis do repositório (Settings → Secrets and variables → Actions → Variables):

| Variável | Valor |
|---|---|
| `AWS_REGION` | `us-east-1` |
| `AWS_ROLE_ARN` | `arn:aws:iam::030223674259:role/github-actions-mpb-ckan-role` |
| `ECR_REGISTRY` | `030223674259.dkr.ecr.us-east-1.amazonaws.com/mpb-ckan` |
| `CKAN_INSTANCE_ID` | ID da EC2, saída `instance_id` do mpb-infra |

Sem `AWS_ROLE_ARN`, o workflow não roda; sem `CKAN_INSTANCE_ID`, só publica as imagens.
