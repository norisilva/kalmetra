# API do histórico

[English](../en/api.md) | **Português (Brasil)**

`kalmetra api` serve o histórico para outros programas deste computador. Ela serve só dados, sem páginas: o painel é um programa à parte, o `kalmetra dashboard`, que repassa os pedidos de dados para esta API, então tudo aqui também vale no endereço do painel. Ela só lê o histórico, só responde em `127.0.0.1` e roda em prioridade baixa, para nunca tirar tempo do jogo. Ela lê o mesmo `kalmetra.db` descrito no [banco](database.md) e pode rodar junto com o gravador. Ao começar, ela primeiro atualiza para a versão atual do esquema um histórico gravado por um Kalmetra mais antigo.

```
kalmetra api
```

| Opção | Padrão |
|---|---|
| `--port` | `8720` |
| `--data-dir` | a pasta das gravações, como no `kalmetra record` |
| `--game` | o jogo cujas configurações o painel mostra; `f1_25` |
| `--lang` | idioma das mensagens de erro |

Aberto com dois cliques ou com `kalmetra` puro, o Kalmetra roda esta API na porta `8721` atrás do painel, e tudo fica em `http://127.0.0.1:8720`, como sempre. O `kalmetra api` sozinho, na `8720`, responde só com dados: o endereço dele já não mostra o painel. Abra o `kalmetra`, ou rode também o `kalmetra dashboard` (ou `kalmetra-dashboard`, o mesmo programa, que vem com `pip install "kalmetra[dashboard]"`). Sem o painel instalado, o `kalmetra` roda a API na `8720` por conta própria.

Os avisos ao vivo, os sinais por trás deles e as preferências, sob `/v1/care`, estão em [Kalmetra Care](care.md).

A descrição de cada rota e campo, em OpenAPI 3, está em `http://127.0.0.1:8720/openapi.json`.

## Regras

- Só `GET`, menos o `PUT /v1/settings`, o `PUT /v1/care/preferences` ([Kalmetra Care](care.md)) e o `POST /v1/recordings/folder/open`. Qualquer outro método é recusado, com `405` ou `404`. O histórico nunca é mudado.
- Só os nomes `127.0.0.1` e `localhost`. Um pedido com outro nome responde `403`: isso impede uma página da internet de ler o histórico pelo seu navegador.
- Um pedido mandado por uma página que não venha de `127.0.0.1` nem de `localhost` (o cabeçalho `Origin` dela) responde `403`, menos para os avisos, os sinais e os textos nas [páginas que você permitir](care.md#páginas-suas).
- A versão da API está no caminho. A `v1` só ganha campos e rotas; uma mudança que quebre quem usa vira `v2`.
- Horários em UTC, no formato ISO 8601 com milissegundos. Durações em milissegundos.
- A privacidade é a do banco: só o seu nome e, offline, os dos pilotos da IA.

## Sessões

Uma sessão é identificada pelo `id`, `<jogo>.<session_label>.<início em milissegundos desde 1970>`, como em `f1_25.bc669339a25c924e.1797181509250`. Ele não muda quando o Kalmetra lê uma gravação de novo. Uma gravação renomeada ou mudada de pasta fica duas vezes no banco; a API mostra a sessão uma vez só, como foi lida por último.

### `GET /v1/info`

```json
{"name": "kalmetra", "version": "1.0.0", "api_version": 1}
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
      "extras": {"car": "f1-26", "game_mode": "grand-prix-23", "total_laps": "13"},
      "player": {"car_index": 0, "final_position": 2, "best_lap_ms": 91234, "laps_completed": 13}
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

`player` é o seu resultado, ou `null` quando a sessão não tem carro seu: `car_index`, `final_position` (vazio sem a classificação final), `best_lap_ms` (da classificação final ou, sem ela, a sua melhor volta válida) e `laps_completed` (da classificação final ou, sem ela, as voltas gravadas).

### `GET /v1/sessions/{id}`

A sessão, como na lista, com `cars`: as colunas da tabela `cars`.

### `GET /v1/sessions/{id}/laps`

`{"laps": [...]}`, por carro e depois por volta, com `car_index`, `lap_number`, `lap_time_ms`, `sector_times_ms` (uma lista), `valid` e `top_speed_kmh`. `?car=<índice>` deixa só um carro.

## Idiomas

### `GET /v1/locales`

`{"languages": ["en", "pt-BR"], "default": "pt-BR"}`: os idiomas oferecidos e o idioma em que o `kalmetra api` roda.

### `GET /v1/locales/{language}`

`{"language": "pt-BR", "messages": {...}}`: todas as mensagens do Kalmetra e dos jogos nesse idioma, com o inglês preenchendo o que faltar. As mensagens usam marcadores `{nome}`. Os códigos do jogo têm nome em chaves como `f1_25.track.jeddah`, `f1_25.session_type.race` e `f1_25.team.476`; um código sem chave aparece como está.

## Atualização

### `GET /v1/update`

Pergunta à [página de versões](https://github.com/norisilva/kalmetra/releases) do Kalmetra no GitHub qual é a versão mais nova, como faz o botão **Procurar versão nova** do painel. O pedido precisa levar o cabeçalho `X-Kalmetra-Request: check-update`; sem ele, responde `403` sem consultar o GitHub. Uma página da internet não consegue mandar esse cabeçalho para este endereço, então nenhum outro site faz o Kalmetra procurar o GitHub. Nada além do próprio pedido é enviado; o GitHub vê o seu endereço de rede e a versão do Kalmetra.

```json
{"current_version": "1.0.0", "latest_version": "1.1.0", "newer": true,
 "release_url": "https://github.com/norisilva/kalmetra/releases/tag/v1.1.0", "notes": "...",
 "upgrade_command": "python -m pip install --upgrade \"kalmetra[dashboard,care]\""}
```

`latest_version`, `release_url` e `notes` vêm vazios enquanto nada foi publicado. `upgrade_command` vem vazio no `Kalmetra.exe` portátil, que se atualiza baixando o novo em `release_url`. Mais em [versões e atualização](updates.md).

## Configurações

### `GET /v1/settings`

As configurações do próprio Kalmetra, as das **Configurações** do painel. Elas valem na próxima vez que o Kalmetra abrir.

```json
{"telemetry_port": 20778, "forward_port": 20777, "configure_game": true}
```

| Campo | O que é |
|---|---|
| `telemetry_port` | a porta para onde o jogo manda; `20777` se não mudar |
| `forward_port` | a porta de outro programa deste computador que recebe cada pacote, ou `null` quando o Kalmetra lê sozinho |
| `configure_game` | se o Kalmetra liga a telemetria do jogo quando abre com o jogo fechado |

Elas ficam no `settings.json`, ao lado da pasta das gravações (`%LOCALAPPDATA%\Kalmetra\settings.json` no Windows): os mesmos três campos e mais `"version": 1`, a versão do formato do arquivo. Arquivo ausente ou estragado vale como o padrão; campos desconhecidos são ignorados.

### `GET /v1/settings/game`

O jogo que o Kalmetra grava, como a tela de configurações precisa: `id`, a porta de telemetria de costume do jogo `default_port` e `can_configure`, se o Kalmetra sabe configurar a telemetria do jogo sozinho.

```json
{"id": "f1_25", "default_port": 20777, "can_configure": true}
```

### `PUT /v1/settings`

Guarda os três campos do `GET /v1/settings`, todos juntos, e responde com o que guardou. Com a abertura da pasta das gravações, é a única mudança que a API faz. O pedido precisa levar o cabeçalho `X-Kalmetra-Request: change-settings`; sem ele, responde `403` e não guarda nada. Uma página da internet não consegue mandar esse cabeçalho para este endereço, então nenhum outro site muda as configurações do Kalmetra. As portas vão de 1 a 65535 e a `forward_port` não pode ser a `telemetry_port`; fora disso, responde `422`. Um corpo inválido responde `422` antes de o cabeçalho ser conferido; nos dois casos, nada é guardado.

## Pasta das gravações

### `GET /v1/recordings/folder`

Onde ficam as gravações e o histórico neste computador.

```json
{"path": "C:\\Users\\voce\\AppData\\Local\\Kalmetra\\recordings"}
```

### `POST /v1/recordings/folder/open`

Mostra essa pasta no gerenciador de arquivos do computador onde o Kalmetra roda, como faz o botão **Gravações** do painel, e responde com o mesmo `path`. Cria a pasta se ela ainda não existir e não muda mais nada. O pedido precisa levar o cabeçalho `X-Kalmetra-Request: open-folder`; sem ele, responde `403` e não abre nada. Uma página da internet não consegue mandar esse cabeçalho para este endereço. Quando a pasta não pode ser mostrada, responde `500` com `folder-not-opened`.

## Erros

Todo erro tem a mesma forma, com um `code` fixo para programas e uma `message` no idioma do `--lang`:

```json
{"error": {"code": "session-not-found", "message": "Essa sessão não está no histórico."}}
```

| Status | `code` |
|---|---|
| 403 | `invalid-host`, `invalid-origin`, `update-check-not-asked`, `settings-change-not-asked`, `folder-open-not-asked` |
| 404 | `session-not-found`, `language-not-found`, `not-found` |
| 405 | `method-not-allowed` |
| 422 | `invalid-request`; a mensagem diz quais parâmetros conferir. `settings-invalid-port`, `settings-same-port` para configurações recusadas |
| 500 | `internal-error`; os detalhes ficam na janela onde roda o `kalmetra api`. `folder-not-opened`: o gerenciador de arquivos não conseguiu mostrar a pasta |
| 503 | `update-source-unavailable`: a página de versões não respondeu |
| outro | `http-error` |

Quando você usa o endereço do painel (porta 8720 quando você abre o Kalmetra) em vez do da API, o pequeno programa dele pode responder antes da API. Os erros dele trazem só o `code`, sem `message`: `502 api-unavailable` (a API por trás não está rodando), `400 invalid-length`, `408 request-timeout`, `411 length-required`, `413 too-large` e `403 invalid-host-or-origin`.
