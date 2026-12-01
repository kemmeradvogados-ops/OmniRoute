# Habilidades de acesso aos tribunais

Plugin da Kemmer Advogados. Uma habilidade por portal de tribunal, com o que a
extensão Justiça já mediu em campo: o que é gratuito, o que gasta tentativa da
credencial única do escritório, se há verificação em duas etapas e quais
recusas são corretas.

## Habilidades

| Habilidade | Portal | Consulta gratuita | Verificação em duas etapas |
| --- | --- | --- | --- |
| `acesso-pje` | Processo Judicial Eletrônico | sim | sim, aplicativo autenticador |
| `acesso-esaj` | e-SAJ | sim, nos dois graus | sim, token |
| `acesso-portal-de-servicos` | Portal de Serviços do Tribunal de Justiça do Rio de Janeiro | sim | não |
| `acesso-eproc` | eproc | não | sim, código do autenticador |
| `eproc-acesso-integra` | eproc | não se aplica | é o próprio procedimento do código |

E uma habilidade que não é de portal:

| Habilidade | Para quê |
| --- | --- |
| `avisos-e-prazos` | indisponibilidade de sistemas em São Paulo (fonte oficial) e suspensão de prazos no Rio de Janeiro (fonte informativa), antes de concluir qualquer prazo |

A coluna da verificação em duas etapas não é opinião: ela repete o que foi lido
na tela real de cada portal, nas datas registradas dentro de cada habilidade, e
o teste `tests/test_habilidades.py` falha se o texto e o código discordarem.

## Instalação

Dentro do Claude Code, com este repositório clonado:

```
/plugin marketplace add ./packages/mcp-justica/habilidades
```

Depois:

```
/plugin install justica-acesso-tribunais --marketplace kemmeradvogados-ops/OmniRoute
```

[Não verificado] A forma de um passo só, com o nome do repositório, depende de
o arquivo de mercado ser encontrado a partir da raiz do repositório, e isso não
foi testado em uma instalação real. A forma de dois passos, com o caminho local
acima, é a que foi validada aqui por `claude plugin validate`.

## Desenho

Regra de operação e o que o advogado lê ficam na habilidade. Seletor, endereço
e formato de tela ficam no código, com teste. O motivo está escrito no
cabeçalho de `tests/test_habilidades.py`: toda vez que uma tela de tribunal
mudou, quem percebeu foi um teste, nunca um texto.

## Limites

Estas habilidades cobrem apenas os quatro portais que a extensão já leu em
campo. Nenhuma delas descreve portal que o escritório ainda não acessou, e
nenhuma afirma comportamento que não tenha sido medido. Onde faltou medição, a
própria habilidade diz que faltou.
