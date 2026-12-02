---
name: eproc-codigo-da-integra
description: Complemento da extensao-justica para o eproc. Use ao ler processo do eproc (pela extensão Justiça ou pelo Claude in Chrome) quando o processo abre sem liberar documentos; clicar em Acesso íntegra do processo e pedir ao advogado o código do autenticador.
---

# eproc: acesso à íntegra dos autos

Use junto com a habilidade `extensao-justica` sempre que for ler um processo do eproc (Justiça Federal da 2ª Região, Tribunal de Justiça do Rio de Janeiro ou outro tribunal no eproc), pela extensão ou pelo Claude in Chrome. Esta habilidade não substitui a `extensao-justica`: acrescenta a ela a regra abaixo.

Dica do advogado Carlos Aragão, registrada em 30 de novembro de 2026.

## Quando aplicar

O eproc abre o processo, mas não libera os documentos: o evento aparece sem link, só com parte dos anexos (por exemplo, só o ANEXO2 de uma petição) ou com "Evento não gerou documento" onde deveria haver peça. Isso costuma ser falta de acesso aos autos, e não ausência da peça.

## Procedimento

1. Abra o processo pela **pesquisa rápida** (campo "Número do processo" no topo da tela). Nunca monte o endereço à mão: endereço sem a assinatura (hash) do sistema é recusado com "Link sem assinatura" e derruba a sessão do advogado.
2. Na tela do processo, no quadro **Ações**, clique em **"Acesso íntegra do processo"**.
3. Na tela que pede o **código do autenticador** (segundo fator), pare e peça ao advogado que o digite. O código é dele: nunca digite, adivinhe ou reaproveite esse código.
4. Depois que o advogado confirmar, volte à lista de eventos: os documentos passam a abrir normalmente. Leia cada peça pelo texto da página ou, quando for PDF no visualizador do Chrome, pela imagem da tela.

Se o quadro Ações não mostrar mais o botão "Acesso íntegra do processo", a íntegra já está liberada nesta sessão. Se mesmo assim a peça não aparecer, o mais provável é documento restrito ou ato lançado sem documento, e não falta de acesso.

Nas corridas de `justica_baixar_autos` no eproc, a própria extensão já faz esse caminho (clica em "Acesso integra do processo" e preenche o código pelo cofre). A regra acima vale para a leitura assistida pelo Chrome.

## Antes de concluir

Nunca diga que o processo não tem determinada peça, ou que o documento não está disponível, sem antes ter tentado o acesso à íntegra. Se ainda assim a peça não aparecer, diga o que foi tentado e o que faltou.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
