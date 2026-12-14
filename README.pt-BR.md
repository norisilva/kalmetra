# Kalmetra

[English](README.md) | **Português (Brasil)**

Gravador de telemetria do **F1 25** com o pacote da temporada 2026, por Nori Silva.

O Kalmetra escuta a telemetria que o jogo manda pela rede, grava cada sessão em disco sem pesar na corrida, salva sozinho quando a sessão termina e organiza o seu histórico para consulta.

## Como usar

No Windows, baixe o [`Kalmetra.exe`](https://github.com/norisilva/kalmetra/releases/latest/download/Kalmetra.exe) e abra. Não há nada para instalar: é um arquivo só, portátil, com o Python dentro, que roda de qualquer pasta e sem administrador. Uma janela mostra o que o gravador está fazendo e o painel do histórico abre no navegador; feche a janela para parar, e a sessão aberta é salva. Enquanto o programa não tiver assinatura digital, o Windows pode avisar que o editor é desconhecido: escolha **Mais informações** e **Executar assim mesmo**. As gravações e o histórico ficam em `%LOCALAPPDATA%\Kalmetra`, então apagar ou trocar o `Kalmetra.exe` não mexe neles. As licenças de tudo o que vai dentro dele estão no `Kalmetra-notices.txt`, na mesma página de versões.

Com Python 3.12 ou mais novo, em qualquer sistema:

```
pip install .
kalmetra
```

`kalmetra` sozinho faz o mesmo que abrir o `Kalmetra.exe`: grava e abre o painel. `kalmetra record` só grava, só com as opções abaixo: ele não lê as configurações.

No jogo, ligue a telemetria UDP, formato 2026, porta 20777, ou deixe o Kalmetra fazer isso (abaixo). O Kalmetra grava cada sessão no seu próprio arquivo `.f1pcap` enquanto ela acontece e fecha o arquivo quando a sessão termina: no resultado final, quando começa outra sessão ou depois de dois minutos sem dados. Cada sessão é classificada enquanto é gravada: tipo, pista, carro (F1 26 ou genérico) e se é online ou offline, decididos pela maioria dos pacotes da sessão, nunca pelo primeiro. O nome do arquivo e a mensagem de salvamento dizem o que ela foi, como em `..._race_jeddah_....f1pcap`. Se o gravador parar de repente, ele recupera na próxima vez o que já tinha gravado, num processo separado e de baixa prioridade, que cede a vez ao jogo.

| Opção | Padrão |
|---|---|
| `--port` | `20777` |
| `--bind` | `127.0.0.1`; use `0.0.0.0` quando o jogo roda em outro aparelho, como um console |
| `--game` | `f1_25` |
| `--forward-port` | nenhuma; repassa cada pacote para outro programa nesta porta deste computador |
| `--data-dir` | `%LOCALAPPDATA%\Kalmetra\recordings` no Windows, `~/.local/share/kalmetra/recordings` nos outros |
| `--lang` | idioma do sistema; `en` ou `pt-BR`, também por `KALMETRA_LANG` |

Depois de cada sessão, um processo separado e de prioridade baixa põe a sessão no histórico: o `kalmetra.db`, um arquivo SQLite na pasta das gravações, com sessões, carros, voltas, tempos de setor e velocidade máxima por volta. Só ficam guardados o seu nome e, offline, os dos pilotos da IA; as outras pessoas aparecem pelo índice do carro. `kalmetra index` põe à mão as gravações que faltam.

`kalmetra api` abre o painel do histórico em `http://127.0.0.1:8720`: todas as sessões com o seu resultado, o resultado de cada corrida, tempos de volta e de setor, e gráficos de tempo de volta e de velocidade máxima, comparando o seu carro com qualquer outro. O mesmo endereço serve a API para outros programas deste computador. Roda em prioridade baixa e não carrega nada da internet. Programas em Python ou TypeScript leem o histórico pelo kit do Kalmetra.

`kalmetra update`, ou o botão **Procurar versão nova** do painel, pergunta à página de versões do GitHub se há versão nova, só quando você pede, e mostra como atualizar. Ele nunca instala nada sozinho.

O formato do arquivo está em [docs/pt-BR/recording-format.md](docs/pt-BR/recording-format.md), o banco do histórico em [docs/pt-BR/database.md](docs/pt-BR/database.md), a API em [docs/pt-BR/api.md](docs/pt-BR/api.md), o kit em [docs/pt-BR/sdk.md](docs/pt-BR/sdk.md), e versões e atualização em [docs/pt-BR/updates.md](docs/pt-BR/updates.md).

### Configurações

O botão de engrenagem no alto do painel abre as configurações do Kalmetra. Elas valem na próxima vez que o `Kalmetra.exe` ou o `kalmetra` abrir e ficam guardadas em `%LOCALAPPDATA%\Kalmetra\settings.json`.

- **Só o Kalmetra**: o jogo manda para a porta do Kalmetra, `20777` se você não mudar.
- **Junto com outro programa**: quando outro programa já lê a telemetria, ele fica na porta dele e não muda nada. O jogo manda para o Kalmetra, em outra porta, como `20778`, e o Kalmetra repassa cada pacote para a porta do outro programa assim que chega. Com o Kalmetra fechado, o outro programa não recebe nada: aponte o jogo de volta para ele ou abra o Kalmetra.
- **Configurar o F1 25 para mim**: cada vez que o Kalmetra abre com o jogo fechado, ele liga a telemetria do jogo neste computador, na porta do Kalmetra, formato 2026, 60 por segundo. Ele muda só a linha da telemetria de `Documentos\My Games\F1 25\hardwaresettings\hardware_settings_config.xml` e, da primeira vez, guarda o arquivo do jogo como estava em `hardware_settings_config.xml.kalmetra-backup`. Ele também desliga a transmissão para a rede e manda só para este computador, então um celular ou outro aparelho que lia a telemetria pela rede deixa de receber. Se o jogo estiver aberto, o Kalmetra só avisa. Vem desligado; desligado, o painel mostra o que ajustar à mão no jogo.

## O que vem por aí

- Espaço para outros jogos de corrida virtual.
- Telas e manual em inglês e português do Brasil, com outros idiomas por arquivos de idioma.

## Princípios

- **A corrida vem primeiro.** Receber o pacote nunca espera por disco, compressão ou banco.
- **Seus dados ficam com você.** Tudo fica no seu computador; só a procura de versão nova, quando você pede, chega ao GitHub, e ela não leva suas sessões nem suas configurações, só o que todo pedido mostra: o seu endereço de rede e a versão do Kalmetra. Painel e API só respondem nesta máquina. Outros pilotos humanos aparecem pelo número do carro, não pelo nome.

## Licença

MIT. Veja [LICENSE](LICENSE) e [NOTICE](NOTICE).
