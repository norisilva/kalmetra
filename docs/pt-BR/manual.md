# Manual do Kalmetra

[English](../en/manual.md) | **Português (Brasil)**

Um guia curto para gravar suas sessões com o Kalmetra, usar junto com outros programas e levar seus dados para onde quiser.

## 1. Começar

1. Baixe o [`Kalmetra.exe`](https://github.com/norisilva/kalmetra/releases/latest/download/Kalmetra.exe). É um arquivo portátil só: ponha em qualquer pasta; não há nada para instalar e não precisa de administrador.
2. Abra. Enquanto o programa não tiver assinatura digital, o Windows pode avisar de editor desconhecido: escolha **Mais informações** e depois **Executar assim mesmo**.
3. Uma janela mostra o que o Kalmetra está fazendo, e o painel abre no navegador.
4. Configure o jogo (próxima seção) e corra. Cada sessão é salva sozinha quando termina.
5. Para parar, feche a janela. Uma sessão ainda aberta é salva antes.

Gravações, histórico e configurações ficam em `%LOCALAPPDATA%\Kalmetra`, não ao lado do programa; trocar ou apagar o `Kalmetra.exe` não apaga nada disso.

### Linux, macOS ou Windows com Python

Com Python 3.12 ou mais novo, instale o Kalmetra num ambiente só dele e abra:

```
python3 -m venv kalmetra-env
kalmetra-env/bin/python -m pip install "kalmetra[dashboard,care]"
kalmetra-env/bin/kalmetra
```

No Windows, use `python` no lugar de `python3` e `kalmetra-env\Scripts` no lugar de `kalmetra-env/bin`. No Linux, os sons também precisam do pacote PortAudio do sistema (`libportaudio2` no Debian e no Ubuntu). Daí em diante, tudo funciona como nos passos 3 a 5. Fora do Windows, gravações, histórico e configurações ficam em `~/.local/share/kalmetra`.

## 2. Configurar o jogo

O jogo precisa mandar a telemetria para o Kalmetra. Escolha um jeito.

**Deixe o Kalmetra fazer.** No painel, abra **Configurações** (a engrenagem no alto), marque **Configurar o F1 25 para mim** e salve. Daí em diante, cada vez que o Kalmetra abre com o jogo fechado, ele ajusta a telemetria do jogo. Da primeira vez, ele guarda uma cópia do arquivo de configurações do jogo, com o final `.kalmetra-backup`. Ele também desliga a transmissão para a rede e manda só para este computador, então um celular ou outro aparelho que lia a telemetria pela rede deixa de receber. Se o jogo estiver aberto, o Kalmetra só avisa para fechar o jogo e abrir o Kalmetra de novo.

**Faça no jogo.** No F1 25, abra **Configurações**, **Configurações de telemetria**, e ajuste (entre parênteses, o nome no jogo em inglês):

| Opção | Valor |
|---|---|
| Telemetria UDP (UDP Telemetry) | Ligada |
| Modo de transmissão UDP (UDP Broadcast Mode) | Desligado |
| Endereço IP UDP (UDP IP Address) | `127.0.0.1` |
| Porta UDP (UDP Port) | `20777`, ou a porta que aparece nas configurações do Kalmetra |
| Taxa de envio UDP (UDP Send Rate) | 60 |
| Formato UDP (UDP Format) | 2026 |

## 3. Usar junto com outro programa de telemetria

O Kalmetra não toma a porta do jogo dos programas que você já usa. Ele fica na frente deles e repassa cada pacote, assim que chega.

1. No painel, abra **Configurações** e escolha **Junto com outro programa**.
2. O Kalmetra sugere a porta `20778` para ele e deixa o outro programa na `20777`, a que ele já usa. Mude se as suas forem outras e salve.
3. Aponte o jogo para a porta do Kalmetra (ou deixe o Kalmetra fazer isso, como acima).
4. Feche o Kalmetra e abra de novo. A janela diz que está repassando os pacotes.

O outro programa não muda nada. Mas, com o Kalmetra fechado, ele não recebe nada: abra o Kalmetra, ou aponte o jogo de volta para o outro programa. O Kalmetra não tem como saber se o outro programa está aberto: se ele não receber nada, confira se está aberto e escutando nessa porta. Se o computador não conseguiu mandar algum pacote adiante, o Kalmetra diz quantos ao parar.

## 4. O painel

O painel fica em `http://127.0.0.1:8720`. Ele mostra:

- todas as sessões, das mais novas para as mais antigas, com o seu resultado, filtradas por tipo de sessão e por online ou offline;
- o resultado de cada sessão, tempos de volta e de setor, e gráficos de tempo de volta e de velocidade máxima, comparando o seu carro com qualquer outro;
- em cada sessão, **Exportar voltas (CSV)**, que salva cada volta e setor de cada carro num arquivo que planilhas e outros programas abrem;
- **Gravações**, que abre a pasta com as suas gravações no Explorador de Arquivos;
- **Avisos**, uma página para uma segunda tela com os avisos que valem agora (veja o [Kalmetra Care](care.md)), e **Preferências dos avisos**;
- botões para trocar o idioma, alternar entre claro e escuro, abrir as configurações e procurar versão nova.

Os outros pilotos humanos aparecem pelo índice do carro, não pelo nome. O seu nome e, offline, os dos pilotos da IA aparecem.

## 5. Levar seus dados para outro lugar

A telemetria é sua, em formatos abertos e documentados. Use o que servir:

| O quê | Onde | Para |
|---|---|---|
| A gravação completa de cada sessão | Arquivos `.f1pcap` em `%LOCALAPPDATA%\Kalmetra\recordings` ([formato](recording-format.md)) | Programas que tocam ou analisam os pacotes brutos |
| O histórico: sessões, carros, voltas, setores, velocidade máxima | `kalmetra.db`, um arquivo SQLite na mesma pasta ([esquema](database.md)) | Planilhas, notebooks, qualquer ferramenta de SQLite |
| O mesmo histórico por HTTP | `http://127.0.0.1:8720/v1` ([API](api.md)) | Seus programas, em qualquer linguagem |
| Clientes prontos | `kalmetra-sdk` para Python e TypeScript ([kit](sdk.md)) | Seus programas, sem ler formato nenhum |
| As voltas e os setores de uma sessão | **Exportar voltas (CSV)** na página da sessão: uma linha por volta, tempos em milissegundos, separados por vírgula | Planilhas e ferramentas de análise. No Excel em português, abra por **Dados**, **De Texto/CSV** |
| Os pacotes ao vivo | **Junto com outro programa** nas Configurações | Qualquer programa que lê a telemetria do jogo |

O CSV tem uma linha por volta, com estas colunas: `session_id`, `game`, `track`, `session_type`, `car_index`, `driver` (vazio para os outros pilotos humanos), `team_id`, `is_player`, `lap`, `lap_time_ms`, `sector1_ms`, `sector2_ms`, `sector3_ms`, `valid` e `top_speed_kmh`. `track`, `session_type` e `team_id` são os códigos do [histórico](database.md), não nomes; os tempos estão em milissegundos.

O botão **Gravações** no alto do painel abre essa pasta. Para fazer cópia de segurança ou mudar de computador, copie a pasta `%LOCALAPPDATA%\Kalmetra`.

## 6. Jogo em outro aparelho

Quando o jogo roda num console ou em outro PC, o Kalmetra pode rodar em qualquer computador da sua rede: Windows, Linux ou macOS, até num servidor sem tela. Lá, ele precisa escutar a rede. Rode:

```
kalmetra record --bind 0.0.0.0
```

Com o arquivo do Windows, abra um terminal na pasta dele e escreva `.\Kalmetra.exe` no lugar de `kalmetra`.

No jogo, ponha no endereço IP UDP o endereço de rede do computador que roda o Kalmetra. O Windows pode perguntar se o Kalmetra pode usar a rede: permita nas redes privadas. No Linux e no macOS, se houver um firewall, libere a porta UDP `20777`.

Para ver o painel ao mesmo tempo, rode `kalmetra api` num segundo terminal e `kalmetra dashboard` num terceiro, e abra `http://127.0.0.1:8730` nesse computador. Se for um servidor sem tela, chegue nele a partir do seu computador por SSH e abra o mesmo endereço ali:

```
ssh -L 8730:127.0.0.1:8730 usuario@servidor
```

Com mais de um PC de jogo, rode um Kalmetra para cada um, com `--port` e `--data-dir` próprios.

## 7. Quando algo dá errado

| O que aparece | O que fazer |
|---|---|
| Nada é gravado | Confira o jogo como na seção 2: telemetria ligada, formato 2026, a mesma porta do Kalmetra. |
| "Não deu para escutar a porta" | Outro programa já usa essa porta. Feche-o, ou use **Junto com outro programa** (seção 3). |
| "As configurações do jogo não foram achadas" | Abra o jogo uma vez para ele criar as configurações, ou configure o jogo à mão. |
| "O jogo está aberto" | Feche o jogo e abra o Kalmetra de novo, antes do jogo. |
| O navegador não abriu | Vá você mesmo a `http://127.0.0.1:8720`. |
| O outro programa não recebe nada | Ele está fechado, ou escuta numa porta diferente da que está nas configurações do Kalmetra. |

Se uma gravação parou no meio, por exemplo por uma queda do programa ou falta de luz, a próxima abertura recupera o que já tinha sido gravado, em segundo plano.

## 8. Atualizar e remover

- **Atualizar:** no painel, **Procurar versão nova**. Ele só procura quando você pede e nunca instala nada. Para atualizar, feche o Kalmetra, baixe o novo `Kalmetra.exe` e use no lugar do antigo. Mais em [versões e atualização](updates.md).
- **Remover:** apague o `Kalmetra.exe`. Para apagar também seus dados, apague `%LOCALAPPDATA%\Kalmetra`. Se você deixou o Kalmetra configurar o jogo, as configurações originais do jogo estão no arquivo `.kalmetra-backup` ao lado delas.

## 9. Linha de comando

O `Kalmetra.exe` e, com Python, o `kalmetra` (`pip install "kalmetra[dashboard]"`; sem o `[dashboard]` não há painel, e o Kalmetra avisa) aceitam os mesmos comandos. Sem comando, eles gravam e abrem o painel, com as configurações do painel, e aceitam `--allow-origin` para [páginas suas](care.md#páginas-suas).

| Comando | O que faz |
|---|---|
| `record` | Só grava. Usa só as opções abaixo, não as configurações do painel |
| `api` | Só serve a API, com os dados e sem páginas (`--port`, `--data-dir`, `--game`, `--allow-origin`) |
| `dashboard` | Só serve as páginas do painel e repassa os pedidos delas para a API (`--port`, `--api-port`) |
| `index` | Põe no histórico as gravações que faltam |
| `recover` | Recupera gravações que pararam no meio |
| `replay` | Envia uma gravação de novo por UDP, para testar sem abrir o jogo programas que leem a telemetria |
| `update` | Procura versão nova |
| `care sound-test` | Toca os sons dos avisos no seu fone ([Kalmetra Care](care.md)) |

| Opção do `record` | Padrão |
|---|---|
| `--port` | `20777` |
| `--bind` | `127.0.0.1`; `0.0.0.0` quando o jogo roda em outro aparelho |
| `--forward-port` | nenhuma; repassa cada pacote para outro programa nesta porta deste computador |
| `--data-dir` | `%LOCALAPPDATA%\Kalmetra\recordings` no Windows, `~/.local/share/kalmetra/recordings` nos outros |
| `--game` | `f1_25` |
| `--no-care`, `--no-sound`, `--volume`, `--screen-port` | os avisos, só desta vez ([Kalmetra Care](care.md)) |
| `--lang` | o idioma do sistema; `en` ou `pt-BR`, também por `KALMETRA_LANG` |

| Opção do `replay` | Padrão |
|---|---|
| `--target` | `127.0.0.1:20777`; repita para enviar a vários programas |
| `--rate` | `1.0`, a da gravação; `2` é o dobro da velocidade, `max` não espera nada |
| `--loop` | desligada; recomeça ao chegar ao fim, até o Ctrl+C |
| `--seek` | `0`; o segundo da gravação em que começa |
| `--max-pause` | `2`; a maior espera entre pacotes, em segundos, para cortar pausas longas |

`kalmetra replay GRAVACAO.f1pcap` envia cada pacote exatamente como o jogo enviou. No fim, ou no Ctrl+C, mostra os pacotes enviados, os ciclos completos, o tempo que levou e o maior desvio em relação ao ritmo gravado. Bom saber:

- Feche o Kalmetra antes, ou envie para outra porta: ele também escuta na `20777` e gravaria o envio como uma sessão nova.
- Ele aceita gravações terminadas (`.f1pcap`), não uma ainda em andamento (`.part`).
- Com `--loop` e um `--seek` avançado numa gravação longa, cada volta começa com alguns segundos de silêncio, enquanto o arquivo é lido até aquele ponto.
- Com `--rate max`, um programa que lê devagar perde pacotes, como em qualquer envio por UDP.
- Enviados para outro computador, os pacotes podem levar os nomes de outros pilotos. O Kalmetra avisa ao começar.

`--help` depois de qualquer comando mostra tudo o que ele aceita.

## 10. Avisos enquanto você dirige

O Kalmetra Care apita para as luzes da largada, as bandeiras, o safety car, o limitador do box e mais, e mostra tudo na página **Avisos** do painel. Vem ligado de fábrica. Para desligar ou mudar o volume, abra **Preferências dos avisos** no painel. Tudo está no [Kalmetra Care](care.md).
