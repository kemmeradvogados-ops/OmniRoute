"""Ler uma peca no Visualizador do Portal de Servicos, sem gravar arquivo.

O Visualizador deste portal e diferente dos outros dois, e isso decide o
desenho. Medido e registrado no proprio `dcp.py` desde outubro:

  - NAO ha um arquivo por peca. O processo e um documento continuo, e o
    indice diz em que PAGINA cada peca comeca. Os numeros saltam (3, 12, 13,
    92, 93), correcao do proprio advogado em 08/10/2026;
  - ja existe o caminho que baixa UMA peca, escolhida pela pagina inicial:
    desmarca tudo, marca aquela, pede o arquivo;
  - e o portal entrega o arquivo como BLOB, cujos bytes o projeto ja le para
    a memoria antes de gravar.

Entao ler sem gravar aqui nao e maquinaria nova: e nao chamar a gravacao. O
que este arquivo garante e que "nao chamar" seja verdade, e nao intencao.
"""

import pytest


# Um indice como `indice_com_paginas` o devolve: (pagina_inicial, elemento,
# marca). Elemento e marca sao dubles; o que se exercita e a ESCOLHA.
class _Marca:
    def __init__(self, nome):
        self.nome = nome


INDICE = [
    (3, object(), _Marca("inicial")),
    (12, object(), _Marca("cpf")),
    (92, object(), _Marca("grerj")),
]


def test_a_peca_e_escolhida_pela_pagina_em_que_comeca():
    from justica_mcp.dcp import escolher_pela_pagina

    inicio, _elemento, marca = escolher_pela_pagina(INDICE, 12)
    assert inicio == 12 and marca.nome == "cpf"


def test_pagina_que_nao_existe_recusa_dizendo_quais_existem():
    from justica_mcp.dcp import DownloadIndisponivel, escolher_pela_pagina

    with pytest.raises(DownloadIndisponivel) as erro:
        escolher_pela_pagina(INDICE, 50)
    texto = str(erro.value)
    assert "3" in texto and "12" in texto and "92" in texto


def test_duas_pecas_na_mesma_pagina_recusam_em_vez_de_chutar():
    """Pegar o errado seria pior que nao pegar: o advogado leria a peca
    trocada sem ter como perceber."""
    from justica_mcp.dcp import DownloadIndisponivel, escolher_pela_pagina

    ambiguo = INDICE + [(12, object(), _Marca("outro"))]
    with pytest.raises(DownloadIndisponivel):
        escolher_pela_pagina(ambiguo, 12)


def test_peca_sem_caixa_de_marcacao_recusa():
    from justica_mcp.dcp import DownloadIndisponivel, escolher_pela_pagina

    with pytest.raises(DownloadIndisponivel):
        escolher_pela_pagina([(7, object(), None)], 7)


def test_a_escolha_e_uma_funcao_so_para_baixar_e_para_ler():
    """Guarda contra o copiar e colar. Quatro vezes nesta semana um trecho
    duplicado divergiu do seu gemeo, e a ultima foi ontem."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.baixar_uma_peca)
    assert "escolher_pela_pagina(" in fonte, (
        "o download voltou a escolher a peca por conta propria")


# ------------------------------------------------- o sorvedouro que nao grava

def test_existe_um_sorvedouro_que_recebe_a_descarga_e_nao_grava():
    """`escutar_descargas` ja recebe o gravador como parametro: essa costura
    e o que permite ler sem gravar, sem tocar no caminho do download."""
    from justica_mcp.dcp import nao_gravar

    class _Baixado:
        suggested_filename = "processo.pdf"
        url = "blob:https://exemplo.invalido/abc"

        def path(self):  # pragma: no cover - nao deve ser chamado
            raise AssertionError("o sorvedouro foi atras do arquivo em disco")

        def save_as(self, *_a):  # pragma: no cover
            raise AssertionError("o sorvedouro gravou")

    assert nao_gravar(_Baixado()) is None


def test_sem_bytes_do_blob_a_leitura_recusa_e_nao_cai_no_disco():
    """O download tem tres redeas, e duas passam pelo disco. A LEITURA tem
    uma so: o blob. Cair nas outras gravaria arquivo justamente no caminho
    que promete nao gravar, e a promessa e o produto."""
    from justica_mcp.dcp import DownloadIndisponivel, bytes_do_capturado

    with pytest.raises(DownloadIndisponivel) as erro:
        bytes_do_capturado([{"url": "https://exemplo.invalido/x.pdf",
                             "bytes": None, "arquivo": "/tmp/x.pdf"}])
    baixo = str(erro.value).lower()
    assert "disco" in baixo or "memoria" in baixo


def test_com_bytes_do_blob_a_leitura_os_devolve():
    from justica_mcp.dcp import bytes_do_capturado

    assert bytes_do_capturado(
        [{"url": "blob:x", "bytes": b"%PDF-1.4 ...", "arquivo": None}]
    ) == b"%PDF-1.4 ..."


def test_captura_vazia_nao_devolve_vazio_em_silencio():
    from justica_mcp.dcp import DownloadIndisponivel, bytes_do_capturado

    with pytest.raises(DownloadIndisponivel):
        bytes_do_capturado([])


def test_o_que_nao_e_pdf_e_recusado_antes_de_virar_texto():
    """A tela pode entregar uma pagina de erro com cara de arquivo. Ler isso
    como peca devolveria lixo ao advogado com aparencia de conteudo."""
    from justica_mcp.dcp import DownloadIndisponivel, bytes_do_capturado

    with pytest.raises(DownloadIndisponivel) as erro:
        bytes_do_capturado([{"url": "blob:x", "bytes": b"<!doctype html>",
                             "arquivo": None}])
    assert "pdf" in str(erro.value).lower()


# ================================================== a leitura de ponta a ponta

class _Pagina:
    """Visualizador de mentira, com o bastante para o caminho correr."""

    url = "https://www3.exemplo.invalido/visualizador"

    def __init__(self, bytes_do_blob=b"%PDF-1.4 fingido"):
        self.bytes_do_blob = bytes_do_blob
        self.cliques = []

    def wait_for_timeout(self, _ms):
        pass


class _GuardaLiberando:
    def __init__(self):
        self.permissoes = []

    def pode_executar(self, *_a, **_k):
        return True

    def avaliar(self, *_a, **_k):
        class _Ok:
            def exigir(self_inner):
                return True
        return _Ok()


def _montar(monkeypatch, *, bytes_do_blob=b"%PDF-1.4 fingido", indice=None,
            calar_a_auditoria=True):
    """Troca as pecas que falam com o navegador, e so elas."""
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "permitir_o_download_marcado", lambda *a, **k: None)
    monkeypatch.setattr(dcp, "abrir_caixa_de_selecao", lambda *a, **k: True)
    monkeypatch.setattr(dcp, "esperar_o_indice",
                        lambda *a, **k: indice if indice is not None else INDICE)
    monkeypatch.setattr(dcp, "desmarcar_tudo", lambda *a, **k: 0)
    monkeypatch.setattr(dcp, "marcar_item", lambda *a, **k: True)
    monkeypatch.setattr(
        dcp, "pedir_os_marcados",
        lambda *a, **k: {"capturados": [{"url": "blob:x",
                                         "bytes": bytes_do_blob,
                                         "arquivo": None}],
                         "parada": None, "contexto": None,
                         "pasta_do_navegador": None, "antes_do_pedido": None})
    if calar_a_auditoria:
        monkeypatch.setattr(dcp, "_registrar_leitura", lambda **k: None)


def test_a_leitura_devolve_texto_e_diz_que_nao_gravou(monkeypatch):
    from justica_mcp import dcp

    _montar(monkeypatch)
    monkeypatch.setattr(
        "justica_mcp.pecas.texto_das_folhas",
        lambda *a, **k: {"texto": "PETICAO INICIAL", "folhas_na_peca": 4})

    lido = dcp.ler_peca_no_visualizador(
        _Pagina(), _GuardaLiberando(), pagina_inicial=12)
    assert lido["texto"] == "PETICAO INICIAL"
    assert lido["pagina_inicial"] == 12
    assert lido["gravado_em_disco"] is False


def test_a_leitura_passa_o_sorvedouro_que_nao_grava(monkeypatch):
    """A PROMESSA DO CAMINHO. Passar o gravador do download aqui faria a
    leitura gravar arquivo exatamente onde ela promete nao gravar."""
    from justica_mcp import dcp

    vistos = {}

    def _espiao(*_a, **kw):
        vistos["gravar"] = kw.get("gravar")
        return {"capturados": [{"url": "blob:x", "bytes": b"%PDF-1.4 x",
                                "arquivo": None}],
                "parada": None, "contexto": None,
                "pasta_do_navegador": None, "antes_do_pedido": None}

    _montar(monkeypatch)
    monkeypatch.setattr(dcp, "pedir_os_marcados", _espiao)
    monkeypatch.setattr("justica_mcp.pecas.texto_das_folhas",
                        lambda *a, **k: {"texto": "x", "folhas_na_peca": 1})

    dcp.ler_peca_no_visualizador(_Pagina(), _GuardaLiberando(),
                                 pagina_inicial=12)
    assert vistos["gravar"] is dcp.nao_gravar, (
        "a leitura nao passou o sorvedouro que se recusa a gravar")


def test_indice_que_nao_aparece_recusa_com_a_forma_da_tela(monkeypatch):
    """A autenticacao ja foi paga. Recusa muda faria descobrir o motivo
    custar outra."""
    from justica_mcp import dcp

    _montar(monkeypatch, indice=[])
    monkeypatch.setattr(dcp, "relatar_a_forma_do_visualizador",
                        lambda *a, **k: ["niveis: 3", "caixas: 0"])

    with pytest.raises(dcp.DownloadIndisponivel) as erro:
        dcp.ler_peca_no_visualizador(_Pagina(), _GuardaLiberando(),
                                     pagina_inicial=12)
    assert "caixas: 0" in str(erro.value)


def test_a_auditoria_sabe_quem_leu_a_peca(monkeypatch):
    """Com credencial compartilhada o portal nao distingue quem acessou, e a
    unica resposta a "quem leu esta peca" e esta."""
    from justica_mcp import dcp

    # ESPIA ONDE A ANOTACAO CHEGA, e nao os argumentos de quem a envia. A
    # primeira versao olhava os argumentos e nao via `sistema`, que vem do
    # padrao da funcao: ela media a chamada, e nao o registro.
    anotado = {}

    def _espiao(estado, solicitante, tribunal, sistema, numero, peca, resultado):
        anotado.update(solicitante=solicitante, tribunal=tribunal,
                       sistema=sistema, numero=numero, peca=peca,
                       resultado=resultado)

    _montar(monkeypatch, calar_a_auditoria=False)
    monkeypatch.setattr("justica_mcp.captura._registrar", _espiao)
    monkeypatch.setattr("justica_mcp.pecas.texto_das_folhas",
                        lambda *a, **k: {"texto": "x", "folhas_na_peca": 1})

    dcp.ler_peca_no_visualizador(
        _Pagina(), _GuardaLiberando(), pagina_inicial=12,
        solicitante="carlos", tribunal="TJRJ", numero="0000001-16.2019.8.19.0001")
    assert anotado.get("solicitante") == "carlos"
    assert anotado.get("peca") == "12"
    assert anotado.get("sistema") == "dcp"
    assert "sem gravar" in (anotado.get("resultado") or "")


# ========================================================= a porta comum

def test_a_porta_da_leitura_reconhece_o_portal_de_servicos():
    """Le o VALOR da lista, e nao o texto do codigo-fonte.

    Lia o texto ate 30/11/2026, e isso mordeu por engano no dia em que a
    lista subiu de dentro da funcao para o modulo: o codigo continuava certo,
    o teste e que procurava a linha onde ela nao estava mais.
    """
    from justica_mcp import portal

    assert "dcp" in portal.ADAPTADORES_DE_LEITURA, (
        "o Portal de Servicos ficou de fora", portal.ADAPTADORES_DE_LEITURA)


def test_no_portal_de_servicos_a_peca_e_pedida_pela_pagina():
    """Nos outros dois portais a peca se pede pelo identificador do
    documento. Aqui NAO existe identificador por peca: o processo e um
    documento continuo e o indice da a pagina inicial. Aceitar um
    identificador qualquer faria o programa procurar o que nao existe."""
    from justica_mcp.dcp import ConsultaIndisponivel, pagina_pedida

    assert pagina_pedida("12") == 12
    assert pagina_pedida(" 92 ") == 92
    with pytest.raises(ConsultaIndisponivel) as erro:
        pagina_pedida("Peticao Inicial")
    assert "pagina" in str(erro.value).lower()


def test_sem_pedido_o_portal_de_servicos_recusa_em_vez_de_escolher():
    """Como no e-SAJ e ao contrario do PJe: sem ordem conhecida, escolher
    sozinho seria o programa decidir que peca o advogado vai ler."""
    from justica_mcp.dcp import ConsultaIndisponivel, pagina_pedida

    with pytest.raises(ConsultaIndisponivel) as erro:
        pagina_pedida("")
    assert "qual" in str(erro.value).lower()


# ============================================ a linha do resultado, e o grau
#
# Achado em 30/11/2026, ao escolher o processo de referencia deste portal: ele
# esta em grau de recurso. No Portal de Servicos, havendo recurso, O MESMO
# NUMERO APARECE EM MAIS DE UMA LINHA, uma por grau ou serventia, cada uma com
# acervo proprio. O proprio `buscar` ja dizia isso, e ja aceitava escolher a
# linha; a leitura escrita hoje nao passava adiante, e pegava sempre a
# primeira.
#
# O estrago seria silencioso: a peca viria do grau errado, com a cara da
# certa, e nada na resposta denunciaria isso.

def test_a_leitura_aceita_escolher_a_linha_do_resultado():
    import inspect

    from justica_mcp import portal

    assinatura = inspect.signature(portal.ler_peca_estruturada)
    assert "linha" in assinatura.parameters, (
        "a leitura nao deixa escolher a linha, e processo com recurso tem "
        "mais de uma")


def test_a_linha_pedida_chega_na_busca_do_portal_de_servicos(monkeypatch):
    """Aceitar o parametro e nao usa-lo seria pior que nao aceitar: daria a
    impressao de que a escolha foi respeitada.

    Este teste EXECUTA o caminho. A primeira versao lia a fonte procurando
    `linha=linha`, e passou com o defeito de volta porque o texto continuava
    presente num ramo morto. Terceiro caso identico em dois dias: leitura de
    fonte nao mede comportamento."""
    from justica_mcp import dcp, portal

    recebido = {}

    def _busca(pagina, guarda, numero, *a, **kw):
        recebido.update(kw)
        return object()

    monkeypatch.setattr(dcp, "buscar", _busca)
    monkeypatch.setattr(dcp, "abrir_visualizador", lambda *a, **k: object())
    monkeypatch.setattr(
        dcp, "ler_peca_no_visualizador",
        lambda *a, **k: {"texto": "x", "peca": "12", "folhas_na_peca": 1})

    class _Id:
        tribunal = "TJRJ"
        sistema = "dcp"

    class _Num:
        formatado = "0000001-16.2019.8.19.0001"

    guardado = {}
    codigo = portal._ler_peca_no_portal_de_servicos(
        object(), object(), None, _Id(), numero=_Num(), peca="12",
        solicitante=None, ocr=False, segundos=10, guardado=guardado, linha=2)

    assert codigo == 0, guardado
    assert recebido.get("linha") == 2, (
        f"a linha pedida nao chegou a busca: {recebido}")
    assert recebido.get("relato") is not None, (
        "o relato da lista nao foi pedido, entao nao da para saber quantas "
        "linhas havia")


def test_quantas_linhas_havia_chega_a_quem_le():
    """Com mais de uma linha, "li a peca" nao basta: sem saber que havia
    outras, o advogado nao tem como desconfiar do grau."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._ler_peca_no_portal_de_servicos)
    assert "relato" in fonte, "o relato da lista nao e pedido"
    assert "linhas_do_resultado" in fonte, (
        "quantas linhas havia nao chega ao resultado")


def test_a_linha_de_comando_deixa_escolher_a_linha_do_resultado(monkeypatch,
                                                                capsys):
    """RODA o comando, em vez de ler a fonte. Ja houve dois casos nesta
    semana de guarda que lia fonte e passava com o defeito de volta."""
    from justica_mcp import cli, portal

    visto = {}

    def _espiao(*a, **kw):
        visto.update(kw)
        # As chaves que o relato da leitura usa. Devolver menos faria o teste
        # morrer no relato e esconder o que ele mede, que e se a linha chegou.
        return {"texto": "x", "peca": "12", "rotulo": "", "endereco": "",
                "bytes": 10, "folhas_na_peca": 1, "de": 1, "ate": 1,
                "folhas_com_texto": 1, "caracteres": 1}

    monkeypatch.setattr(portal, "ler_peca_estruturada", _espiao)
    monkeypatch.setattr("justica_mcp.pecas.gravar_o_texto",
                        lambda *a, **k: "/tmp/x.txt")

    cli.main(["ler-peca", "--tribunal", "TJRJ", "--sistema", "dcp",
              "--processo", "0000001-16.2019.8.19.0001", "--peca", "12",
              "--linha", "2", "--confirmo-tentativa-unica"])
    assert visto.get("linha") == 2, (
        f"a linha pedida nao chegou a leitura: {visto}")


def test_sem_pedir_a_linha_vale_a_primeira():
    """O padrao nao muda: quem nao pede continua abrindo a primeira."""
    import inspect

    from justica_mcp import portal

    assinatura = inspect.signature(portal.ler_peca_estruturada)
    assert assinatura.parameters["linha"].default == 1
