# API do histórico

[English](../en/api.md) | **Português (Brasil)**

`kalmetra api` serve o histórico para outros programas deste computador. Ela só lê, só responde em `127.0.0.1` e roda em prioridade baixa, para nunca tirar tempo do jogo. Ela lê o mesmo `kalmetra.db` descrito no [banco](database.md) e pode rodar junto com o gravador.

```
kalmetra api
```

| Opção | Padrão |
|---|---|
| `--port` | `8720` |
| `--data-dir` | a pasta das gravações, como no `kalmetra record` |
| `--lang` | idioma das mensagens de erro |

A descrição de cada rota e campo, em OpenAPI 3, está em `http://127.0.0.1:8720/openapi.json`.

## Regras

- Só `GET`. Qualquer outra coisa responde `405`.
- Só os nomes `127.0.0.1` e `localhost`. Um pedido com outro nome responde `403`: isso impede uma página da internet de ler o histórico pelo seu navegador.
- A versão da API está no caminho. A `v1` só ganha campos e rotas; uma mudança que quebre quem usa vira `v2`.
- Horários em UTC, no formato ISO 8601 com milissegundos. Durações em milissegundos.
- A privacidade é a do banco: só o seu nome e, offline, os dos pilotos da IA.

## Sessões

Uma sessão é identificada pelo `id`, `<jogo>.<session_label>.<início em milissegundos desde 1970>`, como em `f1_25.bc669339a25c924e.1797181509250`. Ele não muda quando o Kalmetra lê uma gravação de novo. Uma gravação renomeada ou mudada de pasta fica duas vezes no banco; a API mostra a sessão uma vez só, como foi lida por último.

### `GET /v1/info`

```json
{"name": "kalmetra", "version": "0.1.0", "api_version": 1}
```

### `GET /v1/sessions`

Da mais nova para a mais antiga, uma página por vez.

| Parâmetro | Significado |
|---|---|
| `game`, `category`, `session_type`, `track` | Códigos, como no [banco](database.md) |
| `online`, `finished` | `true` ou `false` |
| `since`, `until` | Início da sessão, em ISO 8601; sem fuso, vale UTC |
| `limit` | 1 a 500, padrão 50 |
| `offset` | Sessões a pular, padrão 0, no máximo 2147483647 |

```json
{
  "sessions": [
    {
      "id": "f1_25.bc669339a25c924e.1797181509250",
      "game": "f1_25",
      "session_label": "bc669339a25c924e",
      "part": 1,
      "started_at": "2026-12-13T17:05:09.250Z",
      "ended_at": "2026-12-13T17:27:27.250Z",
      "packet_count": 555266,
      "finished": true,
      "category": "race",
      "session_type": "race",
      "track": "jeddah",
      "online": false,
      "extras": {"car": "f1-26", "game_mode": "grand-prix-23", "total_laps": "13"}
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

### `GET /v1/sessions/{id}`

A sessão, como na lista, com `cars`: as colunas da tabela `cars`.

### `GET /v1/sessions/{id}/laps`

`{"laps": [...]}`, por carro e depois por volta, com `car_index`, `lap_number`, `lap_time_ms`, `sector_times_ms` (uma lista), `valid` e `top_speed_kmh`. `?car=<índice>` deixa só um carro.

## Erros

Todo erro tem a mesma forma, com um `code` fixo para programas e uma `message` no idioma do `--lang`:

```json
{"error": {"code": "session-not-found", "message": "Essa sessão não está no histórico."}}
```

| Status | `code` |
|---|---|
| 403 | `invalid-host` |
| 404 | `session-not-found`, `not-found` |
| 405 | `method-not-allowed` |
| 422 | `invalid-request`; a mensagem diz quais parâmetros conferir |
| 500 | `internal-error`; os detalhes ficam na janela onde roda o `kalmetra api` |
| outro | `http-error` |
