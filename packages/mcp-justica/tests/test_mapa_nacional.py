"""O mapa das telas publicas, e as duas licoes que custaram caro em 01/12/2026.

A varredura nacional rodou de uma maquina FORA DO BRASIL. Duas coisas
aconteceram, e as duas estao codificadas em `mapa_nacional.py`:

  1. A interface do Diario de Justica Eletronico Nacional respondeu 403
     dizendo que bloqueia acesso a partir daquele pais. A partir dali, "nao
     respondeu" deixou de ter causa unica.
  2. Dois tribunais, Santa Catarina e Paraiba, BLOQUEARAM a varredura. Foi ela
     que provocou, por tentar varios enderecos em paralelo e sem pausa.

As guardas abaixo existem para que nenhuma das duas volte em silencio.
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest
from conftest import navegador_de_teste

from justica_mcp import mapa_nacional as mn

semNavegador = pytest.mark.skipif(
    navegador_de_teste() is None, reason="sem Chromium instalado")


# ================================================ o que a tela e, e nao parece

def test_bloqueio_servido_no_endereco_do_eproc_nao_vira_eproc_encontrado():
    """A GUARDA MAIS CARA DESTE ARQUIVO.

    A tela de bloqueio chega no MESMO endereco onde o sistema estaria. Se a
    identificacao olhasse o endereco antes do conteudo, o relatorio diria
    "eproc encontrado" para um tribunal que na verdade fechou a porta, e o
    escritorio iria procurar ali um processo que nao da para consultar.
    """
    achado = mn.classificar(
        "https://eproc1g.tjxx.jus.br/eproc/externo_controlador.php",
        "Just a moment...", 0, status=403,
        corpo="Performing security verification")
    assert achado.get("sistema") is None, achado
    assert achado["recusa"] == mn.BLOQUEIO_DO_PORTAL, achado


def test_recusa_por_pais_nao_se_confunde_com_bloqueio_do_portal():
    """As duas chegam como 403 da mesma infraestrutura, e sao providencias
    opostas: bloqueio quer dizer "espere e nao insista neste tribunal"; recusa
    por pais quer dizer "esta maquina e que esta no lugar errado"."""
    pais = mn.classificar(
        "https://comunicaapi.pje.jus.br/api/v1/comunicacao", "ERROR", 0,
        status=403,
        corpo="The Amazon CloudFront distribution is configured to block "
              "access from your country.")
    assert pais["recusa"] == mn.RECUSA_POR_PAIS, pais

    portal = mn.classificar("https://pje.tjxx.jus.br/1g/ConsultaPublica/x",
                            "Attention Required! | Cloudflare", 0, status=403,
                            corpo="Sorry, you have been blocked")
    assert portal["recusa"] == mn.BLOQUEIO_DO_PORTAL, portal


def test_titulo_que_nomeia_vale_mesmo_sem_formulario():
    """A Justica do Trabalho entrou no mapa por aqui: a tela monta o
    formulario depois, e a contagem de campos sai baixa."""
    achado = mn.classificar("https://pje.trt18.jus.br/consultaprocessual/",
                            "Portal de Consultas - TRT18", 1, status=200)
    assert achado["firme"] and achado["sistema"] == "pje", achado
    assert achado["por"] == "titulo"


def test_formulario_vale_mesmo_sem_titulo_que_nomeie():
    achado = mn.classificar("https://esaj.tjsp.jus.br/cpopg/open.do", "", 7,
                            status=200)
    assert achado["firme"] and achado["sistema"] == "esaj", achado
    assert achado["por"] == "formulario"


def test_indicio_nao_entra_como_firme():
    """Respondeu 200 no endereco do sistema, sem formulario e sem titulo que
    nomeie. Isso e indicio, e indicio no mapa vira numero inventado."""
    achado = mn.classificar("https://pje.jfal.jus.br/1g/ConsultaPublica/x", "",
                            1, status=200)
    assert not achado.get("firme"), achado
    assert achado["recusa"] == mn.NAO_IDENTIFICADO


# ========================================================= o laco da varredura

class _Telas:
    """Responde no lugar do navegador, na ordem em que a varredura pedir."""

    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.pedidos = []

    def __call__(self, pagina, url, segundos):
        self.pedidos.append(url)
        if self.respostas:
            base = self.respostas.pop(0)
        else:
            base = {"status": None, "titulo": "", "campos": 0, "corpo": ""}
        return dict(base, final=url)


def _varrer(monkeypatch, respostas, sigla="tjxx"):
    """Executa o laco DE VERDADE, trocando so a leitura da tela.

    O que se quer conferir aqui e decisao e parada, nao leitura de navegador.
    `_medir_endereco` e a unica parte que toca o navegador, e ela tem o seu
    proprio teste, com Chromium de verdade, no fim deste arquivo.
    """
    telas = _Telas(respostas)
    monkeypatch.setattr(mn, "_medir_endereco", telas)
    dormidas = []
    achado = mn.varrer_um_tribunal(None, sigla, dormir=dormidas.append)
    return achado, telas.pedidos, dormidas


SEM_RESPOSTA = {"status": None, "titulo": "", "campos": 0, "corpo": ""}
ACHOU_ESAJ = {"status": 200, "titulo": "Portal de Servicos e-SAJ", "campos": 7,
              "corpo": ""}


def test_para_no_primeiro_acerto(monkeypatch):
    """Continuar depois de achar custa aberturas que o tribunal conta, e foi
    contagem de aberturas que gerou os dois bloqueios."""
    achado, pedidos, _ = _varrer(monkeypatch, [SEM_RESPOSTA, ACHOU_ESAJ])
    assert achado["firme"] and achado["sistema"] == "esaj", achado
    assert len(pedidos) == 2, pedidos
    assert len(pedidos) < len(mn.enderecos_do_tribunal("tjxx"))


def test_bloqueio_abandona_o_tribunal_na_hora(monkeypatch):
    """Insistir depois do bloqueio foi exatamente o que custou a Paraiba."""
    bloqueio = {"status": 403, "titulo": "Just a moment...", "campos": 0,
                "corpo": "Performing security verification"}
    achado, pedidos, _ = _varrer(monkeypatch, [bloqueio, ACHOU_ESAJ])
    assert achado["recusa"] == mn.BLOQUEIO_DO_PORTAL, achado
    assert len(pedidos) == 1, (
        "a varredura continuou tentando depois do bloqueio", pedidos)


def test_recusa_por_pais_tambem_abandona_na_hora(monkeypatch):
    pais = {"status": 403, "titulo": "ERROR", "campos": 0,
            "corpo": "configured to block access from your country"}
    achado, pedidos, _ = _varrer(monkeypatch, [pais, ACHOU_ESAJ])
    assert achado["recusa"] == mn.RECUSA_POR_PAIS, achado
    assert len(pedidos) == 1, pedidos


def test_ha_pausa_entre_aberturas(monkeypatch):
    """Sem pausa a varredura vira rajada, e rajada foi o que os dois tribunais
    responderam bloqueando."""
    achado, pedidos, dormidas = _varrer(
        monkeypatch, [SEM_RESPOSTA, SEM_RESPOSTA, ACHOU_ESAJ])
    assert len(pedidos) == 3
    assert len(dormidas) == 2, (
        "faltou pausa entre aberturas", dormidas)
    assert all(d > 0 for d in dormidas), dormidas


def test_sem_resposta_nenhuma_devolve_sem_resposta(monkeypatch):
    achado, pedidos, _ = _varrer(monkeypatch, [])
    assert achado["recusa"] == mn.SEM_RESPOSTA, achado
    assert len(pedidos) == len(mn.enderecos_do_tribunal("tjxx"))


# ================================================================ os enderecos

def test_a_justica_do_trabalho_tenta_o_formato_dela_primeiro():
    """Foi o unico formato que respondeu na Justica do Trabalho. Deixa-lo no
    fim da fila faria cada tribunal do trabalho abrir treze telas antes da que
    funciona, e abertura a mais foi o que gerou bloqueio."""
    primeiro = mn.enderecos_do_tribunal("trt18")[0]
    assert primeiro == "https://pje.trt18.jus.br/consultaprocessual/", primeiro
    assert "consultaprocessual" not in mn.enderecos_do_tribunal("tjsp")[0]


def test_os_grupos_cobrem_o_que_o_advogado_pediu():
    assert len(mn.GRUPOS["tj"]) == 27, mn.GRUPOS["tj"]
    assert len(mn.GRUPOS["trf"]) == 6
    assert len(mn.GRUPOS["jf"]) == 27
    assert len(mn.GRUPOS["trt"]) == 25, "24 regioes mais o Superior"
    assert mn.siglas_do_grupo("nao-existe") == []


def test_o_relatorio_distingue_as_recusas_em_palavras():
    """Relatorio que diz so "falhou" faz o operador tratar coisas diferentes
    do mesmo jeito."""
    bloqueio = mn.linha_do_relatorio("tjsc", {"recusa": mn.BLOQUEIO_DO_PORTAL})
    pais = mn.linha_do_relatorio("tjsc", {"recusa": mn.RECUSA_POR_PAIS})
    assert "nao se insiste" in bloqueio, bloqueio
    assert "pais desta maquina" in pais, pais
    assert bloqueio != pais


# =================================================== a leitura, com navegador

_BLOQUEIO = (b'<!doctype html><meta charset="utf-8"><title>Just a moment...'
             b'</title><p>Performing security verification</p>')


class _Servidor:
    def __init__(self, corpo):
        class Tratador(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

        self._s = ThreadingHTTPServer(("127.0.0.1", 0), Tratador)
        self.endereco = f"http://127.0.0.1:{self._s.server_address[1]}/"
        Thread(target=self._s.serve_forever, daemon=True).start()

    def parar(self):
        self._s.shutdown()
        self._s.server_close()


@semNavegador
def test_a_leitura_da_tela_traz_o_que_a_classificacao_precisa():
    """Com navegador de verdade: `_medir_endereco` tem de devolver titulo E
    corpo, porque a marca do bloqueio as vezes esta so num dos dois."""
    from playwright.sync_api import sync_playwright

    servidor = _Servidor(_BLOQUEIO)
    try:
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=navegador_de_teste(),
                                    args=["--no-sandbox"])
            pagina = nav.new_page()
            lido = mn._medir_endereco(pagina, servidor.endereco, 20)
            nav.close()
    finally:
        servidor.parar()

    assert lido["status"] == 200, lido
    assert "just a moment" in lido["titulo"].lower(), lido
    assert "security verification" in lido["corpo"].lower(), lido

    achado = mn.classificar(lido["final"], lido["titulo"], lido["campos"],
                            status=lido["status"], corpo=lido["corpo"])
    assert achado["recusa"] == mn.BLOQUEIO_DO_PORTAL, achado


def test_o_comando_nao_passa_pelo_preambulo_do_ambiente():
    """`mapear-tribunais` nao tem tribunal nem sistema do `.env`. Quando ele
    passava pelo preambulo, o comando morria com erro interno antes de abrir
    qualquer tela."""
    import inspect

    from justica_mcp import cli

    fonte = inspect.getsource(cli.main)
    isentos = fonte.split('if args.comando not in (', 1)[1].split("):", 1)[0]
    assert '"mapear-tribunais"' in isentos, isentos[:300]


# ======================================================= as portas nacionais

def test_quatro_zero_um_nao_e_recusa():
    """O DataJud responde 401: existe e quer chave. Chamar isso de falha
    mandaria o escritorio procurar defeito onde ha credencial faltando."""
    leitura = mn.leitura_da_porta("DataJud", 401, "", "")
    assert leitura.get("aberta") and leitura["pede"] == "chave", leitura


def test_a_recusa_por_pais_da_porta_sai_com_nome_proprio():
    leitura = mn.leitura_da_porta(
        "Diario", 403,
        "The Amazon CloudFront distribution is configured to block access "
        "from your country.", "")
    assert leitura["recusa"] == mn.RECUSA_POR_PAIS, leitura
    linha = mn.linha_da_porta(leitura, "comunicacoes")
    assert "RECUSA O PAIS" in linha, linha


def test_porta_que_desvia_para_o_controle_de_acesso_pede_autenticacao():
    leitura = mn.leitura_da_porta(
        "Jus.br", 200, "Voce esta se autenticando em Portal Jus.br",
        "https://sso.cloud.pje.jus.br/auth/realms/pje/protocol/openid-connect/auth")
    assert leitura["pede"] == "autenticacao", leitura


def test_o_jus_br_e_medido_COM_NAVEGADOR(monkeypatch):
    """A GUARDA QUE IMPORTA NESTA SECAO.

    Pedida sem navegador, a pagina do Jus.br responde 200 e parece aberta: o
    desvio para o controle de acesso so acontece quando os programas dela
    rodam. Medi-la com requisicao simples diria ao advogado que a porta nao
    pede nada, quando ela pede CPF ou CNPJ e senha.

    Confere EXECUTANDO: cada forma de bater anota o que recebeu.
    """
    por_requisicao, por_navegador = [], []

    def requisicao(url, segundos):
        por_requisicao.append(url)
        return 200, "", url

    def navegador(url, segundos):
        por_navegador.append(url)
        return 200, "Voce esta se autenticando", "https://sso.cloud.pje.jus.br/x"

    mn.medir_portas_nacionais(bater=requisicao, bater_com_navegador=navegador)

    assert por_navegador == ["https://www.jus.br/"], (
        "o Jus.br deixou de ser medido com navegador", por_navegador,
        por_requisicao)
    assert "https://www.jus.br/" not in por_requisicao, por_requisicao
    assert len(por_requisicao) == 2, por_requisicao


def test_o_comando_das_portas_nao_passa_pelo_preambulo_do_ambiente():
    import inspect

    from justica_mcp import cli

    fonte = inspect.getsource(cli.main)
    isentos = fonte.split('if args.comando not in (', 1)[1].split("):", 1)[0]
    assert '"portas-nacionais"' in isentos, isentos[:300]


# ======================================== a varredura larga pede confirmacao

def test_varredura_larga_pede_confirmacao(capsys, monkeypatch):
    """Quem apanha do bloqueio e o endereco DO ESCRITORIO, o mesmo de onde se
    consulta processo todo dia. Em 01/12/2026 uma varredura larga fez dois
    tribunais bloquearem a maquina que a rodou."""
    def nao_devia_abrir(*a, **k):
        raise AssertionError("abriu navegador sem confirmacao")

    monkeypatch.setattr(mn, "varrer_um_tribunal", nao_devia_abrir)
    codigo = mn.mapear_tribunais(list(mn.GRUPOS["trf"]))
    assert codigo == 2, codigo
    dito = capsys.readouterr().out.lower()
    assert "bloquearem" in dito and "escritorio" in dito, dito
    assert "--confirmo-varredura" in dito, dito


def test_poucos_tribunais_nao_pedem_confirmacao(monkeypatch):
    """Pedir confirmacao para dois tribunais so ensinaria a confirmar sem
    ler."""
    vistos = []

    class _Nav:
        def close(self):
            pass

    monkeypatch.setattr(mn, "varrer_um_tribunal",
                        lambda pagina, sigla, **k: vistos.append(sigla)
                        or {"recusa": mn.SEM_RESPOSTA})
    monkeypatch.setattr(mn, "_abrir_para_varredura",
                        lambda oculto: (_Nav(), None))
    codigo = mn.mapear_tribunais(["tjba", "tjpb"])
    assert codigo == 0, codigo
    assert vistos == ["tjba", "tjpb"], vistos


def test_o_comando_de_varredura_nao_e_ferramenta_do_conector():
    """Decisao deliberada: varredura larga e ato de quem sabe o que esta
    fazendo, e nao algo que uma sessao de inteligencia artificial dispare por
    achar util. O prejuizo de um tribunal bloqueado recai sobre o escritorio.
    """
    import json
    import pathlib

    raiz = pathlib.Path(__file__).resolve().parents[1]
    manifesto = json.loads(
        (raiz / "conector" / "manifest.json").read_text(encoding="utf-8"))
    nomes = " ".join(t["name"] for t in manifesto["tools"])
    assert "mapear_tribunais" not in nomes, (
        "a varredura virou ferramenta do conector; ver o docstring de "
        "`mapear_tribunais` antes de fazer isso")


# ============================================ enderecos vindos da pesquisa

def test_endereco_extra_do_proprio_tribunal_e_aceito():
    """Inclusive com nome de maquina diferente do padrao, como os que se
    identificaram na varredura."""
    assert mn.endereco_recusado(
        "tjpe", "https://pje.cloud.tjpe.jus.br/1g/ConsultaPublica/x") is None
    assert mn.endereco_recusado(
        "tjsc", "https://eprocwebcon.tjsc.jus.br/consulta1g/x") is None


def test_endereco_de_outro_tribunal_e_recusado():
    """A GUARDA QUE IMPORTA NESTA SECAO.

    A busca de videos VAZOU entre estados em 01/12/2026: o mesmo video do
    eproc de Sao Paulo apareceu para Tocantins e outros tres. Endereco de Sao
    Paulo anotado como de Tocantins viraria "Tocantins usa eproc" no mapa.
    """
    motivo = mn.endereco_recusado("tjto", "https://esaj.tjsp.jus.br/cpopg/open.do")
    assert motivo and "outro tribunal" in motivo, motivo


@pytest.mark.parametrize("url, frase", [
    ("http://esaj.tjal.jus.br/cpopg/open.do", "https"),
    ("https://www.youtube.com/watch?v=x", "nao e dominio do judiciario"),
    ("https://tjal.jus.br.golpe.com/consulta", "nao e dominio do judiciario"),
    ("https://tjal.jus.br@golpe.com/consulta", "nao e dominio do judiciario"),
    ("https://xtjal.jus.br/consulta", "outro tribunal"),
])
def test_endereco_fora_do_judiciario_e_recusado(url, frase):
    """O navegador que abre isto e o DO ESCRITORIO, com perfil e sessao.
    Endereco copiado de video nao pode leva-lo a um site qualquer.

    Confere a FRASE, e nao so que houve recusa: "nao e site do Judiciario"
    (talvez golpe dentro de um video) e "endereco de outro tribunal" (anotacao
    trocada) sao avisos diferentes para quem le. A primeira versao desta guarda
    so exigia recusa, e por isso nao percebeu quando a trava do Judiciario foi
    retirada: a do dominio da sigla recusava no lugar dela, com o motivo errado.
    """
    motivo = (mn.endereco_recusado("tjal", url) or "").lower()
    assert frase in motivo, (url, motivo)


def test_lote_com_um_endereco_ruim_e_recusado_inteiro():
    with pytest.raises(mn.EnderecoRecusado) as erro:
        mn.ler_enderecos_extras([
            "tjba=https://eproc1g.tjba.jus.br/eproc/x",
            "tjto=https://esaj.tjsp.jus.br/cpopg/open.do",
        ])
    assert "TJTO" in str(erro.value), erro.value


def test_par_sem_igual_explica_a_forma_certa():
    with pytest.raises(mn.EnderecoRecusado) as erro:
        mn.ler_enderecos_extras(["https://esaj.tjal.jus.br/cpopg/open.do"])
    assert "SIGLA=ENDERECO" in str(erro.value), erro.value


def test_extras_vem_primeiro_e_sem_duplicata():
    padrao = mn.enderecos_do_tribunal("tjal")
    extra = "https://www2.tjal.jus.br/cpopg/open.do"
    fila = mn.enderecos_do_tribunal("tjal", [extra, padrao[0]])
    assert fila[0] == extra, fila[:2]
    assert fila.count(padrao[0]) == 1, fila
    assert len(fila) == len(padrao) + 1


def test_extra_passa_pelas_mesmas_travas_da_varredura(monkeypatch):
    """Endereco vindo de video nao ganha atalho: bloqueio nele abandona o
    tribunal como em qualquer outro endereco."""
    bloqueio = {"status": 403, "titulo": "Just a moment...", "campos": 0,
                "corpo": "Performing security verification"}
    telas = _Telas([bloqueio, ACHOU_ESAJ])
    monkeypatch.setattr(mn, "_medir_endereco", telas)
    extra = "https://www2.tjal.jus.br/cpopg/open.do"
    achado = mn.varrer_um_tribunal(None, "tjal", dormir=lambda s: None,
                                   extras=[extra])
    assert telas.pedidos == [extra], telas.pedidos
    assert achado["recusa"] == mn.BLOQUEIO_DO_PORTAL, achado


def test_sigla_que_so_veio_por_endereco_entra_na_varredura(monkeypatch):
    vistos = []

    class _Nav:
        def close(self):
            pass

    monkeypatch.setattr(mn, "_abrir_para_varredura", lambda oculto: (_Nav(), None))
    monkeypatch.setattr(mn, "varrer_um_tribunal",
                        lambda pagina, sigla, **k: vistos.append(
                            (sigla, tuple(k.get("extras", ()))))
                        or {"recusa": mn.SEM_RESPOSTA})
    extra = "https://www2.tjal.jus.br/cpopg/open.do"
    assert mn.mapear_tribunais([], extras={"tjal": [extra]}) == 0
    assert vistos == [("tjal", (extra,))], vistos


def test_o_comando_recusa_endereco_ruim_sem_abrir_nada(monkeypatch, capsys):
    from justica_mcp import cli

    def nao_devia_abrir(*a, **k):
        raise AssertionError("abriu navegador com endereco recusado")

    monkeypatch.setattr(mn, "_abrir_para_varredura", nao_devia_abrir)
    codigo = cli.main(["mapear-tribunais", "--endereco",
                       "tjto=https://esaj.tjsp.jus.br/cpopg/open.do"])
    assert codigo == 2, codigo
    assert "nada foi aberto" in capsys.readouterr().out.lower()


# ======================================== resposta de erro nao e falta de resposta
#
# 01/12/2026, da maquina do escritorio: Espirito Santo e Sergipe sairam como
# "nenhum endereco conhecido respondeu", e a pagina inicial dos dois dificilmente
# estaria fora do ar ao mesmo tempo. A classificacao juntava 403 e silencio.

ERRO_403 = {"status": 403, "titulo": "403 Forbidden", "campos": 0,
            "corpo": "Forbidden"}
TELA_SEM_SISTEMA = {"status": 200, "titulo": "Portal do Tribunal", "campos": 2,
                    "corpo": "Bem-vindo"}


def test_codigo_de_erro_nao_e_sem_resposta():
    achado = mn.classificar("https://tjxx.jus.br", "403 Forbidden", 0, status=403)
    assert achado["recusa"] == mn.RESPOSTA_DE_ERRO
    assert achado["status"] == 403
    assert mn.classificar("https://tjxx.jus.br", "", 0,
                          status=None)["recusa"] == mn.SEM_RESPOSTA


def test_varredura_guarda_o_que_cada_endereco_respondeu(monkeypatch):
    silencio = {"status": None, "titulo": "", "campos": 0, "corpo": "",
                "falha": "TimeoutError"}
    achado, pedidos, _ = _varrer(monkeypatch, [ERRO_403, silencio])
    assert achado["recusa"] == mn.RESPOSTA_DE_ERRO, achado
    respostas = [r for _url, r in achado["tentativas"]]
    assert respostas[:2] == ["403", "sem resposta (TimeoutError)"]
    assert len(achado["tentativas"]) == len(pedidos)


def test_tela_que_respondeu_vale_mais_que_o_erro_que_veio_depois(monkeypatch):
    achado, _, _ = _varrer(monkeypatch, [TELA_SEM_SISTEMA, ERRO_403])
    assert achado["recusa"] == mn.NAO_IDENTIFICADO, achado


def test_relatorio_mostra_cada_tentativa():
    linha = mn.linha_do_relatorio("tjes", {
        "recusa": mn.RESPOSTA_DE_ERRO,
        "tentativas": [("https://tjes.jus.br", "403"),
                       ("https://pje.tjes.jus.br", "sem resposta (TimeoutError)")]})
    assert "respondeu, mas com codigo de erro" in linha
    assert "https://tjes.jus.br  ->  403" in linha
    assert "sem resposta (TimeoutError)" in linha
