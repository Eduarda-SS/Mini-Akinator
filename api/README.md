# Akinator de Animais — API

API RESTful em Python/FastAPI para o jogo de adivinhação de animais. O banco inicial utiliza o dataset UCI Zoo e o catálogo de perguntas do projeto.

## Arquitetura

- `akinator-api/akinator_api/app.py`: composição da aplicação FastAPI e configuração de CORS.
- `akinator-api/akinator_api/routers/`: rotas separadas por domínio (jogo, classificação e administração).
- `akinator-api/akinator_api/schemas/`: modelos de validação das requisições e respostas.
- `akinator-api/akinator_api/services/`: regras de jogo, classificação, administração e sessões.
- `akinator-api/akinator_api/repositories/`: acesso e persistência SQLite.
- `akinator-api/akinator_api/domain/`: entidades e regras do domínio.
- `akinator-api/akinator_api/auth.py`: autenticação e sessões administrativas.
- `akinator-api/main.py`: ponto de entrada compatível com `uvicorn main:app`.
- `akinator-api/tests/`: testes locais com `unittest`.
- `akinator-api/animator.sqlite3`: banco SQLite local criado na primeira inicialização.

## Algoritmo

1. A cada passo, o algoritmo calcula o ganho de informação das perguntas ainda não usadas e sorteia entre as que atingem pelo menos 75% do melhor ganho.
2. Se não houver uma divisão completa, pode usar uma pergunta parcialmente conhecida para distinguir um grupo conhecido dos animais sem esse dado.
3. Características desconhecidas nunca são tratadas como respostas negativas.
4. 15 é o limite máximo por rodada, não uma quantidade obrigatória. O jogo tenta adivinhar antes se não houver outra pergunta útil.
5. Em um palpite rejeitado, o animal é removido dos candidatos e uma nova rodada adaptativa começa.

## Persistência

Animais, perguntas e sessões administrativas são armazenados em SQLite no arquivo `akinator-api/animator.sqlite3`. O UCI Zoo e as perguntas padrão são carregados apenas na primeira inicialização; depois disso, o banco persistido é a fonte de dados. Inclusões, edições e exclusões feitas pelo painel ou pelo aprendizado permanecem após reiniciar a API.

Defina `ANIMATOR_DB_PATH` para escolher outro local. Faça backup do arquivo para preservar os dados. Uma partida ativa mantém o catálogo carregado quando começou; novos animais e perguntas ficam disponíveis na próxima partida.

## Segurança administrativa

As rotas `/api/admin/animais` e `/api/admin/caracteristicas` exigem uma sessão autenticada. O login é feito por `POST /api/admin/login`; `GET /api/admin/session` verifica a sessão e `POST /api/admin/logout` a revoga.

Configure `ADMIN_EMAIL` e `ADMIN_PASSWORD` no arquivo `.env` da API (`api/akinator-api/.env`), não no `.env` do frontend. O frontend usa seu `.env` apenas para URLs `VITE_*`. Tokens aleatórios são armazenados por hash no SQLite e expiram após `ADMIN_SESSION_TTL_SECONDS` (o padrão é 8 horas). O cookie de sessão é `HttpOnly` e `SameSite=Strict`. Em produção, use HTTPS e configure `ADMIN_COOKIE_SECURE=true`.

Configure `CORS_ALLOWED_ORIGINS` com as origens exatas do frontend, separadas por vírgula. Nunca coloque credenciais no frontend ou no controle de versão. `.env.example` contém apenas valores ilustrativos.

## Executar localmente

Na raiz do repositório, crie o ambiente da API, copie o exemplo de configuração e instale as dependências:

```powershell
Set-Location .\api\akinator-api
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# Edite .env e substitua ADMIN_EMAIL e ADMIN_PASSWORD por valores próprios.
python -m uvicorn main:app --reload --port 8000
```

O primeiro início importa o UCI Zoo e precisa de acesso à internet. Rode os testes com:

```powershell
python -m unittest discover -s tests -v
```
