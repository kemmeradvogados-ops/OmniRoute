# Habilidades da extensão Justiça

Plugin da Kemmer Advogados com as habilidades que ensinam a usar a extensão
Justiça: como entrar em cada portal, o que nunca clicar, o código do
autenticador, o cofre, o que fazer quando algo falha e como conferir antes do
protocolo. Tudo o que elas afirmam foi medido na tela ou lido em fonte oficial,
na data registrada dentro de cada uma; o que não foi medido está dito como não
medido.

As regras gerais de operação continuam na habilidade `extensao-justica`, que é
instalada à parte. Estas a complementam.

## Habilidades

### Por portal

| Habilidade | Portal | Consulta gratuita | Verificação em duas etapas |
| --- | --- | --- | --- |
| `acesso-pje` | Processo Judicial Eletrônico | sim | sim, aplicativo autenticador |
| `acesso-esaj` | e-SAJ | sim, nos dois graus | sim, token |
| `acesso-portal-de-servicos` | Portal de Serviços do Tribunal de Justiça do Rio de Janeiro | sim | não |
| `acesso-eproc` | eproc | não | sim, código do autenticador |
| `eproc-codigo-da-integra` | eproc | não se aplica | é o próprio procedimento do código |
| `acesso-stj` | Central do Processo Eletrônico do Superior Tribunal de Justiça | não se aplica | sim, desde 2026; a extensão ainda não a preenche |
| `acesso-stf` | Peticionamento Eletrônico do Supremo Tribunal Federal | a extensão não opera | não medido |

### Necessárias

| Habilidade | Para quê |
| --- | --- |
| `ciencia-e-prazos` | o que dá ciência em cada sistema; listar, nunca abrir |
| `avisos-e-prazos` | indisponibilidade de sistemas em São Paulo e suspensão de prazos no Rio |
| `segundo-fator` | código do autenticador, relógio, dispositivo liberado, troca de celular |
| `cofre-de-credenciais` | guardar, conferir, trocar e remover credenciais |
| `diagnostico-da-extensao` | o que fazer quando algo falha, sem gastar tentativa |
| `atualizar-extensao` | versão nova na máquina do escritório |

### Úteis

| Habilidade | Para quê |
| --- | --- |
| `conferencia-antes-do-protocolo` | limites de arquivo, prazo encerrado, comprovante |
| `guias-e-custas` | o que se sabe sobre guias, e os cuidados que evitam perder guia paga |
| `mapa-de-tribunais` | que sistema cada tribunal usa, medido pela tela pública |

### De conforto

| Habilidade | Para quê |
| --- | --- |
| `guia-rapido-da-extensao` | visão geral, custo de cada ferramenta e onde está cada assunto |
| `pesquisa-de-tribunais` | como continuar a pesquisa de vídeos e manuais |

O teste `tests/test_habilidades.py` falha se uma habilidade citar comando,
opção ou ferramenta que não existe, ou se afirmar sobre o código algo que o
código desmente.

## Instalação

Dentro do Claude Code, com este repositório clonado, na raiz dele:

```
/plugin marketplace add ./packages/mcp-justica/habilidades
```

Depois:

```
/plugin install justica-acesso-tribunais@kemmer-justica
```

## Desenho

Regra de operação e o que o advogado lê ficam na habilidade. Seletor, endereço
e formato de tela ficam no código, com teste. O motivo está escrito no
cabeçalho de `tests/test_habilidades.py`: toda vez que uma tela de tribunal
mudou, quem percebeu foi um teste, nunca um texto.

## Fontes

A memória da pesquisa está em `PESQUISA-ACESSO-TRIBUNAIS.md`, e as fichas dos
manuais oficiais, com a página de cada fato, em
`../docs/pesquisa/fichas-manuais/`.
