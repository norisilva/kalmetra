# Contribuir com o Kalmetra

[English](CONTRIBUTING.md) | **Português (Brasil)**

O Kalmetra é aberto para qualquer pessoa usar, entender e estender. São bem-vindas contribuições que o mantenham leve, honesto e fácil de estender: um jogo novo, um jeito novo de guardar ou repassar os dados, um idioma novo, uma correção, uma medida.

## Três jeitos de participar

- **Integre.** Use o Kalmetra no seu programa, pela [API](docs/pt-BR/api.md), pelos [kits](docs/pt-BR/sdk.md) ou pelos arquivos, e conte como foi.
- **Contribua.** Se algo não está bom, melhore. O resto desta página mostra como.
- **Abra uma issue.** Não precisa de código. Diga de qual jogo ou de quais dados o seu programa precisa, ou o que atrapalhou.

Por que isso importa: [a história do Kalmetra](https://norisilva.github.io/kalmetra/pt-BR/story/).

## Antes de começar

- Para qualquer coisa maior que uma correção pequena, abra uma issue antes e diga o que quer mudar e por quê. Isso evita trabalho que talvez não encaixe.
- O Kalmetra roda no PC do jogador durante a corrida. Mudança que tira tempo da corrida não entra, por mais útil que seja.
- Os dados vêm da telemetria que cada jogo publica para outros programas, e saem para pessoas e programas.

## Preparar o ambiente

```
python -m venv .venv
.venv/Scripts/python -m pip install -e ./dashboard/server -e .[dev]     # .venv/bin/python no Linux e no macOS
.venv/Scripts/python -m pytest -q
```

O painel e o kit TypeScript precisam do Node 24:

```
cd dashboard && npm ci && npm test && npm run build
cd sdk/typescript && npm ci && npm test
```

O painel é um programa à parte do backend: as páginas são o app React em `dashboard/` e o servidor pequeno dele é `dashboard/server/` (`kalmetra-dashboard`, que serve as páginas e repassa os pedidos de dados para a API). O `npm run build` grava as páginas em `dashboard/server/kalmetra_dashboard/site/`, que não fica no repositório: rode uma vez depois de clonar para ver o painel, e de novo depois de mudá-lo. Os pacotes e o programa do Windows montam o painel sozinhos, então quem instala o Kalmetra não precisa de Node. Para eles o painel é opcional: `pip install "kalmetra[dashboard]"`; sem ele o `kalmetra` roda só o gravador e a API, e avisa.

## Como o código está organizado

O Kalmetra segue portas e adaptadores (arquitetura hexagonal). As dependências apontam para dentro:

| Pasta | Guarda | Pode importar |
|---|---|---|
| `kalmetra/domain` | O modelo: sessões, voltas, configurações | Nada do Kalmetra |
| `kalmetra/application` | Os casos de uso e as portas (interfaces) de que precisam | `domain` |
| `kalmetra/adapters` | Rede, arquivos, SQLite, API HTTP, linha de comando | `application`, `domain` |
| `kalmetra/games/<jogo>` | Tudo o que um jogo precisa: pacotes, classificação, configuração, textos | `application`, `domain` |
| `kalmetra/i18n`, `kalmetra/locales` | O tradutor e os arquivos de idioma | Nada do Kalmetra |
| `kalmetra/main.py` | O único lugar que conhece todas as peças e liga umas nas outras | Tudo |

A pergunta para toda mudança: o próximo jogo, ou a próxima saída, entra como peça nova sem editar o que já existe? Um jogo novo é uma pasta nova em `kalmetra/games/`, atrás da interface do módulo de jogo, registrada em `kalmetra/main.py`. Nada fora do `main.py` importa de `kalmetra/games/`.

O laço que recebe os pacotes só recebe, anota a hora e enfileira. Comprimir, gravar, classificar e indexar acontecem em outro lugar. Mudança nesse caminho vem com medida de antes e depois feita com `benchmarks/replay.py`: pacotes perdidos, memória e processador.

## Regras do código

- **Teste antes.** Escreva o teste que mostra a mudança, depois o código. Todo pull request mantém verdes o `pytest`, os testes do painel e os do kit.
- **Inglês** em nomes, comentários, mensagens de log, mensagens de commit e nomes de arquivo.
- **Nenhum texto para o usuário no código.** Todo texto que uma pessoa lê vem de um arquivo de idioma: `kalmetra/locales/<idioma>.json`, `kalmetra/games/<jogo>/locales/` para os textos de um jogo, ou `dashboard/src/locales/` para os do painel. Ponha cada chave nova em `en` e em `pt-BR`.
- **Nomes que dizem o que a coisa faz.** Comentário só quando o código não consegue dizer o porquê, em uma linha.
- **Nenhuma dependência nova** sem conversar numa issue antes.
- **Privacidade.** Outros pilotos humanos aparecem pelo índice do carro, nunca pelo nome. Nada é mandado para fora do computador. Nunca faça commit de gravação, banco ou dado pessoal.
- **A API e os formatos de arquivo cumprem o que prometem.** A `v1` só ganha campos e rotas; o `tests/sdk/test_api_description.py` e, para os avisos ao vivo, o `test_care_description.py` garantem isso. Quando a API mudar, atualize o `sdk/openapi.json` ou o `sdk/openapi-care.json` e os dois kits no mesmo pull request.

## Pull requests

- Um assunto por pull request, com a descrição do que mudou, por quê e como você conferiu.
- Mensagens de commit no imperativo, em inglês, dizendo o que a mudança faz.
- Ao contribuir, você concorda que a sua contribuição fica sob a licença MIT do projeto.
