---
name: guias-e-custas
description: Guias de custas, preparo e depósitos nos tribunais (GRERJ do Rio, DARE no e-SAJ de São Paulo, guias do eproc, Guia de Recolhimento da União na Justiça Federal e na Justiça do Trabalho, custas do Superior Tribunal de Justiça e do Supremo, e as fichas dos demais tribunais). Use quando o advogado falar em guia, custas, preparo, recolhimento, depósito recursal, GRERJ, DARE, DAJE ou GRU, ou perguntar quanto custa um recurso. A extensão Justiça não emite guia nem calcula valor; a habilidade diz o que a pesquisa achou, com a marca de cada informação.
---

# Guias e custas

## Primeiro passo: a ferramenta

`justica_custas_do_tribunal`, com o tribunal e, se for o caso, o sistema e a data de referência. Não abre portal e não gasta tentativa. Pelo terminal: `justica-portal custas --tribunal TJRJ --data 2026-12-07`.

A resposta traz, da pesquisa de custas de 07/12/2026 (versão 3.2):

- onde a guia se emite, se nasce dentro do processo, se o sistema confirma o pagamento sozinho e se é preciso juntar o comprovante;
- os atos de custas, com o endereço oficial e a situação na data (vigente, vencido, futuro);
- os itens de tabela vigentes na data (`valores_vigentes`) e o regime que começa depois (`a_partir_de`);
- a marca de cada informação: `texto lido`, `leitura automática`, `não verificado`, `fonte particular`, `inferência`, ou informação do advogado sem ato oficial.

## O que nunca fazer

- **Calcular custas a partir da resposta.** Percentual não vira reais aqui. O valor devido se calcula na habilidade de cálculos jurídicos, com a tabela vigente aberta no endereço oficial.
- **Apresentar como fato o que tem marca fraca.** `leitura automática`, `não verificado`, `fonte particular` e `inferência` se dizem ao advogado com o rótulo.
- **Gerar guia.** A extensão não emite guia, e a trava de navegação barra os botões que geram guia ("Gerar Guia", "Gerar custas", "Nova GRU", "Guia para Apelação", "Vincular ao evento", "Custas Finais"). No eproc de São Paulo, gerar a guia lança evento no processo; no eproc da Justiça Federal, a guia da inicial é juntada automaticamente.
- **Usar valor de tabela vencida.** Quando a data passa do fim de vigência, a ferramenta retira o valor e avisa. Não o recupere da memória.

## Viradas que já estão marcadas

- **01/01/2027, Justiça Federal**: sai a tabela da lei nº. 9.289/1996 (1% do valor da causa, teto de R$ 1.915,38) e entra a da lei nº. 15.498/2026 (faixas de 2% a 3% nas ações cíveis; Agravo de Instrumento R$ 225,00). Regulamentação operacional do Conselho da Justiça Federal: ainda não achada.
- **01/01/2027, Superior Tribunal de Justiça**: o recurso especial deixa de custar R$ 270,12 [não verificado] e passa a 2% do valor atualizado da causa, piso R$ 1.325,45 e teto R$ 107.332,80 (notícia oficial lida). O inteiro teor da Resolução nº. 52/2026 está atrás de verificação humana e não foi aberto.
- **31/12/2026, Rio de Janeiro e São Paulo**: as tabelas de 2026 encerram; as de 2027 ainda não estão na pesquisa.
- **1º de agosto de cada ano, Justiça do Trabalho**: limites novos do depósito recursal.

## Cuidados que valem dinheiro

- **Rio de Janeiro (GRERJ)**: a guia se vincula ao processo no pagamento; petição intercorrente pede GRERJ do tipo intercorrente; o número da GRERJ vai em negrito na margem superior direita da petição; pagar por uma só forma; guia com erro não se corrige, gera-se outra. Validade de 14 dias corridos: informação do advogado, sem ato oficial achado.
- **São Paulo, e-SAJ**: informar o número do DARE no peticionamento queima a guia; confira com o advogado que é a guia certa para aquela petição. Juntar guia e comprovante é obrigatório.
- **São Paulo, eproc**: só valem boletos do próprio eproc; guia do Portal de Custas não é aceita ali. A confirmação é automática.
- **Justiça do Trabalho**: custas só por PIX ou cartão desde 19/10/2026, pela guia em `https://gru.jt.jus.br/gru`; depósito recursal não é guia de recolhimento, é guia de depósito judicial. Juntar o comprovante: nenhum ato lido dispensa [não verificado].
- **Superior Tribunal de Justiça e Supremo**: guia emitida fora do processo; guia e comprovante juntados no protocolo ou na interposição; agendamento bancário não serve.
- **Pagamento agendado não comprova recolhimento** em São Paulo (art. 17, § 1º, do Provimento Conjunto nº. 374/2026).

## Tribunais fora da prioridade

As fichas dos demais tribunais de justiça e regionais federais trazem o emissor, o ato e o endereço oficial, todos [não verificado]. Sirvem para saber onde procurar, não para afirmar.

## Antes de concluir

Diga ao advogado de onde veio cada informação, a marca e a data da pesquisa. Valor de custas muda por ato do tribunal, quase sempre em dezembro ou janeiro. Se a ferramenta avisar que a pesquisa está velha ou que um valor perdeu a vigência, a resposta é ir à página oficial, não estimar.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
