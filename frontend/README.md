# CentralBeer — Frontend

SPA em React 19 + Vite, com React Router, axios e Bootstrap 5.3 (tema escuro da marca).

## Como rodar

```bash
cp .env.example .env      # VITE_API_URL aponta para o backend (padrão: http://localhost:8000/api/v1)
npm install
npm run dev               # http://localhost:5173
```

O backend precisa estar rodando e liberar a origem do front em `DJANGO_CORS_ALLOWED_ORIGINS`.

## Scripts

| Comando | O que faz |
| --- | --- |
| `npm run dev` | servidor de desenvolvimento |
| `npm run build` | build de produção em `dist/` |
| `npm run lint` | lint com oxlint |
| `npm run preview` | serve o build localmente |

## Organização

```
src/
  api/         cliente axios (JWT + renovação automática), autenticação e tratamento de erros
  contexts/    AuthContext (sessão do usuário)
  hooks/       useAuth
  components/  Layout, ProtectedRoute, TelaCarregando
  pages/       Login, Painel e demais telas
  utils/       formatação de centavos e datas
  rotas.js     módulos do menu e permissões por perfil
```

## Autenticação

- O access token fica só em memória; o refresh token fica no `localStorage` para manter a sessão ao recarregar.
  É uma decisão acadêmica: um cookie `httpOnly` seria mais seguro contra XSS.
- Ao receber 401, o cliente renova o token **uma única vez** (mesmo com várias requisições simultâneas)
  e repete a requisição. Se não for possível renovar, a sessão é encerrada e o usuário volta ao login.
- Telas de administrador ficam ocultas para atendentes, mas a permissão é sempre validada no servidor.
- O backend no Render gratuito hiberna; o primeiro acesso pode levar até um minuto e a tela de login avisa.
