---
name: acesso-esaj
description: Complemento da extensao-justica para o e-SAJ (Tribunal de Justiça de São Paulo e demais tribunais no mesmo sistema). Use ao consultar ou ler processo no e-SAJ, pela extensão Justiça ou pelo Claude in Chrome, inclusive para saber o que é gratuito, como é a segunda etapa de entrada e por que a tela de segundo grau pede uma escolha antes do processo.
---

# e-SAJ: acesso ao portal

Use junto com a habilidade `extensao-justica`. Esta habilidade não a substitui: acrescenta a ela o que foi medido no e-SAJ.

Tudo o que está escrito abaixo foi lido na tela real, na data indicada. O que não foi medido está dito como não medido.

## O que é gratuito

**A consulta do e-SAJ nunca precisou de senha.** Medido com navegador de verdade em 30 de novembro de 2026: as telas de consulta do primeiro e do segundo grau abrem o formulário sem pedir senha.

Gastam tentativa da credencial única do escritório: baixar autos, abrir a Pasta Digital e ler peça.

## A tela de segundo grau pede uma escolha

Medido em 30 de novembro de 2026, e ninguém no escritório sabia disto: **no segundo grau a busca não cai na página do processo. Cai numa lista de escolha.**

Três regras saem dessa medição, e as três valem também para quem navega à mão pelo Claude in Chrome:

1. **Escolha pelo número do processo, nunca pela posição.** A tela medida trouxe um item visível, com o número no cabeçalho, e dois itens ocultos, que são incidentes e só aparecem ao expandir. Incidente não traz número no item. O primeiro da lista ter sido o principal foi o que aquela tela mostrou, e não uma regra do portal.
2. **Não feche a lista.** Fechar joga fora a busca já feita, e refazer custa tempo do advogado.
3. **Não expanda os incidentes.** Expandir revela outros feitos, que não são o processo pedido.

O botão que confirma a escolha fica dentro da lista. Há outro botão de consulta na tela, que é o do formulário de busca e fica atrás da lista: clicar nele não escolhe nada. Isto foi aprendido errando, na primeira corrida de campo de 30 de novembro de 2026.

## Entrada e segunda etapa

Entrada conferida em campo em 22 de setembro de 2026, na autenticação que funcionou.

**Há segunda etapa, por token, com tela própria.** A tela de entrada do e-SAJ tem campo de token e botão de envio separados dos campos de usuário e senha.

## O que o tribunal publica

A seccional de São Paulo da Ordem dos Advogados do Brasil registra a autenticação em duas etapas no portal a partir de 24 de março de 2025.

[Não verificado] A base de conhecimento da fornecedora do sistema informa que o código é enviado ao endereço de correio eletrônico cadastrado no portal, e não a um aplicativo autenticador. Isso não foi medido pela extensão. Se for assim, o código chega na caixa de correio do advogado, e pedir a ele "o código do aplicativo" seria pedir a coisa errada. Pergunte onde o código chegou, em vez de presumir.

O token é do advogado. Nunca digite, adivinhe ou reaproveite token.

## Pasta Digital

A Pasta Digital é onde ficam as peças. **Ela nunca foi aberta em campo pela extensão.**

Em 30 de novembro de 2026 mediu-se a provável causa: o botão que abre os autos **muda de grau para grau**. O identificador conferido em setembro, na página de primeiro grau, não existe na página de segundo grau, onde o botão "Visualizar autos" tem outro. A extensão passou a procurar os dois.

Isto não prova que a Pasta Digital abre. Prova que o botão passa a ser encontrado. Abrir exige clicar, e aí entra login. Enquanto a primeira corrida autenticada não acontecer, não afirme ao advogado que a Pasta Digital funciona.

## Uma tentativa por vez

A credencial é única e a conta trava. Uma tentativa de autenticação por pedido, e nunca repetir uma chamada autenticada que falhou. Em caso de dúvida sobre a tela, use antes o `ensaiar-login`, que diagnostica de graça e não envia credencial.

## Antes de concluir

Nunca afirme que o processo não tem determinada peça com base apenas na consulta gratuita: ela mostra a movimentação, e não os autos. Diga o que foi consultado, por qual caminho, e o que ficou de fora.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
