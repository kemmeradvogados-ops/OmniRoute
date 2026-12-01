---
name: cofre-de-credenciais
description: Cofre de credenciais da extensão Justiça, pelo comando justica-credenciais. Serve para ver o que está guardado, gravar ou trocar login, senha e semente do autenticador, conferir a semente e remover. Use quando o advogado falar em senha do tribunal, credencial, cofre, "trocar a senha", "cadastrar o autenticador", "a extensão diz que falta credencial", ou quando um login for recusado por "usuário ou senha inválidos".
---

# Cofre de credenciais

Use junto com a habilidade `extensao-justica`.

## O que é

O cofre guarda, no Gerenciador de Credenciais do Windows e cifrado pelo próprio sistema, o login, a senha e a semente do autenticador de cada par tribunal e sistema. Cada computador tem o seu cofre: gravar numa máquina não grava na outra.

**Credencial nunca passa pela conversa.** Não peça, não aceite e não repita senha, semente ou código no chat. Quem digita é o advogado, no terminal ou na janela que o comando abre.

## Uma entrada por tribunal e sistema

"TJRJ / eproc" e "TRF2 / eproc" são entradas diferentes, e a extensão não usa uma no lugar da outra. Isso importa porque os cadastros são de fato distintos: o eproc do Tribunal de Justiça do Rio tem login e cadastro próprios, separados dos da 2ª Região (confirmado pelo advogado em 1º de dezembro de 2026). No eproc de São Paulo há três bases (1º grau, execução fiscal e Fazenda Pública, 2º grau), e o tribunal exige cadastro em cada uma.

## Os comandos

Na pasta `packages\mcp-justica` da máquina do escritório. No Windows, o comando leva o prefixo `.venv\Scripts\`.

- **Ver o que está guardado, sem mostrar valor**: `.venv\Scripts\justica-credenciais listar`
- **Gravar ou trocar**: `.venv\Scripts\justica-credenciais guardar --tribunal TJRJ --sistema eproc`. Para trocar só uma peça: `--so-login`, `--so-senha` ou `--so-semente`. Com `--janela`, a digitação é feita numa janela, e não no terminal. A senha é pedida duas vezes e não aparece na tela.
- **Conferir a semente contra o aplicativo**: `.venv\Scripts\justica-credenciais testar --tribunal TJRJ --sistema eproc`. Mostra o código de agora e os vizinhos, e o horário da máquina. Se a semente for igual à de outro tribunal, ele avisa: pode ser normal (sistema nacional com um cadastro só, como o Processo Judicial Eletrônico do Rio e o da Justiça do Trabalho da 1ª Região) ou defeito (uma semente gravada por cima da outra). Quem sabe qual é o advogado, olhando se o aplicativo tem uma entrada ou duas.
- **Conferir a saúde de todo o cofre**: `.venv\Scripts\justica-portal saude`, que aponta par incompleto, semente repetida e relógio fora de hora, sem autenticar em nada.
- **Remover**: `.venv\Scripts\justica-credenciais remover --tribunal TJRJ --sistema eproc`, que pede confirmação digitando SIM. Com `--so-semente`, remove só a semente.
- **Carregar da planilha da banca**: `.venv\Scripts\justica-credenciais importar --planilha` seguido do caminho do arquivo; com `--simular`, só mostra o que faria.

Troque `TJRJ` e `eproc` pelo par do caso.

## Login recusado

"Usuário ou senha inválidos" não se resolve tentando de novo: cada tentativa conta, e a conta trava. Antes de qualquer nova tentativa:

1. `listar` para ver se o par existe e está completo;
2. confirmar com o advogado se o login daquele tribunal é próprio ou compartilhado com outro;
3. o advogado entra uma vez à mão, pelo navegador, com o login e a senha que usa ali; se entrar, regrave com `guardar --so-login` e `--so-senha`;
4. se recusar também à mão, o problema é do cadastro no tribunal, e não da extensão.

## Quando o tribunal reinicia a autenticação

Senha e semente antigas deixam de valer. Regrave as duas antes do próximo uso. Veja a habilidade `segundo-fator`.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
