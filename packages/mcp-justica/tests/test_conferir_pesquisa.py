"""O conferidor dos arquivos da pesquisa de videos.

A pesquisa vem de outra sessao de inteligencia artificial, e nada dela entra em
habilidade sem passar pela tela do portal. O conferidor e a ponte, e a regra
que ele nao pode perder e a do vazamento: quem diz de que tribunal e um
endereco e o proprio endereco, nunca o titulo da secao onde ele foi anotado.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import conferir_pesquisa_videos as cpv  # noqa: E402

AMOSTRA = """# Parte 1

## Tribunal de Justiça do Tocantins

### Consulta pública

#### Video particular, anotado no Tocantins com endereco de Sao Paulo
- Endereço: https://www.youtube.com/watch?v=aaaa
- Canal, e se é oficial (sim ou não): Canal Particular, não
- Data de publicação (se anterior a 2025, avisar): 2023, anterior a 2025
- Sistema e grau mostrados na tela: eproc, primeiro grau
- Fala de verificação em duas etapas? Como?: não
- Passos, numerados, com o minuto de cada um: 1. abrir a consulta (0:10)
- Botões, menus, abas e campos citados, com o nome exato: Consultar
- Endereços de página que aparecem na tela: https://eproc-consulta.tjsp.jus.br/consulta_1g/externo_controlador.php
- Observações e [Não verificado]: Transcrição indisponível

#### Video oficial do Tocantins
- Endereço: https://youtu.be/bbbb
- Canal, e se é oficial (sim ou não): Tribunal de Justiça do Tocantins, sim
- Data de publicação (se anterior a 2025, avisar): 2025
- Sistema e grau mostrados na tela: eproc, primeiro grau
- Fala de verificação em duas etapas? Como?: sim, aplicativo autenticador
- Passos, numerados, com o minuto de cada um: 1. pesquisa (0:20)
- Botões, menus, abas e campos citados, com o nome exato: Pesquisar
- Endereços de página que aparecem na tela: https://eproc1g.tjto.jus.br/eproc/externo_controlador.php?acao=processo_consulta_publica e http://eproc1g.tjto.jus.br/inseguro e https://www.cnj.jus.br/pagina
- Observações e [Não verificado]: nada

## Tribunal de Justiça do Pará

### Login

#### Video com campos faltando
- Endereço: https://youtu.be/cccc
- Canal, e se é oficial (sim ou não): Outro canal, não
"""


@pytest.fixture
def relatorio():
    return cpv.conferir(AMOSTRA)


def test_le_os_tres_videos(relatorio):
    assert relatorio["videos"] == 3, relatorio


def test_vazamento_e_apontado_e_nao_vira_medicao(relatorio):
    """A GUARDA QUE IMPORTA.

    Endereco de Sao Paulo anotado na secao do Tocantins. Se virasse argumento
    de medicao, ele mediria Sao Paulo; se virasse "medir para tjto", seria
    recusado; o que nao pode e sumir calado nem entrar no lugar errado.
    """
    assert relatorio["vazamentos"] == [(
        "tjto", "tjsp",
        "https://eproc-consulta.tjsp.jus.br/consulta_1g/externo_controlador.php")]
    assert not any("tjsp.jus.br" in par for par in relatorio["medir"]), relatorio["medir"]


def test_endereco_bom_vira_argumento_pronto(relatorio):
    assert relatorio["medir"] == [
        "tjto=https://eproc1g.tjto.jus.br/eproc/externo_controlador.php"
        "?acao=processo_consulta_publica"], relatorio["medir"]


def test_endereco_sem_https_e_recusado_com_motivo(relatorio):
    recusados = dict(relatorio["recusados"])
    assert "https" in recusados.get("http://eproc1g.tjto.jus.br/inseguro", ""), recusados


def test_endereco_sem_tribunal_fica_fora_do_mapa(relatorio):
    assert "https://www.cnj.jus.br/pagina" in relatorio["fora_do_mapa"], relatorio


def test_endereco_do_proprio_video_nao_conta_como_tela(relatorio):
    tudo = (relatorio["medir"] + relatorio["fora_do_mapa"]
            + [u for u, _ in relatorio["recusados"]])
    assert not any("youtu" in u for u in tudo), tudo


def test_conta_o_que_pesa_na_confianca(relatorio):
    assert relatorio["oficiais"] == 1, relatorio
    assert relatorio["antigos"] == 1, relatorio
    assert relatorio["sem_transcricao"] == 1, relatorio


def test_campo_faltando_e_apontado(relatorio):
    """Falta de campo nao pode passar por informacao."""
    titulos = dict(relatorio["incompletos"])
    faltam = titulos.get("Video com campos faltando", [])
    assert "passos" in faltam and "verificacao em duas etapas" in faltam, titulos


def test_video_completo_nao_e_acusado(relatorio):
    """O lado que a primeira versao nao conferia. O rotulo pedido comeca com
    "Fala de verificacao...", e a conferencia pelo comeco do rotulo acusava os
    videos completos. Falso alarme constante ensina a ignorar o alarme."""
    acusados = [titulo for titulo, _ in relatorio["incompletos"]]
    assert acusados == ["Video com campos faltando"], acusados


@pytest.mark.parametrize("titulo, sigla", [
    ("Tribunal de Justiça do Pará", "tjpa"),
    ("Tribunal de Justiça do Paraná", "tjpr"),
    ("Tribunal de Justiça de Mato Grosso do Sul", "tjms"),
    ("Tribunal de Justiça de Mato Grosso", "tjmt"),
    ("Tribunal de Justiça do Distrito Federal e dos Territórios", "tjdft"),
    ("Tribunal de Justiça do Rio de Janeiro: Portal de Serviços e eproc", "tjrj"),
    ("Tribunal de Justiça do Acre, guia para advogados", "tjac"),
    # O caso que distingue: titulo com sigla no lugar do estado. Procurar o
    # nome em qualquer lugar acharia "para", a preposicao, e diria Para.
    # O certo e nao saber, e deixar o endereco decidir.
    ("Tribunal de Justiça do RJ, passo a passo para advogados", None),
    ("Tribunal Regional Federal da 2ª Região", "trf2"),
    ("Tribunal Regional do Trabalho da 15ª Região", "trt15"),
    ("Consulta pública", None),
])
def test_sigla_do_titulo(titulo, sigla):
    """"Para", o estado, nao pode ser confundido com "para", a preposicao."""
    assert cpv.sigla_do_titulo(titulo) == sigla


def test_sem_arquivo_recusa():
    assert cpv.main([]) == 2


# ===================================================== trechos reais do lote 1
#
# Recortados do arquivo da pesquisa entregue em 01/12/2026. Foi lendo este
# formato real que tres defeitos do conferidor apareceram, antes de qualquer
# lote passar por ele.

LOTE_1 = """# Videos tutoriais
## 2. Tribunal de Justiça de São Paulo: e-SAJ e eproc
### 2.6 Painel do advogado: intimações, citações, prazos e expedientes
#### Painel do Advogado (arquivo do tribunal)
- Endereço: https://www.tjsp.jus.br/download/EPROC/ManuaisPublicoExterno/Videos/1-2-EPROC-ADV-PORTAL-Do-Painel-do-Advogado_16_12_2025-LEGENDADA.mp4
- Canal, e se é oficial (sim ou não): Tribunal de Justiça de São Paulo. Oficial: sim.
- Data de publicação (se anterior a 2025, avisar): 16 de dezembro de 2025
- Sistema e grau mostrados na tela: eproc do Tribunal de Justiça de São Paulo.
- Fala de verificação em duas etapas? Como? Não aparece nos quadros vistos.
- Passos, numerados, com o minuto de cada um:
  1. (0:12) Tela "Painel do Advogado".
- Botões, menus, abas e campos citados, com o nome exato: "Painel do Advogado"
- Endereços de página que aparecem na tela: A barra de endereços mostra um endereço do eproc de primeiro grau do tribunal, ilegível no tamanho capturado [Não verificado].
- Observações e [Não verificado]: Transcrição: Transcrição indisponível (vídeo fora do YouTube).

Localizados e não assistidos:
- "Pós Cadastro no EPROC", canal Joyce Oliveira, https://www.youtube.com/watch?v=eLIgDMJXcCU
- Vídeo oficial "Consulta Processual", fora do YouTube: https://www.tjsp.jus.br/Download/EPROC/ManuaisPublicoExterno/Videos/3.1-EPROC-CIDADAO-PORTAL-TJSP-Consulta-Processual_26.01.2026.mp4

## 3. Tribunal Regional Federal da 2ª Região e Seção Judiciária do Rio de Janeiro: eproc
### 3.2 Cadastro ou credenciamento do advogado
#### Tutorial cadastramento de advogado
- Endereço: https://static.trf2.jus.br/nas-internet/video/e-proc/cadastro-de-advogado.mp4
- Canal, e se é oficial (sim ou não): Tribunal Regional Federal da 2ª Região. Oficial: sim.
- Data de publicação (se anterior a 2025, avisar): Postado na página do tribunal em 8 de maio de 2025
- Sistema e grau mostrados na tela: eproc da 2ª Região.
- Fala de verificação em duas etapas? Como? Não aparece nos quadros vistos.
- Passos, numerados, com o minuto de cada um:
  1. (0:25) Texto: acesse https://eproc.trf2.jus.br/
- Botões, menus, abas e campos citados, com o nome exato: "Salvar"
- Endereços de página que aparecem na tela: https://eproc.trf2.jus.br/ ; https://eproc.jfrj.jus.br ; https://eproc.jfes.jus.br ; eproc@trf2.jus.br (todos escritos na tela)
- Observações e [Não verificado]: Transcrição: Transcrição indisponível (vídeo fora do YouTube).

## 1. Tribunal de Justiça do Rio de Janeiro: Portal de Serviços e eproc
### 1.17 Acompanhamento automático: avisos por correio eletrônico, push
#### Como utilizar o serviço PUSH no portal de serviços do TJRJ?
- Endereço: https://www.youtube.com/watch?v=JMliI6HIwoI
- Canal, e se é oficial (sim ou não): Direito na Prática. Oficial: não.
- Data de publicação (se anterior a 2025, avisar): 17 de jan. de 2023. ATENÇÃO: vídeo anterior a 2025.
- Sistema e grau mostrados na tela: Portal de Serviços do Tribunal de Justiça do Rio de Janeiro, serviço PUSH.
- Fala de verificação em duas etapas? Como? Não fala (vídeo de 2023).
- Passos, numerados, com o minuto de cada um:
  1. (0:05) No site do tribunal, ir em "serviços".
- Botões, menus, abas e campos citados, com o nome exato: "push"
- Endereços de página que aparecem na tela: Nenhum endereço é falado.
- Observações e [Não verificado]: Transcrição: legenda automática.

Localizados e não assistidos:
- Página "Vídeos Tutoriais" da plataforma +Acordo, no site do tribunal (tjrj.jus.br/advogado/servicos/mais-acordo/videos-tutoriais). Vista só no resultado de busca; a página não foi aberta. (fonte oficial)

## 6. Referência: eproc de Santa Catarina (lista inicial)
### 6.3 Login: usuário e senha, certificado digital, gov.br, Jus.br
#### Jus Postulandi - Como acessar o sistema eproc
- Endereço: https://www.youtube.com/watch?v=9464_ai50N4
- Canal, e se é oficial (sim ou não): Tribunal de Justiça de Santa Catarina - TJSC. Oficial: sim.
- Data de publicação (se anterior a 2025, avisar): 21 de set. de 2023. ATENÇÃO: vídeo anterior a 2025.
- Sistema e grau mostrados na tela: eproc de primeiro grau do Tribunal de Justiça de Santa Catarina.
- Fala de verificação em duas etapas? Como? Não fala (vídeo de 2023).
- Passos, numerados, com o minuto de cada um:
  1. (0:09) Acesso pelo link direto eproc1g.tjsc.jus.br ou pelo portal tjsc.jus.br.
- Botões, menus, abas e campos citados, com o nome exato: "painel jus postulandi"
- Endereços de página que aparecem na tela: eproc1g.tjsc.jus.br ; tjsc.jus.br (falados)
- Observações e [Não verificado]: Transcrição: legenda automática.
"""


@pytest.fixture
def lote1():
    return cpv.conferir(LOTE_1)


def test_arquivo_do_proprio_video_nao_vira_endereco_de_tela(lote1):
    """Os videos oficiais de Sao Paulo e da 2a Regiao ficam fora do YouTube.
    O endereco do proprio video e as listas de "nao assistidos" trazem
    arquivos .mp4 do tribunal, e nada disso e tela de portal."""
    tudo = lote1["medir"] + lote1["fora_do_mapa"] + [u for u, _ in lote1["recusados"]]
    assert not any(".mp4" in u for u in tudo), tudo
    assert not any("youtube" in u for u in tudo), tudo


def test_pagina_citada_fora_do_campo_de_tela_nao_e_medida(lote1):
    """O que distingue ler SO o campo: uma pagina do tribunal citada na lista
    de nao assistidos, sem https, e que ninguem viu aberta. Ela nao e tela de
    video nenhum, e nao pode virar endereco a medir."""
    tudo = (lote1["medir"] + lote1["fora_do_mapa"]
            + [u for u, _ in lote1["recusados"]]
            + [u for _a, _b, u in lote1["vazamentos"]])
    assert not any("mais-acordo" in u for u in tudo), tudo


def test_endereco_escrito_em_passo_nao_e_o_campo_de_tela(lote1):
    """O passo fala de https://eproc.trf2.jus.br/, mas o que vale e o campo
    proprio. Aqui os dois coincidem; o teste e que o endereco entra UMA vez."""
    trf2 = [p for p in lote1["medir"] if p.startswith("trf2=")]
    assert trf2 == ["trf2=https://eproc.trf2.jus.br/"], lote1["medir"]


def test_secoes_da_regiao_nao_sao_vazamento(lote1):
    """A secao da 2a Regiao cobre o tribunal e as secoes judiciarias. O video
    oficial mostra os tres enderecos como parte do mesmo acesso."""
    assert lote1["vazamentos"] == [], lote1["vazamentos"]
    assert "jfrj=https://eproc.jfrj.jus.br" in lote1["medir"], lote1["medir"]
    assert "jfes=https://eproc.jfes.jus.br" in lote1["medir"], lote1["medir"]


def test_correio_eletronico_nao_vira_endereco(lote1):
    tudo = " ".join(lote1["medir"] + lote1["fora_do_mapa"])
    assert "eproc@" not in tudo and "https://trf2.jus.br" not in tudo, tudo


def test_endereco_sem_esquema_e_lido(lote1):
    """O material escreve "eproc1g.tjsc.jus.br", sem https."""
    assert "tjsc=https://eproc1g.tjsc.jus.br" in lote1["medir"], lote1["medir"]
    assert "tjsc=https://tjsc.jus.br" in lote1["medir"], lote1["medir"]


def test_campo_sem_endereco_nao_inventa_endereco(lote1):
    """"A barra de enderecos mostra um endereco ilegivel" nao e endereco."""
    assert not any(p.startswith("tjsp=") for p in lote1["medir"]), lote1["medir"]


@pytest.mark.parametrize("titulo, esperadas", [
    ("Tribunal Regional Federal da 2ª Região e Seção Judiciária do Rio de Janeiro: eproc",
     {"trf2", "jfrj", "jfes"}),
    ("Seção Judiciária do Espírito Santo", {"jfes"}),
    ("Tribunal de Justiça de São Paulo: e-SAJ e eproc", {"tjsp"}),
    ("Jus.br, consulta processual unificada", set()),
])
def test_siglas_que_o_titulo_cobre(titulo, esperadas):
    assert cpv.siglas_do_titulo(titulo) == esperadas


def test_linha_de_medicao_no_windows_traz_o_ambiente_virtual():
    """O erro de 01/12/2026: `justica-portal` solto nao existe no PowerShell."""
    linha = cpv.linha_de_medicao(["tjba=https://eproc1g.tjba.jus.br/x"], windows=True)
    assert linha.startswith(".venv\\Scripts\\justica-portal mapear-tribunais"), linha
    assert "--endereco tjba=https://eproc1g.tjba.jus.br/x" in linha


def test_linha_de_medicao_nao_confirma_varredura_por_conta_propria():
    """Confirmar varredura larga e ato de quem le o aviso, nao do script."""
    linha = cpv.linha_de_medicao([f"tj{x}=https://a.tj{x}.jus.br" for x in "abcdefg"],
                                 windows=True)
    assert "--confirmo-varredura" not in linha


@pytest.mark.parametrize("codificacao", ["utf-8", "utf-8-sig", "cp1252"])
def test_arquivo_salvo_em_qualquer_codificacao_comum_e_lido(tmp_path, codificacao):
    arq = tmp_path / "lote.md"
    arq.write_text("## Tribunal de Justiça do Pará\n", encoding=codificacao)
    assert cpv.ler_arquivo(arq).lstrip("﻿").startswith("## Tribunal de Justiça do Pará")


def test_arquivo_ausente_explica_sem_erro_tecnico(tmp_path, capsys):
    """Visto em 01/12/2026 na maquina do escritorio: o lote ainda nao estava
    salvo e o conferidor despejou um FileNotFoundError inteiro."""
    ausente = tmp_path / "videos-tribunais-parte-2.md"
    assert cpv.main([str(ausente)]) == 2
    saida = capsys.readouterr().out
    assert "Nao achei o arquivo" in saida
    assert "LEIA-ME" in saida


# Partes 1 a 3, recebidas em 01/12/2026. Trechos reais, com o titulo do video
# e o tribunal mantidos; nenhum dado de processo.
PARTE_3 = """
## 1. Tribunal Regional Federal da 1ª Região e seções judiciárias

### 1.1 Consulta pública, sem login

#### Como consultar seu processo contra o INSS no PJE do TRF 1.
- Endereço: https://www.youtube.com/watch?v=Aff7LrV_Dcw
- Canal, e se é oficial (sim ou não): julianoleiteadv (youtube.com/@julianoleiteadv). Oficial: não.
- Data de publicação (se anterior a 2025, avisar): 19 de jun. de 2023. ATENÇÃO: vídeo anterior a 2025.
- Sistema e grau mostrados na tela: Consulta pública do Processo Judicial Eletrônico da Justiça Federal da 1ª Região, primeiro grau, sem login.
- Fala de verificação em duas etapas? Como? Não fala (vídeo de 2023).
- Passos, numerados, com o minuto de cada um:
  1. (2:13) Clicar em "consulta processual", que é a consulta pública.
- Botões, menus, abas e campos citados, com o nome exato: "consulta processual" [como falado, Não verificado]
- Endereços de página que aparecem na tela: A descrição do vídeo traz um endereço de consulta pública que começa por pje1g.trf1.jus.br/consultapub (truncado na leitura) [Não verificado].
- Observações e [Não verificado]: Duração: 3:26.

## 2. Tribunal Regional Federal da 3ª Região e seções judiciárias de São Paulo e de Mato Grosso do Sul

### 2.10 Baixar peças e o processo completo

#### Vídeo tutorial - Como efetuar download do processo em PDF (título na página do tribunal)
- Endereço: https://www.trf3.jus.br/documentos/dpje/videos-tutoriais/Video_tutorial_-_Como_efetuar_download_do_processo_em_PDF.mp4
- Canal, e se é oficial (sim ou não): Tribunal Regional Federal da 3ª Região. Oficial: sim.
- Data de publicação (se anterior a 2025, avisar): sem data no vídeo.
- Sistema e grau mostrados na tela: Processo Judicial Eletrônico da Justiça Federal da 3ª Região.
- Fala de verificação em duas etapas? Como? Não aparece.
- Passos, numerados, com o minuto de cada um:
  1. (0:05) Tela "Quadro de avisos".
- Botões, menus, abas e campos citados, com o nome exato: "Quadro de avisos"
- Endereços de página que aparecem na tela: pje1g.trf3.jus.br (lido, em baixa nitidez, na janela de download) [Não verificado]
- Observações e [Não verificado]: Duração: 0:43.
"""

PARTE_1_CORTADO = """
## 1. Tribunal de Justiça do Rio de Janeiro

### 1.1 Consulta pública

#### Video de exemplo do Rio
- Endereço: https://www.youtube.com/watch?v=exemplo00001
- Canal, e se é oficial (sim ou não): canal particular. Oficial: não.
- Data de publicação (se anterior a 2025, avisar): 2025
- Sistema e grau mostrados na tela: Portal de Serviços.
- Fala de verificação em duas etapas? Como? Não fala.
- Passos, numerados, com o minuto de cada um:
  1. (0:10) Abrir o portal.
- Botões, menus, abas e campos citados, com o nome exato: nenhum
- Endereços de página que aparecem na tela: A descrição do vídeo traz um endereço que começa por https://portaltj.tjrj.j (cortado na tela) [Não verificado].
- Observações e [Não verificado]: nenhuma.
"""


def test_campo_em_pergunta_sem_dois_pontos_conta_como_presente():
    """Acusou 95 dos 108 videos das partes 1 a 3 como incompletos."""
    relatorio = cpv.conferir(PARTE_3)
    assert relatorio["videos"] == 2
    assert relatorio["incompletos"] == []


def test_endereco_truncado_nao_vai_para_a_medicao():
    relatorio = cpv.conferir(PARTE_3)
    assert relatorio["cortados"] == ["https://pje1g.trf1.jus.br/consultapub"]
    assert relatorio["medir"] == ["trf3=https://pje1g.trf3.jus.br"]


def test_endereco_cortado_no_meio_do_dominio_e_separado():
    relatorio = cpv.conferir(PARTE_1_CORTADO)
    assert relatorio["cortados"] == ["https://portaltj.tjrj.j"]
    assert relatorio["fora_do_mapa"] == []
    assert relatorio["medir"] == []


def test_rotulo_com_dois_pontos_nao_vira_pergunta():
    assert cpv.campo_da_linha(
        "- Canal, e se é oficial (sim ou não): Fulano. Oficial: não. Por quê?"
    )[0] == "Canal, e se é oficial (sim ou não)"
    assert cpv.campo_da_linha(
        "- Fala de verificação em duas etapas? Como? Sim. Em 2: ativação"
    )[0] == "Fala de verificação em duas etapas? Como?"
