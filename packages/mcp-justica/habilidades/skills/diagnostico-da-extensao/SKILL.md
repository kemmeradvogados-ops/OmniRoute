---
name: diagnostico-da-extensao
description: Diagnóstico da extensão Justiça quando algo falha, não aparece ou responde estranho. Use quando o advogado disser que a extensão "não funciona", "não aparece no Claude", "não entra no tribunal", "travou", "parou pedindo código", "baixou incompleto" ou quando uma ferramenta justica_ recusar. Ensina a diagnosticar sem gastar tentativa da credencial e a separar defeito de recusa correta.
---

# Diagnóstico da extensão

Use junto com a habilidade `extensao-justica`, que lista as recusas que são corretas e não são defeito.

## Princípio

Diagnostique primeiro pelo que é gratuito. Cada autenticação gasta uma tentativa da credencial única do escritório, e várias tentativas seguidas do mesmo lugar já levantaram a verificação humana do portal. Nunca repita uma chamada autenticada que falhou.

## O que não gasta tentativa

Ferramentas do conector:

- `justica_capacidades`: o que a extensão sabe fazer em cada tribunal.
- `justica_credenciais_situacao`: para quais tribunais e sistemas há credencial no cofre, só a presença, nunca o valor.
- `justica_acesso_autenticado_situacao`: se o acesso autenticado está ligado, quais portais estão configurados e quantas tentativas ainda cabem na janela. Consulte antes de qualquer acesso autenticado.
- `justica_auditoria_recente`: o que a extensão fez por último, com o resultado de cada passo.
- `justica_situacao_do_download` e `justica_cobertura_do_processo`: o que já foi baixado e o que falta.

Comandos na máquina do escritório, pasta `packages\mcp-justica`, com o prefixo `.venv\Scripts\`:

- `justica-portal saude`: cofre, sementes repetidas e relógio contra cada portal, sem autenticar.
- `justica-portal ambiente`: onde o programa procura a configuração e o que achou.
- `justica-portal sessao --tribunal TRF2 --sistema eproc`: se a sessão guardada ainda vale, sem gastar tentativa nem código.
- `justica-portal ensaiar-login --tribunal TRF2 --sistema eproc`: abre a tela de entrada, preenche o formulário e confere, SEM clicar em Entrar. Diz qual tela apareceu.
- `justica-portal consulta-publica --tribunal TRF2 --sistema eproc --processo` seguido do número: a tela pública, sem login.
- `justica-portal telas`, `tela` e `estrutura`: mostram telas já gravadas, sem valor de campo, e por isso podem ser coladas na conversa.
- `justica-diagnostico`: diagnóstico geral de campo. Com `--detalhe` ele inclui teor de publicações: nesse caso a saída não deve ser colada no chat.

Troque tribunal, sistema e processo pelos do caso.

## Sintomas comuns

- **A extensão não aparece no Claude**: provavelmente o pacote não foi instalado ou a versão não subiu. Veja a habilidade `atualizar-extensao`.
- **Parou na verificação humana do portal**: quem responde é uma pessoa, na janela aberta. A extensão não resolve, não contorna e não disfarça o desafio. O perfil persistente do navegador guarda a liberação dada pela pessoa.
- **Parou dizendo que o relógio está fora de hora**: acerte o horário do Windows. Veja `segundo-fator`.
- **Código recusado**: `justica-credenciais testar` separa semente errada de relógio errado. Veja `segundo-fator`.
- **"Usuário ou senha inválidos"**: não tente de novo. Veja `cofre-de-credenciais`.
- **Portal fora do ar**: a extensão reconhece página de erro do servidor e para sem gastar tentativa. Se houver prazo vencendo, veja a habilidade `avisos-e-prazos` sobre indisponibilidade.
- **Download parcial**: o download do eproc é assíncrono; peça a situação antes de pedir de novo.

## Antes de concluir

Diga ao advogado o que foi verificado, por qual caminho, e o que ficou sem verificar. "Funcionou" só depois de ver o resultado.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
