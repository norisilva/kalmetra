# Banco do histórico

[English](../en/database.md) | **Português (Brasil)**

O Kalmetra guarda o histórico das suas sessões num arquivo SQLite, `kalmetra.db`, na pasta das gravações. Qualquer programa pode ler esse arquivo direto, sem o Kalmetra rodando. Esta página descreve a versão 2 do esquema.

## Como ele é preenchido

- Depois de salvar cada sessão, o gravador roda `kalmetra index` para o arquivo dela, num processo separado e de prioridade baixa. Uma sessão salva porque o Kalmetra estava fechando entra no histórico na próxima vez que o Kalmetra abrir.
- Quando o gravador começa, ele põe no histórico toda gravação que ainda falta. Se o gravador tinha parado de repente, as gravações recuperadas entram primeiro.
- `kalmetra index` põe à mão as gravações que faltam. Cada gravação é lida inteira, e as sessões dela substituem o que o histórico tinha dela, numa transação só.
- Uma gravação com mais de uma sessão do jogo dá uma linha por sessão.
- Uma sessão que volta depois de ser salva, por exemplo depois de dois minutos de silêncio, continua numa gravação nova, `..._part2.f1pcap`. Cada parte vira uma linha própria em `sessions`, com o mesmo `session_label` e o número dela em `part`. O histórico de voltas do jogo é acumulado: a última parte tem todas as voltas, e a classificação final também vem na última parte. Se o gravador reiniciar no meio de uma sessão, a contagem volta a 1 e a mesma parte pode aparecer mais de uma vez: ordene as linhas da sessão por `started_at`; a completa é a que tem `finished = 1` ou, sem ela, a de `ended_at` mais tarde.
- Apagar uma gravação não tira as linhas dela. Renomear ou mudar uma gravação de pasta põe as sessões dela de novo, com o caminho novo.

## Como ler

- Abra o arquivo só para leitura, por exemplo `file:kalmetra.db?mode=ro`. O banco roda em modo WAL: quem lê nunca espera o Kalmetra, e o Kalmetra nunca espera quem lê.
- A versão do esquema está em `PRAGMA user_version`. Um Kalmetra mais novo só acrescenta ao esquema: tabelas ou colunas novas. Confira a versão e ignore o que você não conhece.
- A versão 2 não muda tabela: esvazia `cars.best_lap_ms` onde era `0` e `cars.total_time_ms` dos carros que não terminaram, valores que a versão 1 guardava como o jogo mandava.
- As colunas `id` mudam toda vez que uma gravação é lida de novo. Para apontar uma sessão de fora, use `game`, `session_label` e `started_at`.
- Horários em UTC, no formato ISO 8601 com milissegundos, como `2026-12-13T17:05:09.250Z`. Durações em milissegundos, números inteiros. Marcas são `0` ou `1`.

## Privacidade

Só ficam guardados o seu nome e os nomes dos pilotos da IA. As outras pessoas aparecem só pelo índice do carro: o `driver_name` delas fica sempre vazio. Um carro que uma pessoa guiou em algum momento da sessão conta como carro de pessoa, mesmo que a IA tenha assumido depois. Em sessão online só o seu nome fica guardado, porque um carro da IA ali pode ter sido de uma pessoa antes de a gravação começar.

## Tabelas

### `recordings`

| Coluna | Significado |
|---|---|
| `id` | Identificador da linha |
| `path` | Arquivo da gravação, relativo à pasta das gravações, com `/` |
| `stamp` | Tamanho e hora de modificação do arquivo quando ele foi lido; se o arquivo mudar, ele é lido de novo |
| `indexed_at` | Quando a gravação foi lida |

### `sessions`

| Coluna | Significado |
|---|---|
| `id` | Identificador da linha |
| `recording_id` | A gravação de onde veio |
| `game` | Identificador do jogo, como `f1_25` |
| `session_label` | Rótulo da sessão dado pelo jogo. No F1 25, o `m_sessionUID` em 16 dígitos hexadecimais |
| `part` | Que parte da sessão a gravação tem, a partir de 1 |
| `started_at`, `ended_at` | Hora do primeiro e do último pacote da sessão |
| `packet_count` | Pacotes gravados da sessão |
| `finished` | `1` quando o jogo mandou a classificação final |
| `category` | `practice`, `qualifying`, `race`, `time_trial` ou `unknown`; vazio se a sessão não mandou pacote de sessão |
| `session_type`, `track` | Os códigos do jogo, os mesmos dos nomes de arquivo (veja o [formato da gravação](recording-format.md)) |
| `online` | `1` online, `0` offline |

### `session_extras`

O que só um jogo tem, em nome e valor. Os dois são texto.

| Nome (F1 25) | Valor |
|---|---|
| `car` | `f1-26`, `f1-generic` e os outros códigos de carro |
| `game_mode` | `grand-prix-23`, `time-trial`, `splitscreen`, `online-custom`, `online-weekly-event`, `story-mode-braking-point`, `my-team-career-25`, `driver-career-25`, `career-25-online`, `challenge-career-25`, `story-mode-apxgp`, `benchmark` |
| `ai_difficulty` | 0 a 110. Não aparece online nem no contra o relógio |
| `total_laps` | Voltas da sessão. Não aparece quando a sessão não tem número de voltas definido |
| `packet_format` | Formato da telemetria que o jogo mandou, `2026` |

Código que o jogo manda e o Kalmetra não conhece fica com o número, como em `game-mode-99`.

### `cars`

Uma linha por carro da sessão, identificada por `session_id` e `car_index`.

| Coluna | Significado |
|---|---|
| `car_index` | Índice do carro nos pacotes do jogo |
| `is_player`, `is_ai` | O seu carro; carro guiado pela IA a sessão inteira |
| `driver_name` | Preenchido só no seu carro e, offline, nos pilotos da IA |
| `team` | Número da equipe no jogo. No F1 25, a tabela "Team IDs" do documento de 2026 da EA |
| `final_position`, `grid_position`, `laps_completed` | Da classificação final; vazios sem ela |
| `best_lap_ms`, `total_time_ms`, `penalty_ms` | Da classificação final. `best_lap_ms` fica vazio sem volta completa. `total_time_ms` só fica para carro que terminou e não inclui as punições |
| `result` | `invalid`, `inactive`, `active`, `finished`, `did-not-finish`, `disqualified`, `not-classified`, `retired` |

### `laps`

Uma linha por volta completa, identificada por `session_id`, `car_index` e `lap_number`. Os tempos de volta e de setor vêm do histórico de voltas do próprio jogo.

| Coluna | Significado |
|---|---|
| `lap_time_ms` | Tempo da volta |
| `sector1_ms`, `sector2_ms`, `sector3_ms` | Tempos dos setores; um jogo com menos setores deixa os outros vazios |
| `valid` | `0` quando o jogo invalidou a volta |
| `top_speed_kmh` | Maior velocidade do carro na volta. Logo depois da linha, a amostra conta para a volta nova, mesmo enquanto o jogo ainda manda o número da volta anterior para os outros carros |
