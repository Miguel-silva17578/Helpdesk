# Helpdesk

Sistema de chamados de suporte técnico. O cliente abre um chamado, um técnico assume, os dois conversam pela página do chamado e o técnico fecha quando o problema é resolvido.

![Lista de chamados vista por um técnico](docs/telas/lista-de-chamados.png)

## Rodar com Docker

Você só precisa do [Docker](https://docs.docker.com/get-started/get-docker/) com o Docker Compose.

1. Baixe o projeto e crie o arquivo de configuração:

   ```
   git clone https://github.com/Miguel-silva17578/Helpdesk.git
   cd Helpdesk
   cp .env.example .env
   ```

2. Abra o `.env` e preencha `POSTGRES_PASSWORD` com uma senha longa e aleatória, só com letras e números. Ela protege o banco de dados, e você não vai precisar digitá-la no dia a dia.

3. Suba tudo. Na primeira vez leva alguns minutos:

   ```
   docker compose up -d --build --wait
   ```

4. Crie o primeiro administrador. O comando pede nome, e-mail e senha:

   ```
   docker compose exec app python -m app.cli create-admin
   ```

5. Abra <http://localhost:8000> e entre com essa conta. Em **Usuários**, crie as contas dos técnicos e dos clientes.

Não existe usuário nem senha padrão. A senha precisa ter pelo menos 12 caracteres, e as fáceis de adivinhar são recusadas.

### Dia a dia

| Para | Comando |
| --- | --- |
| Parar, mantendo os dados | `docker compose down` |
| Subir de novo | `docker compose up -d` |
| Atualizar depois de um `git pull` | `docker compose up -d --build --wait` |
| Ver os logs | `docker compose logs -f app` |

As tabelas do banco são criadas e atualizadas sozinhas quando a aplicação sobe.

> **Cuidado:** `docker compose down -v` apaga o banco inteiro, com todos os usuários e chamados.

### Atalhos no Windows

Depois de criar o `.env`, você pode usar estes arquivos com dois cliques, sem abrir o terminal:

| Arquivo | O que faz |
| --- | --- |
| `iniciar.bat` | Abre o Docker Desktop, se precisar, sobe o helpdesk e abre a página |
| `criar-administrador.bat` | Pede nome, e-mail e senha e cria um administrador |
| `parar.bat` | Para o helpdesk, mantendo os dados |

### Cópia de segurança

Para salvar o banco no arquivo `helpdesk.dump`:

```
docker compose exec postgres pg_dump -U helpdesk -d helpdesk -Fc -f /tmp/helpdesk.dump
docker compose cp postgres:/tmp/helpdesk.dump helpdesk.dump
```

Esse arquivo contém todos os dados do sistema. Guarde-o em um lugar seguro, fora deste computador.

Para restaurar, **substituindo os dados atuais** pelos da cópia:

```
docker compose stop app
docker compose cp helpdesk.dump postgres:/tmp/helpdesk.dump
docker compose exec postgres pg_restore -U helpdesk -d helpdesk --clean --if-exists --single-transaction /tmp/helpdesk.dump
docker compose up -d --wait
```

### Problemas comuns

**A aplicação não sobe e o log mostra `password authentication failed`.** A senha do banco é gravada na primeira vez que ele sobe. Mudar o `.env` depois, ou já ter um banco criado por uma versão antiga do projeto, causa esse erro. Para gravar no banco a mesma senha que está no `.env`, rode o comando abaixo, digite a senha e reinicie a aplicação:

```
docker compose exec postgres psql -U helpdesk -d helpdesk -c "\password helpdesk"
docker compose restart app
```

**A porta 8000 já está em uso.** Defina outra em `APP_PORT`, no `.env`, e suba de novo.

**O login não funciona no Safari.** O Safari não aceita o cookie de sessão sem HTTPS. Use outro navegador ou, só para testar no seu computador, defina `COOKIE_SECURE=false` no `.env`.

## Quem pode fazer o quê

| | Cliente | Técnico | Administrador |
| --- | :---: | :---: | :---: |
| Abrir chamados | sim | sim | sim |
| Ver e responder chamados | só os seus | todos | todos |
| Assumir um chamado da fila | não | sim | sim |
| Mudar status, prioridade e categoria | não | nos que atende | sim |
| Escolher o responsável | não | não | sim |
| Criar, editar e desativar usuários | não | não | sim |

Só o administrador cria contas. Cada pessoa recebe uma senha provisória e precisa trocá-la no primeiro acesso.

![Página de um chamado, com a conversa e as ações do técnico](docs/telas/chamado.png)

## Publicar na internet

Por padrão, o helpdesk só abre no computador em que está rodando. Para outras pessoas acessarem:

1. Coloque na frente um proxy com HTTPS, como [Caddy](https://caddyserver.com/docs/quick-starts/reverse-proxy) ou nginx, no mesmo servidor, encaminhando para `127.0.0.1:8000`. O login exige HTTPS.
2. Faça o proxy enviar o cabeçalho `X-Forwarded-For`. O Caddy já faz isso; no nginx, use `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`.
3. No `.env`, defina `FORWARDED_ALLOW_IPS=172.16.0.0/12,192.168.0.0/16`, as redes internas do Docker, e rode `docker compose up -d`. Sem isso, todos os acessos parecem vir do mesmo endereço, e o limite de tentativas de senha vale para todos juntos.

Mantenha `COOKIE_SECURE` como está e não troque `127.0.0.1` por `0.0.0.0` no `docker-compose.yml`: isso abriria o sistema sem HTTPS.

## Configuração

Ficam no arquivo `.env`, que não vai para o Git. Só a senha é obrigatória.

| Variável | Padrão | Para que serve |
| --- | --- | --- |
| `POSTGRES_PASSWORD` | nenhum | Senha do banco de dados |
| `APP_PORT` | `8000` | Porta em que o helpdesk abre |
| `SESSION_HOURS` | `8` | Horas até um login expirar, de 1 a 168 |
| `COOKIE_SECURE` | `true` | Exige HTTPS para o cookie de sessão, exceto em `localhost` |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | Proxies em que a aplicação confia |

## Desenvolvimento

A API usa Python 3.13, FastAPI, SQLAlchemy e PostgreSQL 16. As telas usam React, TypeScript e Vite, com Node 22.12 ou mais novo.

| Pasta | Conteúdo |
| --- | --- |
| `backend/app` | API: rotas em `api`, regras em `services`, consultas em `repositories`, tabelas em `models` |
| `backend/migrations` | Mudanças do banco (Alembic) |
| `backend/tests` | Testes da API |
| `frontend/src` | Telas web |
| `frontend/e2e` | Testes no navegador |

Suba só o banco, com a porta 5432 aberta para o seu computador. O `.env` da raiz precisa existir, como no passo 1:

```
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --wait postgres
```

Em um terminal, rode a API. No `backend/.env`, troque `SENHA` pela senha do `.env` da raiz:

```
cd backend
python -m venv .venv
source .venv/bin/activate      # no Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
python -m app.cli create-admin
uvicorn app.main:app --reload
```

Em outro terminal, rode as telas e abra <http://localhost:5173>:

```
cd frontend
npm ci
npm run dev
```

A documentação interativa da API fica em <http://localhost:8000/docs>.

### Testes

Os testes **esvaziam as tabelas** do banco que usam. Por isso, só aceitam um banco cujo nome termine em `_test`. Crie um:

```
docker compose exec postgres createdb -U helpdesk helpdesk_test
```

Com o ambiente Python ativo e a senha do banco no lugar de `SENHA`:

```
# no Windows (PowerShell): $env:TEST_DATABASE_URL = "postgresql+psycopg://..."
export TEST_DATABASE_URL=postgresql+psycopg://helpdesk:SENHA@localhost:5432/helpdesk_test

cd backend
pytest

cd ../frontend
npm run lint
npx playwright install chromium
npm run e2e
```
