---
name: pesquisa-de-tribunais
description: Como continuar a pesquisa sobre os portais dos tribunais (vídeos tutoriais e manuais oficiais) e transformá-la em regra da extensão Justiça. Use quando chegar um lote novo de pesquisa de vídeos ou de manuais, quando o advogado pedir para "conferir a pesquisa", "baixar os manuais" ou "destrinchar os manuais", ou quando uma habilidade precisar citar fonte.
---

# Pesquisa de tribunais

## Onde está o que já foi feito

- `habilidades/PESQUISA-ACESSO-TRIBUNAIS.md`: a memória da pesquisa, com o mapa nacional (seção 4), as sínteses dos vídeos (4-B a 4-E, 4-H) e dos manuais (4-F e 4-G).
- `docs/pesquisa/fichas-manuais/`: uma ficha por manual lido, com a página de cada fato.
- `docs/pesquisa/LEIA-ME.md`: onde salvar os lotes.

## Regra de ouro

Vídeo e manual dizem o que o tribunal mostrava na data deles. Nada vira regra de habilidade ou de código antes de ser conferido na tela ou no texto original. Vídeo anterior a 2025 é anterior à exigência geral do segundo fator. Vídeo particular vale menos que oficial, e isso se diz.

## Lote de vídeos

1. Salvar o lote em `docs\pesquisa\` com o nome combinado (por exemplo `videos-tribunais-parte-2.md`). O git ignora esses arquivos.
2. `.venv\Scripts\python.exe scripts\conferir_pesquisa_videos.py docs\pesquisa\videos-tribunais-parte-2.md`: aponta campo faltando, conta oficiais, anteriores a 2025 e sem transcrição, separa endereço anotado no tribunal errado ou cortado e imprime a linha de medição.
3. A linha de medição abre só telas públicas. Acima de cinco tribunais ela pede `--confirmo-varredura`: decisão do advogado (habilidade `mapa-de-tribunais`).

## Manuais

1. Salvar a lista de manuais como `docs\pesquisa\manuais-tribunais.md`.
2. `.venv\Scripts\python.exe scripts\baixar_manuais.py docs\pesquisa\manuais-tribunais.md --numeros 1,3,10-16`: baixa pelo navegador, sem login, com pausa por tribunal, e junta tudo em `docs\pesquisa\manuais.zip`. Os números são os da lista; sem `--numeros`, baixa todos.
3. Ler cada manual inteiro e fazer a ficha com a página de cada fato; conferir no texto original toda afirmação que for virar regra.

## O que ainda falta

Os 48 manuais que não baixaram da sessão de 1º de dezembro de 2026 (entre eles todos os do Tribunal de Justiça do Rio e os do Superior Tribunal de Justiça), e a medição de como o prazo abre para o advogado no eproc da 2ª Região.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
