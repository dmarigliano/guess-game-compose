# Jogo de adivinhação com Docker Compose

**Abra [http://localhost:8081](http://localhost:8081) para jogar.** O Compose inicia quatro containers: um NGINX com o frontend React, duas réplicas do Flask e um Postgres. Os fontes do jogo vêm de [fams/guess_game, commit 2c15943](https://github.com/fams/guess_game/tree/2c159435e19104f7453e2e6001373ba891487de1).

## Instalar e jogar

1. Instale o [Docker Desktop](https://docs.docker.com/get-started/get-docker/) ou o [Docker Engine com o plugin Compose](https://docs.docker.com/compose/install/linux/). Use Docker Compose v2.20 ou superior. Inicie o Docker e confirme que `docker info` e `docker compose version` funcionam.
2. Clone o repositório e inicie a pilha.

   ```sh
   git clone https://github.com/dmarigliano/guess-game-compose.git
   cd guess-game-compose
   docker compose up -d --wait
   docker compose ps
   ```

   Na primeira execução, o Docker baixa as bases e constrói as duas imagens da aplicação. É preciso acesso à internet. Os quatro containers devem aparecer como `healthy`. Em instalações que fornecem o Compose moderno como executável separado, use `docker-compose` no lugar de `docker compose`. O comando simples `docker-compose up` também constrói e inicia o jogo, com os logs no terminal.

3. Abra a página inicial e clique em **Create a Game**. Digite uma palavra, clique em **Create Game** e copie o **Game ID**. Abra **Breaker**, informe o ID e tente adivinhar a palavra. Um acerto exibe **Result: Correct**.

Apenas o NGINX publica uma porta, restrita à máquina local. Se a porta 8081 estiver ocupada, copie `.env.example` para `.env`, ajuste `HTTP_PORT` e rode o comando de subida novamente. Por exemplo, `HTTP_PORT=8082` muda o endereço para `http://localhost:8082`.

## Como os serviços se comunicam

| Componente | Escolha de design |
| --- | --- |
| Frontend e proxy | O [Dockerfile do frontend](frontend/Dockerfile) compila o React com Node 18.17.0 e o lockfile original. A imagem final leva o build estático e o NGINX. As rotas `/maker` e `/breaker` também abrem por link direto. |
| API e balanceamento | No build, `REACT_APP_BACKEND_URL=/api` faz o navegador usar a mesma origem da página. O [NGINX](frontend/default.conf) remove o prefixo ao encaminhar a chamada. Por exemplo, `POST /api/create` chega ao Flask como `POST /create`. O upstream distribui as chamadas em *round-robin* e consulta o DNS interno do Docker a cada cinco segundos para acompanhar mudanças de IP ou de escala. |
| Backend | O [Dockerfile do backend](backend/Dockerfile) usa Python 3.12 e executa o Flask com Gunicorn. Cada réplica tem um worker síncrono e sua própria conexão com o mesmo banco. Um jogo criado por uma réplica pode ser consultado pela outra. |
| Postgres | O volume nomeado `pgdata` guarda os dados em `/var/lib/postgresql/data`. Na primeira inicialização, [um script SQL](db/01-game.sql) cria a tabela esperada pelo jogo antes que as réplicas tentem criá-la simultaneamente. |
| Redes | A rede `web` liga NGINX e Flask. A rede interna `data` liga Flask e Postgres. O NGINX não tem acesso direto ao banco. |

### Queda e recuperação

O [Compose](docker-compose.yml) aguarda o Postgres aceitar conexões TCP antes de subir o Flask e aguarda a saúde das réplicas antes de iniciar o NGINX. Todos os serviços usam `restart: unless-stopped`, que reinicia processos encerrados por falha e respeita uma parada manual.

O jogo mantém uma conexão aberta com o Postgres por worker. A cada sonda de `/health`, a [configuração do Gunicorn](backend/gunicorn.conf.py) testa essa mesma conexão com `SELECT 1`. Se o banco reiniciar e invalidar a sessão, o worker é substituído e abre uma nova conexão. Durante a recuperação do banco, tentativas de jogar podem falhar.

## Verificar a instalação

Os exemplos usam a porta padrão. A sonda deve retornar `{"status":"ok"}`. Para testar um jogo de ponta a ponta pela API, use o ID retornado no segundo comando.

```sh
curl -fsS http://localhost:8081/api/health
curl -fsS -H 'Content-Type: application/json' -d '{"password":"nuvem"}' http://localhost:8081/api/create
curl -fsS -H 'Content-Type: application/json' -d '{"guess":"nuvem"}' http://localhost:8081/api/guess/SEU_GAME_ID
```

O último comando deve devolver `{"result":"Correct"}`. Para observar o balanceamento no macOS ou Linux, faça várias chamadas e compare os campos `upstream=` nos logs. Com duas réplicas saudáveis, aparecem dois endereços distintos na porta 5000.

```sh
for i in 1 2 3 4 5 6; do curl -fsS http://localhost:8081/api/health; done
docker compose logs --tail=30 frontend
```

Para experimentar uma terceira réplica, execute `docker compose up -d --scale backend=3 --wait`. Aguarde a atualização do DNS e repita a verificação. Para retornar a duas, use `--scale backend=2`.

Para verificar a persistência, guarde o ID de um jogo, execute os comandos abaixo na mesma pasta e tente a mesma palavra com o mesmo ID. O volume acompanha o nome do projeto Compose. A opção `down -v` apaga os dados.

```sh
docker compose down
docker compose up -d --wait
```

## Atualizar um componente

O arquivo opcional `.env` seleciona as imagens. Para começar, execute `cp .env.example .env`. O Compose também funciona com os valores padrão.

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

Se a nova tag já estiver presente no Docker local, basta o segundo comando. As imagens da aplicação usam `pull_policy: never` na subida normal para que o primeiro build use os Dockerfiles do repositório. Para voltar à imagem anterior, restaure a tag anterior no `.env` e repita a recriação.

**Construir uma versão local.** Por exemplo, altere `FRONTEND_IMAGE` para `guess-game-frontend:1.1.0` no `.env`, execute `docker compose build --pull frontend` e depois `docker compose up -d --no-deps --no-build --wait frontend`. O mesmo procedimento vale para `BACKEND_IMAGE` e `backend`.

**Postgres.** Antes da atualização, faça um backup. Para uma atualização dentro da série 17, selecione uma tag 17.x publicada em `POSTGRES_IMAGE` e aplique-a. O container usa o mesmo volume ao voltar.

```sh
docker compose exec -T db pg_dump -U guess_game -d guess_game > backup.sql
docker compose pull db
docker compose up -d --wait db
docker compose up -d --wait
```

Mudanças de versão principal exigem migração de dados com [pg_upgrade ou dump e restauração](https://www.postgresql.org/docs/current/upgrading.html). O layout do volume deste projeto corresponde à imagem oficial do PostgreSQL 17.

A senha padrão é de demonstração local. `POSTGRES_PASSWORD` no `.env` permite escolher outra antes de criar o volume. O inicializador do Postgres só aplica essa variável a um banco novo. O Flask original imprime sua configuração ao iniciar, por isso os logs de backend podem conter a senha. O `.gitignore` exclui o `.env` e os backups locais e mantém os dois Dockerfiles, o Compose e o SQL de inicialização versionados.
