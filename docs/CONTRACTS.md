# Contratos entre repositórios

## mpb-infra -> mpb-ckan
A infraestrutura fornece, em `us-east-1`:

- **EC2** Amazon Linux 2023 com Docker, plugin Compose, `git`, `jq`, AWS CLI, `certbot` (com timer de renovação e reload do Nginx) e agente SSM. Clone do repositório em `/opt/mpb_ckan`.
- **Disco**: EBS gp3 criptografado, com `delete_on_termination=false`. Os volumes Docker `pg_data`, `solr_data` e `ckan_storage` ficam nele.
- **Rede**: Elastic IP; Security Group com entrada só em `443`, sem SSH; PostgreSQL, Solr e Redis sem exposição.
- **Acesso**: administração e deploy por Session Manager. A instância tem a tag `Project=mpb`, exigida pela política do grupo de engenharia para `ssm:StartSession`.
- **Instance role** com:
  - `ssm:GetParameters` em `/mpb/ckan/*`;
  - pull no ECR em `mpb-ckan/*`;
  - Route 53 na zona do domínio, para o `certbot --dns-route53`;
  - `s3:ListBucket` e `s3:ListBucketVersions` no bucket, sem restrição de prefixo (o `bin/restore` lista versões em `backups/postgresql/` e `backups/ckan/`);
  - `s3:GetObject`, `s3:GetObjectVersion`, `s3:PutObject` e `s3:AbortMultipartUpload` em `s3://<mpb-data>/backups/postgresql/*` e `backups/ckan/*`, e `s3:DeleteObject` só em `backups/ckan/*`;
  - `logs:CreateLogStream` e `logs:PutLogEvents` nos log groups `/mpb/ckan/*`;
  - `cloudwatch:PutMetricData` no namespace `MPB`;
  - `AmazonSSMManagedInstanceCore`.
- **Parâmetros** em `/mpb/ckan/<CHAVE>`, só para as chaves cujo valor de produção difere do `.env.example`: `CKAN_DOMAIN`, `CKAN_SITE_URL`, porta HTTPS do Nginx, e-mails e `MPB_DATA_BUCKET` (nome do bucket), como `String`; senhas, URLs de banco com senha, segredos de sessão e JWT, senha do sysadmin e `CKAN__DATAPUSHER__API_TOKEN`, como `SecureString`. Os valores secretos são gravados pela operação, fora do state do Terraform.
- **Logs**: log groups `/mpb/ckan/nginx` e `/mpb/ckan/ckan`, com retenção de 14 dias.
- **Backup**: bucket com versionamento ligado. Lifecycle que expira `backups/postgresql/` após 30 dias (e as versões antigas desse prefixo após 7 dias) e, em `backups/ckan/`, só as versões substituídas ou apagadas, após 30 dias (a versão atual não expira); os marcadores de exclusão que sobram são removidos. Essa regra precisa estar aplicada antes do deploy do backup por sync. Alarme quando a métrica `MPB/BackupSuccess` não chega em 26 horas.
- **Monitoramento**: alarmes de status da instância, CPU, memória e disco acima de 80%.
- **DNS**: registro A do domínio do portal apontando para o Elastic IP.
- **ECR e OIDC**: repositórios `mpb-ckan/ckan`, `mpb-ckan/db` e `mpb-ckan/nginx`, e a role `github-actions-mpb-ckan-role`, que confia na `main` e nas tags do mpb-ckan e tem push no ECR e `ssm:SendCommand` na EC2.

## mpb-ckan -> mpb-infra
A aplicação fornece:

- **Stack**: `docker-compose.yml` com Nginx, CKAN, PostgreSQL, Solr, Redis e DataPusher, todos com healthcheck. Só o Nginx publica porta (`443`).
- **Imagens**: construídas pelo GitHub Actions e enviadas ao ECR com a tag `sha-<commit>`.
- **Deploy**: `bin/deploy`, executado na EC2 por SSM Run Command. Gera o `.env` a partir do `.env.example`, trocando cada chave que exista em `/mpb/ckan/` (leitura pelo nome), e recusa subir se restar algum `CHANGE_ME`. Depois faz dump do PostgreSQL, sobe a nova versão, verifica `/api/action/status_show` e a página inicial pelo Nginx e volta à versão anterior em caso de falha.
- **Certificado**: emissão e renovação pelo `certbot` do host, com desafio DNS no Route 53 (`--dns-route53`, pela role da instância). A primeira emissão é feita pelo `bin/deploy`. O Nginx lê os certificados em `/etc/letsencrypt`.
- **E-mail**: sem SMTP. Contas são criadas por um sysadmin com senha provisória, e a redefinição de senha também é feita por um sysadmin.
- **Backup**: `bin/backup`, todo dia às 06:00 UTC pelo timer `mpb-ckan-backup` (instalado pelo `bin/deploy`). Envia um `pg_dump` de cada banco a `backups/postgresql/<data>/`, sincroniza os arquivos do volume `ckan_storage` com `backups/ckan/` (`aws s3 sync --delete`), grava o `VERSION` (versão implantada, que marca o backup como completo) e publica `MPB/BackupSuccess` (sem dimensões) ao terminar. O `bin/restore` restaura um backup, com os arquivos nas versões de `backups/ckan/` vigentes ao fim daquele backup, e reconstrói o índice de busca (`ckan search-index rebuild -c`). O índice do Solr não entra no backup.
- **Logs**: Nginx e CKAN enviam logs aos log groups `/mpb/ckan/nginx` e `/mpb/ckan/ckan` pelo driver `awslogs`, definido em `docker-compose.aws.yml`; na EC2 a stack sobe com `-f docker-compose.yml -f docker-compose.aws.yml`.

Os arquivos das pesquisas ficam no volume `ckan_storage` e são servidos só pelo CKAN, que aplica a permissão de cada arquivo. O bucket não tem link público.

## mpb-data-pipelines -> mpb-ckan
As pipelines publicam e atualizam metadados e referências por API CKAN. A lógica de aquisição e transformação não deve ser incorporada ao ciclo de vida da aplicação CKAN.

As pipelines autenticam com token de API do usuário de serviço `mpb-pipelines`, editor da organização `movimento-pela-base`. Usuário e organização são criados na subida do CKAN por `ckan mpb setup-portal`. O token é gerado por um sysadmin com `ckan user token add mpb-pipelines <nome>` e entregue às pipelines pelo armazenamento de segredos da infraestrutura; nunca é versionado.

As categorias (grupos) vêm do campo `tema`: ao salvar uma pesquisa, o CKAN a vincula ao grupo de mesmo `name` que o valor de `tema`, criando o grupo na primeira vez com o rótulo da opção como `title`, e a desvincula dos grupos dos outros temas. As pipelines enviam só `tema` e não mexem em `groups`. Grupos que não correspondem a um tema são criados e mantidos no portal pelos editores da organização `movimento-pela-base`; o `mpb-pipelines` não cria categorias nem pode ser membro delas, assim o `package_update` das pipelines não remove pesquisas dessas categorias.

O schema do tipo `pesquisa` (`src/ckanext-mpb/ckanext/mpb/schemas/pesquisa.yaml`) implementa o mapeamento `src/mpb_data_pipelines/schemas/pesquisa.yaml` do mpb-data-pipelines. Os `field_name` e as `choices` dos dois arquivos devem ser iguais; uma mudança de campo exige mudança nos dois repositórios.

A exceção é `license_id`, que existe só no CKAN: a pesquisa criada sem licença recebe `cc-by-4.0` (CC BY 4.0), e uma atualização sem o campo mantém a licença atual. As pipelines não enviam o campo; a licença é editada pela equipe no portal.

Os campos com `mpb_private: true` no schema seguem o `access_roles` sem `publico` do mapeamento: só membros da organização dona da pesquisa e sysadmins os veem. Dos arquivos, só o tipo `documento` é público; `relatorio`, `sumario_executivo` e `ficha_site` são privados, e um arquivo sem `tipo_documento` também é tratado como privado.

Arquivos que precisam ser baixados pelo portal são enviados pela API do CKAN (upload no recurso), e não como link para o S3. A equipe também envia arquivos pelo portal; por isso, depois da primeira carga, as pipelines atualizam a pesquisa com `package_patch` sem `resources`. Um `package_update` com a lista de arquivos das pipelines apaga os arquivos enviados pela equipe.
