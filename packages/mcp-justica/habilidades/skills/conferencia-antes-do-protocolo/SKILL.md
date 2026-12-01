---
name: conferencia-antes-do-protocolo
description: Conferência de petição e anexos antes de protocolar em tribunal eletrônico (eproc, Processo Judicial Eletrônico, e-SAJ, Projudi, Central do Superior Tribunal de Justiça). Use quando o advogado for protocolar, juntar documento, áudio ou vídeo, ou pedir para "conferir os arquivos", "preparar o protocolo" ou "ver se o arquivo passa". Traz os limites de arquivo encontrados nos manuais, o que o protocolo faz com o prazo e onde fica o comprovante.
---

# Conferência antes do protocolo

## Quem protocola

**A extensão não protocola.** No desenho combinado com o escritório, ela poderá preparar o protocolo, e o advogado confere e assina cada um, um por vez, nunca em lote, mesmo onde o sistema oferece assinatura em lote. Hoje ela confere os arquivos.

Os próprios sistemas têm rascunho, que é o encaixe natural para esse desenho: no e-SAJ, "SALVAR PARA PROTOCOLAR DEPOIS" e o perfil de assessor, que prepara e não vê o botão de assinar; no eproc de Minas Gerais e no de São Paulo, "Salvar para Distribuição Futura" e "Preparar Movimentação".

## Conferir os arquivos, sem abrir portal

A ferramenta `justica_conferir_arquivos` (ou, no terminal, `.venv\Scripts\justica-portal conferir-arquivos --tribunal TRF2 --sistema eproc` seguido dos arquivos) confere tamanho, formato pelo conteúdo, PDF protegido por senha, declaração de PDF/A e nome, pelas regras da tabela abaixo. O primeiro arquivo é tratado como o principal. Não abre portal e não gasta tentativa.

Como ler o resultado:

- **bloqueia**: regra de fonte oficial violada. Corrija antes de protocolar.
- **atenção**: regra de fonte não oficial ou possivelmente desatualizada, ou ponto a conferir (PDF protegido, nome e conteúdo de formatos diferentes). Diga ao advogado e deixe a decisão com ele.
- Tribunal sem regra conhecida recebe só a conferência geral: ali, "passa" NÃO quer dizer que o tribunal aceita.
- PDF/A: confere-se só se o arquivo se DECLARA PDF/A; a declaração não prova conformidade.

## O que o protocolo faz com o prazo

- Peticionar encerra os prazos marcados na petição (eproc de Minas Gerais). Confira com o advogado QUAL prazo a petição vai encerrar.
- Na Justiça do Trabalho, peticionar com prazo aberto conta como cumprimento.
- "Ciência, com renúncia ao prazo" e "Renúncia ao prazo" encerram o prazo sem petição. Nunca escolha esses eventos sem ordem expressa.

## Limites de arquivo encontrados

Valem só para o tribunal e a data indicados; confira o do caso antes de protocolar.

| Onde | Limite | Fonte |
| --- | --- | --- |
| eproc de Minas Gerais | até 100 MB por arquivo | manual do advogado, novembro de 2026 |
| eproc da 2ª Região | PDF e JPG até 10 MB; nome sem hífen, sublinhado ou espaço; áudio e vídeo só juntados pelo tribunal | vídeo oficial |
| eproc da 2ª Região, sustentação oral | MP3 até 10 MB; MP4 até 200 MB | manual de pedido de preferência e sustentação oral, 2025 |
| eproc do Rio | PDF até 11 MB; áudio e vídeo até 70 MB | aula da Mentoria da seccional do Rio, [Não verificado] na tela |
| Processo Judicial Eletrônico da 1ª Região | até 40 anexos, nos tipos e tamanhos da Portaria Presi nº. 467 | manual de protocolo |
| Justiça do Trabalho, versão 2.6 | documento até 3 MB [pode ter mudado] | vídeo oficial do Tribunal Superior do Trabalho, 2021 |
| Justiça do Trabalho, 2ª Região | áudio e vídeo até 200 MB, MP3 ou MP4, um por vez | vídeo oficial, 2023 |
| e-SAJ do Acre | 3 MB por arquivo, 20 MB no total, 250 KB por página; nome sem acento, traço ou cedilha | página de peticionamento do tribunal |
| Jus.br | arquivo principal em PDF/A | vídeo oficial do Conselho Nacional de Justiça |

## Lista de conferência

1. O tribunal, o sistema e a base certos (no eproc de São Paulo há três bases, cada uma com cadastro próprio).
2. Tipo de petição e tipo de cada documento escolhidos; no e-SAJ e no Processo Judicial Eletrônico, cada anexo precisa de tipo.
3. Tamanho, formato e nome de cada arquivo dentro do limite do tribunal.
4. Qual prazo a petição encerra, ou que não encerra nenhum.
5. Guia: veja a habilidade `guias-e-custas`. No e-SAJ, informar a guia na petição já a consome.
6. Depois do protocolo, o comprovante: recibo em PDF no e-SAJ; "Baixar protocolo" no Jus.br; folha de rosto na Central do Superior Tribunal de Justiça; no eproc do Rio, o evento do processo [Não verificado].

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
