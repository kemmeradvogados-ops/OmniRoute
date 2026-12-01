---
name: mapa-de-tribunais
description: Mapa de qual sistema cada tribunal do país usa, medido pela tela pública, e das portas nacionais (DataJud, Jus.br, Diário de Justiça Eletrônico Nacional). Use quando o advogado perguntar "que sistema usa o tribunal X", pedir para "mapear tribunais", "medir a tela pública" ou entender por que um tribunal não respondeu. Ensina os comandos e os cuidados que evitam bloquear o endereço do escritório.
---

# Mapa de tribunais

## O que existe

- A tabela do que já foi medido está na seção 4 de `habilidades/PESQUISA-ACESSO-TRIBUNAIS.md`. Só entra nela o tribunal cuja tela se identificou; indício não é medição.
- `justica-portal mapear-tribunais`: abre a TELA PÚBLICA de cada tribunal e diz qual sistema está lá. Nenhum login, nenhum processo consultado.
- `justica-portal portas-nacionais`: diz o que DataJud, Jus.br e o Diário Nacional respondem da máquina onde roda.

Os dois rodam na máquina do escritório, na pasta `packages\mcp-justica`, com o prefixo `.venv\Scripts\`. Não são ferramentas do conector de propósito.

## Cuidados

- **Medir do Brasil.** Vários serviços da Justiça recusam acesso de fora do país. Medição feita de fora mede a recusa, e não o tribunal.
- **Poucos de cada vez.** Uma varredura larga já fez tribunal bloquear o endereço de quem a rodou. Acima de cinco tribunais, o comando pede `--confirmo-varredura`. Essa decisão é do advogado, porque o endereço bloqueado seria o do escritório.
- **Um de cada vez, com pausa**: o comando já faz assim, e abandona o tribunal na hora em que ele mostra tela de bloqueio ou recusa por país.

## Como ler a saída

- Tribunal identificado: sistema e como foi reconhecido (título ou formulário).
- `[SEM-RESPOSTA]`: nenhum endereço respondeu.
- `[RESPOSTA-DE-ERRO]`: respondeu, mas com código de erro (403, 404, 500). Não é portal fora do ar.
- `[NAO-IDENTIFICADO]`: a tela respondeu, mas não disse qual sistema é.
- `[BLOQUEIO-DO-PORTAL]` ou `[RECUSA-POR-PAIS]`: pare; não insista.

Para os que não se identificam, a saída lista cada endereço tentado e o que ele respondeu.

## Endereços extras

`--endereco tjxx=https://...` acrescenta um endereço a tentar para aquela sigla: só https, só domínio da própria sigla na Justiça. O conferidor da pesquisa de vídeos (habilidade `pesquisa-de-tribunais`) imprime essa linha pronta.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
