# Kalmetra dashboard

The history dashboard: React, shadcn/ui components and uPlot charts, built with Vite. The frontend, apart from the backend:
the pages are built here, into `server/kalmetra_dashboard/site/` (not kept in the repository), and `server/` is the small
program, `kalmetra-dashboard`, that serves them and passes the requests for data on to the Kalmetra API. The API serves
no page. Users never need Node: the packages and the Windows program build the pages themselves. It talks to the API through the TypeScript SDK in `../sdk/typescript`, taken from source.

```
npm install
npm test          # Vitest with Testing Library
npm run dev       # with `kalmetra api` running: API calls go to 127.0.0.1:8720
npm run build     # builds the dashboard served by `kalmetra api`; run it again after a change to the dashboard or to sdk/typescript
```

The dashboard's own texts are in `src/locales/<language>.json`, bundled with it, so it can still explain itself when the
API cannot be reached. The texts of the data (games, tracks, alerts, API errors) come from the API, through
`GET /v1/locales/{language}`. The dashboard reads no file of the Kalmetra package.
