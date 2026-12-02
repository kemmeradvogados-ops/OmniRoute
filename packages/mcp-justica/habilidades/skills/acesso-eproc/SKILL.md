---
name: acesso-eproc
description: Complemento da extensao-justica para o eproc (Justiça Federal da 2ª Região, Tribunal de Justiça do Rio de Janeiro, Tribunal de Justiça de São Paulo e demais tribunais no mesmo sistema). Use ao consultar ou ler processo no eproc, pela extensão Justiça ou pelo Claude in Chrome, inclusive para saber por que ali não há consulta gratuita e como pedir a peça pelo evento.
---

# eproc: acesso ao portal

Use junto com a habilidade `extensao-justica`. Para o caso em que o processo abre sem liberar documentos, use também a habilidade `eproc-codigo-da-integra`.

Tudo o que está escrito abaixo foi lido na tela real, na data indicada.

## Neste portal não há consulta gratuita

**A consulta pública do eproc não está escrita na extensão, e não será enquanto houver verificação humana nela.** A verificação humana da Cloudflare foi vista no eproc da 2ª Região em 21 de setembro de 2026. Nos demais tribunais que usam eproc ela não foi medida: um vídeo particular de setembro de 2026 mostra a consulta pública do eproc de São Paulo sem login [Não verificado].

Nunca escreva, peça ou sugira código que resolva, contorne ou disfarce essa verificação. Isto não é limitação a contornar: é recusa deliberada da banca.

Consequência prática, e diga isto ao advogado quando ele pedir uma consulta simples no eproc: **aqui, qualquer consulta gasta uma tentativa da credencial única do escritório.** Nos outros três portais, não.

## Entrada e segunda etapa

**Não existe uma tela de entrada do eproc. Existem três, medidas em datas diferentes, e o nome do sistema não diz qual aparece.**

1. A tela do próprio eproc, na Justiça Federal da 2ª Região. Lida em 22 de setembro de 2026.
2. O eproc do Tribunal de Justiça do Rio de Janeiro **não mostra a própria tela**: manda para um controle de acesso separado, com os mesmos identificadores do PJe. Medido em 5 de outubro de 2026.
3. O eproc do Tribunal de Justiça de São Paulo tem controle de acesso próprio do tribunal. Medido em 24 de novembro de 2026.

Por isso a extensão decide pela TELA que está na frente, e não pelo nome do sistema. Quando o advogado disser que a entrada falhou, o `ensaiar-login` diagnostica de graça qual das telas apareceu, sem enviar credencial nenhuma. Use isso antes de gastar tentativa.

**Há segunda etapa, por código de autenticador.** Confirmada ponta a ponta na Justiça Federal da 2ª Região em 2 de outubro de 2026: o código foi enviado e o portal respondeu com a tela de seleção de perfil.

O código é do advogado. Nunca digite, adivinhe ou reaproveite código de autenticador.

**Cada tribunal com eproc tem o seu cadastro.** No eproc do Tribunal de Justiça do Rio de Janeiro o login e o cadastro são distintos dos da 2ª Região; a Justiça Federal do Rio usa o mesmo acesso da 2ª Região. Confirmado pelo advogado em 1º de dezembro de 2026. Login recusado no Tribunal de Justiça do Rio não é motivo para tentar ali o login da 2ª Região.

**Quando um tribunal reinicia a autenticação, a semente do cofre deixa de valer.** O eproc do Tocantins pediu a todos, em novembro de 2026, novo cadastro da autenticação e nova senha. A extensão não percebe isso antes de tentar, e a tentativa sairia gasta. Se o advogado contar que um tribunal fez isso, peça que ele regrave a senha e a semente daquele tribunal no cofre antes de qualquer uso. E se o tribunal mandar "excluir do aplicativo todas as contas do eproc", alerte: as entradas dos outros tribunais (2ª Região, Rio, São Paulo) são outras contas e não devem ser apagadas.

**Código recusado costuma ser relógio.** Desde a versão 0.12.0, antes de digitar a senha, a extensão compara o relógio do computador com o do servidor do tribunal, e para sem gastar tentativa se a diferença chegar a 30 segundos. Se ela parar por isso, o remédio é acertar o horário do Windows, e não regravar a semente. Para separar semente errada de relógio errado sem abrir o portal: `.venv\Scripts\justica-credenciais testar --tribunal TJRJ --sistema eproc` (troque o tribunal conforme o caso).

## O que o tribunal publica

O manual do público externo do Tribunal de Justiça de São Paulo descreve a verificação em dois fatores como obrigatória para todos os usuários do eproc, ativada por leitura de código em aplicativo autenticador e validada a cada acesso. A Justiça Federal da 4ª Região desativou, em outubro de 2026, os cadastros de advogados que não a habilitaram.

Duas consequências: a segunda etapa aqui não é opcional, e cadastro sem ela habilitada corre risco de ser desativado pelo próprio tribunal. Se a entrada falhar com o cadastro aparentemente correto, levante essa hipótese antes de procurar defeito na extensão.

## Como pedir a peça

No eproc cada documento tem endereço próprio na tabela de eventos. A peça pode ser pedida de três formas:

- pelo **número do evento**;
- pelo **rótulo** do documento, por exemplo uma certidão ou uma petição;
- pelos **dois juntos**, na forma `evento:rótulo`, também aceita com espaço ou barra no lugar dos dois pontos.

Prefira os dois juntos sempre que souber o evento: **os rótulos se repetem entre eventos.** Num processo de referência da banca, o mesmo rótulo de certidão aparece em três eventos diferentes, e o mesmo rótulo de petição em outros três. Pedido só pelo rótulo, nesse caso, a extensão recusa e diz em quais eventos ele aparece.

## Nunca monte o endereço à mão

Abra o processo pela pesquisa rápida do próprio portal. Endereço montado à mão, sem a assinatura do sistema, é recusado com "Link sem assinatura" e **derruba a sessão do advogado**, obrigando a nova autenticação.

## A verificação humana, e o que se faz com ela

No eproc da 2ª Região apareceu a verificação humana da Cloudflare, aquela caixa de "confirme que é humano". Três coisas sobre ela, e as três importam para o advogado.

**A resposta é de uma pessoa, e fica guardada.** Quem marca a caixa é o advogado, uma vez. A extensão guarda o perfil do navegador, então a liberação dada por ele não é jogada fora quando o programa fecha, exatamente como em qualquer navegador comum. Por isso, quando a verificação reaparecer, a primeira pergunta não é "a extensão quebrou", é "o perfil está sendo guardado". O comando de diagnóstico da extensão responde isso: ele diz se o perfil é persistente ou se a variável de ambiente que o torna descartável está ligada. Se a caixa volta a toda execução, quase sempre é essa variável ligada, ou a pasta de estado apontando para lugar que não sobrevive ao reinício.

**O que a extensão não faz, e não fará.** Nenhum código da extensão resolve, contorna ou disfarça a verificação humana. Isso é recusa deliberada da banca, e não limitação a vencer. Guardar o perfil não é contornar nada: a prova de que é humano continua sendo dada por uma pessoa; o que muda é que ela não precisa repeti-la a cada vez. Se algum dia o perfil guardado não bastar, o caminho é a pessoa marcar a caixa de novo naquela sessão, nunca escrever algo que marque por ela.

**Ela não fica só na consulta pública.** Na 2ª Região ela apareceu no caminho da autenticação: antes do perfil persistente, reaparecia a cada execução e custava uma tentativa da credencial. É justamente por isso que o perfil persistente importa. Esta frase corrige outra, escrita em 1º de dezembro de 2026, que dizia o contrário sem ter medido.

## Uma tentativa por vez

A credencial é única e a conta trava. Uma tentativa de autenticação por pedido, e nunca repetir uma chamada autenticada que falhou. No eproc isso pesa mais que nos outros portais, porque aqui não há caminho gratuito nenhum.

## Antes de concluir

Nunca diga que o processo não tem determinada peça sem antes ter tentado o acesso à íntegra, pelo procedimento da habilidade `eproc-codigo-da-integra`. Documento que não aparece no eproc costuma ser falta de acesso aos autos, e não falta da peça.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
