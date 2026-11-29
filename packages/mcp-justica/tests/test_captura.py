"""A captura do documento que a propria tela foi buscar.

Escritos em 29/11/2026. O ponto destes testes e que o maquinario e NOVO: o
projeto nunca escutou evento de rede, so evento de download. Por isso a parte
central e exercitada contra um navegador de verdade e um servidor de verdade,
e nao so contra dubles: duble prova que o codigo chama o que eu mandei chamar,
e nao que o navegador se comporta como eu suponho.
"""

import io
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from conftest import navegador_de_teste

semNavegador = pytest.mark.skipif(
    navegador_de_teste() is None, reason="sem Chromium instalado")


def _pdf() -> bytes:
    from pypdf import PdfWriter

    escritor = PdfWriter()
    escritor.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    escritor.write(buffer)
    return buffer.getvalue()


class _Servidor:
    """Uma tela com um link para a peca, servida localmente."""

    def __init__(self, pdf: bytes, tipo: str = "application/pdf") -> None:
        corpo = (b'<!doctype html><meta charset="utf-8"><title>Autos</title>'
                 b'<a id="peca" href="/peca.pdf">Peticao inicial</a>')

        class Tratador(BaseHTTPRequestHandler):
            def log_message(self, *_):  # silencio no relato dos testes
                pass

            def do_GET(self):
                if self.path.startswith("/peca.pdf"):
                    dados, saida = pdf, tipo
                else:
                    dados, saida = corpo, "text/html; charset=utf-8"
                self.send_response(200)
                self.send_header("Content-Type", saida)
                self.send_header("Content-Length", str(len(dados)))
                self.end_headers()
                self.wfile.write(dados)

        self._servidor = ThreadingHTTPServer(("127.0.0.1", 0), Tratador)
        self.porta = self._servidor.server_address[1]
        self.endereco = f"http://127.0.0.1:{self.porta}/"
        self._linha = threading.Thread(target=self._servidor.serve_forever,
                                       daemon=True)
        self._linha.start()

    def parar(self):
        self._servidor.shutdown()
        self._servidor.server_close()


def _guarda_liberando(endereco: str, *, permitir=True):
    from justica_mcp.core.guarda_navegacao import (GuardaNavegacao, Modo,
                                                   Permissao)

    import re

    permissao = Permissao(
        padrao_url=f"^{re.escape(endereco)}",
        descricao="tela de teste",
        conferido_em="execucao atual",
    )
    return GuardaNavegacao(modo=Modo.LEITURA, permissoes=[permissao],
                           permitir_download=bool(permitir))


# ----------------------------- com dubles -----------------------------

class _Pedido:
    def __init__(self, url, resource_type="document"):
        self.url = url
        self.resource_type = resource_type


class _Resposta:
    def __init__(self, tipo, conteudo, tamanho=None):
        self._tipo = tipo
        self._conteudo = conteudo
        self._tamanho = tamanho

    @property
    def headers(self):
        cabecalhos = {"Content-Type": self._tipo}
        if self._tamanho is not None:
            cabecalhos["Content-Length"] = str(self._tamanho)
        return cabecalhos

    def body(self):
        return self._conteudo


class _Rota:
    """Uma rota que anota o desfecho: toda requisicao precisa de um."""

    def __init__(self, pedido, resposta=None):
        self.request = pedido
        self._resposta = resposta
        self.desfecho = None
        self.buscou = False

    def fetch(self):
        self.buscou = True
        if self._resposta is None:
            raise RuntimeError("sem resposta para esta rota")
        return self._resposta

    def fulfill(self, response=None, body=None):
        self.desfecho = "fulfill"

    def fallback(self):
        self.desfecho = "fallback"


class _Pagina:
    def __init__(self):
        self.rotas = []

    def route(self, padrao, funcao):
        self.rotas.append((padrao, funcao))

    def unroute(self, padrao, funcao):
        self.rotas.remove((padrao, funcao))

    def pedir(self, rota):
        for _, funcao in list(self.rotas):
            funcao(rota)
        assert rota.desfecho is not None, (
            "a rota ficou sem desfecho, e a tela ficaria pendurada")
        return rota


def _pdf_curto(resto=b" conteudo"):
    return b"%PDF-1.4" + resto


def test_tipo_principal_ignora_o_que_vem_depois_do_ponto_e_virgula():
    from justica_mcp.captura import tipo_de_documento

    assert tipo_de_documento("application/pdf; charset=binary") is True
    assert tipo_de_documento("APPLICATION/PDF") is True
    assert tipo_de_documento("text/html; charset=utf-8") is False
    assert tipo_de_documento("") is False


def test_so_o_que_anuncia_documento_e_guardado():
    from justica_mcp.captura import CapturaDeDocumento

    pagina, guarda = _Pagina(), _guarda_liberando("http://x/")
    with CapturaDeDocumento(pagina, guarda) as captura:
        pagina.pedir(_Rota(_Pedido("http://x/tela"),
                           _Resposta("text/html", b"<html>")))
        assert captura.peca is None
        pagina.pedir(_Rota(_Pedido("http://x/peca.pdf"),
                           _Resposta("application/pdf", _pdf_curto())))
    assert captura.peca is not None
    assert captura.peca.conteudo.startswith(b"%PDF")
    assert captura.endereco == "http://x/peca.pdf"


def test_o_que_nunca_e_documento_nem_chega_a_ser_buscado():
    """Tela pesada pede dezenas de folhas de estilo e imagens."""
    from justica_mcp.captura import CapturaDeDocumento

    pagina, guarda = _Pagina(), _guarda_liberando("http://x/")
    with CapturaDeDocumento(pagina, guarda):
        # COM resposta de proposito: sem ela, tirar o filtro faria o `fetch`
        # levantar e cair em `fallback` do mesmo jeito, e a guarda passaria
        # pelo motivo errado.
        rota = pagina.pedir(_Rota(_Pedido("http://x/estilo.css", "stylesheet"),
                                  _Resposta("text/css", b"body{}")))
    assert rota.desfecho == "fallback", "folha de estilo nao deve ser buscada"
    assert rota.buscou is False, (
        "a folha de estilo foi buscada: o filtro de tipo de recurso nao valeu")


def test_conteudo_que_nao_casa_com_o_tipo_anunciado_e_recusado():
    """A guarda do engano de 29/11/2026.

    Escutando o evento de resposta, o navegador devolvia o HTML da pagina
    anterior para uma resposta anunciada como PDF, sem erro nenhum. A peca
    teria saido silenciosamente errada. Mesmo com a troca para interceptacao
    de rota, a conferencia da assinatura fica: ela custa quatro bytes e e a
    diferenca entre peca errada e recusa honesta.
    """
    from justica_mcp.captura import CapturaDeDocumento

    pagina, guarda = _Pagina(), _guarda_liberando("http://x/")
    with CapturaDeDocumento(pagina, guarda) as captura:
        pagina.pedir(_Rota(_Pedido("http://x/peca.pdf"),
                           _Resposta("application/pdf", b"<!doctype html>")))
    assert captura.peca is None
    assert any("nao comeca como tal" in r for r in captura.recusas), captura.recusas


def test_a_trava_decide_antes_de_os_bytes_serem_guardados():
    from justica_mcp.captura import CapturaDeDocumento

    pagina = _Pagina()
    guarda = _guarda_liberando("http://x/", permitir=False)
    with CapturaDeDocumento(pagina, guarda) as captura:
        pagina.pedir(_Rota(_Pedido("http://x/peca.pdf"),
                           _Resposta("application/pdf", _pdf_curto())))
    assert captura.peca is None
    assert any("trava recusou" in r for r in captura.recusas), captura.recusas


def test_documento_de_outra_tela_nao_entra():
    from justica_mcp.captura import CapturaDeDocumento

    pagina, guarda = _Pagina(), _guarda_liberando("http://x/")
    with CapturaDeDocumento(pagina, guarda) as captura:
        pagina.pedir(_Rota(_Pedido("http://outro/peca.pdf"),
                           _Resposta("application/pdf", _pdf_curto())))
    assert captura.peca is None
    assert captura.recusas


def test_o_teto_em_memoria_vale_pelo_anuncio_e_pelo_tamanho_real():
    from justica_mcp.captura import CapturaDeDocumento

    guarda = _guarda_liberando("http://x/")

    pagina = _Pagina()
    with CapturaDeDocumento(pagina, guarda, teto=10) as anunciado:
        pagina.pedir(_Rota(_Pedido("http://x/a.pdf"),
                           _Resposta("application/pdf", _pdf_curto(), tamanho=999)))
    assert anunciado.peca is None
    assert any("teto em memoria" in r for r in anunciado.recusas)

    outra = _Pagina()
    with CapturaDeDocumento(outra, guarda, teto=4) as medido:
        outra.pedir(_Rota(_Pedido("http://x/b.pdf"),
                          _Resposta("application/pdf", _pdf_curto(b" bem maior"))))
    assert medido.peca is None
    assert any("teto em memoria" in r for r in medido.recusas)


def test_a_primeira_peca_vence_e_as_seguintes_nao_substituem():
    from justica_mcp.captura import CapturaDeDocumento

    pagina, guarda = _Pagina(), _guarda_liberando("http://x/")
    with CapturaDeDocumento(pagina, guarda) as captura:
        pagina.pedir(_Rota(_Pedido("http://x/1.pdf"),
                           _Resposta("application/pdf", _pdf_curto(b" um"))))
        pagina.pedir(_Rota(_Pedido("http://x/2.pdf"),
                           _Resposta("application/pdf", _pdf_curto(b" dois"))))
    assert captura.peca.conteudo.endswith(b" um")
    assert captura.endereco.endswith("1.pdf")


def test_a_rota_sempre_tem_desfecho_mesmo_quando_tudo_falha():
    """Rota sem desfecho deixa a tela pendurada para sempre."""
    from justica_mcp.captura import CapturaDeDocumento

    pagina, guarda = _Pagina(), _guarda_liberando("http://x/")
    with CapturaDeDocumento(pagina, guarda) as captura:
        # Sem resposta: `fetch` levanta dentro do tratador.
        rota = pagina.pedir(_Rota(_Pedido("http://x/peca.pdf")))
    assert rota.desfecho == "fallback"
    assert captura.peca is None
    assert captura.recusas


def test_a_interceptacao_entra_na_entrada_e_sai_na_saida():
    """O clique acontece DENTRO do gerenciador, e nao ha como inverter."""
    from justica_mcp.captura import CapturaDeDocumento

    pagina, guarda = _Pagina(), _guarda_liberando("http://x/")
    assert pagina.rotas == []
    with CapturaDeDocumento(pagina, guarda) as captura:
        assert captura.interceptando is True
        assert len(pagina.rotas) == 1
    assert captura.interceptando is False
    assert pagina.rotas == []


def test_a_frase_de_quando_nada_veio_diz_o_motivo():
    from justica_mcp.captura import CapturaDeDocumento, porque_nao_veio

    pagina, guarda = _Pagina(), _guarda_liberando("http://x/", permitir=False)
    with CapturaDeDocumento(pagina, guarda) as captura:
        pagina.pedir(_Rota(_Pedido("http://x/peca.pdf"),
                           _Resposta("application/pdf", _pdf_curto())))
    assert "trava recusou" in porque_nao_veio(captura)

    vazia = _Pagina()
    with CapturaDeDocumento(vazia, _guarda_liberando("http://x/")) as nada:
        pass
    assert "nenhuma requisicao" in porque_nao_veio(nada)


# -------------------------- com navegador de verdade --------------------------

@semNavegador
def test_captura_a_peca_de_uma_tela_de_verdade(tmp_path, monkeypatch):
    """Ponta a ponta: navegador real, servidor real, clique real.

    Prova o que duble nenhum prova: que o evento de resposta chega, que o
    corpo pode ser lido de dentro do tratador, e que o conteudo e o PDF.
    """
    from playwright.sync_api import sync_playwright

    from justica_mcp.captura import CapturaDeDocumento

    esperado = _pdf()
    servidor = _Servidor(esperado)
    monkeypatch.chdir(tmp_path)  # qualquer gravacao apareceria aqui
    try:
        with sync_playwright() as p:
            navegador = p.chromium.launch(
                executable_path=navegador_de_teste(), args=["--no-sandbox"])
            try:
                pagina = navegador.new_page()
                pagina.goto(servidor.endereco)
                guarda = _guarda_liberando(servidor.endereco)
                with CapturaDeDocumento(pagina, guarda) as captura:
                    pagina.click("#peca")
                    pagina.wait_for_timeout(2000)
            finally:
                navegador.close()
    finally:
        servidor.parar()

    assert captura.peca is not None, captura.recusas
    assert captura.peca.conteudo == esperado
    assert captura.peca.conteudo.startswith(b"%PDF")
    assert list(tmp_path.iterdir()) == [], "a captura gravou algo em disco"


@semNavegador
def test_a_peca_capturada_abre_e_da_texto(tmp_path):
    """O que foi capturado precisa servir para ler, e nao so para existir."""
    from playwright.sync_api import sync_playwright

    from justica_mcp.captura import CapturaDeDocumento
    from justica_mcp.pecas import texto_das_folhas

    servidor = _Servidor(_pdf())
    try:
        with sync_playwright() as p:
            navegador = p.chromium.launch(
                executable_path=navegador_de_teste(), args=["--no-sandbox"])
            try:
                pagina = navegador.new_page()
                pagina.goto(servidor.endereco)
                with CapturaDeDocumento(
                        pagina, _guarda_liberando(servidor.endereco)) as captura:
                    pagina.click("#peca")
                    pagina.wait_for_timeout(2000)
            finally:
                navegador.close()
    finally:
        servidor.parar()

    assert captura.peca is not None, captura.recusas
    lido = texto_das_folhas(captura.peca, 1, 1, ocr=False)
    assert "erro" not in lido, lido
    assert lido["folhas_na_peca"] == 1


# ----------------------------- a montagem -----------------------------

class _EstadoDeMentira:
    def __init__(self):
        self.registros = []

    def registrar(self, **campos):
        self.registros.append(campos)


class _PaginaComEspera(_Pagina):
    def __init__(self):
        super().__init__()
        self.esperou = 0

    def wait_for_timeout(self, ms):
        self.esperou += ms


def test_a_montagem_devolve_texto_e_nao_grava_nada(tmp_path, monkeypatch):
    from justica_mcp.captura import ler_peca_na_tela

    monkeypatch.chdir(tmp_path)
    pagina, guarda = _PaginaComEspera(), _guarda_liberando("http://x/")
    estado = _EstadoDeMentira()

    def clicar():
        pagina.pedir(_Rota(_Pedido("http://x/peca.pdf"),
                           _Resposta("application/pdf", _pdf())))

    lido = ler_peca_na_tela(pagina, guarda, clicar=clicar, estado=estado,
                            tribunal="TJRJ", sistema="pje",
                            numero="0000000-00.0000.0.00.0000", peca="7",
                            ocr=False, segundos=0)

    assert "erro" not in lido, lido
    assert lido["folhas_na_peca"] == 1
    assert lido["endereco"] == "http://x/peca.pdf"
    assert lido["gravado"] is False
    assert list(tmp_path.iterdir()) == [], "a montagem gravou algo em disco"


def test_a_montagem_registra_quem_pediu_e_o_que_leu():
    """Com credencial compartilhada, esta linha e a unica resposta possivel
    a 'quem leu esta peca'."""
    from justica_mcp.captura import ler_peca_na_tela

    pagina, guarda = _PaginaComEspera(), _guarda_liberando("http://x/")
    estado = _EstadoDeMentira()

    def clicar():
        pagina.pedir(_Rota(_Pedido("http://x/peca.pdf"),
                           _Resposta("application/pdf", _pdf())))

    ler_peca_na_tela(pagina, guarda, clicar=clicar, estado=estado,
                     solicitante="carlos", tribunal="TJRJ", sistema="pje",
                     numero="0000000-00.0000.0.00.0000", peca="7",
                     ocr=False, segundos=0)

    assert len(estado.registros) == 1
    registro = estado.registros[0]
    assert registro["acao"] == "leitura_de_peca_no_portal"
    assert registro["solicitante"] == "carlos"
    assert "peca 7" in registro["resultado"]
    assert "sem gravar" in registro["resultado"]


def test_sem_documento_a_montagem_diz_o_motivo_e_registra():
    from justica_mcp.captura import ler_peca_na_tela

    pagina = _PaginaComEspera()
    guarda = _guarda_liberando("http://x/", permitir=False)
    estado = _EstadoDeMentira()

    def clicar():
        pagina.pedir(_Rota(_Pedido("http://x/peca.pdf"),
                           _Resposta("application/pdf", _pdf())))

    lido = ler_peca_na_tela(pagina, guarda, clicar=clicar, estado=estado,
                            ocr=False, segundos=0)

    assert "erro" in lido
    assert "trava recusou" in lido["motivo"]
    assert estado.registros and "sem documento" in estado.registros[0]["resultado"]


def test_documento_ilegivel_volta_com_o_tamanho():
    """"Nao deu para abrir" nao distingue resposta vazia de arquivo cifrado."""
    from justica_mcp.captura import ler_peca_na_tela

    pagina, guarda = _PaginaComEspera(), _guarda_liberando("http://x/")

    def clicar():
        # Assinatura de PDF, conteudo que nao abre: passa pela conferencia de
        # assinatura e morre na leitura, que e o caso que este teste cobre.
        pagina.pedir(_Rota(_Pedido("http://x/peca.pdf"),
                           _Resposta("application/pdf", b"%PDF-1.4 truncado")))

    lido = ler_peca_na_tela(pagina, guarda, clicar=clicar, ocr=False, segundos=0)

    assert "erro" in lido
    assert lido["bytes"] == len(b"%PDF-1.4 truncado")
    assert lido["endereco"] == "http://x/peca.pdf"


def test_a_interceptacao_pode_ser_instalada_no_contexto_e_nao_na_aba():
    """No PJe a peca abre em ABA NOVA, e a aba atual nao a veria."""
    from justica_mcp.captura import ler_peca_na_tela

    aba, contexto = _PaginaComEspera(), _Pagina()
    guarda = _guarda_liberando("http://x/")

    def clicar():
        # A resposta chega pelo CONTEXTO, como aconteceria na aba nova.
        contexto.pedir(_Rota(_Pedido("http://x/peca.pdf"),
                             _Resposta("application/pdf", _pdf())))

    lido = ler_peca_na_tela(aba, guarda, clicar=clicar, onde=contexto,
                            ocr=False, segundos=0)

    assert "erro" not in lido, lido
    assert aba.rotas == [], "a interceptacao foi parar na aba, e nao no contexto"
    assert contexto.rotas == [], "a interceptacao ficou pendurada no contexto"


def test_falha_na_auditoria_nao_tira_o_texto_do_advogado():
    from justica_mcp.captura import ler_peca_na_tela

    class _EstadoQuebrado:
        def registrar(self, **_):
            raise RuntimeError("diario indisponivel")

    pagina, guarda = _PaginaComEspera(), _guarda_liberando("http://x/")

    def clicar():
        pagina.pedir(_Rota(_Pedido("http://x/peca.pdf"),
                           _Resposta("application/pdf", _pdf())))

    lido = ler_peca_na_tela(pagina, guarda, clicar=clicar,
                            estado=_EstadoQuebrado(), ocr=False, segundos=0)
    assert "erro" not in lido, lido
    assert lido["folhas_na_peca"] == 1


# ----------------------------- o diagnostico -----------------------------
#
# Serve para descobrir COMO um portal novo entrega a peca sem adivinhar. Se o
# visualizador trouxer imagem por folha em vez de documento, isso aparece na
# primeira corrida e o adaptador nasce sabendo, em vez de custar uma
# autenticacao para descobrir que o palpite estava errado.

def test_o_diagnostico_conta_os_tipos_que_a_tela_buscou():
    from justica_mcp.captura import CapturaDeDocumento

    pagina, guarda = _Pagina(), _guarda_liberando("http://x/")
    with CapturaDeDocumento(pagina, guarda) as captura:
        pagina.pedir(_Rota(_Pedido("http://x/a"), _Resposta("image/png", b"\x89PNG")))
        pagina.pedir(_Rota(_Pedido("http://x/b"), _Resposta("image/png", b"\x89PNG")))
        pagina.pedir(_Rota(_Pedido("http://x/c"), _Resposta("text/html", b"<html>")))

    assert captura.tipos_vistos == {"image/png": 2, "text/html": 1}


def test_o_diagnostico_nao_guarda_endereco_nenhum():
    """Endereco de documento carrega identificador e as vezes o proprio
    numero do processo, e este relato e feito para ser colado numa conversa."""
    from justica_mcp.captura import CapturaDeDocumento, porque_nao_veio

    pagina, guarda = _Pagina(), _guarda_liberando("http://x/")
    with CapturaDeDocumento(pagina, guarda) as captura:
        pagina.pedir(_Rota(_Pedido("http://x/0809090-88.2023.8.19.0001.png"),
                           _Resposta("image/png", b"\x89PNG")))

    assert "0809090" not in str(captura.tipos_vistos)
    assert "0809090" not in porque_nao_veio(captura)


def test_quando_nada_veio_a_frase_diz_o_que_a_tela_buscou():
    from justica_mcp.captura import CapturaDeDocumento, porque_nao_veio

    pagina, guarda = _Pagina(), _guarda_liberando("http://x/")
    with CapturaDeDocumento(pagina, guarda) as captura:
        pagina.pedir(_Rota(_Pedido("http://x/f1"), _Resposta("image/tiff", b"II*")))
        pagina.pedir(_Rota(_Pedido("http://x/f2"), _Resposta("image/tiff", b"II*")))

    frase = porque_nao_veio(captura)
    assert "A tela buscou" in frase
    assert "image/tiff (2)" in frase


def test_com_peca_capturada_a_frase_continua_vazia():
    """Diagnostico e para quando falta, e nao ruido quando deu certo."""
    from justica_mcp.captura import CapturaDeDocumento, porque_nao_veio

    pagina, guarda = _Pagina(), _guarda_liberando("http://x/")
    with CapturaDeDocumento(pagina, guarda) as captura:
        pagina.pedir(_Rota(_Pedido("http://x/peca.pdf"),
                           _Resposta("application/pdf", _pdf_curto())))

    assert porque_nao_veio(captura) == ""
