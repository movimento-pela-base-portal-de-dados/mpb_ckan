# Operação do repositório CKAN

Este documento cobre somente preparação, desenvolvimento local e validações de
CI. O deploy da implantação anterior em GCP não faz parte do Portal de Dados do
Movimento pela Base. O CD para AWS será definido depois que registro, domínio,
parâmetros e método de autenticação forem aprovados.

## Serviços do baseline

| Serviço | Função | Persistência esperada |
| --- | --- | --- |
| `nginx` | Proxy reverso e terminação HTTPS | Certificados externos ao container |
| `ckan` / `ckan-dev` | Aplicação CKAN | `ckan_storage` |
| `db` | PostgreSQL do CKAN e Datastore | `pg_data` |
| `solr` | Indexação e busca | `solr_data` |
| `redis` | Cache e filas | Não é fonte primária de dados |
| `datapusher` | Carga tabular no Datastore | Sem persistência própria |

PostgreSQL, Solr e Redis permanecem em redes Docker internas no Compose de
produção. A definição funcional dos plugins, metadados e experiência do portal
fica para a etapa de engenharia de aplicação.

## Desenvolvimento local

Pré-requisitos: Docker Engine, Docker Compose V2 e Git.

```bash
cp .env.example .env
bin/compose build
bin/install_src
bin/compose up -d --wait
```

O `.env` é local e ignorado pelo Git. Os valores `CHANGE_ME` devem ser usados
somente como marcadores; nenhum segredo real pode ser incluído no repositório.

Atalhos disponíveis:

| Comando | Operação |
| --- | --- |
| `bin/compose ...` | Executa Docker Compose no ambiente de desenvolvimento |
| `bin/ckan ...` | Executa a CLI do CKAN |
| `bin/shell` | Abre shell no container de desenvolvimento |
| `bin/install_src` | Instala extensões locais |
| `bin/reload` | Recarrega o processo Python |
| `bin/restart` | Reinicia somente o CKAN de desenvolvimento |
| `bin/test [args do pytest]` | Roda os testes da extensão em stack descartável, como no CI |

### Extensão `ckanext-mpb`

A extensão do portal fica em `src/ckanext-mpb` e é ativada pelo plugin `mpb`
em `CKAN__PLUGINS`. A imagem base carrega esses plugins antes de executar
`/docker-entrypoint.d`, por isso o container de desenvolvimento instala as
extensões de `src/` antes de iniciar o CKAN
(`ckan/setup/start_ckan_development_with_extensions.sh`). Em produção a
extensão é instalada no build da imagem. `bin/install_src` continua disponível
para instalar também `requirements.txt` e `dev-requirements.txt`.

Stacks locais criadas antes da renomeação de `ckanext-abc` para `ckanext-mpb`
precisam de uma limpeza única; sem ela, cada processo Python registra um erro
do pacote antigo:

```bash
# atualizar CKAN__PLUGINS no .env conforme o .env.example
bin/compose up -d --build --wait
bin/compose exec ckan-dev pip uninstall -y ckanext-abc
bin/restart
```

## Diagnóstico local

```bash
bin/compose ps
bin/compose logs --tail=200 ckan-dev db solr redis datapusher
```

Não execute `docker compose down -v` em ambiente com dados que precisem ser
preservados. A opção `-v` remove volumes nomeados.

## Validação de dependências, healthchecks e persistência

O CKAN de desenvolvimento só inicia depois que PostgreSQL, Solr e Redis estão
saudáveis. As sondas HTTP usam `127.0.0.1`: em Docker recente, `localhost`
resolve primeiro para IPv6 e faz o healthcheck falhar com o serviço no ar.
`start_period` cobre a inicialização do banco e da aplicação antes das
tentativas contarem como falha.

O `pg_isready` usa `-h 127.0.0.1` porque, pelo socket Unix, ele responde ao
servidor temporário do init antes de `ckandb` e `datastore` existirem. O Solr é
sondado em `/solr/ckan/admin/ping`, que só responde com o core do CKAN carregado.

| Dado | Volume | Sobrevive a `docker compose down` |
| --- | --- | --- |
| PostgreSQL | `pg_data` | sim |
| Índice Solr | `solr_data` | sim |
| Arquivos do CKAN | `ckan_storage` | sim |
| Redis | nenhum | não; cache e fila são recriados |
| DataPusher | nenhum | não |

No Compose de desenvolvimento, `site_packages`, `local_bin`, `home_dir` e
`pip_cache` guardam pacotes, extensões instaladas por `bin/install_src` e o
`ckan.ini`. Não são dados: depois de trocar a imagem base (por exemplo, nova
versão do CKAN), remova esses volumes para que a imagem nova não fique mascarada:

```bash
bin/compose down
project="$(basename "$PWD")"
docker volume rm "${project}_site_packages" "${project}_local_bin" "${project}_home_dir"
```

PostgreSQL, Solr e Redis ficam em redes internas. No Compose de desenvolvimento
o retorno do DataPusher aponta para `http://ckan-dev:5000`, porque o serviço
local não se chama `ckan`.

```bash
python3 tests/test_compose_contract.py
tests/test_compose_persistence.sh
```

O segundo comando usa o projeto Compose `mpbckanvalidacao` e apaga esses
volumes ao terminar. Ele não altera a stack de desenvolvimento já em execução.

## Automação atual

O CI valida Compose e scripts, roda os testes da extensão e constrói as imagens de produção sem
publicá-las. O deploy em produção é feito pelo workflow `Release` (ver `docs/CI_CD.md`).

## Produção

A stack roda na EC2 em `/opt/mpb_ckan`, com `-f docker-compose.yml -f docker-compose.aws.yml` e o
projeto Compose `mpb_ckan`. Acesso só por Session Manager; os comandos abaixo rodam como root.

### Primeiro deploy

1. Gravar os segredos em `/mpb/ckan/` (são criados pelo mpb-infra como `CHANGE_ME`). As URLs de
   banco levam as mesmas senhas dos usuários, por isso as senhas devem ser só letras e números
   (`openssl rand -hex 24`). Os dois segredos `CKAN___API_TOKEN__JWT__*` levam o prefixo `string:`,
   com o mesmo valor nos dois:

   ```bash
   aws ssm put-parameter --overwrite --type SecureString --name /mpb/ckan/CKAN_DB_PASSWORD --value '...'
   aws ssm put-parameter --overwrite --type SecureString --name /mpb/ckan/CKAN___API_TOKEN__JWT__ENCODE__SECRET --value 'string:...'
   ```

   `CKAN__DATAPUSHER__API_TOKEN` pode ficar `CHANGE_ME` no primeiro deploy (passo 4).
2. Conferir que o registro DNS do domínio está na zona do Route 53 liberada para a role da EC2: o
   `bin/deploy` emite o certificado com `certbot --dns-route53` se ele ainda não existir.
3. Configurar as variáveis do GitHub (`docs/CI_CD.md`) e rodar o workflow `Release`.
4. Gerar o token fixo do DataPusher, gravá-lo e rodar o `Release` de novo:

   ```bash
   cd /opt/mpb_ckan
   docker compose -p mpb_ckan exec ckan sh -c 'ckan -c "$CKAN_INI" user token add ckan_admin datapusher'
   aws ssm put-parameter --overwrite --type SecureString --name /mpb/ckan/CKAN__DATAPUSHER__API_TOKEN --value '...'
   ```

   Enquanto ele for `CHANGE_ME`, o CKAN cria um token novo a cada subida.
5. Gerar o token do `mpb-pipelines` (`user token add mpb-pipelines publicacao`) e entregá-lo a
   quem publica as pesquisas.

### Deploy e rollback manuais

```bash
cd /opt/mpb_ckan
flock /var/lib/mpb-ckan/lock env MPB_LOCKED=1 sh -c 'git fetch --tags origin \
  && git checkout --detach <commit> \
  && bin/deploy 030223674259.dkr.ecr.us-east-1.amazonaws.com/mpb-ckan sha-<commit>'
```

O `flock` segura o lock desde o checkout, para um backup ou uma restauração em andamento não ver o
repositório mudar no meio.

As imagens `sha-<commit>` precisam estar no ECR (o workflow `Release` as publica). Para voltar a uma
versão anterior, faça o mesmo com o commit dela, ou rode o `Release` manualmente com esse commit.
A última versão que passou fica em `/var/lib/mpb-ckan/last-good`, e os dumps feitos antes de cada
deploy, em `/var/lib/mpb-ckan/predeploy/` (os 5 mais recentes).

O rollback troca só as imagens. Se a versão que falhou já migrou o banco, a anterior sobe sobre o
schema novo. Nesse caso, com o portal parado, restaure o dump de `predeploy/` feito antes dela e
rode o deploy da versão anterior de novo:

```bash
cd /opt/mpb_ckan
docker compose -p mpb_ckan stop nginx ckan datapusher
gunzip -c /var/lib/mpb-ckan/predeploy/<arquivo>.sql.gz |
  docker compose -p mpb_ckan exec -T db psql -U postgres -d template1
```

`bin/deploy --env-only <registry> <tag>` só gera o `.env`, para conferir os valores.

### Backup e restauração

O `bin/deploy` instala o timer `mpb-ckan-backup`, que roda o `bin/backup` todo dia às 06:00 UTC
(03:00 em Brasília). Cada backup vai para `s3://<bucket>/backups/postgresql/<data>/` (um dump de
`ckandb` e um de `datastore`), e os arquivos das pesquisas são sincronizados com `backups/ckan/`,
que guarda só o estado atual. O S3 apaga os dumps com mais de 30 dias e, em `backups/ckan/`, guarda
por 30 dias as versões de arquivos substituídos ou apagados. Se o volume estiver vazio e o espelho
não, o backup falha em vez de apagar o espelho. O índice de busca não entra: ele é refeito a partir
do banco. O `VERSION`, gravado por último junto dos dumps, traz a versão implantada e marca o backup
como completo. Deploy, backup e restauração não rodam ao mesmo tempo: cada um espera o anterior
terminar.

```bash
systemctl list-timers mpb-ckan-backup.timer   # próxima execução
journalctl -u mpb-ckan-backup                 # saída das execuções
cd /opt/mpb_ckan && bin/backup                # backup fora de hora
```

Para restaurar, o portal fica fora do ar até o fim:

```bash
cd /opt/mpb_ckan
bin/restore                       # lista os backups completos
bin/restore 20261203T060412Z --yes
```

O `bin/restore` para o Nginx, o CKAN e o DataPusher, guarda em `/var/lib/mpb-ckan/predeploy/` um
dump do banco atual e os arquivos atuais do `ckan_storage` (pasta `<data>-prerestore-storage`, que
deve ser apagada depois de conferir o portal), recria os dois bancos a partir do backup, deixa o
`ckan_storage` como estava ao fim daquele backup (pelas versões dos objetos em `backups/ckan/`),
sobe a stack e reconstrói o índice de busca. Um backup de uma versão anterior pode ser restaurado na
versão atual: ao subir, o CKAN aplica as migrations que faltam. Um backup de uma versão mais nova
que a implantada é recusado. Se a restauração falhar no meio, o portal fica parado e o script mostra
como voltar ao banco e aos arquivos de antes. Backups anteriores ao backup por sync não têm arquivos
em `backups/ckan/`: neles, só os bancos são restaurados e os arquivos atuais ficam. Teste a
restauração depois do primeiro backup e sempre que mudar a versão do PostgreSQL.
