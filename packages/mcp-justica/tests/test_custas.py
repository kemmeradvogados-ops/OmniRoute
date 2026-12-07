"""Custas e guias por tribunal (src/justica_mcp/custas.py).

O que se confere e o que o advogado receberia em cada data: o valor que perde a
vigencia sai, o regime novo aparece separado, e nada vira fato sem a marca.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import fields, is_dataclass
from datetime import date

import pytest

from justica_mcp import custas as cu
from justica_mcp.core.guarda_navegacao import GuardaNavegacao


def _textos(obj):
    """Todo texto de uma ficha, descendo pelas estruturas."""
    if isinstance(obj, str):
        yield obj
    elif is_dataclass(obj):
        for f in fields(obj):
            yield from _textos(getattr(obj, f.name))
    elif isinstance(obj, (tuple, list)):
        for x in obj:
            yield from _textos(x)


def _marcas(obj):
    if isinstance(obj, (cu.Fato, cu.Ato, cu.Valor)):
        yield obj.marca
    if is_dataclass(obj):
        for f in fields(obj):
            yield from _marcas(getattr(obj, f.name))
    elif isinstance(obj, (tuple, list)):
        for x in obj:
            yield from _marcas(x)


def _vigentes(r):
    return " | ".join(f"{v['ato']}: {v['valor']}" for v in r["valores_vigentes"])


def _futuros(r):
    return " | ".join(f"{v['ato']}: {v['valor']}" for v in r["a_partir_de"])


# ------------------------------------------------------ toda ficha, por inteiro

@pytest.mark.parametrize("chave", sorted(cu.FICHAS))
def test_toda_ficha_tem_marca_valida_e_o_estilo_da_banca(chave):
    ficha = cu.FICHAS[chave]
    marcas = list(_marcas(ficha))
    assert marcas, chave
    assert set(marcas) <= set(cu.MARCAS), set(marcas) - set(cu.MARCAS)
    for texto in _textos(ficha):
        assert "—" not in texto, (chave, texto)
    for ato in ficha.atos:
        assert not ato.endereco or ato.endereco.startswith("https://"), ato


@pytest.mark.parametrize("chave", sorted(k for k, f in cu.FICHAS.items()
                                         if f.prioridade == 2 and k != "TRT"))
def test_ficha_resumida_e_toda_nao_verificada(chave):
    marcas = set(_marcas(cu.FICHAS[chave]))
    assert marcas == {cu.NAO_VERIFICADO}, marcas
    r = cu.consultar(chave, data=date(2026, 12, 7))
    assert any("Não verificado" in a for a in r["avisos"])


def test_cobre_todos_os_tribunais_da_pesquisa():
    estaduais = {"AC", "AL", "AP", "AM", "BA", "CE", "DFT", "ES", "GO", "MA",
                 "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN",
                 "RS", "RO", "RR", "SC", "SE", "SP", "TO"}
    assert {f"TJ{uf}" for uf in estaduais} <= set(cu.FICHAS)
    assert {f"TRF{n}" for n in range(1, 7)} <= set(cu.FICHAS)
    assert {"TRT1", "TRT", "STJ", "STF"} <= set(cu.FICHAS)


def test_nome_de_pessoa_do_escritorio_nao_entra_no_repositorio_publico():
    tudo = " ".join(t for f in cu.FICHAS.values() for t in _textos(f))
    assert "Aragão" not in tudo and "Carlos" not in tudo


# ------------------------------------------------------ a data decide

def test_rio_valores_de_2026_e_depois_da_virada():
    r = cu.consultar("TJRJ", data=date(2026, 12, 7))
    assert "Apelação (processo eletrônico): R$ 992,38" in _vigentes(r)
    assert all(v["marca"] == cu.TEXTO_LIDO for v in r["valores_vigentes"])
    depois = cu.consultar("tjrj", data=date(2027, 1, 2))
    assert depois["valores_vigentes"] == []
    assert any("perderam a vigência" in a for a in depois["avisos"])


def test_rio_antes_da_portaria_517_nao_usa_os_valores_dela():
    r = cu.consultar("TJRJ", data=date(2026, 2, 1))
    assert "992,38" not in _vigentes(r)
    assert "992,38" in _futuros(r)


def test_justica_federal_troca_de_tabela_em_2027():
    hoje = cu.consultar("TRF2", data=date(2026, 12, 31))
    assert "R$ 1.915,38" in _vigentes(hoje)
    assert "R$ 107.332,80" in _futuros(hoje)
    assert any("regime novo a partir de 01/01/2027" in a for a in hoje["avisos"])
    depois = cu.consultar("TRF2", data=date(2027, 1, 1))
    assert "R$ 1.915,38" not in _vigentes(depois)
    assert "Agravo de Instrumento: R$ 225,00" in _vigentes(depois)


def test_superior_tribunal_troca_de_regime_em_2027():
    hoje = cu.consultar("STJ", data=date(2026, 12, 7))
    assert "Recurso especial: R$ 270,12" in _vigentes(hoje)
    assert "piso R$ 1.325,45" in _futuros(hoje)
    depois = cu.consultar("STJ", data=date(2027, 1, 1))
    assert "270,12" not in _vigentes(depois)
    assert "piso R$ 1.325,45" in _vigentes(depois)
    situacao = {a["nome"]: a["situacao"] for a in depois["atos"]}
    assert situacao["Resolução STJ/GP nº. 7/2025"] == "vencido"


def test_pesquisa_velha_avisa():
    r = cu.consultar("STF", data=date(2027, 8, 1))
    assert any("mais de seis meses" in a for a in r["avisos"])


# ------------------------------------------------------ sistemas e apelidos

def test_sao_paulo_separa_eproc_e_esaj():
    esaj = cu.consultar("TJSP", "esaj", date(2026, 12, 7))
    assert [c["sistema"] for c in esaj["caminhos"]] == ["esaj"]
    assert esaj["caminhos"][0]["juntar_comprovante"]["texto"].startswith("sim")
    eproc = cu.consultar("TJSP", "EPROC", date(2026, 12, 7))
    assert eproc["caminhos"][0]["guia_nasce_no_processo"]["texto"].startswith("sim")
    ambos = cu.consultar("TJSP", data=date(2026, 12, 7))
    assert len(ambos["caminhos"]) == 2


def test_sistema_desconhecido_avisa_e_mostra_o_que_ha():
    r = cu.consultar("TJSP", "pje", date(2026, 12, 7))
    assert len(r["caminhos"]) == 2
    assert any("não tem caminho próprio" in a for a in r["avisos"])


def test_apelidos_e_justica_do_trabalho():
    assert cu.ficha_de("JFRJ") is cu.FICHAS["TRF2"]
    assert cu.ficha_de("trt1") is cu.FICHAS["TRT1"]
    assert cu.ficha_de("TRT15") is cu.FICHAS["TRT"]
    assert cu.ficha_de("TRTX") is None


def test_tribunal_sem_ficha_nao_inventa():
    r = cu.consultar("TSE")
    assert r["achado"] is False
    assert "Não informe valor" in r["aviso"]


def test_toda_resposta_diz_que_nao_e_calculo():
    for chave in cu.FICHAS:
        r = cu.consultar(chave, data=date(2026, 12, 7))
        assert any("Nada aqui é cálculo" in a for a in r["avisos"]), chave


# ------------------------------------------------------ trava de navegacao

@pytest.mark.parametrize("alvo", [
    "Gerar Guia", "Gerar custas", "Nova GRU", "Gerar GRU", "Nova custa",
    "Guia para Apelação", "Guia para Agravo", "Vincular ao evento",
    "Incluir Item de recolhimento", "Incluir condução Oficial de Justiça",
    "Custas Finais", "button#btnGerarGuia",
])
def test_botoes_que_geram_guia_estao_na_trava(alvo):
    assert GuardaNavegacao._termo_de_risco(alvo), alvo


@pytest.mark.parametrize("alvo", ["Custas", "Guias geradas para um processo",
                                  "Consultar Guia"])
def test_ler_a_tela_de_custas_nao_e_barrado_pelo_termo(alvo):
    assert GuardaNavegacao._termo_de_risco(alvo) is None, alvo


# ------------------------------------------------------ pelo conector e pelo terminal

def _ferramenta():
    from justica_mcp import tools

    class _Conector:
        def __init__(self):
            self.ferramentas = {}

        def tool(self, name=None, annotations=None, **_):
            def registrar(funcao):
                self.ferramentas[name] = (funcao, annotations)
                return funcao
            return registrar

    conector = _Conector()
    tools.registrar(conector)
    return conector.ferramentas["justica_custas_do_tribunal"], tools


def test_a_ferramenta_do_conector_responde_pela_data():
    (ferramenta, anotacoes), tools = _ferramenta()
    assert anotacoes.read_only_hint is True
    r = json.loads(asyncio.run(ferramenta(
        tools.CustasInput(tribunal="TRF2", data="2027-01-01"))))
    assert "R$ 225,00" in _vigentes(r)


def test_a_ferramenta_recusa_data_mal_escrita():
    _, tools = _ferramenta()
    with pytest.raises(Exception):
        tools.CustasInput(tribunal="TRF2", data="01/01/2027")


def test_o_comando_do_terminal_nao_pede_configuracao(capsys):
    from justica_mcp import portal

    codigo = portal.main(["custas", "--tribunal", "TJRJ", "--data", "2026-12-07"])
    saida = capsys.readouterr().out
    assert codigo == 0
    assert "Nenhum portal aberto, nenhuma guia gerada, nenhum cálculo feito" in saida
    assert "www3.tjrj.jus.br/grerjweb" in saida
    assert "R$ 992,38" in saida
    assert portal.main(["custas", "--tribunal", "TSE"]) == 1


def test_o_manifesto_declara_a_ferramenta():
    from pathlib import Path

    manifesto = json.loads((Path(__file__).resolve().parents[1] / "conector"
                            / "manifest.json").read_text(encoding="utf-8"))
    assert "justica_custas_do_tribunal" in {t["name"] for t in manifesto["tools"]}
