# Kalmetra Care: avisos para quem dirige

[English](../en/care.md) | **Português (Brasil)**

O Kalmetra Care transforma o que o jogo já mostra ao piloto em avisos que você ouve e lê: um bipe para uma bandeira, o safety car, o limitador do box, as luzes da largada, um carro ao lado. Ajuda quem perde os sinais pequenos da tela, e vem ligado de fábrica.

## O que ele avisa

| Aviso | Quando | Som |
|---|---|---|
| Luz da largada, largada | Cada luz, depois a largada | Um grupo para cada |
| Carro ao lado | Quando um carro fica ao lado do seu, depois a cada 1,5 segundo enquanto ele continua (dá para mudar) | Um bipe curto e agudo no ouvido do lado dele; com carros dos dois lados, esquerda e depois direita |
| Bandeira vermelha, bandeira amarela, safety car, safety car virtual | Quando começa | Um grupo, "atenção" |
| Bandeira azul | Quando começa | O seu |
| Limitador do box esquecido | Um segundo depois de sair do box, depois a cada 2 segundos | O grupo do box |
| Acima do limite de velocidade do box | Quando começa, depois a cada segundo | O grupo do box |
| Ajuda de ultrapassagem disponível | Quando fica disponível | O seu |
| Punição a cumprir, aviso de limite de pista, volta invalidada | Quando acontece | O grupo das regras |
| Lembrete de pausa | Depois de uma hora de jogo, quando você não está dirigindo | Duas notas suaves |

Cada aviso também aparece na página **Avisos** do painel, em palavras e com um símbolo próprio, nunca só por cor. Nada nessa página se mexe nem pede clique, então ela pode ficar numa segunda tela. Quando nada chega do jogo, ela não diz "tudo certo": diz que o jogo não está sendo acompanhado.

O aviso de **carro ao lado** conta os carros emparelhados com o seu na pista, até 6 metros para o lado, do meio de um carro ao meio do outro. Carros no box e carros numa pista que passa por cima ou por baixo não contam. Nada toca com você no box, no contra o relógio ou na classificação de uma volta só, em que os outros carros são fantasmas. Na página **Avisos**, ele ocupa a metade da tela do lado dele, com uma seta e a palavra. Use fone, e confira com `kalmetra care sound-test` se ele está do lado certo.

O **lembrete de pausa** conta o tempo com o jogo aberto e rodando; dez minutos fora contam como pausa, e a conta recomeça; uma parada mais curta continua na conta. Ele nunca vem com você dirigindo: espera dez segundos na garagem, num menu, numa pausa ou com o carro parado depois da corrida, e sai da tela assim que você volta a dirigir. Nada sobre quanto tempo você joga fica guardado.

Rode `kalmetra care sound-test --all` para ouvir cada som no fone, um de cada vez (`--volume N` muda o volume, de 0 a 100).

## Perfis

Um perfil é um jeito pronto de receber os avisos, para começar por ele. Escolha um em **Preferências dos avisos**, o alto-falante no alto do painel, e depois mude o que quiser: as suas mudanças ficam.

| Perfil | Som | Tela | Quais avisos | Carro ao lado |
|---|---|---|---|---|
| **Padrão**, o de fábrica | Ligado | Ligada | Todos, menos corte de curva e volta invalidada | Repete |
| **Mais som** | Ligado | Ligada | Todos | Repete |
| **Tudo na tela** | Desligado | Ligada, com letra maior | Todos | Na tela |
| **Só o essencial** | Ligado | Ligada | Largada, carro ao lado, bandeira vermelha, safety car, velocidade no box | Um bipe só |

O lembrete de pausa vem em todos. Escolher um perfil não muda o volume, nem se ou de quanto em quanto tempo o lembrete de pausa vem.

## Desligar e volume

- No painel, **Preferências dos avisos**: avisos ligados ou não, som ligado ou não, volume, quais avisos chegam, de quanto em quanto tempo toca um carro que continua ao lado (de 1 a 5 segundos, ou só uma vez), depois de quanto tempo vem o lembrete de pausa (de 30 minutos a 3 horas), letras maiores na página **Avisos** e se o leitor de tela lê ali cada aviso novo. Para desligar o lembrete de pausa, tire-o da lista de avisos. Uma gravação aberta segue a mudança em até um segundo. Se os avisos estavam desligados quando o Kalmetra abriu, abra o Kalmetra de novo.
- Só por uma vez, o `record` aceita `--no-care` (sem avisos), `--no-sound` (avisos só na página) e `--volume N`.
- A gravação manda os avisos para a API do Kalmetra, que a página **Avisos** acompanha. Aberto do jeito de sempre, o Kalmetra faz isso sozinho. Se você roda `kalmetra record` e `kalmetra api` separados e dá outra porta à API, diga à gravação com `--screen-port` (a porta da API, padrão `8720`).

## Som

O som toca na saída padrão do Windows e acompanha quando você liga ou desliga um fone. Precisa da biblioteca `sounddevice`: o `Kalmetra.exe` já a traz; com Python, instale `pip install "kalmetra[care]"`. Sem ela o Kalmetra grava como sempre e diz uma vez como ter o som.

## O arquivo `care.db`

Ao lado do `settings.json` (`%LOCALAPPDATA%\Kalmetra\care.db`). É um arquivo SQLite, com a versão 1 do esquema em `PRAGMA user_version`, aberto só na hora de ler ou salvar. Outro programa pode lê-lo direto; para mudar, use a API abaixo.

| Tabela | Colunas | Significado |
|---|---|---|
| `preference` | `name`, `value` | `enabled`, `sound`, `large_text` (letras maiores) e `read_out` (leitor de tela) como `0` ou `1`; `volume` de `0` a `100`; `car_alongside_repeat`, em segundos, de `1` a `5`, ou `0` para só uma vez; `break_every`, em minutos, de `30` a `180` |
| `muted_alert` | `alert` | Uma linha para cada aviso que não chega, com o nome dele, como `blue_flag` |

Um Kalmetra mais novo só acrescenta ao esquema, e uma preferência que não está lá vale o que vale no perfil **Padrão**. Um arquivo escrito por versão mais nova é deixado como está, e as preferências aparecem como indisponíveis. Um arquivo danificado é posto de lado como `care.db.damaged` na próxima vez que as preferências forem salvas.

## A API

Sob `/v1/care`, com as mesmas proteções do resto da [API](api.md).

| Rota | O que faz |
|---|---|
| `GET /v1/care/preferences` | As preferências, com os nomes do `care.db` e os avisos que não chegam em `muted` |
| `PUT /v1/care/preferences` | Troca todas as preferências. Pede o cabeçalho `X-Kalmetra-Request: change-care-preferences`, senão responde `403 care-change-not-asked`. Um valor fora do limite responde `422`: `care-invalid-volume`, `care-invalid-repeat`, `care-invalid-break-interval` ou `care-unknown-alert` |
| `GET /v1/care/preferences/alerts` | Os nomes dos avisos que podem ser calados, o mais urgente primeiro |
| `GET /v1/care/preferences/profiles` | Os perfis, com o que cada um define. Os textos deles são `care.profile.{name}` e `care.profile.{name}.about` em `GET /v1/locales/{language}` |
| `GET /v1/care/alerts` | Os avisos à mostra agora: `state` (`playing`, `waiting`, `off` ou `absent`) e `alerts` |
| `GET /v1/care/alerts/stream` | O mesmo como eventos do servidor: o quadro inteiro a cada mudança, e um sinal de vida a cada 15 segundos |
| `GET /v1/care/alerts/stats` | `state`, como nos avisos, e `sound`: o que aconteceu com o som de cada aviso desde que a gravação abriu: `played` (tocou), `expired` (tarde demais para servir), `queue_full` (fila cheia), `muted` (som desligado) e `no_output` (sem saída de som). Vazio quando nenhuma gravação com som está aberta |
| `GET /v1/care/signals`, `GET /v1/care/signals/stream` | O que o jogo mostra ao piloto, para programas com regras próprias |

## Avisos no seu programa

Uma sobreposição, um colete que vibra, uma ferramenta de transmissão ou um leitor de tela pode acompanhar os avisos, prontos para mostrar ou tocar, sem conhecer a telemetria do jogo. Os kits fazem isso em poucas linhas: veja [Kit](sdk.md#avisos). Em qualquer outra linguagem, leia `GET /v1/care/alerts/stream`, que é HTTP comum com um quadro em JSON em cada linha `data:`:

```json
{"schema": "kalmetra.care.alerts.v1", "state": "playing", "alerts": [
  {"id": 1797181509251, "alert": "blue_flag", "priority": 2, "side": "both", "at": 1797181509.25,
   "params": {}, "text_key": "care.alert.blue_flag"}]}
```

O fluxo entrega o quadro quando você conecta e o quadro inteiro de novo a cada mudança, então guarde só o último. A lista diz o que mostrar ao piloto agora, o que não é o mesmo que o estado da pista:

- `start_light`, `lights_out`, `red_flag`, `penalty_pending`, `track_limit_warning` e `lap_invalidated` contam um momento e ficam até 5 segundos; o `break_reminder`, até um minuto. Os outros ficam enquanto dura o que eles contam.
- Uma pausa esvazia a lista, menos o `break_reminder`, e o que já estava acontecendo quando o jogo volta não é avisado de novo.
- Os avisos que o piloto desligou não vêm.

Então nunca leia uma lista vazia como pista livre: mostre os avisos que vierem, e nada no lugar deles. Para saber que bandeira e que safety car o piloto vê agora, leia os [sinais](#sinais-para-as-suas-próprias-regras).

| Campo | O que é |
|---|---|
| `schema` | O contrato: `kalmetra.care.alerts.v1` |
| `state` | `playing`: o jogo está mandando dados. `waiting`: a gravação está aberta e nada vem do jogo, como numa pausa. `off`: os avisos estão desligados. `absent`: nenhuma gravação com avisos está aberta, ou o Care estava desligado quando ela abriu |
| `alerts` | Os avisos à mostra agora, o mais urgente primeiro |
| `id` | Muda cada vez que um aviso toca de novo, para você separar uma repetição de um aviso que continua |
| `alert` | O nome do aviso, da tabela abaixo |
| `priority` | 1 é o mais urgente |
| `side` | `both` (os dois lados), `left` (esquerdo) ou `right` (direito): o ouvido em que toca. No `car_alongside`, os lados que têm carro |
| `at` | Quando o aviso surgiu, em segundos desde 1970 |
| `params` | `count`: o número da luz da largada ou da advertência |
| `text_key` | A chave do texto em `GET /v1/locales/{language}`, com `{count}` no lugar do número |

| `alert` | O que é |
|---|---|
| `start_light`, `lights_out` | A largada |
| `car_alongside` | Um carro ao lado do carro do piloto, no lado dado em `side` |
| `red_flag`, `yellow_flag`, `blue_flag` | As bandeiras |
| `safety_car`, `virtual_safety_car` | O safety car |
| `pit_speeding`, `pit_limiter_on` | Acima do limite de velocidade do box; limitador do box esquecido ligado |
| `overtake_aid` | Ajuda de ultrapassagem disponível |
| `penalty_pending`, `track_limit_warning`, `lap_invalidated` | Punição a cumprir, advertência de limite de pista, volta anulada |
| `break_reminder` | Hora de uma pausa. Só vem com o piloto sem dirigir |

Quando a conexão cai, ou nem o sinal de vida chega, avise o piloto: uma tela vazia pareceria pista livre. Os dois kits entregam o estado `lost` nessa hora.

**Com o que você pode contar.** Dentro da `v1`, para os avisos e para os sinais abaixo, campos e nomes só são acrescentados, nunca renomeados nem tirados, então ignore os que você não conhece. Uma mudança que quebre isso vira `v2`, e a `v1` continua por pelo menos mais uma versão do Kalmetra. O [`sdk/openapi-care.json`](../../sdk/openapi-care.json) descreve o contrato, e um teste mantém a API igual a ele.

## Sinais, para as suas próprias regras

Os sinais são o que o jogo mostra ao piloto, antes de o Care decidir o que avisar, em palavras iguais para todo jogo. O `GET /v1/care/signals/stream` funciona como o fluxo dos avisos: tudo o que se sabe, quando você conecta e de novo a cada mudança.

```json
{"schema": "kalmetra.care.signals.v1", "state": "playing",
 "signals": {"flag": "yellow", "safety_car": "none", "in_pit_lane": false, "pit_limiter": false,
             "pit_speed_margin_kmh": null, "pending_penalties": 0, "track_limit_warnings": 1,
             "lap_invalid": false, "overtake_aid": "none", "car_alongside": "left", "driving": true},
 "moments": [{"id": 1797181509251, "moment": "start_light", "at": 1797181509.25, "params": {"count": 3}}]}
```

| Sinal | Valores |
|---|---|
| `flag` | A bandeira mostrada a este piloto, não o estado da pista toda: `none` (nenhuma), `green` (verde), `blue` (azul) ou `yellow` (amarela). A bandeira vermelha vem só em `moments` |
| `safety_car` | `none`, `full` (na pista), `virtual` ou `formation` (volta de apresentação) |
| `in_pit_lane`, `pit_limiter`, `lap_invalid` | `true` ou `false`: no box, limitador ligado, volta anulada |
| `pit_speed_margin_kmh` | Quanto o carro está acima do limite do box, abaixo de zero quando está dentro dele; `null` fora do box. Vem até umas 20 vezes por segundo |
| `pending_penalties` | Punições ainda a cumprir no box |
| `track_limit_warnings` | Advertências de limite de pista até agora |
| `overtake_aid` | `none`, `wing` (a asa traseira móvel) ou `energy` (potência elétrica extra) |
| `car_alongside` | Que lados do carro têm outro ao lado: `none` (nenhum), `left` (esquerdo), `right` (direito) ou `both` (os dois) |
| `driving` | `true` na pista e no box; `false` na garagem e quando o carro para depois da corrida |

Um sinal é `null` enquanto não se sabe: numa pausa, com os avisos desligados ou antes de o jogo dizer. `moments` traz o que aconteceu nos últimos 5 segundos: `start_light` (com `count`), `lights_out` e `red_flag`. O jogo diz quando a bandeira vermelha sai, não quando ela acaba, então deixe-a na sua tela pelo tempo que o seu programa precisar. O `state` é o mesmo dos avisos.

Para usar os seus avisos no lugar dos bipes, o piloto desliga o som e deixa os avisos ligados: com os avisos desligados, os sinais também param.

## Páginas suas

Uma página que não seja o painel, como uma sobreposição de transmissão, lê os avisos, os sinais e os textos (`/v1/locales`) depois que você permite o endereço dela:

```
kalmetra --allow-origin http://localhost:3000
```

Escreva como o navegador escreve, com `http://` ou `https://` e a porta, se o endereço mostrar uma, e repita a opção para cada endereço. Para uma página que não foi permitida, o navegador só mostra uma conexão que falhou, então o kit dá o estado `lost`: se ele nunca sair disso, confira o endereço. O `kalmetra api` também aceita a opção. Uma página aberta de um arquivo não tem endereço para permitir: sirva a página, por exemplo com `python -m http.server 3000`.
