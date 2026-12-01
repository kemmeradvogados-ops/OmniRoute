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
