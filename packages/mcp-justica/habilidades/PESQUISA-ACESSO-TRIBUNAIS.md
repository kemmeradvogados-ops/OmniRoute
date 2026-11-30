# Pesquisa de acesso aos tribunais

Levantamento feito em 30 de novembro de 2026, a pedido do advogado Carlos
Aragão, para responder três perguntas: que manuais de acesso os tribunais
publicam, onde há verificação em duas etapas, e se já dá para transformar isso
em habilidade do plugin.

Este arquivo **não é uma habilidade**. Ele é a memória da pesquisa. A diferença
importa: as habilidades do plugin só afirmam o que a extensão mediu na tela
real, e aqui está o que terceiros publicam. Fonte publicada é ponto de partida
para medir, e não substituto da medição.

## 1. O que foi medido pela extensão

Única parte deste arquivo que não depende de fonte externa. Lido na tela real,
nas datas indicadas, e amarrado por `tests/test_habilidades.py`.

| Portal | Consulta gratuita | Verificação em duas etapas | Medido em |
| --- | --- | --- | --- |
| Processo Judicial Eletrônico | sim | sim, aplicativo autenticador | 22/09/2026 |
| e-SAJ | sim, nos dois graus | sim, campo de token em tela própria | 22/09/2026 e 30/11/2026 |
| Portal de Serviços do Tribunal de Justiça do Rio de Janeiro | sim | não | 06/10/2026 |
| eproc | não, há verificação humana da Cloudflare | sim, código do autenticador | 22/09, 02/10, 05/10 e 24/11/2026 |

## 2. O que os tribunais publicam sobre a verificação em duas etapas

Tudo nesta seção vem de fonte publicada por tribunal, conselho ou seccional da
Ordem dos Advogados do Brasil. Confirma o que foi medido, e acrescenta o que a
medição não alcança: desde quando a exigência vale e para quem.

**Processo Judicial Eletrônico.** O Conselho Nacional de Justiça registra que,
a partir de 3 de novembro de 2025, o acesso passou a exigir múltiplo fator de
autenticação para usuários externos, isto é, advogados, partes e demais
interessados. A medida é apresentada como resposta ao golpe do falso advogado.
O Conselho Federal da Ordem dos Advogados do Brasil pediu a suspensão da
exigência em 5 de novembro de 2025, depois de relatos de falha no recebimento
dos códigos; o desfecho do pedido não foi localizado nesta pesquisa, mas há
registro de que a exigência voltou a valer.

**e-SAJ.** A seccional de São Paulo da Ordem dos Advogados do Brasil registra a
autenticação em duas etapas no portal a partir de 24 de março de 2025. A base
de conhecimento da fornecedora do sistema informa que o código é enviado ao
endereço de correio eletrônico cadastrado no portal. [Não verificado] Esse
envio por correio eletrônico não foi medido pela extensão, e é diferente do
aplicativo autenticador usado nos outros portais; se confirmado, muda o
procedimento, porque o código chega na caixa do advogado e não no telefone.

**eproc.** O manual do público externo do Tribunal de Justiça de São Paulo
descreve a verificação em dois fatores como obrigatória para todos os usuários,
ativada por leitura de código em aplicativo autenticador e validada a cada
acesso. A Justiça Federal da 4ª Região desativou, em outubro de 2026, os
cadastros de advogados que não habilitaram a verificação. O Tribunal de Justiça
de Santa Catarina ampliou a exigência a outras instituições em setembro de
2026.

**Projudi.** O Tribunal de Justiça do Paraná anunciou a exigência para acesso
ao Projudi, com a ressalva de que o acesso por certificado digital dispensa a
segunda etapa. [Não verificado] O ano do anúncio não aparece na fonte
localizada.

**Sistema Eletrônico de Execução Unificado.** Protocolo do Conselho Nacional de
Justiça determina ativação obrigatória para todos os usuários, internos e
externos.

**Portal de Serviços do Tribunal de Justiça do Rio de Janeiro.** Nenhuma fonte
publicada sobre segunda etapa foi localizada, o que é coerente com o medido:
ali não há.

### Conclusão prática desta seção

A verificação em duas etapas deixou de ser exceção e virou a regra nos sistemas
que a banca usa. Três consequências para o escritório:

1. A credencial única passa a depender, em quase todo acesso, de um código que
   só o advogado tem. Corrida automatizada que não tenha o código no cofre vai
   parar e pedir.
2. Cadastro sem a segunda etapa habilitada corre risco de ser desativado pelo
   próprio tribunal, como já aconteceu na Justiça Federal da 4ª Região.
3. O Portal de Serviços do Rio de Janeiro é hoje a exceção, e é justamente o
   portal que o tribunal está substituindo. Ver a seção 3.

## 3. O achado mais importante para a banca

O Tribunal de Justiça do Rio de Janeiro está migrando do Portal de Serviços
para o eproc. A página de cronogramas do próprio tribunal prevê os juizados
especiais cíveis da Capital e dos 12º e 13º Núcleos Regionais em 10 de dezembro
de 2026, e os demais núcleos em janeiro e fevereiro de 2027. Documento do
projeto de implantação, de setembro de 2026, registra que o cronograma já foi
reavaliado pela complexidade dos juizados.

Por que isto pesa: o Portal de Serviços é o portal **mais usado pela banca**, é
o único dos quatro **sem** segunda etapa, e ganhou consulta gratuita na
extensão em 30 de novembro de 2026. O eproc, que o substitui, é o único dos
quatro **sem** consulta gratuita e **com** segunda etapa obrigatória.

Traduzindo: à medida que a migração avança, consultas que hoje são gratuitas
passam a gastar a tentativa da credencial única, e passam a exigir o código do
advogado. Isso não é defeito da extensão, e é melhor avisar o escritório antes
de acontecer do que explicar depois.

[Não verificado] As datas acima podem mudar. Confirme em
`www.tjrj.jus.br/eproc/cronogramas` antes de decidir qualquer coisa com base
nelas.

## 4. Mapa nacional de sistemas: o que não deu para fechar

A pergunta "qual sistema cada tribunal usa" não tem, hoje, resposta oficial
consolidada que esta pesquisa tenha alcançado.

O Conselho Nacional de Justiça mantém o painel Panorama Tecnológico dos
Sistemas de Processo Judicial Eletrônico, e informa que ao menos 33 tribunais
usam exclusivamente o Processo Judicial Eletrônico. O detalhamento tribunal por
tribunal está no painel, que esta pesquisa não conseguiu abrir.

As listas que circulam fora dos tribunais estão defasadas ou se contradizem, e
há migração em curso em vários estados ao mesmo tempo. Exemplos colhidos, todos
**[Não verificado]**: o Tribunal de Justiça de São Paulo usa eproc no cível e
mantém e-SAJ em parte da matéria; o Tribunal de Justiça do Paraná implanta o
eproc por fases e mantém o Projudi no acervo antigo; o Tribunal de Justiça do
Rio Grande do Sul está no eproc; o Tribunal de Justiça de Minas Gerais iniciou
migração do Processo Judicial Eletrônico para o eproc.

Nenhuma dessas linhas serve para escrever habilidade. Servem para escolher onde
medir primeiro.

## 5. Dá para montar habilidade dos outros tribunais agora?

**Não, não com o padrão das quatro que existem.** O que elas afirmam foi lido
na tela; o que está nas seções 2 a 4 foi lido em notícia e manual.

Três vezes neste mesmo dia uma corrida de campo desmentiu uma medição feita com
navegador de verdade. Fonte publicada é mais frágil que medição, e não menos.
Habilidade que instrui a partir de manual descreveria a tela que o tribunal
documentou, não a que o advogado encontra.

O que dá para fazer, em ordem de custo:

1. **Nada custa**: este arquivo já serve de mapa para decidir onde medir.
2. **Custa só navegação, sem credencial**: medir as telas públicas e as telas
   de entrada dos sistemas que faltam, do mesmo jeito que o e-SAJ e o Portal de
   Serviços foram medidos em 30 de novembro. Abrir a tela de entrada não gasta
   tentativa; só enviar credencial gasta. É assim que nasce uma habilidade nova
   honesta.
3. **Custa uma tentativa por portal**: confirmar a segunda etapa de cada um.
   Isso só com o advogado presente, porque o código é dele.

Recomendação: antes de qualquer tribunal novo, medir o eproc do Tribunal de
Justiça do Rio de Janeiro a fundo, pelo motivo da seção 3. É o portal para onde
o trabalho da banca está indo.

## Fontes

Conselho Nacional de Justiça, acesso em duas etapas e painel Panorama
Tecnológico; seccional de São Paulo da Ordem dos Advogados do Brasil, avisos
sobre e-SAJ, Processo Judicial Eletrônico e eproc; Tribunal de Justiça de São
Paulo, manuais do público externo do eproc; Tribunal de Justiça de Santa
Catarina, avisos de ampliação da verificação em dois fatores; Tribunal de
Justiça do Paraná, aviso sobre o Projudi; Tribunal de Justiça do Rio de
Janeiro, página de cronogramas do eproc e documento do projeto de implantação;
seccional do Rio de Janeiro da Ordem dos Advogados do Brasil, atualização do
cronograma dos juizados especiais cíveis.
