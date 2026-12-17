# Versões e atualização

[English](../en/updates.md) | **Português (Brasil)**

## Procurar uma versão nova

Clique em **Procurar versão nova**, no alto do painel, ou rode:

```
kalmetra update
```

O Kalmetra pergunta à [página de versões](https://github.com/norisilva/kalmetra/releases) no GitHub qual é a versão mais nova. Ele só faz isso quando você pede, nunca sozinho, e não manda nada além desse pedido: nem sessões, nem nomes, nem configurações. Como todo pedido na internet, o GitHub vê o seu endereço de rede, e o pedido diz qual versão do Kalmetra pergunta. Se houver versão nova, ele mostra o número, as novidades, o link da página dela e como atualizar. Ele nunca instala nada sozinho.

Para atualizar, feche todas as janelas do Kalmetra. Usando o `Kalmetra.exe` portátil, baixe o novo na página da versão e use no lugar do antigo: as gravações e o histórico ficam. Instalado pelo pip, rode:

```
python -m pip install --upgrade "kalmetra[dashboard,care]"
```

Tire dos colchetes o que você não usa: `dashboard` é o painel, `care` são os sons do Kalmetra Care. A versão 1.0.0 sempre trazia o painel; da 1.1.0 em diante, ele vem com `dashboard`. Também da 1.1.0 em diante, o `kalmetra api` sozinho responde só com dados: para ver as páginas, rode `kalmetra`, ou o `kalmetra-dashboard` ao lado dele.

Um histórico gravado por um Kalmetra mais antigo é atualizado na próxima vez que o Kalmetra abrir.

## Números de versão

O Kalmetra, o `kalmetra-dashboard`, o `kalmetra-sdk` para Python e o `kalmetra-sdk` para TypeScript saem juntos, com o mesmo número, no formato `maior.menor.correção`. A partir da versão 1.0.0:

- **correção** (1.0.**1**): só consertos.
- **menor** (1.**1**.0): algo acrescentado, como uma rota, um campo, um filtro, um comando, uma opção ou um jogo novo. O que funcionava continua funcionando.
- **maior** (**2**.0.0): algo que pode quebrar um programa ou script que usa o Kalmetra. As notas da versão dizem o quê.

O que a promessa cobre:

| Parte | Dentro de uma mesma versão maior |
|---|---|
| [API](api.md) | `/v1` só ganha rotas, campos e parâmetros opcionais. Um campo que pode vir vazio está dito na descrição e continua assim. Um teste impede a API de perder ou mudar o que o [`sdk/openapi.json`](../../sdk/openapi.json) descreve |
| [Avisos e sinais ao vivo](care.md#avisos-no-seu-programa) | O `kalmetra.care.alerts.v1` e o `kalmetra.care.signals.v1` só ganham campos e nomes. Um teste os compara com o [`sdk/openapi-care.json`](../../sdk/openapi-care.json) |
| [Kit](sdk.md) | As chamadas, os parâmetros e os campos das respostas continuam |
| [Banco](database.md) | O esquema só ganha tabelas e colunas; a versão em `PRAGMA user_version` diz qual |
| [Arquivos de gravação](recording-format.md) | O Kalmetra continua lendo todo `.f1pcap` que gravou |
| Comandos | Os comandos e as opções continuam. Na 1.1.0 houve uma exceção: o painel virou um programa próprio, então o `kalmetra api` sozinho e o `pip install kalmetra` simples não trazem mais as páginas |

Antes da 1.0.0, as versões são prévias e podem mudar qualquer um desses pontos.
