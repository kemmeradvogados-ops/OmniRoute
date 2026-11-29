"""A fonte do documento: arquivo em disco ou bytes que nunca foram gravados.

Escritos em 28/11/2026, com a leitura de peca SEM baixar. O que estes testes
guardam nao e a conveniencia de aceitar bytes: e que exista UM caminho. Esta
semana mostrou tres vezes o preco do caminho duplicado, e o pior deles foi a
classe `.text-danger`, que o gravador de telas conhecia e os dois leitores ao
vivo nao, custando duas autenticacoes sem que o motivo chegasse a quem podia
agir sobre ele.
"""

import io

import pytest


def _pdf_de_uma_folha(texto: str = "") -> bytes:
    """Um PDF de verdade, feito em memoria, sem tocar o disco."""
    from pypdf import PdfWriter

    escritor = PdfWriter()
    escritor.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    escritor.write(buffer)
    return buffer.getvalue()


def test_peca_em_memoria_recusa_caminho():
    """Receber um caminho aqui seria o engano que apaga a diferenca."""
    from pathlib import Path

    from justica_mcp.fonte import PecaEmMemoria

    with pytest.raises(TypeError):
        PecaEmMemoria(Path("/tmp/qualquer.pdf"))


def test_o_resumo_sai_uma_vez_e_depende_do_conteudo():
    from justica_mcp.fonte import PecaEmMemoria

    uma = PecaEmMemoria(b"conteudo A")
    outra = PecaEmMemoria(b"conteudo B")
    igual = PecaEmMemoria(b"conteudo A")

    assert uma.digest == uma.digest, "o resumo precisa ser estavel"
    assert uma.digest == igual.digest, "mesmo conteudo, mesma chave"
    assert uma.digest != outra.digest


def test_identidade_separa_memoria_de_disco(tmp_path):
    from justica_mcp.fonte import PecaEmMemoria, identidade

    arquivo = tmp_path / "peca.pdf"
    arquivo.write_bytes(b"conteudo A")

    do_disco = identidade(arquivo)
    da_memoria = identidade(PecaEmMemoria(b"conteudo A"))
    assert do_disco != da_memoria, (
        "mesmo conteudo em disco e em memoria sao fontes diferentes, e a "
        "chave do cache precisa dizer isso")
    assert "peca.pdf" in do_disco
    assert da_memoria.startswith("memoria|")


def test_a_entrada_do_pypdf_abre_dos_dois_jeitos(tmp_path):
    from pypdf import PdfReader

    from justica_mcp.fonte import PecaEmMemoria, entrada_pypdf

    dados = _pdf_de_uma_folha()
    arquivo = tmp_path / "peca.pdf"
    arquivo.write_bytes(dados)

    assert len(PdfReader(entrada_pypdf(arquivo)).pages) == 1
    assert len(PdfReader(entrada_pypdf(PecaEmMemoria(dados))).pages) == 1


def test_a_entrada_do_pdfium_abre_dos_dois_jeitos(tmp_path):
    pdfium = pytest.importorskip("pypdfium2")

    from justica_mcp.fonte import PecaEmMemoria, entrada_pdfium

    dados = _pdf_de_uma_folha()
    arquivo = tmp_path / "peca.pdf"
    arquivo.write_bytes(dados)

    for fonte in (arquivo, PecaEmMemoria(dados)):
        documento = pdfium.PdfDocument(entrada_pdfium(fonte))
        try:
            assert len(documento) == 1
        finally:
            documento.close()


def test_a_leitura_de_texto_aceita_peca_em_memoria(tmp_path):
    """O mesmo PDF, lido de disco e de memoria, da o mesmo desfecho."""
    from justica_mcp.fonte import PecaEmMemoria
    from justica_mcp.pecas import texto_das_folhas

    dados = _pdf_de_uma_folha()
    arquivo = tmp_path / "peca.pdf"
    arquivo.write_bytes(dados)

    do_disco = texto_das_folhas(arquivo, 1, 1, ocr=False)
    da_memoria = texto_das_folhas(PecaEmMemoria(dados), 1, 1, ocr=False)

    assert "erro" not in do_disco, do_disco
    assert "erro" not in da_memoria, da_memoria
    assert do_disco["folhas_na_peca"] == da_memoria["folhas_na_peca"] == 1
    assert do_disco["texto"] == da_memoria["texto"]
    assert do_disco["folhas_sem_texto"] == da_memoria["folhas_sem_texto"]


def test_ler_de_memoria_nao_cria_arquivo_nenhum(tmp_path, monkeypatch):
    """A promessa inteira da funcao: o documento nao chega ao disco."""
    from justica_mcp.fonte import PecaEmMemoria
    from justica_mcp.pecas import texto_das_folhas

    pasta = tmp_path / "vazia"
    pasta.mkdir()
    monkeypatch.chdir(pasta)

    lido = texto_das_folhas(PecaEmMemoria(_pdf_de_uma_folha()), 1, 1, ocr=False)

    # A LEITURA PRECISA TER DADO CERTO. Sem esta linha o teste passava com a
    # leitura quebrada: nada era gravado porque nada funcionava, e a guarda
    # dizia "nao gravou" sobre uma funcao que nem abriu o documento.
    assert "erro" not in lido, lido
    assert lido["folhas_na_peca"] == 1
    assert list(pasta.iterdir()) == [], "a leitura em memoria gravou algo"


def test_a_chave_do_cache_optico_muda_com_o_conteudo():
    """Sem isso, duas pecas diferentes dividiriam o texto reconhecido."""
    from justica_mcp.fonte import PecaEmMemoria
    from justica_mcp.ocr import _chave

    uma = _chave(PecaEmMemoria(b"conteudo A"), 1)
    outra = _chave(PecaEmMemoria(b"conteudo B"), 1)
    mesma_outra_folha = _chave(PecaEmMemoria(b"conteudo A"), 2)

    assert uma != outra
    assert uma != mesma_outra_folha


def test_a_chave_do_cache_optico_continua_valendo_para_arquivo(tmp_path):
    """Guarda de regressao: o caminho de disco nao pode ter mudado."""
    from justica_mcp.ocr import _chave

    arquivo = tmp_path / "peca.pdf"
    arquivo.write_bytes(b"conteudo A")
    primeira = _chave(arquivo, 1)
    assert primeira == _chave(arquivo, 1), "a chave de disco ficou instavel"
    assert primeira != _chave(arquivo, 2)
