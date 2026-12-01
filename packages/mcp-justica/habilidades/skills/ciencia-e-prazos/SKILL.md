---
name: ciencia-e-prazos
description: Regra de ouro da extensão Justiça sobre intimações, citações e expedientes. Use SEMPRE antes de abrir, listar ou ler intimação, citação, expediente, comunicação do Domicílio Judicial Eletrônico ou painel do advogado em qualquer tribunal, e sempre que o advogado pedir "ver as intimações", "o que tem de prazo", "o painel" ou "as pendências". Diz, sistema por sistema, o que dá ciência e abre prazo, o que dá para ver sem dar ciência e o que a extensão nunca clica.
---

# Ciência e prazos: o que nunca clicar

Use junto com a habilidade `extensao-justica`. Esta habilidade acrescenta a ela o que os manuais oficiais dizem sobre ciência, lidos e conferidos em 1º de dezembro de 2026. As fichas, com a página de cada fato, estão em `docs/pesquisa/fichas-manuais/` e na seção 4-G de `habilidades/PESQUISA-ACESSO-TRIBUNAIS.md`.

## A regra

**Listar, nunca abrir.** Abrir uma intimação, um expediente ou uma comunicação pode dar ciência e começar a contar o prazo do advogado. Isso é irreversível. A extensão lista o que o painel mostra (quantidade, número do processo, tipo, data final para ciência) e nunca clica em ícone de expediente. Abrir é decisão do advogado, feita por ele.

A base legal é a lei nº. 11.419/2006, artigo 5º, § 3º: a consulta ao teor da comunicação dá a ciência, e, sem consulta, ela se considera feita ao fim de 10 dias corridos.

## Cada sistema tem a sua regra

| Sistema | O que dá ciência ou abre prazo |
| --- | --- |
| Domicílio Judicial Eletrônico | "Ler inteiro teor". O manual diz que não há como conhecer o conteúdo sem dar ciência. Intimação não aberta em 10 dias: ciência automática. Citação não aberta em 3 dias: expira. |
| Processo Judicial Eletrônico (1ª Região, Bahia) | "lupa vermelha", "Tomar ciência" e "Responder". O agrupador "Pendentes de ciência ou de seu registro" mostra o prazo máximo para a ciência ficta. |
| eproc de São Paulo | Desde 3 de junho de 2025, nada no painel: o prazo abre no primeiro dia útil seguinte à publicação no Diário de Justiça Eletrônico Nacional. |
| eproc de Minas Gerais | Nada no painel: o prazo corre da publicação no Diário Nacional, e o expediente no eproc é "meramente informacional". O advogado não tem "Abrir prazo". |
| eproc da 2ª Região | Para o advogado, continua não medido. O manual da unidade externa (quem não é parte) fala em "Abrir Prazo" ou 10 dias. [Não verificado] para o advogado. O painel do advogado foi medido em 1º de dezembro de 2026, mas o que ele mostra é a fila, e não a regra do prazo. |
| e-SAJ de São Paulo | O painel é "meramente informativo"; a intimação vale pela publicação no Diário. O checkbox "Fechar" tira a pendência do painel. |
| Projudi do Paraná | Visualizar a citação abre o prazo. |

Não generalize de um tribunal para outro: São Paulo e Minas Gerais usam eproc e contam pelo Diário; a regra da 2ª Região ainda não foi medida.

## O que a trava da extensão barra

Desde a versão 0.12.1, a trava de navegação reconhece a grafia da tela, com acento e espaço, e recusa clicar em qualquer alvo com estes nomes, mesmo que alguém o libere por engano: "Tomar ciência", "Abrir Prazo", "Ler inteiro teor", "Renunciar Prazo", "Ciência, com renúncia ao prazo". Se uma tarefa parecer exigir um desses cliques, pare e pergunte ao advogado.

## Renúncia e cumprimento também consomem prazo

- "Ciência, com renúncia ao prazo" e "Renúncia ao prazo" encerram o prazo sem petição (eproc de São Paulo e da 2ª Região). No painel paulista, a renúncia em bloco fica a um clique da lista.
- Peticionar encerra os prazos marcados na petição (eproc de Minas Gerais) e, na Justiça do Trabalho, peticionar com prazo aberto conta como cumprimento.

## Onde ver sem dar ciência

- O Diário de Justiça Eletrônico Nacional não tem ciência: o prazo corre da publicação. A consulta por inscrição na Ordem é segura (ferramentas `justica_publicacoes_por_oab` e `justica_publicacoes_por_processo`).
- A grade do Domicílio mostra tipo, "data final ciência" e "forma ciência" sem abrir nada.
- "Minhas publicações" da Central do Processo Eletrônico do Superior Tribunal de Justiça não são intimações e não substituem o Diário.
- O painel do advogado do eproc da 2ª Região, pelo comando `justica-portal painel --tribunal TRF2 --sistema eproc --confirmo-tentativa-unica`. Ele lê o NOME de cada fila ("Processos com prazo em aberto", "Processos pendentes de citação/intimação", "Decursos de prazo nos últimos 30 dias") e QUANTOS processos há em cada uma, e não abre nada: o número é um link para a lista, e o comando lê o número sem segui-lo. Custa uma tentativa de credencial e um código, porque a sessão do eproc não sobrevive ao fechamento do navegador. Medido em 1º de dezembro de 2026.

## Antes de concluir

Nunca diga que "não há intimação" apoiado só no painel: diga qual painel foi lido, em que data e hora, e lembre que, onde o prazo corre do Diário, o que vale é a publicação.

E leia o rodapé da leitura antes de concluir. "NENHUM LOCALIZADOR RECONHECIDO" não quer dizer que não há prazo: quer dizer que a tela não foi reconhecida. "SEM QUANTIDADE AO LADO" quer dizer que o rótulo foi lido e o número não, e que a tela pode ter mudado de forma. Nos dois casos, pare e avise o advogado em vez de concluir ausência.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
