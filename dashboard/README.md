# Kalmetra dashboard

The history dashboard: React, shadcn/ui components and uPlot charts, built with Vite. Users never need Node: the build
goes into `kalmetra/adapters/inbound/http_api/dashboard/`, ships inside the Python package and is served by
`kalmetra api`. It talks to the API through the TypeScript SDK in `../sdk/typescript`, taken from source.

```
npm install
npm test          # Vitest with Testing Library
npm run dev       # with `kalmetra api` running: API calls go to 127.0.0.1:8720
npm run build     # rebuild before committing a change to the dashboard or to sdk/typescript
```

Texts come from the same language files as the rest of Kalmetra, through `GET /v1/locales/{language}`; the English core
file is bundled so the dashboard can still explain itself when the API cannot be reached.
