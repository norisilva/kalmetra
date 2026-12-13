# Formato da gravação

[English](../en/recording-format.md) | **Português (Brasil)**

O Kalmetra salva cada sessão do jogo no seu próprio arquivo `.f1pcap`, formato versão 2. Esta página basta para ler uma gravação sem o Kalmetra.

## Nome dos arquivos

```
2026-12-13_14-05-09_f1_25_bc669339a25c924e.f1pcap
└─ início ──────────┘ └jogo┘ └─ sessão ─────┘
```

| Parte | Significado |
|---|---|
| início | Hora local do primeiro pacote, `AAAA-MM-DD_HH-MM-SS` |
| jogo | Identificador do jogo: `f1_25` |
| sessão | Rótulo da sessão dado pelo jogo. No F1 25, o `m_sessionUID` em 16 dígitos hexadecimais |
| `_part2`, `_part3`… | Pacotes de uma sessão que chegaram depois de a gravação dela já ter sido salva |
| `_interrupted` | Recuperada depois de o gravador parar de repente. Completa e legível; faltam os pacotes que o gravador ainda não tinha escrito ou que uma falta de energia estragou. Uma gravação sem nenhum pacote é apagada |
| `.f1pcap.part` | Gravação em andamento. Na próxima vez, o Kalmetra transforma as que sobraram em arquivos `_interrupted` |
| `.claim` | Marca um arquivo que um processo do Kalmetra está gravando ou recuperando, para nenhum outro mexer nele. Some quando esse processo termina; se sobrar algum, não atrapalha |

Se o gravador for reiniciado no meio de uma sessão, ele começa outro arquivo, com outro horário de início, para a mesma sessão.

## Estrutura

Todos os números são little-endian.

### Cabeçalho, 12 bytes, sem compressão

| Posição | Tamanho | Campo |
|---|---|---|
| 0 | 6 | Marca `F1UDP\0` |
| 6 | 1 | Opções. Bits 0-3: compressão, `2` = um único fluxo LZMA para o corpo inteiro. Bits 4-7: reservados |
| 7 | 1 | Versão. Bit 7: `1` = little-endian. Bits 4-6: versão principal, `2`. Bits 0-3: versão secundária, `0` |
| 8 | 4 | Número de pacotes, `uint32` |

### Corpo

Um fluxo XZ (LZMA2). Descomprimido, é uma sequência de quadros:

| Tamanho | Campo |
|---|---|
| 8 | Hora do recebimento, `float64`, segundos desde a época Unix |
| 4 | Tamanho do pacote, `uint32` |
| n | O pacote UDP exatamente como o jogo mandou |

## Lendo em Python

```python
import lzma, struct

with open("gravacao.f1pcap", "rb") as f:
    marca, opcoes, versao, total = struct.unpack("<6sBBI", f.read(12))
    corpo = lzma.decompress(f.read())

posicao = 0
while posicao < len(corpo):
    recebido_em, tamanho = struct.unpack_from("<dI", corpo, posicao)
    pacote = corpo[posicao + 12 : posicao + 12 + tamanho]
    posicao += 12 + tamanho
```

## O que uma gravação contém

- Todos os pacotes de uma sessão, na ordem de chegada, inclusive o resultado final repetido.
- Só pacotes no formato de telemetria 2026, com identificador de pacote conhecido e com sessão. Pacotes de menu, com `m_sessionUID` 0, não são gravados.
