# Kalmetra Care: avisos para quem dirige

[English](../en/care.md) | **Português (Brasil)**

O Kalmetra Care transforma o que o jogo já mostra ao piloto em avisos que você ouve e lê: um bipe para uma bandeira, o safety car, o limitador do box, as luzes da largada. Ajuda quem perde os sinais pequenos da tela, e vem ligado de fábrica.

## O que ele avisa

| Aviso | Quando | Som |
|---|---|---|
| Luz da largada, largada | Cada luz, depois a largada | Um grupo para cada |
| Bandeira vermelha, bandeira amarela, safety car, safety car virtual | Quando começa | Um grupo, "atenção" |
| Bandeira azul | Quando começa | O seu |
| Limitador do box esquecido | Um segundo depois de sair do box, depois a cada 2 segundos | O grupo do box |
| Acima do limite de velocidade do box | Quando começa, depois a cada segundo | O grupo do box |
| Ajuda de ultrapassagem disponível | Quando fica disponível | O seu |
| Punição a cumprir, aviso de limite de pista, volta invalidada | Quando acontece | O grupo das regras |

Cada aviso também aparece na página **Avisos** do painel, em palavras e com um símbolo próprio, nunca só por cor. Nada nessa página se mexe nem pede clique, então ela pode ficar numa segunda tela. Quando nada chega do jogo, ela não diz "tudo certo": diz que o jogo não está sendo acompanhado.

Rode `kalmetra care sound-test --all` para ouvir cada som no fone, um de cada vez (`--volume N` muda o volume, de 0 a 100).

## Desligar e volume

- No painel, **Preferências dos avisos** (o alto-falante no alto): avisos ligados ou não, som ligado ou não, volume e quais avisos tocam. Uma gravação aberta segue a mudança em até um segundo. Se os avisos estavam desligados quando o Kalmetra abriu, abra o Kalmetra de novo.
- Só por uma vez, o `record` aceita `--no-care` (sem avisos), `--no-sound` (avisos só na página) e `--volume N`.
- A gravação manda os avisos para a API do Kalmetra, que a página **Avisos** acompanha. Aberto do jeito de sempre, o Kalmetra faz isso sozinho. Se você roda `kalmetra record` e `kalmetra api` separados e dá outra porta à API, diga à gravação com `--screen-port` (a porta da API, padrão `8720`).

## Som

O som toca na saída padrão do Windows e acompanha quando você liga ou desliga um fone. Precisa da biblioteca `sounddevice`: o `Kalmetra.exe` já a traz; com Python, instale `pip install "kalmetra[care]"`. Sem ela o Kalmetra grava como sempre e diz uma vez como ter o som.

## O arquivo `care.db`

Ao lado do `settings.json` (`%LOCALAPPDATA%\Kalmetra\care.db`). É um arquivo SQLite, com a versão 1 do esquema em `PRAGMA user_version`, aberto só na hora de ler ou salvar. Outro programa pode lê-lo direto; para mudar, use a API abaixo.

| Tabela | Colunas | Significado |
|---|---|---|
| `preference` | `name`, `value` | `enabled` e `sound` como `0` ou `1`; `volume` de `0` a `100` |
| `muted_alert` | `alert` | Uma linha para cada aviso que não toca, com o nome dele, como `blue_flag` |

Um Kalmetra mais novo só acrescenta ao esquema. Um arquivo escrito por versão mais nova é deixado como está, e as preferências aparecem como indisponíveis. Um arquivo danificado é posto de lado como `care.db.damaged` na próxima vez que as preferências forem salvas.

## A API

Sob `/v1/care`, com as mesmas proteções do resto da [API](api.md).

| Rota | O que faz |
|---|---|
| `GET /v1/care/preferences` | As preferências: `enabled`, `sound`, `volume`, `muted` |
| `PUT /v1/care/preferences` | Troca as preferências. Pede o cabeçalho `X-Kalmetra-Request: change-care-preferences` |
| `GET /v1/care/preferences/alerts` | Os nomes dos avisos que podem ser calados, o mais urgente primeiro |
| `GET /v1/care/alerts` | Os avisos à mostra agora: `state` (`playing`, `waiting`, `off` ou `absent`) e `alerts` |
| `GET /v1/care/alerts/stream` | O mesmo como eventos do servidor: o quadro inteiro a cada mudança, e um sinal de vida a cada 15 segundos |

## Avisos no seu programa

Uma sobreposição, um colete que vibra, uma ferramenta de transmissão ou um leitor de tela pode acompanhar os avisos, prontos para mostrar ou tocar, sem conhecer a telemetria do jogo. Os kits fazem isso em poucas linhas: veja [Kit](sdk.md#avisos). Em qualquer outra linguagem, leia `GET /v1/care/alerts/stream`, que é HTTP comum com um quadro em JSON em cada linha `data:`:

```json
{"schema": "kalmetra.care.alerts.v1", "state": "playing", "alerts": [
  {"id": 1797181509251, "alert": "blue_flag", "priority": 2, "side": "both", "at": 1797181509.25,
   "params": {}, "text_key": "care.alert.blue_flag"}]}
```

O fluxo entrega o quadro quando você conecta e o quadro inteiro de novo a cada mudança, então guarde só o último. A lista diz o que mostrar ao piloto agora, o que não é o mesmo que o estado da pista:

- `start_light`, `lights_out`, `red_flag`, `penalty_pending`, `track_limit_warning` e `lap_invalidated` contam um momento e ficam até 5 segundos. Os outros ficam enquanto dura o que eles contam.
- Uma pausa esvazia a lista, e o que já estava acontecendo quando o jogo volta não é avisado de novo.
- Os avisos que o piloto desligou não vêm.

Então nunca leia uma lista vazia como pista livre: mostre os avisos que vierem, e nada no lugar deles.

| Campo | O que é |
|---|---|
| `schema` | O contrato: `kalmetra.care.alerts.v1` |
| `state` | `playing`: o jogo está mandando dados. `waiting`: a gravação está aberta e nada vem do jogo, como numa pausa. `off`: os avisos estão desligados. `absent`: nenhuma gravação com avisos está aberta, ou o Care estava desligado quando ela abriu |
| `alerts` | Os avisos à mostra agora, o mais urgente primeiro |
| `id` | Muda cada vez que um aviso toca de novo, para você separar uma repetição de um aviso que continua |
| `alert` | O nome do aviso, da tabela abaixo |
| `priority` | 1 é o mais urgente |
| `side` | `both` (os dois lados), `left` (esquerdo) ou `right` (direito) |
| `at` | Quando o aviso surgiu, em segundos desde 1970 |
| `params` | `count`: o número da luz da largada ou da advertência |
| `text_key` | A chave do texto em `GET /v1/locales/{language}`, com `{count}` no lugar do número |

| `alert` | O que é |
|---|---|
| `start_light`, `lights_out` | A largada |
| `red_flag`, `yellow_flag`, `blue_flag` | As bandeiras |
| `safety_car`, `virtual_safety_car` | O safety car |
| `pit_speeding`, `pit_limiter_on` | Acima do limite de velocidade do box; limitador do box esquecido ligado |
| `overtake_aid` | Ajuda de ultrapassagem disponível |
| `penalty_pending`, `track_limit_warning`, `lap_invalidated` | Punição a cumprir, advertência de limite de pista, volta anulada |

Quando a conexão cai, ou nem o sinal de vida chega, avise o piloto: uma tela vazia pareceria pista livre. Os dois kits entregam o estado `lost` nessa hora.

**Com o que você pode contar.** Dentro da `v1`, campos e nomes de aviso só são acrescentados, nunca renomeados nem tirados, então ignore os que você não conhece. Uma mudança que quebre isso vira `v2`, e a `v1` continua por pelo menos mais uma versão do Kalmetra. O [`sdk/openapi-care.json`](../../sdk/openapi-care.json) descreve o contrato, e um teste mantém a API igual a ele.
