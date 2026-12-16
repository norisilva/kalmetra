# Kalmetra Care: avisos para quem dirige

[English](../en/care.md) | **Português (Brasil)**

O Kalmetra Care transforma o que o jogo já mostra ao piloto em avisos que você ouve e lê: um bipe para uma bandeira, o safety car, o limitador do box, as luzes da largada. Ajuda quem perde os sinais pequenos da tela, e vem ligado de fábrica. Ele só lê a telemetria que o jogo publica. Nunca age no jogo, e é informação, não um sistema de segurança.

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

## Privacidade

O Care não guarda dado de saúde, diagnóstico nem deficiência. Só as suas escolhas ficam guardadas, em `care.db`. Nada sai do seu computador: o som nunca passa pela rede.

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
| `GET /v1/care/alerts` | Os avisos que valem agora: `state` (`playing`, `waiting`, `off` ou `absent`) e `alerts` |
| `GET /v1/care/alerts/stream` | O mesmo como eventos do servidor: o quadro inteiro a cada mudança, e um sinal de vida a cada 15 segundos |

`absent` quer dizer que nenhuma gravação com avisos está aberta, ou que o Care estava desligado quando ela abriu. Cada aviso tem `id`, `alert` (o nome), `priority` (1 é o mais urgente), `side` (`both`, `left` ou `right`), `at` (segundos desde 1970) e `params` (`count` para uma luz da largada ou um aviso). O texto de um aviso vem dos arquivos de idioma: `care.alert.<nome>`. Um contrato formal e versionado para outros programas vem depois.
