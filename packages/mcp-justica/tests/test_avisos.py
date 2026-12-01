"""Avisos que mexem em prazo: indisponibilidade (Sao Paulo) e suspensao (Rio).

O material destes testes e REAL, lido dos sites dos tribunais em 01/12/2026, e
nao imitacao: foi imitacao escrita a mao que falhou mais de uma vez nesta
extensao. Os arquivos estao em `tests/dados/avisos/`.

Duas guardas valem mais que as outras, porque erram contra o advogado:

  - fonte informativa NUNCA sai sem o aviso de que nao substitui a publicacao
    oficial;
  - calendario vencido NUNCA sai como atual.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from justica_mcp import avisos as av

DADOS = Path(__file__).resolve().parent / "dados" / "avisos"
HOJE = dt.date(2026, 12, 1)


def _ler(nome: str) -> str:
    return (DADOS / nome).read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def comunicados():
    return av.comunicados_de_indisponibilidade(
        _ler("tjsp_indisponibilidade_2026-12-01.html"))


@pytest.fixture(scope="module")
def capital():
    return _ler("tjrj_capital_2026_texto.txt")


@pytest.fixture(scope="module")
def instancias():
    return _ler("tjrj_instancias_2026_texto.txt")


@pytest.fixture(scope="module")
def nucleo2():
    return _ler("tjrj_nur2_texto.txt")


# ================================================================ Sao Paulo

def test_le_os_dez_comunicados_reais(comunicados):
    assert len(comunicados) == 10, len(comunicados)
    assert comunicados[0]["codigo"] == "84328"
    assert comunicados[0]["url"] == (
        "https://www.tjsp.jus.br/Indisponibilidade/Comunicado"
        "?codigoComunicado=84328&pagina=1"), comunicados[0]["url"]


def test_comunicado_de_sao_paulo_e_fonte_oficial_com_base_normativa(comunicados):
    assert all(c["fonte"] == av.FONTE_OFICIAL for c in comunicados)
    assert "Para os fins do artigo" in comunicados[0]["resumo"], comunicados[0]["resumo"]


@pytest.mark.parametrize("expressao, quantos, primeiro, ultimo", [
    ("27/11/2026", 1, dt.date(2026, 11, 27), dt.date(2026, 11, 27)),
    ("12 e 13/11/2026", 2, dt.date(2026, 11, 12), dt.date(2026, 11, 13)),
    ("27/10 A 04/11/2026", 9, dt.date(2026, 10, 27), dt.date(2026, 11, 4)),
    ("28/12 A 03/01/2027", 7, dt.date(2026, 12, 28), dt.date(2027, 1, 3)),
])
def test_datas_do_aviso(expressao, quantos, primeiro, ultimo):
    """As tres primeiras formas estao na lista real; a quarta e a virada de
    ano, que a mesma regra precisa aguentar."""
    datas = av.datas_do_aviso(expressao)
    assert len(datas) == quantos, datas
    assert datas[0] == primeiro and datas[-1] == ultimo, datas


@pytest.mark.parametrize("expressao", ["semana passada", "", "31/02/2026"])
def test_data_que_nao_se_reconhece_nao_vira_data_inventada(expressao):
    assert av.datas_do_aviso(expressao) == []


def test_traco_colado_na_data(comunicados):
    """Forma real: "21/10/2026– INDISPONIBILIDADE", sem espaco antes do traco."""
    assert av.separar_data_do_titulo("21/10/2026– INDISPONIBILIDADE DO EPROC") == (
        "21/10/2026", "INDISPONIBILIDADE DO EPROC")


def test_periodo_pega_intervalo_que_cruza_o_mes(comunicados):
    outubro = av.comunicados_que_tocam(
        comunicados, dt.date(2026, 10, 1), dt.date(2026, 10, 31))
    titulos = " | ".join(c["assunto"] for c in outubro)
    assert "INDISPONIBILIDADE SEVERA" in titulos, titulos
    assert "SISTEMA EPROC" not in titulos.replace("PORTAL EPROC", ""), titulos


def test_comunicado_sem_data_reconhecida_entra_marcado():
    """Deixa-lo de fora seria concluir sobre o que nao se leu."""
    sem = {"datas": [], "assunto": "X", "expressao_de_data": "", "publicado": "",
           "url": "u", "fonte": av.FONTE_OFICIAL}
    saida = av.comunicados_que_tocam([sem], dt.date(2026, 1, 1), dt.date(2026, 1, 2))
    assert saida and saida[0]["data_reconhecida"] is False, saida


def test_pagina_sem_comunicado_reconhecivel_nao_vira_nao_houve():
    """A GUARDA QUE IMPORTA do lado de Sao Paulo."""
    with pytest.raises(av.AvisoIlegivel) as erro:
        av.ler_indisponibilidades_tjsp(buscar=lambda url, s: "<html>mudou</html>")
    assert "NAO quer dizer que nao houve" in str(erro.value), erro.value


def test_relatorio_de_sao_paulo_diz_a_fonte_e_o_limite(comunicados):
    linhas = av.relatar_indisponibilidades(comunicados)
    assert linhas[0] == av.AVISO_FONTE_OFICIAL
    assert av.AVISO_LISTA_NAO_PROVA in linhas[-1], linhas[-1]


# ============================================================ Rio de Janeiro

def test_data_de_atualizacao_nas_tres_formas_reais(capital, instancias, nucleo2):
    assert av.atualizacao_do_calendario(capital) == dt.date(2026, 11, 16)
    # Com PONTO. So com barra, este calendario atual sairia como "sem data".
    assert av.atualizacao_do_calendario(instancias) == dt.date(2026, 11, 24)
    assert av.atualizacao_do_calendario(nucleo2) == dt.date(2022, 10, 13)


def test_calendario_vencido_e_apontado(capital, nucleo2):
    """A GUARDA QUE IMPORTA do lado do Rio: o 2o Nucleo Regional estava
    parado desde 2022, com regra excepcional de 2020 dentro."""
    assert av.calendario_desatualizado(av.atualizacao_do_calendario(nucleo2), HOJE)
    assert not av.calendario_desatualizado(av.atualizacao_do_calendario(capital), HOJE)
    assert av.calendario_desatualizado(None, HOJE), "sem data e vencido ate prova"


def test_mes_do_calendario_da_capital(capital):
    junho = av.bloco_do_mes(capital, 6)
    assert "05 de junho de 2026" in junho, junho[:300]
    # Citado como veio, sem "corrigir" a palavra partida pela extracao.
    assert "Executiv o TJ" in junho, junho[:600]
    assert "--- folha" not in junho
    assert "meramente informativo" not in junho.lower()


def test_mes_no_calendario_em_ordem_inversa(instancias):
    """O calendario de primeira e segunda instancia vem de Dezembro para
    Janeiro. Recortar "Junho ate Julho" corria ate o fim do arquivo."""
    junho = av.bloco_do_mes(instancias, 6)
    assert "29 de junho de" in junho, junho[:400]
    assert "Teresópolis" not in junho, "o recorte engoliu a secao por comarca"
    assert "\nMaio\n" not in f"\n{junho}\n", "o recorte passou para o mes seguinte"


def test_ultimo_mes_nao_engole_a_secao_por_comarca(instancias):
    janeiro = av.bloco_do_mes(instancias, 1)
    assert janeiro, "janeiro nao foi achado"
    assert "Teresópolis" not in janeiro, janeiro[-300:]


@pytest.mark.parametrize("mes", [0, 13])
def test_mes_invalido_devolve_vazio(capital, mes):
    assert av.bloco_do_mes(capital, mes) == ""


LINKS_REAIS = [
    ("2026", "https://www.tjrj.jus.br/documents/d/portal-conhecimento/"
             "suspensao-prazos-comarca-capital-e-2a-inst_2026_seesc"),
    ("2026", "https://www.tjrj.jus.br/documents/d/portal-conhecimento/"
             "suspensao-prazos-1a-e-2a-instancia_2026_seesc"),
    ("", "https://www.tjrj.jus.br/documents/5736540/6175653/"
         "suspensao-prazos-1a-e-2a-instancia_2021_SEESC.pdf"),
    ("2º NUR", "https://www.tjrj.jus.br/documents/5736540/6175653/calend_2_nurc.pdf"),
    ("10º NUR", "https://www.tjrj.jus.br/documents/5736540/6175653/"
                "calend_10_nurc%20.pdf/accbddeb-84a4-67c3-5d9b-e480745c175d"),
    ("Anos Anteriores", "https://www.tjrj.jus.br/web/portal-conhecimento/"
                        "suspensao-de-prazos-2a-instancia-e-forum-central"),
]


def test_fontes_do_rio_pelo_endereco():
    fontes = av.fontes_de_suspensao_tjrj(LINKS_REAIS)
    tipos = [(f["tipo"], f["ano"], f["nucleo"]) for f in fontes]
    assert ("capital e segunda instancia", 2026, None) in tipos, tipos
    assert ("primeira e segunda instancia", 2026, None) in tipos, tipos
    assert ("primeira e segunda instancia", 2021, None) in tipos, tipos
    assert ("nucleo regional", None, 2) in tipos, tipos
    # O endereco real do 10o tem um espaco codificado no nome. Tem de entrar.
    assert ("nucleo regional", None, 10) in tipos, tipos
    assert len(fontes) == 5, "a pagina de anos anteriores nao e calendario"


def test_toda_fonte_do_rio_e_informativa_mesmo_sem_a_frase_no_pdf(nucleo2):
    """O PDF do 2o Nucleo nao traz a frase "meramente informativo"; quem a diz
    e a pagina. A classificacao vem da pagina, e nao do PDF."""
    assert not av.declara_se_informativo(nucleo2)
    assert all(f["fonte"] == av.FONTE_INFORMATIVA
               for f in av.fontes_de_suspensao_tjrj(LINKS_REAIS))


def test_relatorio_do_rio_avisa_fonte_e_vencimento():
    dados = {"mes": 6, "ano": 2026, "nucleos": [{}], "calendarios": [
        {"tipo": "nucleo regional", "ano": 2026, "atualizado": dt.date(2022, 10, 13),
         "desatualizado": True, "trecho": "x"}]}
    linhas = av.relatar_suspensoes(dados)
    assert linhas[0] == av.AVISO_FONTE_INFORMATIVA
    texto = "\n".join(linhas)
    assert "13/10/2022" in texto and "ATENCAO" in texto, texto
    assert av.AVISO_LISTA_NAO_PROVA in linhas[-1]


# ================================================================== comando

def test_tribunal_sem_leitor_e_recusado(capsys):
    assert av.avisos_do_terminal("tjxx") == 2
    assert "tjsp" in capsys.readouterr().out


def test_o_comando_nao_passa_pelo_preambulo_do_ambiente():
    import inspect

    from justica_mcp import cli

    isentos = inspect.getsource(cli.main).split(
        "if args.comando not in (", 1)[1].split("):", 1)[0]
    assert '"avisos"' in isentos, isentos[:300]


# ======================================================= ferramenta do conector

class _Conector:
    """Captura as ferramentas registradas, para EXECUTA-LAS no teste em vez de
    ler o codigo delas."""

    def __init__(self):
        self.ferramentas = {}

    def tool(self, name=None, annotations=None, **_):
        def registrar(funcao):
            self.ferramentas[name] = funcao
            return funcao
        return registrar


def _ferramenta():
    from justica_mcp import tools

    conector = _Conector()
    tools.registrar(conector)
    return conector.ferramentas["justica_avisos_do_tribunal"], tools.AvisosInput


def _chamar(monkeypatch, **campos):
    import asyncio
    import json

    ferramenta, entrada = _ferramenta()
    return json.loads(asyncio.run(ferramenta(entrada(**campos))))


def test_ferramenta_de_sao_paulo_devolve_fonte_oficial_e_o_limite(monkeypatch, comunicados):
    monkeypatch.setattr(av, "ler_indisponibilidades_tjsp", lambda **k: comunicados)
    r = _chamar(monkeypatch, tribunal="tjsp", de="01/10/2026", ate="31/10/2026")
    assert r["fonte"] == av.FONTE_OFICIAL
    assert r["limite"] == av.AVISO_LISTA_NAO_PROVA
    assuntos = [c["assunto"] for c in r["comunicados"]]
    assert any("SEVERA" in a for a in assuntos), assuntos
    assert not any("SISTEMA EPROC" == a.split("DO ")[-1] for a in assuntos), assuntos


def test_ferramenta_do_rio_nunca_sai_sem_o_aviso_de_fonte_informativa(monkeypatch):
    """A GUARDA QUE IMPORTA NA FERRAMENTA: e por ela que o modelo le o Rio, e
    o modelo so diz ao advogado o que vem escrito na resposta."""
    import datetime as dt

    monkeypatch.setattr(av, "ler_suspensoes_tjrj", lambda mes, ano, **k: {
        "mes": mes, "ano": ano, "nucleos": [{}],
        "calendarios": [{"tipo": "nucleo regional", "ano": ano, "url": "u",
                         "atualizado": dt.date(2022, 10, 13),
                         "desatualizado": True, "trecho": "x"}]})
    r = _chamar(monkeypatch, tribunal="tjrj", mes=6, ano=2026)
    assert r["fonte"] == av.FONTE_INFORMATIVA
    assert r["aviso_da_fonte"] == av.AVISO_FONTE_INFORMATIVA
    assert r["calendarios"][0]["desatualizado"] is True
    assert "2022" in r["aviso_dos_nucleos"]


def test_ferramenta_com_pagina_ilegivel_nao_diz_que_nao_houve(monkeypatch):
    def ilegivel(**k):
        raise av.AvisoIlegivel("NAO quer dizer que nao houve indisponibilidade")

    monkeypatch.setattr(av, "ler_indisponibilidades_tjsp", ilegivel)
    r = _chamar(monkeypatch, tribunal="tjsp")
    assert r["codigo"] == "aviso_ilegivel", r
    assert "Nao conclua" in r["sugestao"], r


def test_ferramenta_recusa_data_mal_escrita_sem_abrir_nada(monkeypatch):
    def nao_devia_ler(**k):
        raise AssertionError("leu a pagina com data invalida")

    monkeypatch.setattr(av, "ler_indisponibilidades_tjsp", nao_devia_ler)
    r = _chamar(monkeypatch, tribunal="tjsp", de="2026-10-01")
    assert r["codigo"] == "data_invalida", r


def test_ferramenta_recusa_tribunal_sem_leitor(monkeypatch):
    r = _chamar(monkeypatch, tribunal="tjmg")
    assert r["codigo"] == "tribunal_sem_leitor_de_avisos", r
