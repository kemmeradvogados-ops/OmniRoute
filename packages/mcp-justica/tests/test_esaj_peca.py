"""Ler peca sem baixar no e-SAJ: o que se sabe, e o que se recusa a chutar.

A Pasta Digital e o unico caminho do e-SAJ para o conteudo das pecas, e
abri-la ja esta provado em campo (22/09/2026). O que NAO esta provado e como
UM documento e escolhido la dentro: nao ha tela gravada da arvore de
documentos da Pasta Digital.

Entao este adaptador nasce com uma divisao explicita. A metade conhecida abre
a pasta pelo caminho provado. A metade desconhecida NAO e inventada: os itens
sao enumerados da tela de verdade e a escolha casa com o que estiver la. Nada
de seletor escrito de memoria, e nada de posicao: item sem identificador e sem
texto unico faz o adaptador RECUSAR e pedir o reconhecimento, porque clicar em
"o terceiro da lista" numa tela de tribunal e clicar no que ninguem conferiu.
"""

import pytest


ITENS = [
    {"indice": 0, "identificador": "fl1", "rotulo": "Petição Inicial",
     "habilitado": True},
    {"indice": 1, "identificador": "fl2", "rotulo": "Procuração",
     "habilitado": True},
    {"indice": 2, "identificador": "", "rotulo": "", "habilitado": True},
    {"indice": 3, "identificador": "fl9", "rotulo": "Sentença",
     "habilitado": False},
]


# ----------------------------------------------------------------- seletor

def test_o_seletor_sai_do_identificador_do_item():
    from justica_mcp.esaj import seletor_do_item

    assert seletor_do_item({"identificador": "fl1", "rotulo": "x"}) == '#fl1'


def test_sem_identificador_o_seletor_vai_pelo_texto_exato():
    from justica_mcp.esaj import seletor_do_item

    seletor = seletor_do_item({"identificador": "", "rotulo": "Petição Inicial"})
    assert 'text="Petição Inicial"' == seletor


def test_item_sem_identificador_e_sem_texto_nao_tem_seletor():
    """Posicao na lista nao vira seletor. Clicar em "o terceiro" e clicar no
    que ninguem conferiu, e numa tela de tribunal isso pode dar ciencia."""
    from justica_mcp.esaj import seletor_do_item

    with pytest.raises(ValueError):
        seletor_do_item({"identificador": "", "rotulo": "", "indice": 2})


# ------------------------------------------------------------------ escolha

def test_o_identificador_pedido_manda():
    from justica_mcp.esaj import alvo_na_pasta

    assert alvo_na_pasta(ITENS, "fl2")["identificador"] == "fl2"


def test_o_pedido_tambem_casa_pelo_rotulo():
    from justica_mcp.esaj import alvo_na_pasta

    assert alvo_na_pasta(ITENS, "Procuração")["identificador"] == "fl2"


def test_sem_pedido_no_esaj_a_escolha_e_recusada():
    """No PJe, em branco quer dizer "a mais antiga", porque a linha do tempo
    tem ordem conhecida. A Pasta Digital NAO tem ordem conhecida: nao ha tela
    gravada dela. Escolher em branco seria adivinhar, e adivinhar aqui custa
    uma autenticacao da conta do escritorio."""
    from justica_mcp.esaj import ConsultaESAJIndisponivel, alvo_na_pasta

    with pytest.raises(ConsultaESAJIndisponivel) as erro:
        alvo_na_pasta(ITENS, "")
    assert "qual" in str(erro.value).lower()


def test_pedido_que_nao_existe_recusa_dizendo_o_que_ha():
    from justica_mcp.esaj import ConsultaESAJIndisponivel, alvo_na_pasta

    with pytest.raises(ConsultaESAJIndisponivel) as erro:
        alvo_na_pasta(ITENS, "fl404")
    texto = str(erro.value)
    assert "fl1" in texto and "fl2" in texto


def test_item_desligado_nunca_e_escolhido():
    from justica_mcp.esaj import ConsultaESAJIndisponivel, alvo_na_pasta

    with pytest.raises(ConsultaESAJIndisponivel):
        alvo_na_pasta(ITENS, "fl9")


def test_pasta_sem_item_nenhum_diz_isso_e_nao_devolve_vazio():
    from justica_mcp.esaj import ConsultaESAJIndisponivel, alvo_na_pasta

    with pytest.raises(ConsultaESAJIndisponivel) as erro:
        alvo_na_pasta([], "fl1")
    assert "reconhec" in str(erro.value).lower()


# ------------------------------------------------------------- nunca clicar

def test_alvo_proibido_e_recusado_mesmo_que_o_portal_o_mostre():
    """`#radioEmail` mandaria os autos do cliente para fora por e-mail, e
    `#btnCancelarProcessamento` jogaria fora documento em producao. Eles ja
    sao proibidos no download; a leitura usa a MESMA lista, e nao uma copia
    que diverge."""
    from justica_mcp.esaj import NUNCA_CLICAR, ConsultaESAJIndisponivel, alvo_na_pasta

    for proibido in NUNCA_CLICAR:
        itens = [{"indice": 0, "identificador": proibido.lstrip("#"),
                  "rotulo": "parece inocente", "habilitado": True}]
        with pytest.raises(ConsultaESAJIndisponivel):
            alvo_na_pasta(itens, proibido.lstrip("#"))


# ================================================================== a tela
#
# Daqui para baixo o exercicio e contra NAVEGADOR DE VERDADE. Duble prova que
# o codigo chama o que eu mandei chamar, e nao que o navegador se comporta
# como eu suponho, e foi exatamente essa diferenca que custou a semana: o
# ouvinte de resposta devolvia o corpo da pagina ANTERIOR, em silencio, e so
# um Chromium de verdade mostrou isso.
#
# A arvore servida abaixo NAO afirma como a Pasta Digital do e-SAJ se desenha:
# eu nao vi essa tela. Ela afirma o que a ENUMERACAO precisa saber fazer, que
# e achar item com identificador, item so com texto e item desligado, em
# qualquer arvore. O formato real entra pelo reconhecimento, em campo.

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from conftest import navegador_de_teste

semNavegador = pytest.mark.skipif(
    navegador_de_teste() is None, reason="sem Chromium instalado")

_ARVORE = (
    b'<!doctype html><meta charset="utf-8"><title>Pasta Digital</title>'
    b'<ul>'
    b'<li id="fl1"><a href="#" onclick="return false">Peticao Inicial</a></li>'
    b'<li id="fl2"><a href="#" onclick="return false">Procuracao</a></li>'
    b'<li><a href="#" onclick="return false">Sem identificador</a></li>'
    b'<li id="fl9"><a href="#" onclick="return false" disabled>Sentenca</a></li>'
    b'</ul>'
    b'<button id="radioEmail">Enviar por e-mail</button>'
)


class _Pasta:
    def __init__(self) -> None:
        class Tratador(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(_ARVORE)))
                self.end_headers()
                self.wfile.write(_ARVORE)

        self._s = ThreadingHTTPServer(("127.0.0.1", 0), Tratador)
        self.endereco = f"http://127.0.0.1:{self._s.server_address[1]}/"
        threading.Thread(target=self._s.serve_forever, daemon=True).start()

    def parar(self):
        self._s.shutdown()
        self._s.server_close()


@semNavegador
def test_a_enumeracao_le_a_tela_de_verdade_e_nao_um_duble():
    from playwright.sync_api import sync_playwright

    from justica_mcp.esaj import itens_da_pasta

    pasta = _Pasta()
    try:
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=navegador_de_teste())
            pagina = nav.new_page()
            pagina.goto(pasta.endereco)
            itens = itens_da_pasta(pagina)
            nav.close()
    finally:
        pasta.parar()

    por_id = {i["identificador"]: i for i in itens if i["identificador"]}
    assert "fl1" in por_id and "fl2" in por_id, (
        f"a enumeracao nao achou os itens com identificador: {itens}")
    assert "Peticao Inicial" in por_id["fl1"]["rotulo"]
    # Item sem identificador existe e e relatado, mesmo sem poder virar alvo:
    # omiti-lo faria o relato mentir sobre o que ha na tela.
    assert any(not i["identificador"] and i["rotulo"] for i in itens)


@semNavegador
def test_elemento_sem_identificador_e_sem_texto_nao_vira_item():
    """A tela tem um link que CASA com os candidatos, e nao tem nem `id` nem
    texto: e o caso que o filtro existe para barrar.

    A primeira versao deste teste usava uma pagina sem elemento nenhum, e
    passava com o filtro removido: nao havia candidato para filtrar. Guarda
    que passa com o defeito de volta nao e guarda, e esta nao estava provando
    nada."""
    from playwright.sync_api import sync_playwright

    from justica_mcp.esaj import itens_da_pasta

    with sync_playwright() as p:
        nav = p.chromium.launch(executable_path=navegador_de_teste())
        pagina = nav.new_page()
        pagina.set_content(
            '<!doctype html><title>vazia</title><a href="#"></a>')
        itens = itens_da_pasta(pagina)
        nav.close()
    assert itens == [], (
        f"um elemento sem identificador e sem texto virou item: {itens}")


@semNavegador
def test_o_relato_da_pasta_nao_leva_texto_de_processo_para_a_conversa():
    """O relato e colado em conversa. A promessa do projeto e que nenhum dado
    de processo apareca nele, e por isso ele conta e nomeia estrutura, nunca
    o rotulo do documento."""
    from playwright.sync_api import sync_playwright

    from justica_mcp.esaj import relatar_a_pasta

    pasta = _Pasta()
    try:
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=navegador_de_teste())
            pagina = nav.new_page()
            pagina.goto(pasta.endereco)
            relato = relatar_a_pasta(pagina)
            nav.close()
    finally:
        pasta.parar()

    texto = repr(relato)
    assert "Peticao Inicial" not in texto and "Procuracao" not in texto, (
        f"o relato levou rotulo de documento para a conversa: {texto}")
    assert relato["itens"] >= 3, relato
    assert "fl1" in relato["identificadores"], relato


# ============================================================ a porta comum

def test_o_esaj_deixou_de_ser_recusa_na_porta_da_leitura():
    """Antes de 29/11/2026 a porta so conhecia o PJe e levantava
    `NotImplementedError` para todo o resto."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.ler_peca_estruturada)
    assert '"esaj"' in fonte, (
        "a porta da leitura nao reconhece o e-SAJ")


def test_a_recusa_do_esaj_sobe_com_o_relato_da_pasta():
    """A autenticacao ja foi paga quando a peca nao e achada. Se o relato da
    pasta ficar para tras, descobrir por que ela nao foi achada custa OUTRA
    tentativa da conta do escritorio, e foi esse custo que motivou o relato
    existir."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.ler_peca_estruturada)
    assert "pasta" in fonte, (
        "o relato da pasta nao chega a quem recebe a recusa")


def test_o_adaptador_do_esaj_nunca_aceita_termo_sozinho():
    """A Pasta Digital nao tem o botao de ciencia, mas a pagina do processo
    tem. Um adaptador que aceitasse termo abriria a porta para ele."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._ler_peca_no_esaj)
    assert "aceitar_termo" not in fonte, (
        "o adaptador do e-SAJ mexe em aceite de termo")


# ================================================== o reconhecimento da pasta

def test_existe_um_reconhecimento_da_pasta_na_linha_de_comando():
    """O que falta ao adaptador do e-SAJ nao e codigo, e TELA: ninguem gravou
    a arvore de documentos da Pasta Digital. Este comando e o que troca o
    palpite por medicao, em campo, gastando UMA tentativa de proposito."""
    import inspect

    from justica_mcp import cli

    fonte = inspect.getsource(cli)
    assert '"reconhecer-pasta"' in fonte


def test_o_reconhecimento_da_pasta_recusa_sem_a_confirmacao_e_nao_autentica(
        capsys, monkeypatch):
    """Ele autentica de verdade. Um comando de diagnostico que gasta tentativa
    sem avisar e pior que nenhum.

    Este teste RODA o comando, em vez de ler o codigo-fonte dele. Ler a fonte
    provaria que a palavra esta la, e nao que a recusa acontece antes de o
    portal ser tocado, que e o que importa."""
    from justica_mcp import cli, portal

    def nao_deveria_chegar_aqui(*_a, **_k):  # pragma: no cover
        raise AssertionError("autenticou sem a confirmacao do operador")

    monkeypatch.setattr(portal, "reconhecer_pasta_digital",
                        nao_deveria_chegar_aqui)

    codigo = cli.main(["reconhecer-pasta", "--tribunal", "TJSP",
                       "--processo", "0000001-78.2020.8.26.0100"])
    assert codigo == 1
    assert "--confirmo-tentativa-unica" in capsys.readouterr().err


def test_o_manifesto_nao_promete_menos_portais_do_que_o_codigo_atende():
    """Descricao de ferramenta e contrato: e por ela que o agente decide se
    vale tentar.

    Esta semana custou tres vezes o preco de informacao duplicada que
    diverge: tres listas de seletor de recado, duas de aviso e dois caminhos
    de login. A descricao do manifesto e mais uma copia da mesma verdade, e
    a hora de amarrar as duas e agora, nao depois de o agente recusar o e-SAJ
    por ler uma descricao velha.
    """
    import inspect
    import json
    import pathlib
    import re

    from justica_mcp import portal

    raiz = pathlib.Path(inspect.getfile(portal)).parents[2]
    manifesto = json.loads((raiz / "conector" / "manifest.json").read_text(
        encoding="utf-8"))
    descricao = next(
        t["description"] for t in manifesto["tools"]
        if t["name"] == "justica_ler_peca_no_portal")

    # Os sistemas que o codigo REALMENTE atende, lidos da fonte, e nao de uma
    # segunda lista escrita a mao aqui, que divergiria igual.
    fonte = inspect.getsource(portal.ler_peca_estruturada)
    linha = re.search(r"ADAPTADORES_DE_LEITURA = \(([^)]*)\)", fonte)
    assert linha, "nao achei a lista de adaptadores no codigo"
    atendidos = re.findall(r'"([a-z-]+)"', linha.group(1))
    assert atendidos, "a lista de adaptadores veio vazia"

    baixa = descricao.lower()
    faltando = [s for s in atendidos if s.lower() not in baixa]
    assert not faltando, (
        f"o manifesto nao menciona {faltando}, que o codigo atende. "
        f"Descricao atual: {descricao!r}")
