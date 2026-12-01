"""Conferencia dos arquivos antes do protocolo (src/justica_mcp/conferencia.py).

Arquivos de verdade, gerados no teste: nada de ler a regra no codigo. O que se
confere e o que o advogado veria.
"""

from __future__ import annotations

import io

import pytest

from justica_mcp import conferencia as cf


def _pdf(caminho, paginas=1, pdfa=False, senha=None, enchimento=0):
    from pypdf import PdfWriter
    from pypdf.xmp import XmpInformation

    w = PdfWriter()
    for _ in range(paginas):
        w.add_blank_page(595, 842)
    if pdfa:
        x = XmpInformation.create()
        x.pdfaid_part = "2"
        x.pdfaid_conformance = "B"
        w.xmp_metadata = x
    if enchimento:
        w.add_attachment("enchimento.bin", b"\0" * enchimento)
    if senha:
        w.encrypt(senha)
    buf = io.BytesIO()
    w.write(buf)
    caminho.write_bytes(buf.getvalue())
    return caminho


def _jpg(caminho):
    caminho.write_bytes(b"\xff\xd8\xff\xe0" + b"\0" * 64)
    return caminho


def _mp4(caminho, tamanho=64):
    caminho.write_bytes(b"\0\0\0\x18ftypmp42" + b"\0" * tamanho)
    return caminho


def _um(resultado, i=0):
    return resultado["arquivos"][i]


# ------------------------------------------------------------- conferencia geral

def test_tribunal_sem_regra_faz_so_a_conferencia_geral(tmp_path):
    r = cf.conferir("TJXX", "eproc", [_pdf(tmp_path / "peticao.pdf")])
    assert r["regra"] is None
    assert "Sem regra medida" in r["aviso"]
    assert r["passa"] is True
    assert _um(r)["formato"] == "pdf" and _um(r)["paginas"] == 1


def test_arquivo_ausente_e_vazio_bloqueiam(tmp_path):
    vazio = tmp_path / "vazio.pdf"
    vazio.write_bytes(b"")
    r = cf.conferir("TJXX", "eproc", [tmp_path / "nao-existe.pdf", vazio])
    assert "arquivo não encontrado" in _um(r, 0)["bloqueios"]
    assert "arquivo vazio" in _um(r, 1)["bloqueios"]
    assert r["passa"] is False


def test_o_formato_vem_do_conteudo_e_nao_do_nome(tmp_path):
    falso = _jpg(tmp_path / "peticao.pdf")
    r = cf.conferir("TJXX", "eproc", [falso])
    assert _um(r)["formato"] == "jpg"
    assert any("o nome diz .pdf, mas o conteúdo é JPG" in a for a in _um(r)["alertas"])


def test_pdf_protegido_e_ilegivel(tmp_path):
    protegido = _pdf(tmp_path / "protegido.pdf", senha="segredo")
    quebrado = tmp_path / "quebrado.pdf"
    quebrado.write_bytes(b"%PDF-1.7\nisto nao e um pdf")
    r = cf.conferir("TJXX", "eproc", [protegido, quebrado])
    assert any("protegido por senha" in a for a in _um(r, 0)["alertas"])
    assert "PDF ilegível ou corrompido" in _um(r, 1)["bloqueios"]


# ------------------------------------------------------ regras de fonte oficial

def test_segunda_regiao_tamanho_formato_e_nome(tmp_path):
    grande = _pdf(tmp_path / "Peticao inicial-final_v2.pdf",
                  enchimento=11 * cf.MB)
    video = _mp4(tmp_path / "audiencia.mp4")
    r = cf.conferir("trf2", "EPROC", [grande, video])
    b0 = " | ".join(_um(r, 0)["bloqueios"])
    assert "acima do limite de 10 MB" in b0
    assert "nome com hífen, sublinhado, espaço" in b0
    assert any("formato MP4 não está entre os aceitos" in b
               for b in _um(r, 1)["bloqueios"])
    assert r["regra"]["oficial"] is True
    assert r["passa"] is False


def test_segunda_regiao_arquivo_certo_passa(tmp_path):
    r = cf.conferir("TRF2", "eproc", [_pdf(tmp_path / "PeticaoInicial.pdf"),
                                       _jpg(tmp_path / "Documento1.jpg")])
    assert r["passa"] is True, r


def test_acre_total_pagina_e_nome(tmp_path):
    arquivos = [_pdf(tmp_path / f"Doc{i}.pdf", enchimento=2 * cf.MB + i)
                for i in range(11)]
    arquivos.append(_pdf(tmp_path / "Petição.pdf"))
    r = cf.conferir("TJAC", "esaj", arquivos)
    assert any("acima de 20 MB" in g for g in r["bloqueios_gerais"])
    assert any("KB por página" in b for b in _um(r, 0)["bloqueios"])
    assert any("acento" in b and "cedilha" in b for b in _um(r, 11)["bloqueios"])


def test_jusbr_exige_pdfa_so_no_principal(tmp_path):
    sem = _pdf(tmp_path / "principal.pdf")
    anexo = _pdf(tmp_path / "anexo.pdf")
    r = cf.conferir("TJRJ", "jusbr", [sem, anexo])
    assert "o arquivo principal não se declara PDF/A" in _um(r, 0)["bloqueios"]
    assert _um(r, 1)["passa"] is True
    com = _pdf(tmp_path / "principal-a.pdf", pdfa=True)
    r2 = cf.conferir("TJRJ", "jusbr", [com])
    assert r2["passa"] is True
    assert any("declara PDF/A-2B" in a and "não prova conformidade" in a
               for a in _um(r2)["alertas"])


def test_primeira_regiao_limita_a_quantidade(tmp_path):
    arquivos = [_pdf(tmp_path / f"a{i}.pdf") for i in range(42)]
    r = cf.conferir("TRF1", "pje", arquivos)
    assert any("42 arquivos, acima de 41" in g for g in r["bloqueios_gerais"])


# -------------------------------------------- regras de fonte NAO oficial: avisam

def test_regra_nao_oficial_avisa_e_nao_bloqueia(tmp_path):
    grande = _pdf(tmp_path / "Peticao.pdf", enchimento=12 * cf.MB)
    r = cf.conferir("TJRJ", "eproc", [grande])
    assert _um(r)["bloqueios"] == []
    assert r["passa"] is True
    assert any("acima do limite de 11 MB" in a and "fonte não oficial" in a
               for a in _um(r)["alertas"])
    assert "NÃO oficial" in r["aviso"]


def test_no_rio_video_tem_limite_proprio(tmp_path):
    video = _mp4(tmp_path / "video.mp4", tamanho=20 * cf.MB)
    r = cf.conferir("TJRJ", "eproc", [video])
    assert not any("11 MB" in a for a in _um(r)["alertas"]), _um(r)["alertas"]


def test_justica_do_trabalho_vale_para_qualquer_regiao(tmp_path):
    assert cf.regra_para("TRT1", "pje") is cf.REGRAS[("TRT", "pje")]
    assert cf.regra_para("trt15", "PJE") is cf.REGRAS[("TRT", "pje")]


# ------------------------------------------------------------ toda regra tem fonte

@pytest.mark.parametrize("chave", sorted(cf.REGRAS))
def test_toda_regra_tem_fonte_e_o_estilo_da_banca(chave):
    regra = cf.REGRAS[chave]
    assert len(regra.fonte) > 20, chave
    textos = [regra.fonte, *regra.observacoes]
    assert not any("—" in t for t in textos), chave


def test_terminal_diz_que_nao_abre_portal(tmp_path, capsys):
    codigo = cf.conferir_do_terminal("TRF2", "eproc", [_pdf(tmp_path / "Ok.pdf")])
    saida = capsys.readouterr().out
    assert codigo == 0
    assert "Nenhum portal aberto, nenhuma tentativa gasta" in saida
    assert "[PASSA] Ok.pdf" in saida


# ------------------------------------------------- pelo conector e pelo terminal

def test_a_ferramenta_do_conector_confere_de_verdade(tmp_path):
    import asyncio
    import json

    from justica_mcp import tools

    class _Conector:
        def __init__(self):
            self.ferramentas = {}

        def tool(self, name=None, annotations=None, **_):
            def registrar(funcao):
                self.ferramentas[name] = funcao
                return funcao
            return registrar

    conector = _Conector()
    tools.registrar(conector)
    ferramenta = conector.ferramentas["justica_conferir_arquivos"]
    entrada = tools.ConferirArquivosInput(
        tribunal="TRF2", sistema="eproc",
        arquivos=[str(_pdf(tmp_path / "Peticao inicial.pdf"))])
    r = json.loads(asyncio.run(ferramenta(entrada)))
    assert r["passa"] is False
    assert any("espaço" in b for b in r["arquivos"][0]["bloqueios"])


def test_o_comando_do_terminal_confere_sem_pedir_configuracao(tmp_path, capsys):
    from justica_mcp import portal

    arquivo = _pdf(tmp_path / "Peticao.pdf")
    codigo = portal.main(["conferir-arquivos", "--tribunal", "TRF2",
                          "--sistema", "eproc", str(arquivo)])
    assert codigo == 0
    assert "[PASSA] Peticao.pdf" in capsys.readouterr().out


def test_arquivo_pequeno_aparece_em_kb(tmp_path, capsys):
    """Primeira execucao no escritorio, 01/12/2026: o icone de 5 KB saiu como
    '0.0 MB'."""
    assert cf.tamanho_legivel(5 * cf.KB) == "5 KB"
    assert cf.tamanho_legivel(10) == "1 KB"
    assert cf.tamanho_legivel(3 * cf.MB) == "3.00 MB"
    cf.conferir_do_terminal("TRF2", "eproc", [_jpg(tmp_path / "Foto.jpg")])
    saida = capsys.readouterr().out
    assert "0.0 MB" not in saida and "Foto.jpg  1 KB" in saida
