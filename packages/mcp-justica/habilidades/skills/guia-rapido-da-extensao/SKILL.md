---
name: guia-rapido-da-extensao
description: Visão geral da extensão Justiça da Kemmer Advogados, para quem começa a usá-la. Use quando o advogado ou a equipe perguntar "o que a extensão faz", "como uso a extensão", "quais tribunais ela atende", "o que custa tentativa" ou pedir um resumo das ferramentas justica_. Aponta para a habilidade certa de cada assunto.
---

# Guia rápido da extensão Justiça

As regras de operação estão na habilidade `extensao-justica`. Este guia é o mapa.

## Tribunais que a extensão conhece

Superior Tribunal de Justiça, Justiça Federal da 2ª Região, Justiça do Trabalho da 1ª Região, Tribunal de Justiça do Rio de Janeiro e Tribunal de Justiça de São Paulo. Outros tribunais: só consulta por portas nacionais (Diário Nacional, DataJud) e o mapa das telas públicas.

## O que é gratuito e o que gasta tentativa

**Gratuito**, não toca a credencial do escritório: identificar o tribunal e o sistema (`justica_identificar_tribunal`, `justica_resolver_sistema`), consultar e listar andamentos por caminho público (`justica_consultar_processo`, `justica_listar_andamentos`, `justica_verificar_novos_andamentos`), publicações do Diário (`justica_publicacoes_por_oab`, `justica_publicacoes_por_processo`), o que já está guardado na máquina (`justica_consulta_gravada`, `justica_pecas_do_processo`, `justica_ler_peca`, `justica_processos_guardados`, `justica_cobertura_do_processo`), avisos de indisponibilidade e suspensão (`justica_avisos_do_tribunal`), conferência dos arquivos antes do protocolo (`justica_conferir_arquivos`), custas e guias de cada tribunal pela pesquisa de custas (`justica_custas_do_tribunal`) e as ferramentas de situação (`justica_capacidades`, `justica_credenciais_situacao`, `justica_acesso_autenticado_situacao`, `justica_auditoria_recente`, `justica_situacao_do_download`).

**Gasta tentativa** da credencial única: o que exige entrar no portal (`justica_consultar_processo_autenticado`, `justica_ler_peca_no_portal`, `justica_baixar_autos`, `justica_sondar_sistemas`). Antes de qualquer uma, confira `justica_acesso_autenticado_situacao`.

A habilidade `extensao-justica` é a referência final sobre o custo de cada ferramenta; em caso de dúvida, ela manda.

## O que nunca acontece

- Dar ciência, abrir prazo, renunciar prazo: habilidade `ciencia-e-prazos`.
- Protocolar ou assinar: habilidade `conferencia-antes-do-protocolo`.
- Resolver ou contornar verificação humana: quem responde é uma pessoa.
- Repetir uma chamada autenticada que falhou.
- Credencial na conversa: habilidade `cofre-de-credenciais`.

## Onde está cada assunto

| Assunto | Habilidade |
| --- | --- |
| Entrar em cada portal | `acesso-pje`, `acesso-esaj`, `acesso-eproc`, `acesso-portal-de-servicos`, `acesso-stj`, `acesso-stf` |
| Acesso íntegra do eproc | `eproc-codigo-da-integra` |
| Código do autenticador | `segundo-fator` |
| Senha, semente e certificado digital | `cofre-de-credenciais` |
| Intimações e prazos | `ciencia-e-prazos`, `avisos-e-prazos` |
| Algo falhou | `diagnostico-da-extensao` |
| Versão nova | `atualizar-extensao` |
| Protocolo e guias | `conferencia-antes-do-protocolo`, `guias-e-custas` |
| Que sistema usa cada tribunal | `mapa-de-tribunais` |
| Pesquisa de vídeos e manuais | `pesquisa-de-tribunais` |

## Estilo

Ao relatar ao advogado: nº. com ponto, nomes por extenso em vez de siglas, sem o caractere travessão.
