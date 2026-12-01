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
4. `.venv\Scripts\python.exe scripts\empacotar.py`: gera o pacote `.mcpb` e mostra a versão e o número de ferramentas.
5. Arrastar o arquivo `.mcpb` para o Claude e reabrir o Claude.

O Claude só aceita trocar a extensão por uma versão MAIOR que a instalada. Se a versão mostrada no passo 4 for a mesma de antes, a troca não acontece: não houve mudança na extensão, só em documentos ou habilidades, e não é preciso reinstalar.

## Conferir depois

- A resposta do `git reset` mostra a linha "HEAD is now at" e o começo do código da versão. Essa linha é resultado, não comando: não deve ser colada no PowerShell.
- O empacotador mostra a versão e o número de ferramentas. Compare com o que foi combinado.
- No Claude, a ferramenta `justica_capacidades` responde se a extensão está viva.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
