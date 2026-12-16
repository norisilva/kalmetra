<p align="center"><img src="brand/kalmetra-mark.svg" width="96" alt=""></p>

<h1 align="center">Kalmetra</h1>

<p align="center"><strong>Telemetria limpa, para qualquer programa e qualquer fonte.</strong></p>

<p align="center"><a href="README.md">English</a> | <strong>Português (Brasil)</strong></p>

O Kalmetra é uma camada aberta de engenharia de telemetria, de Nori Silva. Ele recebe a telemetria crua e com ruído que cada fonte publica, guarda tudo em formatos abertos e documentados e entrega um modelo limpo para qualquer programa, ao lado das ferramentas que você já usa. Ele quase não pesa no que grava, e nada sai do seu computador.

Ele começa pela corrida virtual: hoje suporta o **F1 25** com o formato de telemetria 2026. Outros jogos estão a caminho e, depois, telemetria de software em geral.

O nome vem do filtro de Kalman, que transforma medidas com ruído numa estimativa limpa. O Kalmetra segue a mesma ideia: entra o formato de cada fonte, sai um modelo limpo e igual para todos.

## Começar

1. Baixe o [`Kalmetra.exe`](https://github.com/norisilva/kalmetra/releases/latest/download/Kalmetra.exe) e abra. É um arquivo portátil só, sem nada para instalar e sem precisar de administrador. Enquanto ele não tiver assinatura digital, o Windows pode avisar de editor desconhecido: escolha **Mais informações** e **Executar assim mesmo**.
2. No jogo, ligue a telemetria UDP, formato 2026, IP `127.0.0.1`, porta 20777, ou marque **Configurar o F1 25 para mim** nas configurações do painel.
3. Corra. Cada sessão é salva sozinha, e o painel do histórico abre no navegador. Feche a janela para parar.

O [manual](docs/pt-BR/manual.md) cobre o resto: usar o Kalmetra junto com outro programa de telemetria, jogo num console ou em outro PC, levar seus dados para outro lugar e o que fazer quando algo dá errado.

**Windows, Linux e macOS.** O Kalmetra roda em qualquer um deles com Python 3.12 ou mais novo: `pip install "kalmetra[dashboard]"` e depois `kalmetra`. O `pip install kalmetra` simples deixa o painel de fora: você ainda tem o gravador e a API. O `Kalmetra.exe`, pronto para usar, por enquanto é só para Windows, porque a única fonte que ele lê hoje, o F1 25, roda no Windows. A versão pronta para outro sistema chega junto com a primeira fonte que rode nele.

## O que você ganha

- **Cada sessão, salva.** Cada sessão vai para um arquivo `.f1pcap` próprio enquanto você corre, fechado no resultado final, quando começa outra sessão ou depois de dois minutos sem dados. Ela é classificada enquanto grava: tipo, pista, carro e online ou offline, decididos pela maioria dos pacotes da sessão. Se o gravador parar de repente, a próxima abertura recupera o que já tinha sido gravado.
- **Um painel do histórico** em `http://127.0.0.1:8720`: todas as sessões com o seu resultado, o resultado de cada corrida, tempos de volta e de setor, e gráficos de tempo de volta e de velocidade máxima contra qualquer outro carro.
- **Trabalha junto.** Já usa outro programa de telemetria? O Kalmetra recebe os pacotes do jogo e repassa cada um para a porta desse programa. Nada muda do lado dele.
- **Leve na corrida.** 1,6% de um núcleo do processador sem perder nenhum pacote, medido num contra o relógio de 6 minutos tocado na velocidade do jogo. O que é pesado roda depois, em prioridade baixa.
- **Avisos enquanto você dirige.** O Kalmetra Care transforma o que o jogo já mostra em bipes no seu fone e numa página de **Avisos** para uma segunda tela: luzes da largada, bandeiras, safety car, limitador do box, punições. Vem ligado, pesa pouco na corrida e só lê o que o jogo publica. Veja o [Kalmetra Care](docs/pt-BR/care.md).
- **Seus dados, abertos.** Gravações num [formato documentado](docs/pt-BR/recording-format.md), o histórico num [banco SQLite](docs/pt-BR/database.md) com esquema versionado, uma [API HTTP](docs/pt-BR/api.md) local e [kits para Python e TypeScript](docs/pt-BR/sdk.md). As voltas e os setores de cada sessão saem em CSV pelo painel, e o botão **Gravações** abre a pasta com os seus arquivos.

## Para quem programa

Leia sessões, voltas e setores do Kalmetra em vez de estudar os pacotes de cada jogo. O próximo jogo que o Kalmetra suportar chega na sua ferramenta pela mesma API.

```python
from kalmetra_sdk import KalmetraClient

kalmetra = KalmetraClient()
for race in kalmetra.all_sessions(category="race"):
    print(race.game, race.track, race.started_at)
```

A API, os kits e os formatos de arquivo têm versão: a `v1` só ganha campos e rotas. Veja a [API](docs/pt-BR/api.md), o [kit](docs/pt-BR/sdk.md) e [versões e atualização](docs/pt-BR/updates.md).

## O que vem por aí

- **Mais acessibilidade.** Bipes no ouvido esquerdo ou direito para carro ao lado, perfis de acessibilidade e lembrete de pausa, e os avisos como um fluxo versionado para outros programas e para os kits, para qualquer ferramenta oferecer acessibilidade sem escrever esse código.
- **Outros jogos.** Outros simuladores, como iRacing e Assetto Corsa, cada um como um módulo separado atrás da mesma interface.
- **Outros idiomas**, por arquivos de idioma.

## Princípios

- **Aberto.** Licença MIT, formatos documentados, testes que você roda.
- **Leve.** A corrida vem primeiro: receber um pacote nunca espera disco, compressão nem banco.
- **Junto.** O Kalmetra trabalha ao lado de qualquer programa e nunca toma dele a porta do jogo.
- **Seu.** Tudo fica no seu computador. Só a procura de versão nova, quando você pede, chega ao GitHub, sem levar nenhuma sessão nem configuração. O painel e a API só respondem nesta máquina. Os outros pilotos humanos aparecem pelo índice do carro, não pelo nome.
- **Para todos.** Acessibilidade desde o começo: o Kalmetra Care avisa de bandeiras, safety car e mais, por som e na tela.

## Contribuir

O Kalmetra é código aberto e continua assim. Use, entenda como funciona, mude, construa em cima. Contribuições sérias são bem-vindas: veja o [CONTRIBUTING.pt-BR.md](CONTRIBUTING.pt-BR.md).

## Licença

MIT. Veja [LICENSE](LICENSE) e [NOTICE](NOTICE).

F1 é marca registrada da Formula One Licensing B.V. iRacing e Assetto Corsa são marcas dos seus donos. O Kalmetra é um projeto independente, sem ligação com eles e sem aval deles.
