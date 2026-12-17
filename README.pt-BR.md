<p align="center"><img src="brand/kalmetra-mark.svg" width="96" alt=""></p>

<h1 align="center">Kalmetra</h1>

<p align="center"><strong>Telemetria de jogos para todo programa e todo jogador.</strong></p>

<p align="center"><a href="README.md">English</a> | <strong>Português (Brasil)</strong></p>

O Kalmetra é uma camada aberta para a telemetria de jogos, de Nori Silva. Ele grava o que o seu jogo publica, guarda tudo em formatos abertos e documentados e entrega limpo e organizado para qualquer programa: por uma API, por kits em Python e TypeScript e por arquivos que qualquer um lê. O **Kalmetra Care**, o módulo de acessibilidade, transforma os mesmos dados em avisos que você ouve e lê enquanto corre.

Hoje ele suporta o **F1 25** com o formato de telemetria 2026. Outros jogos de corrida estão a caminho. Ele quase não pesa na corrida e trabalha ao lado das ferramentas que você já usa.

O nome vem do filtro de Kalman, que transforma medidas com ruído numa estimativa limpa. O Kalmetra segue a mesma ideia: entra o formato de cada jogo, sai um modelo limpo e igual para todos.

## Começar

1. Baixe o [`Kalmetra.exe`](https://github.com/norisilva/kalmetra/releases/latest/download/Kalmetra.exe) e abra. É um arquivo portátil só, sem nada para instalar e sem precisar de administrador. Enquanto ele não tiver assinatura digital, o Windows pode avisar de editor desconhecido: escolha **Mais informações** e **Executar assim mesmo**.
2. No jogo, ligue a telemetria UDP, formato 2026, IP `127.0.0.1`, porta 20777, ou marque **Configurar o F1 25 para mim** nas configurações do painel.
3. Corra. Cada sessão é salva sozinha, e o painel do histórico abre no navegador. Feche a janela para parar.

O [manual](docs/pt-BR/manual.md) cobre o resto: usar o Kalmetra junto com outro programa de telemetria, jogo num console ou em outro PC, levar seus dados para outro lugar e o que fazer quando algo dá errado.

### Outras formas de baixar

O Kalmetra roda no Windows, no Linux e no macOS, no PC em que você joga ou em outro computador da sua rede.

| Para | Como |
|---|---|
| Qualquer sistema com Python 3.12 ou mais novo | `pip install "kalmetra[dashboard,care]"` e depois `kalmetra`. O `dashboard` (o painel) e o `care` (os sons do Kalmetra Care) são opcionais: o `pip install kalmetra` simples traz o gravador e a API |
| Um servidor de casa, uma lan house ou outro computador | Instale lá com `pip install kalmetra`, rode `kalmetra record --bind 0.0.0.0` e aponte o endereço UDP do jogo para esse computador ([como fazer](docs/pt-BR/manual.md#6-jogo-em-outro-aparelho)) |
| O seu programa | `pip install kalmetra-sdk` ou `npm install kalmetra-sdk` |
| O painel como um programa próprio | `pip install kalmetra-dashboard` e depois `kalmetra-dashboard`: ele serve as páginas em `http://127.0.0.1:8730` e lê os dados da API do Kalmetra |

## Integrar seu programa

Leia sessões, voltas e setores do Kalmetra em vez de estudar os pacotes de cada jogo. O próximo jogo que o Kalmetra suportar chega no seu programa pela mesma integração. Escolha por onde entrar:

| Entrada | O que entrega |
|---|---|
| [API HTTP](docs/pt-BR/api.md) | Sessões, carros, voltas e setores em JSON, com descrição OpenAPI |
| [Kits](docs/pt-BR/sdk.md) | `pip install kalmetra-sdk` ou `npm install kalmetra-sdk`: com tipos e sem dependências |
| Pacotes ao vivo | Cada pacote repassado, como o jogo mandou, para a porta do seu programa |
| [SQLite](docs/pt-BR/database.md) e [gravações](docs/pt-BR/recording-format.md) | O histórico e os arquivos brutos das sessões, lidos direto, em formatos documentados |
| CSV | As voltas e os setores de cada sessão, para planilhas |

```python
from kalmetra_sdk import KalmetraClient

kalmetra = KalmetraClient()
for race in kalmetra.all_sessions(category="race"):
    print(race.game, race.track, race.started_at)
```

A API, os kits e os formatos de arquivo têm versão: a `v1` só ganha campos e rotas. Veja a [API](docs/pt-BR/api.md), o [kit](docs/pt-BR/sdk.md) e [versões e atualização](docs/pt-BR/updates.md).

## Por que ele existe

Eu era mais um cara que jogava de vez em quando, corria por hobby e tinha necessidades que nenhum jogo nem programa de telemetria atendia. Testei todos os que encontrei, pagos e gratuitos, e comecei a escrever o meu. Aí olhei o cenário inteiro: overlays, treinamento, apoio a coaches e ligas, tudo boa ideia, e todos escrevendo de novo o mesmo adaptador para cada jogo.

Nós não precisamos disso. YAGNI. Lembrei do meu professor Franklin Nascimento, em 2008, contando a história do Hibernate: uma camada no meio, para cada sistema não ter mais que falar o dialeto de cada banco de dados. Troque "banco de dados" por "jogo", e esse é o Kalmetra.

Se você desenvolve software para jogos de corrida: **integre** o seu programa, **contribua** se algo não estiver bom ou apenas **[abra uma issue](https://github.com/norisilva/kalmetra/issues/new)** contando o que precisa. Leia [a história inteira](https://norisilva.github.io/kalmetra/pt-BR/story/).

Nori Silva

## O que você ganha

- **Cada sessão, salva.** Cada sessão vai para um arquivo `.f1pcap` próprio enquanto você corre, fechado no resultado final, quando começa outra sessão ou depois de dois minutos sem dados. Ela é classificada enquanto grava: tipo, pista, carro e online ou offline, decididos pela maioria dos pacotes da sessão. Se o gravador parar de repente, a próxima abertura recupera o que já tinha sido gravado.
- **Um painel do histórico** em `http://127.0.0.1:8720`: todas as sessões com o seu resultado, o resultado de cada corrida, tempos de volta e de setor, e gráficos de tempo de volta e de velocidade máxima contra qualquer outro carro.
- **Trabalha junto.** Já usa outro programa de telemetria? O Kalmetra recebe os pacotes do jogo e repassa cada um para a porta desse programa. Nada muda do lado dele.
- **Leve na corrida.** Cerca de 6% de um núcleo do processador com os avisos ligados, e uns 2% sem eles, sem perder nenhum pacote, medido num contra o relógio de 6 minutos tocado na velocidade do jogo. O que é pesado roda depois, em prioridade baixa.
- **Seus dados, abertos.** Gravações num [formato documentado](docs/pt-BR/recording-format.md), o histórico num [banco SQLite](docs/pt-BR/database.md) com esquema versionado, uma [API HTTP](docs/pt-BR/api.md) e [kits para Python e TypeScript](docs/pt-BR/sdk.md). As voltas e os setores de cada sessão saem em CSV pelo painel, e o botão **Gravações** abre a pasta com os seus arquivos.

## Kalmetra Care

O Kalmetra Care é o módulo de acessibilidade do Kalmetra. Os jogos de corrida mostram muito do que importa num sinal pequeno na tela. O Care pega essa mesma informação na telemetria que o jogo publica e a entrega ao piloto de outro jeito.

- **Som e palavras.** Bipes no fone e uma página de **Avisos** para uma segunda tela: carro ao lado (no ouvido do lado dele), luzes da largada, bandeiras, safety car, limitador do box, ajuda de ultrapassagem, punições e voltas invalidadas. Cada aviso tem seu símbolo, nunca só uma cor.
- **Do jeito de cada pessoa.** Perfis para começar, como tudo na tela ou só o essencial, e depois o som, o volume e cada aviso separado, pelo painel. Vem ligado.
- **Um lembrete de pausa.** Depois de uma hora de jogo, e só quando você não está dirigindo.
- **Para outros programas também.** Os mesmos avisos num fluxo ao vivo versionado, com uma chamada nos kits Python e TypeScript, para qualquer ferramenta oferecê-los.

Veja o [guia do Kalmetra Care](docs/pt-BR/care.md).

## O que vem por aí

- **Outros jogos.** Outros simuladores, como iRacing e Assetto Corsa, cada um como um módulo separado atrás da mesma interface.
- **Outros idiomas**, por arquivos de idioma.

## Princípios

- **Aberto.** Licença MIT, formatos documentados, testes que você roda.
- **Leve.** A corrida vem primeiro: receber um pacote nunca espera disco, compressão nem banco.
- **Junto.** O Kalmetra trabalha ao lado de qualquer programa e nunca toma dele a porta do jogo.
- **Seu.** As gravações e o histórico são arquivos seus, em formatos abertos, para usar como quiser.
- **Para todos.** Acessibilidade desde o começo: o Kalmetra Care avisa de bandeiras, safety car e mais, por som e na tela.

## Contribuir

O Kalmetra é código aberto e continua assim. Use, entenda como funciona, mude, construa em cima. Contribuições sérias são bem-vindas: veja o [CONTRIBUTING.pt-BR.md](CONTRIBUTING.pt-BR.md).

## Licença

MIT. Veja [LICENSE](LICENSE) e [NOTICE](NOTICE).

F1 é marca registrada da Formula One Licensing B.V. iRacing e Assetto Corsa são marcas dos seus donos. O Kalmetra é um projeto independente, sem ligação com eles e sem aval deles.
