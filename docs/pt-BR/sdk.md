# Kit para outros programas

[English](../en/sdk.md) | **Português (Brasil)**

Dois kits pequenos leem o histórico e acompanham os avisos ao vivo do [Kalmetra Care](care.md) a partir de outro programa, pela `kalmetra api`: um para Python e um para TypeScript ou JavaScript. Os dois não têm dependências, oferecem as mesmas chamadas e respondem com os campos descritos na [API](api.md). Abra a `kalmetra api` antes; os kits falam com `http://127.0.0.1:8720`, a não ser que você indique outro endereço.

## Instalar

```
pip install kalmetra-sdk
```

```
npm install kalmetra-sdk
```

Python 3.11 ou mais novo. Node 18 ou mais novo. No navegador, numa página servida pelo Kalmetra; os avisos, os sinais e os textos também nas [páginas que você permitir](care.md#páginas-suas).

## Python

```python
from kalmetra_sdk import KalmetraClient

client = KalmetraClient()
for session in client.all_sessions(category="race", online=False):
    print(session.track, session.started_at, session.player and session.player.final_position)

latest = next(client.all_sessions(category="race"), None)
if latest and latest.player:
    laps = client.laps(latest.id, car=latest.player.car_index)
```

As respostas são dataclasses congeladas. As datas são `datetime` em UTC; um `datetime` sem fuso passado em `since` ou `until` é hora local, como em todo o Python.

## TypeScript

```ts
import { KalmetraClient } from 'kalmetra-sdk'

const client = new KalmetraClient()
for await (const session of client.allSessions({ category: 'race', online: false })) {
  console.log(session.track, session.started_at, session.player?.final_position)
}
```

As respostas são o JSON da API, com tipos. As datas são texto ISO 8601; `since` e `until` também aceitam um `Date`, que já carrega o fuso. Um texto sem fuso é UTC, como na API.

## Avisos

Os avisos do [Kalmetra Care](care.md#avisos-no-seu-programa), ao vivo, enquanto uma gravação está aberta:

```python
from kalmetra_sdk import KalmetraClient

client = KalmetraClient()
texts = client.messages("pt-BR")
for board in client.follow_alerts():
    print(board.state, [texts[alert.text_key].format(**alert.params) for alert in board.alerts])
```

```ts
import { KalmetraClient } from 'kalmetra-sdk'

for await (const board of new KalmetraClient().followAlerts()) {
  console.log(board.state, board.alerts.map((alert) => alert.alert))
}
```

Cada volta do laço é o quadro inteiro: o estado e todos os avisos à mostra agora. O laço não tem fim. Quando a conexão cai, ele entrega um quadro com o estado `lost` e reconecta sozinho, a cada 2,5 segundos (`retry_after`, `retryAfterMs`). Um erro do lado da API (status 500 ou mais) também conta como conexão perdida; uma recusa lança `KalmetraApiError`, como o 404 de um Kalmetra que não tem avisos. Numa [página sua](care.md#páginas-suas) que não foi permitida, o navegador esconde a recusa e o estado fica em `lost`. Só o laço espera o Kalmetra abrir: o `messages` lança `KalmetraUnavailable` se ele ainda não estiver aberto.

Em Python o laço espera cada mudança, então, num programa que faça mais alguma coisa, dê a ele uma thread própria, com `daemon=True` para ela não segurar o programa aberto. Em TypeScript, saia do laço ou passe um `signal` para parar.

Para criar as suas próprias regras, acompanhe os [sinais](care.md#sinais-para-as-suas-próprias-regras), do mesmo jeito; em TypeScript a chamada é `followSignals()`:

```python
for told in client.follow_signals():
    print(told.signals.flag, told.signals.safety_car, [moment.moment for moment in told.moments])
```

Enquanto a conexão está perdida, todo sinal vem vazio.

## Chamadas

| Python | TypeScript | Rota |
|---|---|---|
| `info()` | `info()` | `GET /v1/info` |
| `sessions(...)` | `sessions({...})` | `GET /v1/sessions`, uma página, com todos os filtros da rota |
| `all_sessions(...)` | `allSessions({...})` | todas as sessões que combinam, pedindo uma página por vez |
| `session(id)` | `session(id)` | `GET /v1/sessions/{id}`, com os carros |
| `laps(id, car=None)` | `laps(id, car?)` | `GET /v1/sessions/{id}/laps` |
| `languages()` | `languages()` | `GET /v1/locales` |
| `messages(language)` | `messages(language)` | `GET /v1/locales/{language}` |
| `check_update()` | `checkUpdate()` | `GET /v1/update`, com o cabeçalho que ela pede |
| `settings()` | `settings()` | `GET /v1/settings` |
| `recorded_game()` | `recordedGame()` | `GET /v1/settings/game` |
| `recordings_folder()` | `recordingsFolder()` | `GET /v1/recordings/folder` |
| `open_recordings_folder()` | `openRecordingsFolder()` | `POST /v1/recordings/folder/open`, com o cabeçalho que ela pede |
| `change_settings(settings)` | `changeSettings(settings)` | `PUT /v1/settings`, com o cabeçalho que ela pede; a única chamada que muda alguma coisa |
| `alerts()` | `alerts()` | `GET /v1/care/alerts`, os avisos à mostra agora |
| `follow_alerts()` | `followAlerts()` | `GET /v1/care/alerts/stream`, cada mudança na hora |
| `alert_stats()` | `alertStats()` | `GET /v1/care/alerts/stats`, o que aconteceu com os sons |
| `signals()` | `signals()` | `GET /v1/care/signals`, o que o jogo mostra ao piloto agora |
| `follow_signals()` | `followSignals()` | `GET /v1/care/signals/stream`, cada mudança na hora |

O cliente recebe o endereço e um tempo limite: `KalmetraClient("http://127.0.0.1:9000", timeout=5)` em Python, `new KalmetraClient({ baseUrl: 'http://127.0.0.1:9000', timeoutMs: 5000 })` em TypeScript, que também aceita o seu próprio `fetch`.

`all_sessions` e `allSessions` trazem as mais novas primeiro. Uma sessão gravada enquanto eles percorrem a lista fica para a próxima vez, e nenhuma vem repetida.

O kit Python nunca manda os pedidos por um proxy, nem pelo que estiver configurado no ambiente, porque a API está neste computador. O `fetch` do Node só usa proxy se for mandado; no navegador, a página pede ao próprio endereço.

## Erros

Os dois kits lançam os mesmos três tipos:

| Erro | Quando |
|---|---|
| `KalmetraApiError` | A API respondeu com erro. `status` é o código HTTP, `code` o código estável da [API](api.md), `message` um texto para pessoas |
| `KalmetraUnavailable` | Nada respondeu no endereço, ou não a tempo: a `kalmetra api` não está rodando ali |
| `KalmetraError` | O pai dos dois |

## Outras linguagens

[`sdk/openapi.json`](../../sdk/openapi.json) é a descrição OpenAPI 3 da API do histórico, com `info.version` igual à versão da API, e o [`sdk/openapi-care.json`](../../sdk/openapi-care.json) é a dos avisos e dos sinais. A `kalmetra api` serve as duas juntas em `/openapi.json`. Testes mantêm esses arquivos iguais à API, e os campos, filtros e limites dos dois kits iguais a eles. Qualquer ferramenta de OpenAPI faz com eles um cliente em outra linguagem; para os avisos ao vivo, leia o fluxo como o [Kalmetra Care](care.md#avisos-no-seu-programa) mostra.
