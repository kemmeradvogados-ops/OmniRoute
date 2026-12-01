---
name: avisos-e-prazos
description: Use antes de concluir qualquer prazo processual no Tribunal de Justiça de São Paulo ou no Tribunal de Justiça do Rio de Janeiro, e sempre que o advogado perguntar se houve suspensão de prazo, feriado, ponto facultativo ou sistema fora do ar. Consulta os avisos do tribunal pela extensão Justiça, sem login, e ensina a pesar cada fonte.
---

# Avisos que mexem em prazo

Use junto com a `calculadora-prazos`. Esta habilidade não calcula prazo: diz onde estão os avisos que mudam a data fatal, quanto cada fonte vale, e o que nunca concluir.

Tudo abaixo foi medido nos sites dos tribunais em 1º de dezembro de 2026, e a primeira consulta feita da máquina do escritório funcionou nos dois.

## Como consultar

Pela ferramenta do conector `justica_avisos_do_tribunal`, ou pelo terminal:

- São Paulo, indisponibilidade de sistemas, por período: `--tribunal tjsp --de DD/MM/AAAA --ate DD/MM/AAAA`;
- Rio de Janeiro, suspensão de prazos, por mês: `--tribunal tjrj --mes N --ano AAAA`.

Nenhuma das duas faz login nem gasta tentativa da credencial do escritório.

## Quanto vale cada fonte

**São Paulo é fonte oficial.** Cada comunicado de indisponibilidade é do próprio tribunal e traz escrita a base normativa. Pode fundamentar.

**Rio de Janeiro é fonte informativa.** O próprio tribunal declara, na página e no PDF, que o conteúdo "não substitui em hipótese alguma, a publicação Oficial". Serve de alerta. A data fatal se confere no Diário, pelo ato e pela publicação que o calendário cita em cada entrada. Diga isso ao advogado sempre que usar o Rio.

## Calendário vencido

Cada calendário do Rio vem com a data de atualização. Na medição, o calendário do 2º Núcleo Regional estava parado desde 13 de outubro de 2022, e ainda trazia uma regra excepcional de 2020. Se a ferramenta marcar o calendário como desatualizado, avise antes de usar qualquer data dele.

Os calendários por município dos Núcleos Regionais ainda **não** são lidos pela extensão. Para comarca fora da Capital, diga isso ao advogado.

## Ponto facultativo também suspende no Rio

O calendário do tribunal transcreve o art. 83, inc. II, da lei estadual nº. 10.633/2024: não há expediente no Judiciário nos dias declarados ponto facultativo nas repartições públicas estaduais. Ou seja, decreto do governador sobre ponto facultativo também mexe em prazo. Em junho de 2026 houve três casos assim, nos dias 05, 24 e 29.

## Indisponibilidade de sistema

Base legal, conferida em 1º de dezembro de 2026:

- lei nº. 11.419/2006, art. 10, § 2º: sistema indisponível por motivo técnico prorroga o prazo para o primeiro dia útil seguinte à solução do problema;
- Resolução do Conselho Nacional de Justiça nº. 455/2022: a prorrogação depende de indisponibilidade acima de 60 minutos entre 6h e 23h, ou de qualquer indisponibilidade entre 23h e 24h;
- o Superior Tribunal de Justiça informa que, na prática, a prorrogação precisa ser pedida, e emite comprovante autenticado da indisponibilidade.

Então, quando um comunicado cair dentro do prazo, não conclua que ele foi prorrogado: aponte o comunicado, a regra e o comprovante a juntar, e deixe a decisão ao advogado.

## O que nunca concluir

Lista vazia **não** prova que não houve indisponibilidade ou suspensão. Página que mudou de forma também devolve vazio. Quando a extensão não reconhecer a página, ela recusa dizendo isso; repasse a recusa como veio, com o endereço para conferir.

Comunicado cuja data a extensão não reconheceu vem marcado para leitura. Leia antes de descartar.

## O que ainda não está coberto

- indisponibilidade de sistemas do Rio de Janeiro: a página ainda não foi localizada;
- os demais tribunais;
- os calendários por município dos Núcleos Regionais do Rio.

Para esses, confira no site do tribunal e diga ao advogado que a extensão não cobriu.

## Estilo

Ao relatar ao advogado: nº. com ponto, lei em caixa baixa, nomes por extenso em vez de siglas, sem o caractere travessão.
