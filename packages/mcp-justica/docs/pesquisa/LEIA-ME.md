# Pesquisa de vídeos tutoriais

A pesquisa chega em quatro lotes, produzidos em outra conversa. Os lotes 2 a 4
cobrem os tribunais que o mapa nacional ainda não fechou, e é por isso que o
conferidor deve rodar na máquina do escritório: os endereços que ele encontra
precisam ser medidos de uma máquina no Brasil.

## Onde salvar

Salve cada lote nesta pasta, com estes nomes exatos, em UTF-8:

- `videos-tribunais-parte-2.md`
- `videos-tribunais-parte-3.md`
- `videos-tribunais-parte-4.md`

Os arquivos ficam só na máquina; não precisam ir para o repositório.

## Como conferir

Na pasta `packages\mcp-justica`, para o lote 2:

```
.venv\Scripts\python.exe scripts\conferir_pesquisa_videos.py docs\pesquisa\videos-tribunais-parte-2.md
```

O conferidor aponta vídeo com campo faltando, conta quantos são oficiais,
anteriores a 2025 e sem transcrição, separa o endereço anotado no tribunal
errado e imprime a linha pronta para medir os endereços bons. Essa linha não
gasta tentativa nenhuma: só abre telas públicas.

Se ela juntar mais de cinco tribunais, o comando de medição vai pedir
`--confirmo-varredura`. Isso é de propósito: uma varredura larga já fez tribunal
bloquear o endereço de quem a rodou, e o endereço bloqueado seria o do
escritório. Decida antes de acrescentar.

Depois, cole as duas saídas na conversa.
