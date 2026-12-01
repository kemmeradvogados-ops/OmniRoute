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

## 1-A. O painel do advogado do eproc da 2ª Região, medido em 01/12/2026

Medido na tela real, numa autenticação só, com `--reconhecer-apos inicio`. Não
há aqui número de processo, nome de parte, inscrição na Ordem nem a quantidade
de cada fila: o que se registra é a FORMA da tela.

**Onde o login desemboca.** A autenticação completa (credencial, código do
autenticador e escolha de perfil) termina em "Alterar Cadastro", e não no
painel. O endereço do painel leva parâmetro de sessão (`hash=`), que não se
escreve de antemão. O link de início da própria tela (`a#btn-home`) leva ao
"Painel do Advogado": é por isso que existe `--reconhecer-apos inicio`, que
segue esse link em vez de adivinhar endereço.

**Como o painel é montado.** As filas vivem em blocos `fieldset`, um por seção
do tribunal (`fldCitacaoIntimacaoRJ`, `fldCitacaoIntimacaoTRF2`,
`fldCitacaoIntimacaoES`), e em blocos próprios para petições iniciais
preparadas, substabelecimento, audiências, conciliações, perícias e recursos do
tribunal. Dentro de cada bloco, a célula do rótulo leva um identificador que é
o próprio rótulo sem espaço: `td#processoscomprazoemaberto`,
`td#processoscomprazoemaberto-urgente`, a de processos pendentes de citação ou
intimação (com uma variante para urgentes), a de pendentes de intimação de
homologação de acordo, a de pendentes de citação do artigo 334 do Código de
Processo Civil, a de processos com intimação de pauta e
`td#decursosdeprazonosúltimos30dias`.

**A quantidade é um link, e o link é a lista.** O número de cada fila é o texto
de uma ligação para `controlador.php?acao=citacao_intimacao_prazo_aberto_listar`
e congêneres. Ler o número é de graça; CLICAR nele abre a lista de intimações, e
é exatamente o que a extensão não faz. O comando `painel` lê o número e nunca
segue o link.

**A tabela não tem coluna fixa.** Na mesma tela há tabelas de quatro colunas e
de duas. Por isso a leitura casa rótulo com o número que vem DEPOIS dele na
linha, em vez de supor em qual coluna o número mora, e relata separadamente
todo rótulo que ficou sem número.

**A sessão não sobrevive ao fechamento do navegador.** Conferida com `sessao`
logo depois da medição, a sessão já estava fechada. Cada leitura de painel
custa, portanto, uma tentativa de credencial e um código.

**Cuidado com o relato de ligações.** Nesta tela os endereços das filas das
seções trazem a inscrição na Ordem no parâmetro `loginUsuario`. O relato passou
a omitir esse valor em 01/12/2026; antes disso, colar o reconhecimento desta
tela numa conversa publicava a inscrição.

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

## 4. Mapa nacional: o que as telas públicas mostraram

Medido em 1º de dezembro de 2026, com navegador de verdade, abrindo apenas a
tela de consulta pública. Nenhuma autenticação, nenhum processo consultado,
nenhuma tentativa da credencial do escritório gasta.

Entra na tabela abaixo só o tribunal cuja **tela se identificou**: devolveu
código 200 e, ou trouxe formulário de busca visível, ou tem título que nomeia o
sistema. Tribunal que respondeu de forma ambígua está na lista de indícios, e
não na tabela.

### Justiça Estadual

| Tribunal | Sistema na tela pública |
| --- | --- |
| Tribunal de Justiça do Acre | e-SAJ e eproc, os dois no ar |
| Tribunal de Justiça da Bahia | eproc, primeiro grau |
| Tribunal de Justiça do Ceará | e-SAJ |
| Tribunal de Justiça do Distrito Federal e dos Territórios | Processo Judicial Eletrônico |
| Tribunal de Justiça de Goiás | Projudi |
| Tribunal de Justiça do Maranhão | Projudi |
| Tribunal de Justiça de Minas Gerais | eproc, primeiro e segundo graus |
| Tribunal de Justiça de Pernambuco | Processo Judicial Eletrônico |
| Tribunal de Justiça do Paraná | Projudi |
| Tribunal de Justiça de Roraima | Processo Judicial Eletrônico e Projudi |
| Tribunal de Justiça de São Paulo | e-SAJ, e a tela do eproc também responde |

O Tribunal de Justiça de Mato Grosso respondeu com tela própria, intitulada
apenas "Consulta Processual", que não nomeia o sistema. Fica fora da tabela de
propósito: o endereço sugere Processo Judicial Eletrônico, e sugestão de
endereço não é medição.

O Tribunal de Justiça do Rio de Janeiro não entra por varredura: o que a banca
usa ali é o Portal de Serviços, medido direto pela extensão em 6 de outubro de
2026, e a migração para o eproc está na seção 3.

### Justiça Federal

| Tribunal | Sistema na tela pública |
| --- | --- |
| Tribunal Regional Federal da 1ª Região | Processo Judicial Eletrônico |
| Tribunal Regional Federal da 2ª Região | eproc |
| Seção Judiciária do Rio de Janeiro | eproc |
| Tribunal Regional Federal da 6ª Região | eproc, primeiro e segundo graus |

### Justiça do Trabalho

| Tribunal | Sistema na tela pública |
| --- | --- |
| Tribunal Regional do Trabalho da 11ª Região | Processo Judicial Eletrônico |
| Tribunal Regional do Trabalho da 16ª Região | Processo Judicial Eletrônico |
| Tribunal Regional do Trabalho da 18ª Região | Processo Judicial Eletrônico |
| Tribunal Regional do Trabalho da 24ª Região | Processo Judicial Eletrônico |

### Indícios, que não são medição

Telas que responderam sem formulário visível, por carregarem o conteúdo depois,
e por isso não foram contadas acima: as seções judiciárias de Alagoas, Ceará,
Paraíba, Pernambuco, Rio Grande do Norte e Sergipe, todas em endereço de
Processo Judicial Eletrônico, o que é coerente com a 5ª Região; o Tribunal
Regional do Trabalho da 14ª Região; e o Tribunal de Justiça do Pará, cuja tela
ficou carregando.

### O que não foi alcançado, e por quê

A varredura cobriu 27 Tribunais de Justiça, 6 Tribunais Regionais Federais, 27
seções judiciárias da Justiça Federal, 24 Tribunais Regionais do Trabalho e o
Tribunal Superior do Trabalho. Fechou pouco mais de um terço.

A causa não é falta de tela pública: é que **cada tribunal escolhe o próprio
endereço**, e a varredura tenta endereços no formato padrão de cada sistema.
Onde o tribunal fugiu do padrão, nada responde. O Tribunal de Justiça de
Pernambuco é o exemplo: a consulta dele está em `pje.cloud`, e só apareceu
porque esse formato foi aprendido com outro tribunal.

**Um bloqueio aconteceu, e é honesto registrar.** O Tribunal de Justiça de
Santa Catarina respondeu com a tela "Verificação de segurança do portal
institucional", dizendo que detectou muitas tentativas consecutivas de acesso
em curto espaço de tempo e bloqueou o acesso. Foi a própria varredura que
provocou isso, por tentar vários endereços em paralelo. Não se deve insistir
naquele tribunal, e a continuação da varredura precisa ser sequencial e com
pausa, em vez de paralela.

### O comando que fecha o resto

A varredura deixou de ser script de uma sessão e virou comando da extensão:

```
justica-portal mapear-tribunais --grupo tj --oculto
```

Os grupos são `tj`, `trf`, `jf` e `trt`, e também se pode passar
`--tribunal tjba` quantas vezes quiser. Ele abre só a tela pública, um
tribunal de cada vez, com pausa entre aberturas, para no primeiro endereço em
que a tela se identifica e abandona o tribunal que responder com tela de
bloqueio. Nenhuma autenticação, nenhum processo consultado, nenhuma tentativa
da credencial do escritório gasta.

Três coisas que ele distingue, e que a varredura improvisada não distinguia:
tribunal que bloqueou, serviço que recusa o país da máquina, e endereço que
simplesmente não existe. Se aparecer recusa por país, ele avisa em voz alta que
o mapa não pode ser fechado daquela máquina.

**Rode-o de uma máquina no Brasil.** É a única forma de a lista de não
alcançados ter uma causa só.

Ele também aceita endereços específicos, para medir os que a pesquisa de
vídeos encontrar na tela dos tutoriais:

```
justica-portal mapear-tribunais --endereco tjal=https://endereco.tjal.jus.br/consulta
```

Duas travas valem para esses endereços, e nenhuma é detalhe. Só `https` e só
domínio do Judiciário, porque o navegador que os abre é o do escritório, com
perfil e sessão. E só o domínio **da própria sigla**: a busca de vídeos vazou
entre estados, e um endereço de São Paulo anotado como de Tocantins viraria
"Tocantins usa eproc" no mapa. Endereço recusado não abre nada, e o motivo sai
por extenso.

Os arquivos da pesquisa de vídeos passam antes pelo conferidor:

```
python scripts/conferir_pesquisa_videos.py videos-tribunais-parte-1.md
```

Ele aponta vídeo com campo faltando, conta quantos são oficiais, anteriores a
2025 e sem transcrição, aponta como **vazamento** o endereço cujo domínio não
bate com o tribunal da seção, e devolve a linha de comando pronta para medir os
endereços bons, de graça, da máquina do escritório.

Acima de cinco tribunais ele pede `--confirmo-varredura`, e a razão é dura:
quem apanha do bloqueio não é um endereço qualquer, é o **do escritório**, o
mesmo de onde se consulta processo todo dia. Pelo mesmo motivo ele não foi
exposto como ferramenta do conector: varredura larga é ato deliberado de quem
sabe o que está fazendo, e não algo que uma sessão de inteligência artificial
dispare por achar útil. Há teste que falha se alguém transformá-lo em
ferramenta.

### Como fechar o resto

Para cada tribunal que faltou, o caminho que funciona é o mesmo que achou o
Tribunal de Justiça de Pernambuco e o do Paraná: partir da página do tribunal,
seguir o link de consulta processual que ela mesma oferece e anotar a tela que
aparece. A primeira tentativa disso rendeu pouco porque as páginas iniciais dos
tribunais são aplicações de página única, e os links não estão no documento
inicial. Fazer isso direito exige esperar a página montar e procurar também em
menus que só abrem com clique, tribunal por tribunal, devagar.

## 4-A. Os caminhos nacionais, que valem mais que a varredura

Pergunta do advogado em 1º de dezembro de 2026: o Jus.br e o Diário de Justiça
Eletrônico Nacional também ajudam? Sim, e com distinções que mudam a conta.
Tudo abaixo foi medido na mesma data, com navegador de verdade.

**DataJud, do Conselho Nacional de Justiça.** Já está dentro da extensão, em
`api-publica.datajud.cnj.jus.br`. Respondeu com código 401, isto é, chegou e
pediu chave. É uma porta nacional que já temos, cobre os tribunais e devolve
dados do processo sem tocar em portal nenhum. Não traz peças.

**Jus.br.** Medido: `www.jus.br` redireciona para o controle de acesso único do
Processo Judicial Eletrônico, em `sso.cloud.pje.jus.br`, e pede CPF ou CNPJ e
senha, com opção de certificado digital. **Não é consulta gratuita.** O que ele
é, e isso tem valor, é UMA porta para vários tribunais em vez de uma porta por
portal. Pela seção 2, essa porta tem verificação em duas etapas obrigatória
desde 3 de novembro de 2025.

**Diário de Justiça Eletrônico Nacional.** Aqui o resultado foi inesperado e
precisa ser dito como é: `comunicaapi.pje.jus.br` respondeu **403, com a
mensagem de que a distribuição bloqueia acesso a partir do nosso país**. O
endereço `comunica.pje.jus.br` derrubou a conexão.

Ou seja: **não foi possível medir o Diário Nacional a partir desta sessão, que
roda fora do Brasil.** Isso não diz que ele não funciona; muito provavelmente
funciona normalmente da máquina do escritório. Diz que esta sessão não é o
lugar de medir.

### O comando que mede as três portas

```
justica-portal portas-nacionais
```

Pergunta se cada porta responde e o que ela pede, sem enviar credencial
nenhuma. Distingue três coisas: porta que respondeu e pede chave, porta que
respondeu e pede autenticação, e porta que recusou. Quando alguma recusar por
país, ele avisa que a medição precisa ser refeita no Brasil.

Uma descoberta do caminho, que ficou dentro do comando: **o Jus.br só revela
que exige autenticação quando um navegador de verdade roda os programas da
página.** Pedida de forma simples, ela responde 200 e parece aberta. Medi-la
assim diria ao escritório que a porta não pede nada, quando ela pede CPF ou
CNPJ e senha. Por isso aquela porta é medida com navegador, e há teste que não
deixa isso voltar atrás.

### A ressalva que isso joga sobre a seção 4

Se um serviço do Judiciário bloqueia por país, outros podem bloquear também. A
lista de tribunais "não alcançados" da seção 4, portanto, **mistura duas causas
diferentes**: tribunal cujo endereço foge do formato padrão, e tribunal que
recusou esta sessão por vir de fora do Brasil. A varredura, como está, não
separa as duas.

**Atualização, ainda em 1º de dezembro: deixou de ser hipótese.** A consulta
pública do Processo Judicial Eletrônico do Tribunal de Justiça do Espírito
Santo, no endereço publicado na Carta de Serviços do próprio tribunal,
respondeu 403 com o mesmo texto do Diário Nacional: a distribuição bloqueia
acesso a partir do país desta máquina. Ou seja, **tribunal também recusa por
país**, e não só o serviço nacional. Medido, e não deduzido.

Consequência prática, e é a conclusão mais útil deste arquivo: **o mapa
nacional deve ser fechado a partir de uma máquina no Brasil**, e não daqui. O
que esta sessão mediu e confirmou continua valendo, porque o que respondeu
respondeu de verdade. O que não respondeu fica sem explicação única.

## 4-B. Vídeos de tutorial: o que servem e o que não servem

Sugestão do advogado em 1º de dezembro de 2026: há muitos vídeos no YouTube
explicando como acessar cada portal e cada funcionalidade. A pesquisa foi feita
no mesmo dia. O resultado tem uma parte útil e um limite que precisa ficar
escrito.

### O limite, primeiro

**Não consigo ler o conteúdo dos vídeos.** Tentei: a página abre, o título vem
certo, e não há transcrição nem legenda alcançável daqui. Consigo catalogar
título, canal, idade e endereço. Nada além disso.

Consequência direta: **vídeo nunca vira afirmação de habilidade pela minha
mão.** O que eu não leio, eu não escrevo como fato. O que os vídeos podem ser é
lista de onde olhar, para quem assiste.

### O segundo limite, medido

Buscar por tribunal **não identifica com segurança o sistema daquele
tribunal**. Os resultados vazam entre estados: um vídeo sobre o eproc do
Tribunal de Justiça de São Paulo apareceu entre os primeiros resultados para
Tocantins, Santa Catarina, Sergipe e Rio Grande do Sul. Serve de pista fraca,
não de atalho para o mapa da seção 4.

### A parte útil: canais oficiais

Esses são de canais dos próprios tribunais e conselhos, e tratam exatamente das
funcionalidades que a banca usa. Valem como material de treinamento para a
equipe e como roteiro do que medir em seguida.

Portas nacionais, Conselho Nacional de Justiça:

- Acesso ao Jus.br: https://www.youtube.com/watch?v=asfMRkVBDVs
- Como acessar a consulta processual unificada: https://www.youtube.com/watch?v=UVJCl46ON9g

Diário de Justiça Eletrônico Nacional, canal oficial do Tribunal de Justiça de
Pernambuco:

- Como acessar e obter informações: https://www.youtube.com/watch?v=_1hQLIg8QDA
- Apresentação do Diário: https://www.youtube.com/watch?v=JPEWHye7W5g

Verificação em duas etapas, que é o ponto que mais trava o trabalho:

- Tutorial para advogados, eproc, Tribunal de Justiça de Santa Catarina: https://www.youtube.com/watch?v=yoosjUmjH7A
- Ativação no eproc e no Sistema Eletrônico de Informações, Justiça Federal de Santa Catarina: https://www.youtube.com/watch?v=DGK7gmAns-M
- Acesso ao Processo Judicial Eletrônico com CPF e senha, canal Suporte PJe: https://www.youtube.com/watch?v=3FS9XKYoTi0

eproc, canal oficial do Tribunal de Justiça de Santa Catarina:

- Como acessar o sistema: https://www.youtube.com/watch?v=9464_ai50N4
- Confirmar correio eletrônico: https://www.youtube.com/watch?v=e_OgVQgdm4k

### Um achado lateral que vale para o mapa

O canal oficial do Tribunal de Justiça do Amapá tem vídeos sobre sistemas
próprios, chamados Tucujuris e SERP JUD, que não estão entre os quatro que a
extensão conhece. É pista de que aquele tribunal pode não usar nenhum dos
quatro, e é mais um motivo para o mapa da seção 4 ser fechado medindo, e não
deduzindo.

### Como usar isto sem estragar o padrão

Proposta, para o advogado decidir: os vídeos entram como **lista de leitura da
equipe**, neste arquivo, e não dentro das habilidades. Quando alguém da banca
assistir a um e confirmar um procedimento na tela do portal, aí sim aquilo vira
medição, com data, e pode entrar na habilidade do portal como qualquer outra
coisa medida.

## 4-C. O que o lote 1 dos vídeos trouxe

Recebido em 1º de dezembro de 2026: 38 vídeos assistidos, 16 de fonte oficial
(tribunais, Conselho Nacional de Justiça e Ordem dos Advogados do Brasil),
cobrindo Rio de Janeiro, São Paulo, 2ª Região, Processo Judicial Eletrônico e
Jus.br. Nada daqui entra em habilidade antes de ser conferido na tela. Abaixo,
o que pesa para a extensão, com o peso de cada fonte.

### Confirma o que já tínhamos

- No eproc do Rio, "acesso integral" pede o código do autenticador (aula da
  Mentoria da seccional do Rio de Janeiro da Ordem). É o que a habilidade
  `eproc-acesso-integra` e o código da extensão já fazem.
- No eproc, a tela do processo tem o botão "Download Completo" (vídeo oficial
  da 2ª Região, texto de tela). É o caminho que o download da extensão usa.
- O Jus.br exige login, com gov.br nível Ouro ou certificado (vídeo oficial do
  Conselho Nacional de Justiça). Bate com a medição de 1º de dezembro.

### Corrigiu uma afirmação nossa

A habilidade do eproc dizia que a verificação humana "fica na consulta
pública" e que o acesso autenticado "não passa por ela". O histórico do próprio
código desmentia: na 2ª Região o desafio apareceu no caminho da autenticação.
Corrigido no mesmo dia, com guarda. A afirmação também foi restrita ao
tribunal onde foi medida, porque um vídeo mostra a consulta pública do eproc
de São Paulo sem login.

### Muda o desenho

1. **Gerar guia no eproc de São Paulo lança movimentação no processo**
   (vídeo particular de outubro de 2026; o autor não gerou a guia por isso)
   [Não verificado]. Se confirmado, emitir guia deixa de ser ação sem efeito e
   passa a pedir confirmação do advogado, como o protocolo. Há vídeos oficiais
   de custas no site do tribunal para conferir.
2. **O cadastro do eproc estadual do Rio é separado do federal; o login federal
   é recusado** (subseção da Ordem e Mentoria). E cada tribunal com eproc pede
   o seu próprio registro no aplicativo autenticador. Já no Processo Judicial
   Eletrônico o código seria um só para todos os tribunais (vídeo particular,
   demonstrado em três tribunais) [Não verificado].
   Confirmado pelo advogado em 1º de dezembro de 2026 quanto ao Rio: o eproc
   do Tribunal de Justiça tem login e cadastro próprios, distintos dos da
   2ª Região; e a Justiça Federal do Rio usa o mesmo login e a mesma senha da
   2ª Região.
3. **Código recusado costuma ser relógio errado** (vídeo oficial da Justiça
   Federal de Santa Catarina, texto de tela). A extensão gera o código pelo
   cofre, no computador do escritório: relógio adiantado ou atrasado ali vira
   código inválido e tentativa gasta. Entra na saúde da credencial.
   Feito em 1º de dezembro de 2026, versão 0.12.0: antes de digitar a senha,
   a extensão mede o relógio contra o cabeçalho de data do próprio servidor
   do tribunal e para, sem gastar tentativa, a partir de 30 segundos de
   diferença. Quantas janelas de 30 segundos cada portal aceita não foi
   medido.
   Primeira medição em campo, no mesmo dia, pelo comando `saude` na máquina
   do escritório: o servidor respondeu a hora em 7 dos 8 portais
   configurados (Superior Tribunal de Justiça, eproc e Processo Judicial
   Eletrônico do Rio, eproc e e-SAJ de São Paulo, 2ª Região e Justiça do
   Trabalho da 1ª Região), com diferença de 0 a 1 segundo. No Portal de
   Serviços do Rio não deu para medir [Inferência: a página inicial
   redireciona para outro endereço, e o navegador barra a pergunta]; ali o
   login segue sem a conferência, como antes.
4. **"Não usar 2FA neste dispositivo e navegador"** é opção oficial do eproc
   (texto de tela, Justiça Federal de Santa Catarina). Com o perfil
   persistente, pouparia o pedido de código. É troca de segurança por
   comodidade, e a decisão é do advogado.
5. **Limites de arquivo**: 2ª Região, PDF e JPG até 10 MB, nome sem hífen,
   sublinhado ou espaço, e áudio e vídeo só juntados por servidor no tribunal
   (vídeo oficial, texto de tela); Rio, PDF até 11 MB e áudio e vídeo até
   70 MB (Mentoria); Jus.br, arquivo principal obrigatoriamente em PDF/A
   (vídeo oficial). São as primeiras regras da conferência do arquivo antes do
   protocolo.
6. **Comprovante de protocolo muda por sistema**: no e-SAJ, recibo em PDF; no
   Jus.br, "Baixar protocolo"; no eproc do Rio, segundo a Mentoria, não há
   certidão de protocolo e o comprovante é o evento [Não verificado].
7. **Painel do eproc de São Paulo, com os nomes da tela** (vídeo oficial em
   ambiente de homologação): quadro "Citações/Intimações", abas "SP", "TJSP",
   "CR" e "EF", linhas "Processos com prazo em aberto" e "Processos com prazo
   vencendo hoje", colunas "Início Prazo" e "Final Prazo". É o ponto de partida
   do painel de intimações.
8. **"Paradas do Sistema"** está no menu do eproc do Rio, de São Paulo e da
   2ª Região. É o candidato mais forte para onde o Rio publica a
   indisponibilidade de sistemas, que a varredura não achou.

### Roteiro de medição, pela ordem combinada

- **Saúde da credencial:** relógio do computador antes de qualquer código;
  um segredo de autenticador por tribunal com eproc; validade do certificado.
- **Painel de intimações:** São Paulo já tem os nomes da tela; medir o Rio e a
  2ª Região.
- **Guias:** confirmar no vídeo oficial de São Paulo se gerar guia movimenta o
  processo; medir a GRERJ do Rio, que se emite sem login.
- **Protocolo:** conferência do arquivo pelos limites acima, e comprovante por
  sistema.
- **Indisponibilidade do Rio:** procurar "Paradas do Sistema".

## 4-D. O que as partes 2 e 3 dos vídeos trouxeram

Recebidas em 1º de dezembro de 2026. Parte 2: 60 vídeos dos tribunais de
justiça dos estados, 47 de fonte oficial, 41 anteriores a 2025. Parte 3: 10
vídeos dos tribunais regionais federais da 1ª, 3ª, 4ª, 5ª e 6ª Regiões, 4
oficiais, 6 anteriores a 2025. A parte 1 é o lote 1 da seção 4-C. Nada daqui
entra em habilidade antes de ser conferido na tela.

O conferidor tinha um defeito que estas partes mostraram: dava como faltando o
campo da verificação em duas etapas sempre que a resposta vinha sem
dois-pontos, e acusou 95 dos 108 vídeos. Corrigido no mesmo dia, com teste.

### Pesa no desenho

1. **Abrir intimação nova inicia a contagem do prazo** (Projudi do Paraná,
   aula da escola da seccional da Ordem, julho de 2026). Confirma a regra que a
   extensão já segue pela lei nº. 11.419/2006, artigo 5º, § 3º: a ciência se dá
   pela consulta ao teor da comunicação. O painel de intimações vai LISTAR, e
   nunca abrir; a trava de navegação já barra ciência, abertura de expediente
   e confirmação de recebimento.
2. **Tribunal que reinicia a autenticação invalida a semente do cofre.** No
   eproc do Tocantins, "com a volta do sistema", todos precisaram cadastrar de
   novo a autenticação e trocar a senha (vídeo oficial, 3 de novembro de
   2026). A extensão não tem como saber disso antes de tentar: o código sairia
   da semente antiga e seria recusado. Quando um tribunal anunciar algo assim,
   a semente e a senha precisam ser regravadas no cofre antes do próximo uso.
3. **O mesmo vídeo manda excluir do aplicativo "todas as contas do eproc"**
   antes de ler o novo código. Seguido ao pé da letra, apagaria as entradas da
   2ª Região, do Rio e de São Paulo [Inferência: o vídeo provavelmente se
   refere só às do Tocantins, mas diz "todas"]. A habilidade do eproc passou a
   avisar.
4. **Relógio**: a seccional do Paraná da Ordem (2021) atribui o "código
   autenticador inválido" a data e hora erradas e manda usar o horário da rede.
   Segunda fonte para a conferência do relógio da versão 0.12.0.
5. **Entrar pelo gov.br não dispensa o código** no Processo Judicial Eletrônico
   de Mato Grosso (vídeo oficial, outubro de 2025).
6. **Senha nova do eproc do Tocantins**: 13 a 30 caracteres, com letra
   maiúscula, número e caractere especial; e-mail de confirmação pessoal, não
   institucional (vídeo oficial).

### Situação dos sistemas, para o mapa

- 3ª Região: Processo Judicial Eletrônico, inclusive nos juizados (vídeo
  particular, março de 2025). O download dos autos tem filtros por tipo de
  documento, intervalo de identificadores e período (vídeo oficial, tela de
  2018).
- 4ª Região: eproc; autenticação em dois fatores obrigatória desde 22 de abril
  de 2024 [notícia, não vídeo]. Botão "Pedido de TED" na capa do processo, para
  dados bancários de precatório e requisição de pequeno valor (vídeo oficial,
  2022).
- 5ª Região: passagem do Processo Judicial Eletrônico para a versão 2.x, com
  processos novos só na 2.x desde 12 de julho de 2025 (vídeo particular sobre o
  Ato nº. 423/2025) [Não verificado se a migração terminou].
- 6ª Região: eproc (vídeo oficial, fevereiro de 2025).

### Guias e painel, para os próximos itens

Vídeos oficiais localizados: emissão do DAJE na Bahia (2023), guia de custas no
Espírito Santo (2024), novo sistema de arrecadação integrado ao Processo
Judicial Eletrônico em Mato Grosso (fevereiro de 2026); painel do advogado em
Alagoas (e-SAJ, 2019), Espírito Santo (2024), Goiás (2018), Mato Grosso (2022)
e Paraná (julho de 2026).

### Medição pendente, da máquina do escritório

O conferidor separou estes endereços públicos para medir, sem login: da parte
1, Rio, São Paulo, 2ª Região, Justiça Federal do Rio e do Espírito Santo,
Santa Catarina e Justiça Federal de Santa Catarina; da parte 2, Bahia,
Distrito Federal, Espírito Santo e Sergipe; da parte 3, 3ª Região. Dois
endereços ficaram de fora porque a própria pesquisa avisa que estão cortados.

Medido do escritório em 1º de dezembro de 2026, parte 2: a Bahia se
identificou como eproc (o vídeo de 2023 mostrava o Processo Judicial
Eletrônico, e por isso está desatualizado) e o Distrito Federal como Processo
Judicial Eletrônico, pela tela de entrada da Plataforma Digital do Poder
Judiciário. Espírito Santo e Sergipe não se identificaram. A varredura daquele
dia ainda juntava "não respondeu" com "respondeu com erro"; a partir desta
data ela separa os dois e mostra o que cada endereço respondeu, e esses dois
tribunais precisam ser medidos de novo para se saber qual foi o caso.

## 4-E. O que a parte 4 dos vídeos trouxe: Justiça do Trabalho

Recebida em 1º de dezembro de 2026: 9 vídeos, 7 de fonte oficial, 6 anteriores
a 2025. Todos os tribunais regionais usam o mesmo Processo Judicial Eletrônico
da Justiça do Trabalho. O conferidor não acusou falha de formato. Nada daqui
entra em habilidade antes de ser conferido na tela.

### Pesa no desenho

1. **Peticionar com prazo aberto conta como cumprimento.** Na lista de
   processos, o ícone da caneta leva direto ao peticionamento, e, havendo prazo
   aberto, o sistema avisa que o prazo está sendo cumprido; os expedientes
   pendentes também podem ser cumpridos em lote (aula da escola da seccional do
   Paraná da Ordem, 9ª Região, julho de 2026). Para o protocolo: a extensão
   prepara, o advogado confirma, e a confirmação precisa mostrar QUAL
   expediente a petição vai cumprir.
2. **O processo registra quem o acessou.** O menu do processo tem "acesso de
   terceiros", que mostra quem consultou os autos (mesma aula). [Inferência]
   Cada leitura feita pela extensão, inclusive em processo de terceiro numa
   pesquisa de dossiê, pode ficar visível ali. Vale avisar o advogado antes de
   consultar processo em que o escritório não atua.
3. **Painel**: "acervo geral", agrupadores e "pendentes de manifestação" no
   centro; menu lateral com "meu painel", "consulta de processos de
   terceiros", pauta e solicitação de habilitação (vídeo oficial da 6ª Região,
   2021; a aula de 2026 mostra a mesma organização geral). É o ponto de
   partida do painel de intimações na Justiça do Trabalho.
4. **Leitura dos autos**: "baixar processo completo", "baixar documentos
   filtrados" e a opção de extrair o texto do PDF ao lado do documento aberto
   (aula de 2026).
5. **Limites de arquivo**: documento de até 3 megabytes na versão 2.6 (vídeo
   oficial do Tribunal Superior do Trabalho, 2021) [Não verificado se mudou];
   áudio e vídeo até 200 megabytes, MP3 ou MP4, um arquivo por vez (vídeo
   oficial da 2ª Região, 2023); na 12ª Região, em 2021, mídia ia por programa
   instalado, o Processo Judicial Eletrônico Mídias.
6. **Entrada na 1ª Região** pela Plataforma Digital do Poder Judiciário, com
   três formas: login e senha, gov.br e certificado (vídeo particular, abril de
   2025, anterior à exigência do código de aplicativo em novembro de 2025).
   Bate com o cofre do escritório, que guarda semente para "TRT1 / pje".
7. **Certidões** trabalhistas e certidão do advogado em "consulta", "emitir
   certidão"; a do advogado só para o próprio usuário (6ª Região, 2021).
8. **Assinatura em lote** de petições, pelo ícone de cadeado (17ª Região,
   2022). A extensão não assina em lote: cada protocolo é confirmado e
   assinado um a um pelo advogado.

## 4-F. Manuais (fase 6 da pesquisa)

Recebida em 1º de dezembro de 2026: 145 endereços de manuais, tutoriais e
páginas de índice, localizados por busca e **nenhum aberto** pela pesquisa.
Sem abrir, são só o lugar onde procurar. Abertos nesta sessão, no mesmo dia:

### Manual do Domicílio Judicial Eletrônico

Conselho Nacional de Justiça, 3ª edição, fevereiro de 2025, 96 páginas.

1. A lista de comunicações mostra, **sem abrir nenhuma**, número do processo,
   assunto, tipo (intimação, citação ou notificação), data final para ciência e
   forma da ciência: "em curso", "ciente", "ciência automática", "cancelado" ou
   "expirado". Há exportação da lista em CSV.
2. "Ler inteiro teor" abre o documento **e registra a ciência**, com o
   responsável, a data e a hora. Na pergunta 7 o manual responde que não é
   possível conhecer o conteúdo sem dar ciência.
3. Intimação não aberta em 10 dias recebe ciência automática; citação não aberta
   em 3 dias expira (é como o manual escreve, sem dizer se os dias são úteis).
4. A certidão de erro, para comunicação indisponível, não interrompe nem
   suspende o prazo: cabe pedir ao juízo de origem.

Para o painel de intimações: o Domicílio pode entrar como fonte de LISTA, e
nunca de leitura. O botão "Ler inteiro teor" teria de entrar na trava de
navegação antes de a extensão tocar nesse sistema; hoje ela não toca.

### Tutorial de verificação em duas etapas da Justiça Federal da 2ª Região

8 páginas, hospedado pela seccional do Rio de Janeiro da Ordem.

1. Obrigatória para os usuários externos a partir de 27 de maio (o ano não
   está no texto; a parte 2 dos vídeos traz 27 de maio de 2024).
2. "Código de autenticação inválido" ou "não reconhecido": provável horário
   errado no aparelho. Terceira fonte para a conferência do relógio.
3. "Não usar o 2FA neste dispositivo e navegador" existe na tela do código.
4. "Desativar 2FA" envia link por e-mail e só desativa depois do clique no
   link. A trava de navegação da extensão já barra "desativar".
5. O e-mail cadastrado não pode ser institucional.

### Não abertos daqui

- Os manuais do Tribunal de Justiça do Rio (verificação em duas etapas do
  eproc, com "dispositivo de confiança" e "desativação"; peticionamento do
  eproc; Processo Judicial Eletrônico do advogado, versão 1.4, com as abas
  "Expedientes" e "Minhas Petições"; consulta da GRERJ) não baixaram: o site
  do tribunal manda o certificado sem a cadeia completa, e esta sessão não
  desliga a verificação. Precisam vir da máquina do escritório.
- O manual do Portal de Serviços (Jus.br) respondeu 404 no endereço anotado.

## 4-G. Os manuais destrinchados (fase 6, segunda etapa)

Em 1º de dezembro de 2026 esta sessão tentou baixar os 145 endereços da fase 6,
um de cada vez e com pausa por tribunal. Chegaram 97 com texto: 72 PDFs (1.730
páginas) e 25 páginas da web. Os 48 restantes recusaram esta sessão (fora do
Brasil) ou falharam pelo certificado do Rio; o comando
`scripts/baixar_manuais.py` os busca da máquina do escritório. Os 97 foram lidos
inteiros, em oito grupos por sistema, e cada manual ganhou uma ficha com a
página de cada fato, em `docs/pesquisa/fichas-manuais/`.

As afirmações que mais pesam foram conferidas no texto original antes de entrar
aqui. As que não puderam ser conferidas estão marcadas.

### Ciência: cada sistema tem a sua regra, e às vezes cada tribunal

| Sistema e tribunal | O que dá ciência ou abre prazo | Fonte conferida |
| --- | --- | --- |
| Domicílio Judicial Eletrônico | "Ler inteiro teor"; o manual diz que não há como conhecer o conteúdo sem dar ciência | manual do Conselho Nacional de Justiça, 3ª edição, p. 89 e 94 |
| Processo Judicial Eletrônico, 1ª Região | "lupa vermelha" e o ícone de resposta | cartilha para advogados, aba "Expedientes" |
| Processo Judicial Eletrônico, Bahia | "Tomar ciência" e "Responder"; sem isso, intimação feita ao fim de 10 dias | manual do representante processual |
| eproc, Minas Gerais | o prazo abre pela publicação no Diário de Justiça Eletrônico Nacional; o advogado não tem "Abrir prazo"; expediente no eproc é "meramente informacional" | manual do advogado, p. 16 e 17 |
| eproc, São Paulo | desde 3 de junho de 2025, o prazo abre sozinho pela publicação no Diário Nacional; antes havia "Abrir Prazo" | painel do advogado, versões de 2024, 2025 e 2026 |
| eproc, 2ª Região | "Abrir Prazo" ou 10 dias, mas escrito no manual da UNIDADE EXTERNA, perfil de quem não é parte | manual da unidade externa, p. 13 |
| e-SAJ, São Paulo | o painel é "meramente informativo"; a intimação vale pelo Diário | painel do advogado, p. 4 |
| Projudi, Paraná | visualizar a citação abre o prazo ("A abertura do prazo, neste caso, se dá na visualização da citação") | manual do perfil do representante legal |

Para o advogado na 2ª Região, nenhum manual lido diz como o prazo abre.
[Inferência] A regra dos 10 dias é a da lei nº. 11.419/2006, artigo 5º, § 3º,
e provavelmente vale; mas Minas Gerais e São Paulo mostram que o tribunal pode
contar pela publicação no Diário Nacional. [Não verificado] para a 2ª Região.

**Consequência para o painel de intimações:** listar pelos agrupadores e
localizadores ("Processos com prazo em aberto", "Pendentes de ciência ou de seu
registro", a grade do Domicílio, a mesa do Projudi), e nunca clicar em ícone de
expediente. A trava de navegação passou, no mesmo dia, a reconhecer a grafia da
tela com acento e espaço ("Tomar ciência" passava) e a barrar "Abrir Prazo",
"Ler inteiro teor" e "Renunciar".

### Protocolo: os próprios sistemas têm rascunho

- e-SAJ: "SALVAR PARA PROTOCOLAR DEPOIS", e o perfil de assessor, que prepara
  e não vê o botão de assinar.
- eproc de Minas Gerais: "Salvar para Distribuição Futura" e "Preparar
  Movimentação".

[Inferência] É o encaixe natural para "a extensão prepara, o advogado confere e
assina": a extensão deixa o rascunho no próprio tribunal, e quem protocola é o
advogado.

Peticionar encerra os prazos marcados (eproc de Minas Gerais e Justiça do
Trabalho); "Ciência, com renúncia ao prazo" e "Renúncia ao prazo" encerram
prazo sem petição, e no painel paulista a renúncia em bloco fica a um clique da
lista.

### Guias e custas

- e-SAJ de São Paulo: a guia é informada em "Despesas Processuais" e "a queima
  da guia ocorrerá no momento do cadastro da petição"; guia não validada entra
  como R$ 0,00 e não impede o protocolo (peticionamento inicial, p. 8).
  Informar uma guia já a consome.
- eproc de São Paulo: a guia da apelação é gerada e vinculada depois do
  peticionamento; a do agravo é paga antes.
- Bahia, DAJE; Pernambuco, SICAJUD; Rondônia, guia avulsa. Os manuais de custas
  do eproc paulista só aparecem listados no índice.

### Limites de arquivo encontrados

eproc de Minas Gerais, 100 MB; Processo Judicial Eletrônico da 1ª Região, até 40
anexos; e-SAJ do Acre, 3 MB por arquivo e 20 MB no total; 2ª Região, sustentação
oral em MP3 até 10 MB e MP4 até 200 MB; Projudi de Mato Grosso (manual de 2010),
PDF ou MP3 até 3 MB.

### Conta e acesso

- eproc de São Paulo: três bases, 1º grau, execução fiscal e Fazenda Pública,
  e 2º grau; quem acessa "deve estar previamente cadastrado em cada uma delas"
  (Infoeproc nº. 146, p. 2). [Inferência] A extensão hoje conhece os endereços
  de 1º e 2º grau; a base de execução fiscal e Fazenda Pública não está
  coberta.
- eproc de São Paulo: a liberação do dispositivo ("Não usar o 2FA neste
  computador e navegador") cai depois de 30 dias sem acesso (manual dos
  cartórios, p. 9).
- Justiça do Trabalho: entrada só pela Plataforma Digital do Poder Judiciário
  desde 22 de abril de 2025; desde 3 de novembro de 2025 o código vem de
  aplicativo autenticador, e não mais por e-mail (notícia da 12ª Região,
  conferida). Nenhum manual lido trata da perda do aparelho.
- Processo Judicial Eletrônico da Bahia: quem entra só com senha, sem
  certificado, não vê o que é sigiloso.

### Outros achados

- Consultas de advogado não habilitado ficam registradas em "Acesso de
  terceiros", com data, hora, nome e inscrição (Ceará); a parte 4 dos vídeos já
  mostrava o mesmo na Justiça do Trabalho.
- O Escritório Digital do Conselho Nacional de Justiça guarda login e senha dos
  tribunais; não combina com a credencial única do escritório.
- O tribunal do Distrito Federal cita um ambiente de testes do Processo
  Judicial Eletrônico [Não verificado se é aberto a advogado].

### O que não foi lido

Os 48 que não baixaram daqui, entre eles todos os do Tribunal de Justiça do Rio,
os do Superior Tribunal de Justiça, os da 2ª e da 15ª Regiões do Trabalho e os
da 3ª e da 6ª Regiões federais. Os cinco de Santa Catarina vieram como tela de
verificação e não puderam ser lidos.

## 4-H. O que a parte 5 dos vídeos trouxe: tribunais superiores

Recebida em 1º de dezembro de 2026: 9 vídeos, 7 oficiais, 7 anteriores a 2025.

### Superior Tribunal de Justiça: alerta

1. **A Central do Processo Eletrônico passou a exigir autenticação de
   múltiplo fator** (vídeo oficial de 2026, registrado por quadros): primeiro
   um código enviado por e-mail, para confirmar o endereço; depois um QR code
   para o aplicativo autenticador; depois o campo "Digite o código de 6 dígitos
   do seu aplicativo autenticador", com o botão "Verificar Código".
2. No cofre do escritório, "STJ / cpe" está sem segundo fator, e a
   configuração da extensão para esse sistema tem o campo de código vazio:
   foi escrita antes dessa exigência. [Inferência] O próximo login pela
   extensão pararia na tela do código, depois de a senha já ter sido enviada.
   Antes de usar a extensão no Superior Tribunal de Justiça: o advogado ativa
   a autenticação no próprio portal, grava a semente no cofre e a tela nova é
   medida com `ensaiar-login`, que não envia credencial.
3. "Minhas publicações" não são intimações e não substituem o Diário (vídeo
   oficial de 2020). A folha de rosto da petição comprova o envio e, na petição
   incidental, vale para a contagem de prazo.
4. A estrela de favorito inscreve o processo no aviso por e-mail
   automaticamente.
5. Peticionar: "resumo e envio", depois "enviar petição"; a confirmação e o
   protocolo vão por e-mail.

### Supremo Tribunal Federal

Só vídeos particulares (2022 e 2024). O peticionamento tem uma etapa "não sou
robô" (vídeo de junho de 2024): protocolo ali é sempre feito pela pessoa; a
extensão não resolve, contorna nem disfarça verificação humana.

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

A varredura de 1º de dezembro mudou um pouco essa conta: para os tribunais da
tabela da seção 4, o sistema já está medido, e o que falta para uma habilidade
é medir a tela de entrada e a segunda etapa, não descobrir qual sistema é.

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
