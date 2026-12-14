# Kit para outros programas

[English](../en/sdk.md) | **Português (Brasil)**

Dois kits pequenos leem o histórico a partir de outro programa, pela `kalmetra api`: um para Python e um para TypeScript ou JavaScript. Os dois não têm dependências, oferecem as mesmas chamadas e respondem com os campos descritos na [API](api.md). Abra a `kalmetra api` antes; os kits falam com `http://127.0.0.1:8720`, a não ser que você indique outro endereço.

## Instalar

Os kits ainda não estão no PyPI nem no npm. Até lá, instale a partir deste repositório:

```
pip install "kalmetra-sdk @ git+https://github.com/norisilva/kalmetra#subdirectory=sdk/python"
```

```
git clone https://github.com/norisilva/kalmetra
cd kalmetra/sdk/typescript && npm install && npm run build
cd seu-projeto && npm install caminho/para/kalmetra/sdk/typescript
```

Python 3.11 ou mais novo. Node 18 ou mais novo, ou qualquer navegador atual.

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

[`sdk/openapi.json`](../../sdk/openapi.json) é a descrição OpenAPI 3 da API, a mesma que a `kalmetra api` serve em `/openapi.json`, com `info.version` igual à versão da API. Um teste mantém esse arquivo igual à API, e os campos, filtros e limites dos dois kits iguais a ele. Qualquer ferramenta de OpenAPI faz com ele um cliente em outra linguagem.
