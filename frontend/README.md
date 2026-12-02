# Akinator de Animais — Frontend

Interface React/Vite do jogo e do painel administrativo. Os HTMLs na raiz do frontend são entradas do Vite; o código-fonte fica em `src/`.

## Estrutura

- `src/app/`: composição da aplicação, entrada React e navegação.
- `src/features/home/`: página inicial.
- `src/features/game/`: páginas, componentes, dados e estilos do jogo.
- `src/features/admin/`: autenticação e páginas de gerenciamento.
- `src/styles/`: estilos globais.
- `tests/`: testes de navegação e responsividade com Node, além dos testes de interface com Vitest e Testing Library. Os testes de interface seguem a estrutura de funcionalidades em `tests/features/`.

## Executar

Na pasta `frontend`:

```powershell
npm install
npm run dev
```

O Vite normalmente inicia em `http://localhost:5173`. Configure as origens da API em `.env` com base em `.env.example` e reinicie o Vite depois de alterações.

## Administração e segurança

O painel autentica pela API usando cookie de sessão `HttpOnly`; não há senha de demonstração embutida no JavaScript. As páginas administrativas redirecionam para o login quando não existe uma sessão válida, e a API também protege cada rota CRUD. O parâmetro `?page=admin` só abre o painel depois de a API confirmar a sessão; ao sair, ele é removido da URL e a sessão é revogada no servidor.

Configure `ADMIN_EMAIL` e `ADMIN_PASSWORD` no ambiente da API antes de entrar no painel. Para produção, use HTTPS e `ADMIN_COOKIE_SECURE=true`. A URL por si só não é um mecanismo de autenticação.

## Testes e build

```powershell
npm test
npm run build
```

As páginas administrativas legadas mantêm entradas próprias em `animais.html` e `perguntas.html`, ambas protegidas pela verificação da sessão no servidor.
