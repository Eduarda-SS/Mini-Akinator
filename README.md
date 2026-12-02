# Mini-Akinator

Jogo web de adivinhação de animais com frontend React/Vite e API FastAPI.

## Organização

```text
api/
  akinator-api/
    akinator_api/    # módulos Python da aplicação
    tests/           # testes locais da API
frontend/
  src/
    app/             # inicialização, navegação e composição
    features/        # home, jogo e administração
    styles/          # CSS global
  tests/             # testes locais do frontend
```

## Executar localmente

1. Configure credenciais administrativas na API conforme `api/akinator-api/.env.example`.
2. Inicie a API seguindo [api/README.md](./api/README.md).
3. Configure as URLs do frontend copiando `frontend/.env.example` para `frontend/.env`.
4. Em `frontend/`, execute `npm install` e `npm run dev`.

## Testes

- API: em `api/akinator-api/`, execute `python -m unittest discover -s tests -v`.
- Frontend: em `frontend/`, execute `npm test`.
- Build do frontend: em `frontend/`, execute `npm run build`.

Use credenciais fortes e HTTPS ao publicar a aplicação. O painel exige autenticação no frontend e na API; nunca exponha segredos em arquivos versionados.
