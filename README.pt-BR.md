# Kalmetra

[English](README.md) | **Português (Brasil)**

Gravador de telemetria do **F1 25** com o pacote da temporada 2026, por Nori Silva.

O Kalmetra escuta a telemetria que o jogo manda pela rede, grava cada sessão em disco sem pesar na corrida, salva sozinho quando a sessão termina e organiza o seu histórico para consulta.

## O que vem por aí

- Salvar sozinho no fim de cada sessão.
- Classificar a sessão: corrida, corrida offline, classificação, treino e as outras.
- Histórico num banco SQLite, com esquema documentado para outro programa ler direto.
- Painel de histórico no navegador.
- API local, só de leitura, para outros programas.
- Kit para Python e TypeScript.
- Espaço para outros jogos de corrida virtual.
- Telas e manual em inglês e português do Brasil, com outros idiomas por arquivos de idioma.

## Princípios

- **A corrida vem primeiro.** Receber o pacote nunca espera por disco, compressão ou banco.
- **Seus dados ficam com você.** Tudo fica no seu computador. Painel e API só respondem nesta máquina. Outros pilotos humanos aparecem pelo número do carro, não pelo nome.

## Licença

MIT. Veja [LICENSE](LICENSE) e [NOTICE](NOTICE).
