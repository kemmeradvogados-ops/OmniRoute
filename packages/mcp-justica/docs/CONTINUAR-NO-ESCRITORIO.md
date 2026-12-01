# Continuar o trabalho na máquina do escritório

Este documento é para uma sessão do Claude Code aberta **no computador do
escritório**, na pasta `packages/mcp-justica`. Ele passa o trabalho que vinha
sendo feito numa sessão na nuvem, que não alcança este computador. Aqui o
Claude roda os comandos e lê as saídas sozinho: o advogado não precisa copiar
e colar tela nenhuma.

## Antes de tudo

- Ramo de trabalho: `claude/zealous-keller-xn1ji9`. Se as regras do
  repositório (arquivos `AGENTS.md` e `CLAUDE.md` da raiz) pedirem worktree,
  siga-as com essa base.
- As regras gerais de operação da extensão estão na habilidade
  `extensao-justica`, instalada pela organização, e não neste repositório. As
  deste pacote estão em `habilidades/skills/`: leia pelo menos
  `ciencia-e-prazos`, `segundo-fator`, `cofre-de-credenciais` e
  `diagnostico-da-extensao`.
- A memória da pesquisa está em `habilidades/PESQUISA-ACESSO-TRIBUNAIS.md`.
- No Windows, os comandos da extensão levam o prefixo `.venv\Scripts\`.

## Regras que não se negociam

1. **Credencial única.** Tentativa de login falha bloqueia a conta do
   escritório. No máximo uma autenticação por pedido. Se falhar, pare e conte
   ao advogado. **Nunca repita** uma chamada autenticada que falhou.
2. **Nunca dar ciência.** Não clique em processo, evento, intimação,
   expediente, "Abrir Prazo", "Tomar ciência", "Responder", "Ler inteiro teor"
   nem em renúncia de prazo. Abrir pode dar ciência e iniciar prazo. A trava
   de navegação barra esses nomes; não a contorne.
3. **Nunca salvar nada em "Alterar Cadastro".** O eproc da 2ª Região leva o
   login para essa tela; a extensão não altera cadastro.
4. **Verificação humana** ("Confirme que é humano") é respondida pelo
   advogado, na janela. Nunca resolva, contorne ou disfarce.
5. **Repositório público.** Nada de nome de cliente, número de processo, número
   de inscrição na Ordem, CPF ou credencial em código, teste, commit ou
   documento. Números de processo em teste só os fictícios declarados em
   `tests/test_seguranca.py`.
6. **Git**: nunca `git stash`, nunca `git clean`, nunca `git pull`. Commits sem
   rodapé de assistente de IA.
7. **Testes**: toda mudança de código com teste que EXECUTA o caminho; depois,
   verificação negativa (reintroduzir o defeito, ver o teste falhar,
   restaurar). Antes de commitar, `pytest -q` inteiro, sem editar código
   enquanto ele roda.
8. **Texto ao advogado**: português, "nº." com ponto, nomes por extenso, sem o
   caractere travessão, e o que não foi verificado marcado como
   [Não verificado].

## Onde paramos (1º de dezembro de 2026)

O próximo item é o **painel de intimações**, começando pela Justiça Federal da
2ª Região (`TRF2 / eproc`, endereço no `.env`). Medido naquele dia:

- `sessao` disse que a sessão guardada estava fechada.
- `autenticar` entrou nas três etapas (credencial, código gerado do cofre,
  escolha de perfil) e desembocou em **"Alterar Cadastro"**, e não no painel.
  A tela tem o link de início `a#btn-home`.
- Por isso foi criado `--reconhecer-apos inicio`: depois do login, segue o
  link de início da própria tela e imprime a ESTRUTURA da tela de chegada
  (campos, botões, caminhos sem parâmetro e tabelas sem o texto das células).
  Ele navega, não clica em nada, e passa pela trava como qualquer destino.

## Próximos passos

1. Atualizar: `git status` (se houver arquivo modificado fora da lista
   "Untracked files", pare e pergunte), `git fetch origin` e
   `git reset --hard origin/claude/zealous-keller-xn1ji9`.
2. Conferir a sessão, de graça:
   `.venv\Scripts\justica-portal sessao --tribunal TRF2 --sistema eproc`
3. Medir o painel. Gasta uma tentativa se a sessão estiver fechada; avise o
   advogado antes, porque o código do autenticador sai do cofre mas a
   verificação humana, se aparecer, é com ele:
   `.venv\Scripts\justica-portal autenticar --tribunal TRF2 --sistema eproc --confirmo-tentativa-unica --reconhecer-apos inicio`
4. Ler a estrutura da "TELA INTERNA" e escrever a **leitura do painel**: os
   localizadores ("Citações/Intimações", "prazo em aberto" e afins) com a
   QUANTIDADE de cada um, e nada além. Nomes de localizador e quantidades não
   são dado de cliente; número de processo e nome de parte são, e não podem
   ser lidos nem gravados por essa leitura.
   - A leitura NÃO clica em nada. Ela lê a tela onde o login chegou depois do
     início.
   - Teste com uma tela falsa montada a partir da estrutura real medida, sem
     dado de ninguém.
   - Novo subcomando de linha de comando primeiro; ferramenta do conector
     depois, só com o advogado de acordo.
5. Registrar a medição, sem inscrição na Ordem e sem dado pessoal, em
   `habilidades/PESQUISA-ACESSO-TRIBUNAIS.md`, e atualizar a habilidade
   `ciencia-e-prazos` com o que for medido sobre a 2ª Região (hoje está como
   [Não verificado] para o advogado).
6. Commitar e enviar (`git push origin claude/zealous-keller-xn1ji9`). Se o
   envio falhar por falta de permissão, conte ao advogado; o trabalho fica no
   computador e pode ser enviado depois.

## Depois do painel

Na ordem combinada com o advogado: guias, certidões e protocolo até a última
revisão dele no portal (a extensão prepara e salva o rascunho no próprio
portal; "Protocolar" e "Assinar" continuam sempre com o advogado). Cada um
começa pela medição da tela, do mesmo jeito: com `--reconhecer-apos`, e sem
pedir ao advogado que navegue ou cole tela.
