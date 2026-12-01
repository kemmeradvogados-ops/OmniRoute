---
name: atualizar-extensao
description: Como atualizar e reinstalar a extensão Justiça na máquina do escritório (Windows). Use quando houver versão nova, quando o advogado pedir para "atualizar", "instalar de novo", "gerar o pacote", ou quando a extensão não aparecer no Claude depois de uma mudança.
---

# Atualizar a extensão

## Regras

- Um comando por vez, sem juntar dois na mesma linha.
- Comando sem lacuna para preencher: dê o comando pronto.
- No Windows, os comandos da extensão levam o prefixo `.venv\Scripts\`. Sem ele, o PowerShell responde que o termo não é reconhecido.
- Nunca `git pull`, `git clean` nem `git stash`. Antes de `git reset --hard`, sempre `git status`: se houver arquivo modificado (fora da lista "Untracked files"), pare e pergunte, porque o reset apagaria a mudança.
- Os arquivos da lista "Untracked files" (cópias `.bak`, pastas de backup, pacotes antigos) não são tocados pelo reset e podem ficar.

## Passo a passo

Na pasta `packages\mcp-justica`:

1. `git status`
2. `git fetch origin`
3. `git reset --hard origin/` seguido do nome do ramo de trabalho combinado com o advogado
4. Fechar e reabrir o Claude.

O código Python NÃO vai dentro do pacote `.mcpb`: o manifesto aponta para a pasta do projeto e para o Python do ambiente virtual, e a extensão roda o código que estiver em disco (é o que o próprio empacotador diz). Por isso o `git reset` mais reabrir o Claude já bastam para valer o código novo.

## Quando reempacotar

Só quando o manifesto ou o lançador mudam, por exemplo quando entra ferramenta nova. Para saber, logo depois do passo 3: `git diff --stat ORIG_HEAD HEAD -- conector`. Se nada aparecer, não reempacote. Se aparecer:

1. `.venv\Scripts\python.exe scripts\empacotar.py`: gera o pacote e mostra a versão e o número de ferramentas;
2. arrastar o `.mcpb` para o Claude, em Configurações, Extensões, e reabrir o Claude.

O Claude só aceita trocar a extensão por uma versão MAIOR que a instalada.

## Atualizar o plugin de habilidades

Quando as habilidades mudam, no Claude Code, na pasta raiz do repositório, depois do passo 3:

1. `claude plugin marketplace update kemmer-justica`
2. `claude plugin update justica-acesso-tribunais@kemmer-justica`
3. `claude plugin details justica-acesso-tribunais@kemmer-justica`, que mostra a versão instalada e as habilidades.

Se o plugin foi publicado para a organização, a versão nova precisa ser publicada de novo lá, a partir do aplicativo Claude ou de um terminal no computador do escritório.

## Conferir depois

- A resposta do `git reset` mostra a linha "HEAD is now at" e o começo do código da versão. Essa linha é resultado, não comando: não deve ser colada no PowerShell.
- Quando houver reempacotamento, o empacotador mostra a versão e o número de ferramentas. Compare com o que foi combinado.
- No Claude, a ferramenta `justica_capacidades` responde se a extensão está viva.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
