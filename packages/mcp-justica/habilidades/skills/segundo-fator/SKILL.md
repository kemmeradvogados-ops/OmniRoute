---
name: segundo-fator
description: Segundo fator de autenticação (código do aplicativo autenticador) nos portais que a extensão Justiça opera. Use quando o advogado falar em código, autenticador, 2FA, MFA, QR code, "código inválido", troca ou perda de celular, ou quando a extensão parar pedindo código ou recusando o código. Diz como é em cada sistema, como separar semente errada de relógio errado e o que nunca fazer.
---

# Segundo fator: o código do autenticador

Use junto com as habilidades `extensao-justica` e `cofre-de-credenciais`.

## Regras que valem em todo portal

- **O código é do advogado.** Nunca digite, adivinhe ou reaproveite código. Quando o cofre tiver a semente, a extensão gera o código sozinha; quando não tiver, ela para e pede ao advogado na hora.
- **Uma tentativa por vez.** Código errado conta como tentativa falha da credencial única do escritório.
- **Nunca toque em "Desativar 2FA"** nem em "Cancelar Dispositivos Liberados". A trava da extensão já barra os dois.
- **"Não usar o 2FA neste dispositivo e navegador"** existe no eproc. Marcar ou não é decisão do advogado: troca segurança por comodidade. A extensão não marca. No eproc de São Paulo, a liberação cai depois de 30 dias sem acesso.

## Código recusado: relógio ou semente?

Três fontes oficiais (Justiça Federal de Santa Catarina, 2ª Região e seccional do Paraná da Ordem) dizem o mesmo: código recusado costuma ser hora errada.

- Desde a versão 0.12.0, antes de digitar a senha, a extensão compara o relógio do computador com o do servidor do tribunal e para, sem gastar tentativa, se a diferença chegar a 30 segundos. Se ela parar por isso, o remédio é acertar o horário do Windows.
- Para separar semente errada de relógio errado sem abrir o portal: `.venv\Scripts\justica-credenciais testar --tribunal TJRJ --sistema eproc` (troque tribunal e sistema). Ele mostra o código de agora e os das janelas vizinhas. Mesmo código que o aplicativo: tudo certo. Código de outra linha: relógio. Nenhum: a semente guardada não é a do aplicativo.
- Não peça ao advogado para colar o código na conversa: ele vale poucos segundos e não serve para nada depois.
- Para conferir tudo de uma vez, antes de precisar: `.venv\Scripts\justica-portal saude`. Ele mostra os pares incompletos do cofre, as sementes repetidas entre tribunais e o relógio contra cada portal configurado, pela tela de entrada pública, sem autenticar. Com `--sem-relogio`, só o cofre.

## Como é em cada sistema

- **eproc**: código de 6 dígitos de aplicativo (Google Authenticator, Authy, Microsoft Authenticator). Cada tribunal tem o seu cadastro e a sua entrada no aplicativo: o eproc do Tribunal de Justiça do Rio é distinto do da 2ª Região. Na ativação, o tribunal manda um link de confirmação para um e-mail que não pode ser institucional.
- **Processo Judicial Eletrônico**: a entrada é pela Plataforma Digital do Poder Judiciário; desde 3 de novembro de 2025 o código vem de aplicativo autenticador, e não mais por e-mail. Entrar pelo gov.br também pede código.
- **Justiça do Trabalho**: o mesmo, com entrada só pela Plataforma Digital desde 22 de abril de 2025.
- **e-SAJ**: a tela de entrada tem campo de token próprio. Segundo a fornecedora do sistema, o código é enviado ao e-mail cadastrado, e não gerado por aplicativo [Não verificado pela extensão]: pergunte ao advogado onde o código chegou. A extensão decide pela tela: se a tela disser que o código foi enviado, ela não usa semente, porque o número gerado seria recusado.
- **Central do Processo Eletrônico do Superior Tribunal de Justiça**: passou a exigir múltiplo fator em 2026. Veja a habilidade `acesso-stj` antes de qualquer uso.

## Quando o tribunal reinicia a autenticação

Se um tribunal pedir a todos novo cadastro da autenticação (o Tocantins fez isso em novembro de 2026), a semente do cofre deixa de valer. Regrave a semente e a senha daquele tribunal antes de usar a extensão. Se o tribunal mandar "excluir do aplicativo todas as contas do eproc", alerte: as entradas dos outros tribunais são outras contas e não devem ser apagadas.

## Troca ou perda do celular

Nenhum manual lido trata disso no Processo Judicial Eletrônico. No eproc, a saída oficial é "Desativar 2FA", que manda um link por e-mail: é o advogado quem faz, no portal, nunca a extensão. Depois, a semente nova vai para o cofre com `justica-credenciais guardar --so-semente`.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
