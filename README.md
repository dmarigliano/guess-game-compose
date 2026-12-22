# Jogo de adivinhação com Docker Compose

**Endereço do jogo após `docker compose up`** · [http://localhost:8081](http://localhost:8081)

Ao criar uma partida, o jogador recebe um ID. Quando tenta adivinhar a palavra, o palpite pode chegar a outra réplica do Flask. É por isso que as duas consultam a mesma tabela no PostgreSQL. O NGINX entrega o React e distribui as chamadas da API, sem expor o banco nem a porta do Flask ao navegador.

O código do jogo é o do [projeto de Fernando Augusto Medeiros Silva](https://github.com/fams/guess_game/tree/2c159435e19104f7453e2e6001373ba891487de1). As mudanças desta unidade ficam na infraestrutura e na documentação.

## Como jogar

Use o [Docker Desktop](https://docs.docker.com/get-started/get-docker/) ou o [Docker Engine com Compose](https://docs.docker.com/compose/install/linux/). Confira se `docker info` e `docker compose version` funcionam. O roteiro usa Compose v2.20 ou posterior. Na primeira execução, o Docker precisa de internet para baixar as imagens e instalar as dependências.

```sh
git clone https://github.com/dmarigliano/guess-game-compose.git
cd guess-game-compose
docker compose up -d --wait
docker compose ps
```

Procure quatro contêineres saudáveis, um de frontend, dois de backend e um de banco. Se o Compose estiver instalado como executável separado, use `docker-compose` nos comandos. Para ver os logs no terminal, use `docker-compose up` e mantenha a janela aberta.

1. Acesse [a página inicial](http://localhost:8081), clique em **Create a Game**, digite `nuvem` e clique em **Create Game**.
2. Copie o **Game ID** e abra **Breaker**. Cole o identificador em **Game ID**.
3. Em **Your Guess**, digite `sol` e clique em **Submit Guess**. A mensagem deve indicar que o palpite é curto.
4. Apague `sol`, digite `nuvem` e envie. O resultado esperado é **Result: Correct**.

Caso a porta esteja em uso, defina `HTTP_PORT=8082` em `.env`, repita a subida e use `http://localhost:8082`. Só o NGINX publica uma porta, restrita à máquina local.

## O caminho de uma partida

O [frontend](frontend/Dockerfile) usa Node 18.17.0 para compilar o React. A imagem final serve os arquivos estáticos pelo NGINX. Ao abrir `/maker` ou `/breaker` diretamente, o servidor entrega `index.html` para que o React reconheça a rota.

Ao clicar em **Create Game**, o navegador envia `POST /api/create` para a mesma origem da página. O [NGINX](frontend/default.conf) retira o prefixo `/api` e encaminha `POST /create` a uma das réplicas. A distribuição segue a ordem circular (*round-robin*). O NGINX guarda a resposta do DNS do Docker por cinco segundos, o que permite acompanhar alterações nos endereços das réplicas.

Cada [backend](backend/Dockerfile) roda Python 3.12 e um processo de trabalho do Gunicorn. A rede `web` liga os backends ao NGINX. A rede interna `data` liga os backends ao PostgreSQL. Como o NGINX só participa de `web`, ele não tem conexão direta com o banco.

Na primeira inicialização, [o SQL](db/01-game.sql) cria a tabela antes de as réplicas abrirem suas conexões. O [Compose](docker-compose.yml) monta `pgdata` em `/var/lib/postgresql/data`. O volume continua disponível quando o contêiner do banco é substituído.

### Recuperação após falhas

Todos os serviços usam `restart: unless-stopped`. O Docker reinicia o contêiner quando o processo termina por falha. Uma parada manual é respeitada. O estado `unhealthy`, por si só, não reinicia o contêiner.

Na subida, a API aguarda o banco aceitar conexões e o NGINX espera a API responder. Depois disso, cada chamada a `/health` faz o [Gunicorn](backend/gunicorn.conf.py) testar a conexão da própria réplica com `SELECT 1`. Se o PostgreSQL reiniciar e a sessão cair, o Gunicorn substitui o processo e abre outra conexão. Nessa janela, uma tentativa pode falhar.

## Como conferir

Para observar o balanceamento, execute na pasta do projeto em um terminal compatível com `sh`. Procure dois endereços distintos em `upstream=`, ambos na porta 5000.

```sh
for i in 1 2 3 4 5 6; do curl -fsS http://localhost:8081/api/health; done
docker compose logs --tail=30 frontend
```

Para conferir a persistência, guarde o ID criado no navegador, execute os comandos abaixo e volte ao **Breaker**. Informe o mesmo ID e a mesma palavra. Usar um novo ID só testa a criação de outra partida.

```sh
docker compose down
docker compose up -d --wait
```

Use a mesma pasta e o mesmo nome de projeto. A opção `down -v` apaga o volume com as partidas.

Para testar a interface com o [Cypress do projeto](frontend/cypress/e2e/fulltest.cy.ts), use um terminal com Node e npm. Este passo é opcional.

```sh
cd frontend
npm ci
npx cypress run --config baseUrl=http://127.0.0.1:8081 --spec cypress/e2e/fulltest.cy.ts
cd ..
```

## O que foi verificado

Na [execução de 22/12/2026](https://github.com/dmarigliano/guess-game-compose/actions/runs/51163842870), o NGINX enviou consultas de saúde a dois endereços diferentes. Uma réplica do Flask voltou a responder após o encerramento do processo. A mesma partida continuou acessível depois de recriar os contêineres e trocar, uma por vez, as tags dos três serviços. Para o frontend e o backend, o teste aplicou novas tags às mesmas imagens locais. Para o banco, a troca foi de `postgres:17.11` para `postgres:17`. Os dois testes do Cypress passaram.

Há uma limitação no jogo original. Com um ID que não existe, o [acesso ao PostgreSQL](repository/postgres.py) devolve `None`. A [rota de palpite](guess/game_routes.py) tenta ler a senha desse resultado e a API devolve HTTP 500. O teste automatizado registra esse retorno separadamente. A implementação do jogo foi mantida como fornecida para a Unidade I.

## Atualizar um componente

O arquivo opcional `.env` seleciona as imagens. Se ainda não houver um `.env`, crie-o com `cp .env.example .env`. O Compose também funciona com os valores padrão.

| Variável | Padrão | Componente atualizado |
| --- | --- | --- |
| `BACKEND_IMAGE` | `guess-game-backend:1.0.0` | Python, dependências e servidor Flask |
| `FRONTEND_IMAGE` | `guess-game-frontend:1.0.0` | Build React, NGINX e configuração do proxy |
| `POSTGRES_IMAGE` | `postgres:17.11` | Servidor PostgreSQL |

**Backend ou frontend já empacotado.** Defina no `.env` a referência completa da nova imagem disponível para sua plataforma. Para uma imagem de registro, baixe a tag explicitamente. Depois, recrie apenas o serviço escolhido. O exemplo usa o backend. Para o frontend, substitua `backend` por `frontend` nos comandos.

```sh
docker compose pull --policy always backend
docker compose up -d --no-deps --no-build --wait backend
```

Se a nova tag já estiver presente no Docker local, basta o segundo comando. Na subida normal, `pull_policy: never` evita procurar no registro as tags locais do frontend e do backend. Se não estiverem disponíveis, o Compose usa os Dockerfiles. Para voltar à imagem anterior, restaure a tag anterior no `.env` e repita a recriação.

**Construir uma versão local.** Por exemplo, altere `FRONTEND_IMAGE` para `guess-game-frontend:1.1.0` no `.env`, execute `docker compose build --pull frontend` e depois `docker compose up -d --no-deps --no-build --wait frontend`. O mesmo procedimento vale para `BACKEND_IMAGE` e `backend`.

**Postgres.** Antes da atualização, faça um backup. Para uma atualização dentro da série 17, selecione uma tag 17.x publicada em `POSTGRES_IMAGE` e aplique-a. O contêiner usa o mesmo volume ao voltar.

```sh
docker compose exec -T db pg_dump -U guess_game -d guess_game > backup.sql
docker compose pull db
docker compose up -d --wait db
docker compose up -d --wait
```

Mudanças de versão principal exigem migração de dados com [pg_upgrade ou dump e restauração](https://www.postgresql.org/docs/current/upgrading.html). O layout do volume deste projeto corresponde à imagem oficial do PostgreSQL 17.

A senha padrão é de demonstração local. `POSTGRES_PASSWORD` no `.env` permite escolher outra antes de criar o volume. O inicializador do Postgres só aplica essa variável a um banco novo. O Flask original imprime sua configuração ao iniciar, por isso os logs de backend podem conter a senha. O `.gitignore` exclui o `.env` e os backups locais e mantém os dois Dockerfiles, o Compose e o SQL de inicialização versionados.
