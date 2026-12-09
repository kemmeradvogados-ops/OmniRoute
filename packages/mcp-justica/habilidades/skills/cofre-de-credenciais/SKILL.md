---
name: cofre-de-credenciais
description: Cofre de credenciais da extensão Justiça, pelo comando justica-credenciais. Serve para ver o que está guardado, gravar ou trocar login, senha e semente do autenticador, conferir a semente e remover, e guardar o certificado digital A1 do escritório. Use quando o advogado falar em senha do tribunal, credencial, cofre, "trocar a senha", "cadastrar o autenticador", "certificado digital", "certificado A1", ".pfx", "a extensão diz que falta credencial", ou quando um login for recusado por "usuário ou senha inválidos".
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

## Certificado digital A1

O escritório tem um certificado A1 de um sócio, que autorizou o uso para **entrar e ler** andamentos e processos. Pela extensão, o certificado nunca assina, nunca protocola e nunca recebe intimação; protocolar é ato do advogado. Todo acesso com ele fica registrado no tribunal em nome do titular.

- Guardar: `justica-credenciais certificado-guardar --arquivo C:\caminho\do\certificado.pfx`. A senha do certificado é digitada no terminal (ou em janela, com `--janela`), nunca na conversa. O arquivo é aberto com ela antes de gravar: senha errada ou certificado vencido não entram no cofre.
- Conferir: `justica-credenciais certificado-situacao` mostra titular e validade, nunca a senha nem o número de cadastro. O `justica-portal saude` também mostra, e avisa a 30 dias do vencimento.
- Apagar: `justica-credenciais certificado-remover`. O arquivo .pfx no computador não é tocado.
- O cofre guarda o CAMINHO do arquivo: se o .pfx mudar de pasta, guarde de novo.

O arquivo .pfx e a senha não se mandam ao Claude, nem anexados: o certificado é usado só no computador do escritório.

### Medição antes de virar a primeira forma de entrada

`justica-portal medir-certificado --confirmo-acesso-com-certificado` abre cada portal do `.env` num navegador visível, com o certificado oferecido. Quem clica é a pessoa, na opção de certificado; o programa só observa e anota o mecanismo (direto no navegador, programa local de assinatura como PJeOffice ou Web Signer, ou gov.br), o botão clicado e as origens que pediram certificado sem tê-lo. Depois de entrar, a pessoa fecha a janela, sem abrir intimação nem processo, e responde se entrou. O resultado fica em `medicoes-certificado.json`, na pasta de estado.

Primeira medição em campo, 09/12/2026, oito portais:

| Portal | Certificado | Como |
| --- | --- | --- |
| eproc da Justiça Federal da 2ª Região | entrou, e pediu o código do autenticador | direto no navegador |
| eproc do Tribunal de Justiça do Rio | entrou, e pediu o código do autenticador | direto no navegador, por `certificado-eproc-sso.tjrj.jus.br` |
| eproc do Tribunal de Justiça de São Paulo | entrou, e pediu o código do autenticador | direto no navegador, por `certificado-sso.tjsp.jus.br` |
| Portal de Serviços do Tribunal de Justiça do Rio | entrou | direto no navegador, tela "autenticacao-certificado", perfil Advogado |
| Processo Judicial Eletrônico (Rio e 1ª Região do Trabalho) | não entrou | programa local de assinatura (PJeOffice, no endereço local 8800) |
| e-SAJ de São Paulo | não entrou | a página pediu o Web Signer e o Google Chrome |
| Superior Tribunal de Justiça | não entrou | só achou "Cadastrar com certificado digital", que NÃO é entrar |

No eproc, o certificado troca login e senha, mas NÃO dispensa o segundo fator. O código tem de ser o da conta do TITULAR do certificado; código de outra conta é tentativa falha. Na tela do código, nunca marcar "Não usar o 2FA neste dispositivo e navegador" (eproc do Rio e de São Paulo) nem a caixa de liberar dispositivo (eproc da 2ª Região).

Enquanto a medição de um portal não disser que o certificado entra ali, a entrada nesse portal continua por senha e segundo fator. [Não verificado: como cada tribunal aceita o certificado.]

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
