---
name: acesso-stj
description: Superior Tribunal de Justiça, Central do Processo Eletrônico, pela extensão Justiça ou pelo Claude in Chrome. Use antes de qualquer consulta, leitura ou peticionamento no Superior Tribunal de Justiça. Traz o alerta da autenticação de múltiplo fator de 2026, que a extensão ainda não sabe preencher, e o que a Central mostra e não mostra.
---

# Superior Tribunal de Justiça: Central do Processo Eletrônico

Use junto com a habilidade `extensao-justica`.

## Alerta: múltiplo fator ainda não preparado na extensão

Um vídeo oficial do tribunal de 2026 mostra que a Central passou a exigir autenticação de múltiplo fator: primeiro um código enviado por e-mail, para confirmar o endereço; depois um QR code para o aplicativo autenticador; depois o campo "Digite o código de 6 dígitos do seu aplicativo autenticador", com o botão "Verificar Código".

**A extensão ainda não tem o campo do código configurado para este sistema**, e no cofre do escritório o par "STJ / cpe" está sem semente. [Inferência] Um login pela extensão hoje pararia na tela do código, depois de a senha já ter sido enviada, e gastaria a tentativa. Até isso ser resolvido:

1. não use acesso autenticado da extensão no Superior Tribunal de Justiça;
2. o advogado ativa a autenticação no próprio portal, com o aplicativo;
3. a semente vai para o cofre (habilidade `cofre-de-credenciais`, `guardar --so-semente`);
4. a tela nova é medida com `justica-portal ensaiar-login --tribunal STJ --sistema cpe`, que não clica em Entrar, e só então a extensão passa a preenchê-la.

## O que a Central mostra (vídeos oficiais de 2020)

- "Meus processos": tramitando, baixados e arquivados, com filtros e lista em planilha. O processo abre por inteiro, com download de peça e do processo todo em PDF.
- A estrela de favorito inscreve o processo, automaticamente, no aviso por e-mail. Não marque sem o advogado pedir.
- "Minhas petições": todas, aguardando protocolo, protocoladas e rejeitadas, com o motivo da rejeição em "observações". A folha de rosto comprova o envio e, na petição incidental, vale para a contagem de prazo.
- "Minhas publicações" **não são intimações** e não substituem as publicadas no Diário de Justiça eletrônico.

## Peticionar

O fluxo termina em "resumo e envio" e "enviar petição"; a confirmação e o protocolo vão por e-mail. A petição incidental mostra uma lista de tipos com o valor das custas de cada um. Protocolo é sempre do advogado: a extensão não envia petição.

## Antes de concluir

Os vídeos de fluxo são de 2020, anteriores ao múltiplo fator. Diga ao advogado quando uma informação vier deles.

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
