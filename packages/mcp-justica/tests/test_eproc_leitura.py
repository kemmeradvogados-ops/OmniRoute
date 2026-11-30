"""Ler peca do eproc sem gravar arquivo.

Dos tres portais, este e o mais simples, e nao por sorte: o projeto ja tinha
medido tudo o que importa.

  - `extrair_eventos` le a tabela `tblEventos`, e cada documento do evento ja
    vem com ROTULO e ENDERECO PROPRIO. Nada e aberto nem baixado ali;
  - `baixar_documentos_dos_eventos` ja busca pelo endereco, com os cookies da
    sessao, sem clicar e sem navegar, que e o padrao do projeto desde a Fase 2;
  - e ja confere se o que chegou e documento, depois de a auditoria de
    30/10/2026 flagrar tres telas gravadas como se fossem pecas, com o dano
    resumido numa frase: "o documento parece baixado, mas nao esta".

Entao aqui nao ha interceptacao de rede, como no PJe, nem blob, como no
Portal de Servicos. Ha uma busca por endereco cujos bytes param na memoria em
vez de irem para o disco.
"""

import pytest


EVENTOS = [
    {"evento": "3", "data_hora": "10/05/2026", "descricao": "Peticao inicial",
     "documentos": [{"rotulo": "INIC1", "endereco": "/eproc/doc?id=111"}]},
    {"evento": "2", "data_hora": "09/05/2026", "descricao": "Juntada",
     "documentos": [{"rotulo": "CERT1", "endereco": "/eproc/doc?id=222"},
                    {"rotulo": "CERT2", "endereco": "/eproc/doc?id=333"}]},
    {"evento": "1", "data_hora": "08/05/2026", "descricao": "Distribuicao",
     "documentos": []},
]


# --------------------------------------------------------------- a escolha

def test_evento_com_um_documento_so_e_escolhido_pelo_numero_do_evento():
    from justica_mcp.documentos import escolher_documento_do_evento

    achado = escolher_documento_do_evento(EVENTOS, "3")
    assert achado["rotulo"] == "INIC1"
    assert achado["endereco"] == "/eproc/doc?id=111"
    assert achado["evento"] == "3"


def test_o_rotulo_tambem_identifica_o_documento():
    from justica_mcp.documentos import escolher_documento_do_evento

    assert escolher_documento_do_evento(EVENTOS, "CERT2")["endereco"] == \
        "/eproc/doc?id=333"


def test_evento_com_mais_de_um_documento_recusa_e_lista_os_rotulos():
    """Pegar o errado seria pior que nao pegar: o advogado leria outra peca
    sem ter como perceber."""
    from justica_mcp.documentos import DocumentoIndisponivel, escolher_documento_do_evento

    with pytest.raises(DocumentoIndisponivel) as erro:
        escolher_documento_do_evento(EVENTOS, "2")
    texto = str(erro.value)
    assert "CERT1" in texto and "CERT2" in texto


def test_pedido_que_nao_existe_recusa_dizendo_o_que_ha():
    from justica_mcp.documentos import DocumentoIndisponivel, escolher_documento_do_evento

    with pytest.raises(DocumentoIndisponivel) as erro:
        escolher_documento_do_evento(EVENTOS, "ZZZ9")
    assert "INIC1" in str(erro.value)


def test_sem_pedido_a_escolha_e_recusada():
    """Como no e-SAJ e no Portal de Servicos, e ao contrario do PJe: escolher
    sozinho seria o programa decidir que peca o advogado vai ler."""
    from justica_mcp.documentos import DocumentoIndisponivel, escolher_documento_do_evento

    with pytest.raises(DocumentoIndisponivel) as erro:
        escolher_documento_do_evento(EVENTOS, "")
    assert "qual" in str(erro.value).lower()


def test_evento_sem_documento_nunca_e_escolhido():
    from justica_mcp.documentos import DocumentoIndisponivel, escolher_documento_do_evento

    with pytest.raises(DocumentoIndisponivel):
        escolher_documento_do_evento(EVENTOS, "1")


def test_endereco_de_script_nao_serve_para_buscar():
    """`javascript:` nao e endereco: o link depende de script da pagina. O
    caminho do download ja sabia disso, e a leitura usa a mesma regra."""
    from justica_mcp.documentos import DocumentoIndisponivel, escolher_documento_do_evento

    so_script = [{"evento": "9", "descricao": "x", "documentos": [
        {"rotulo": "X1", "endereco": "javascript:abrir(9)"}]}]
    with pytest.raises(DocumentoIndisponivel) as erro:
        escolher_documento_do_evento(so_script, "9")
    assert "script" in str(erro.value).lower()


# ------------------------------------------------------- os bytes, e o disco

class _Resposta:
    def __init__(self, corpo, ok=True, status=200):
        self._corpo = corpo
        self.ok = ok
        self.status = status

    def body(self):
        return self._corpo

    def header_value(self, _nome):
        return "application/pdf"


class _Pedido:
    def __init__(self, resposta):
        self._resposta = resposta
        self.pedidos = []

    def get(self, endereco, **kw):
        self.pedidos.append(endereco)
        return self._resposta


class _Contexto:
    def __init__(self, resposta):
        self.request = _Pedido(resposta)


class _Pagina:
    url = "https://eproc.exemplo.invalido/eproc/processo"

    def __init__(self, resposta):
        self.context = _Contexto(resposta)


class _GuardaLiberando:
    def __init__(self):
        self.permissoes = []

    def avaliar(self, *_a, **_k):
        class _Ok:
            permitido = True
            motivo = ""
        return _Ok()


def test_os_bytes_vem_da_busca_por_endereco_e_nao_do_disco():
    from justica_mcp.documentos import bytes_do_documento

    pagina = _Pagina(_Resposta(b"%PDF-1.7 conteudo"))
    dados = bytes_do_documento(pagina, _GuardaLiberando(), "/eproc/doc?id=111")
    assert dados == b"%PDF-1.7 conteudo"
    assert pagina.context.request.pedidos, "nao buscou pelo endereco"


def test_o_que_nao_e_documento_recusa_em_vez_de_virar_peca():
    """Item 9 da auditoria de 30/10/2026: tres telas foram gravadas como se
    fossem pecas, e anotadas como copias bem sucedidas."""
    from justica_mcp.documentos import DocumentoIndisponivel, bytes_do_documento

    pagina = _Pagina(_Resposta(b"<!doctype html><title>Sessao expirada"))
    with pytest.raises(DocumentoIndisponivel) as erro:
        bytes_do_documento(pagina, _GuardaLiberando(), "/eproc/doc?id=111")
    baixo = str(erro.value).lower()
    assert "documento" in baixo


def test_resposta_de_erro_do_portal_recusa_dizendo_o_codigo():
    from justica_mcp.documentos import DocumentoIndisponivel, bytes_do_documento

    pagina = _Pagina(_Resposta(b"", ok=False, status=403))
    with pytest.raises(DocumentoIndisponivel) as erro:
        bytes_do_documento(pagina, _GuardaLiberando(), "/eproc/doc?id=111")
    assert "403" in str(erro.value)


def test_a_trava_barra_a_busca_quando_nao_autoriza():
    from justica_mcp.documentos import DocumentoIndisponivel, bytes_do_documento

    class _GuardaBarrando:
        permissoes: list = []

        def avaliar(self, *_a, **_k):
            class _Nao:
                permitido = False
                motivo = "alvo com termo de risco"
            return _Nao()

    pagina = _Pagina(_Resposta(b"%PDF-1.7 x"))
    with pytest.raises(DocumentoIndisponivel) as erro:
        bytes_do_documento(pagina, _GuardaBarrando(), "/eproc/doc?id=111")
    assert "termo de risco" in str(erro.value)
    assert not pagina.context.request.pedidos, (
        "buscou mesmo com a trava barrando")


# ============================================ a montagem e a porta comum

def test_a_leitura_devolve_texto_e_diz_que_nao_gravou(monkeypatch):
    from justica_mcp import documentos

    monkeypatch.setattr(documentos, "extrair_eventos", lambda *_a: EVENTOS)
    monkeypatch.setattr("justica_mcp.pecas.texto_das_folhas",
                        lambda *a, **k: {"texto": "PETICAO", "folhas_na_peca": 2})

    lido = documentos.ler_peca_dos_eventos(
        _Pagina(_Resposta(b"%PDF-1.7 x")), _GuardaLiberando(), peca="3")
    assert lido["texto"] == "PETICAO"
    assert lido["peca"] == "INIC1"
    assert lido["evento"] == "3"
    assert lido["gravado_em_disco"] is False


def test_sem_evento_nenhum_a_leitura_recusa(monkeypatch):
    """Tela sem a tabela de eventos nao e processo sem pecas."""
    from justica_mcp import documentos

    monkeypatch.setattr(documentos, "extrair_eventos", lambda *_a: [])
    with pytest.raises(documentos.DocumentoIndisponivel) as erro:
        documentos.ler_peca_dos_eventos(
            _Pagina(_Resposta(b"%PDF-1.7 x")), _GuardaLiberando(), peca="3")

    # O QUE SE AFERE E A DISTINCAO, e nao que houve recusa.
    #
    # Sem a guarda, a recusa vem assim mesmo, mas pela outra porta: "nao
    # achei '3' nos eventos", que o advogado le como "esta peca nao existe".
    # Sao conclusoes opostas, e a primeira versao deste teste procurava so a
    # palavra "evento", presente nas duas. Passava com o defeito de volta.
    texto = str(erro.value).lower()
    assert "nao foi encontrada" in texto or "nao foi encontrado" in texto, texto
    assert "nao diz que o processo nao tem pecas" in texto, (
        "falta a negacao: tela sem a tabela nao e processo sem pecas")
    assert "nao achei" not in texto, (
        "a recusa saiu pela porta de 'documento nao encontrado'")


def test_a_auditoria_sabe_quem_leu_a_peca_no_eproc(monkeypatch):
    from justica_mcp import documentos

    anotado = {}

    def _espiao(estado, solicitante, tribunal, sistema, numero, peca, resultado):
        anotado.update(solicitante=solicitante, sistema=sistema, peca=peca,
                       resultado=resultado)

    monkeypatch.setattr(documentos, "extrair_eventos", lambda *_a: EVENTOS)
    monkeypatch.setattr("justica_mcp.captura._registrar", _espiao)
    monkeypatch.setattr("justica_mcp.pecas.texto_das_folhas",
                        lambda *a, **k: {"texto": "x", "folhas_na_peca": 1})

    documentos.ler_peca_dos_eventos(
        _Pagina(_Resposta(b"%PDF-1.7 x")), _GuardaLiberando(), peca="3",
        solicitante="carlos", tribunal="TJRJ")
    assert anotado.get("solicitante") == "carlos"
    assert anotado.get("sistema") == "eproc"
    assert anotado.get("peca") == "INIC1"


def test_a_porta_da_leitura_reconhece_o_eproc():
    """Le o VALOR da lista, e nao o texto do codigo-fonte. Mesmo motivo do
    teste irmao em `test_dcp_leitura.py`."""
    from justica_mcp import portal

    assert "eproc" in portal.ADAPTADORES_DE_LEITURA, (
        portal.ADAPTADORES_DE_LEITURA)


# ================================ rotulo que se repete, e a promessa cumprida
#
# Medido em 30/11/2026, no proprio arquivo dos autos do processo de
# referencia deste portal: os rotulos SE REPETEM entre eventos. `CERT1`
# aparece nos eventos 3, 5 e 11; `PET1` nos eventos 7, 8 e 15.
#
# A recusa dizia "informe o numero do evento junto", e o codigo nao aceitava
# isso. Mensagem que manda fazer o impossivel e pior que mensagem muda: ela
# faz o advogado tentar, falhar e nao entender.

REPETIDOS = [
    {"evento": "3", "descricao": "Certidao",
     "documentos": [{"rotulo": "CERT1", "endereco": "/doc?id=3"}]},
    {"evento": "5", "descricao": "Certidao",
     "documentos": [{"rotulo": "CERT1", "endereco": "/doc?id=5"}]},
    {"evento": "11", "descricao": "Certidao",
     "documentos": [{"rotulo": "CERT1", "endereco": "/doc?id=11"}]},
]


def test_rotulo_repetido_sozinho_recusa_e_diz_em_quais_eventos_ele_esta():
    from justica_mcp.documentos import DocumentoIndisponivel, escolher_documento_do_evento

    with pytest.raises(DocumentoIndisponivel) as erro:
        escolher_documento_do_evento(REPETIDOS, "CERT1")
    texto = str(erro.value)
    for evento in ("3", "5", "11"):
        assert evento in texto, texto


def test_evento_e_rotulo_juntos_resolvem_a_ambiguidade():
    """A recusa manda informar o evento junto. Este teste exige que isso
    FUNCIONE, e nao apenas que seja dito."""
    from justica_mcp.documentos import escolher_documento_do_evento

    achado = escolher_documento_do_evento(REPETIDOS, "5:CERT1")
    assert achado["endereco"] == "/doc?id=5"
    assert achado["evento"] == "5"


def test_o_separador_tolera_espaco_e_barra():
    from justica_mcp.documentos import escolher_documento_do_evento

    for pedido in ("11:CERT1", "11 CERT1", "11/CERT1"):
        assert escolher_documento_do_evento(
            REPETIDOS, pedido)["endereco"] == "/doc?id=11"


def test_evento_e_rotulo_que_nao_combinam_recusam():
    """Pedir CERT1 do evento 9, que nao tem CERT1, nao pode cair no do 3."""
    from justica_mcp.documentos import DocumentoIndisponivel, escolher_documento_do_evento

    with pytest.raises(DocumentoIndisponivel) as erro:
        escolher_documento_do_evento(REPETIDOS, "9:CERT1")
    # A MENSAGEM CERTA, e nao qualquer recusa. Sem a guarda, o pedido cai na
    # porta generica e volta "nao achei '9:CERT1' nos eventos", que contem o
    # digito 9 e passava a primeira versao deste teste. Sao conclusoes
    # diferentes: uma diz que o evento 9 nao tem aquele documento, a outra
    # sugere que o pedido inteiro nao foi entendido.
    texto = str(erro.value)
    assert "O evento 9 nao tem" in texto, texto
    assert "nao achei" not in texto.lower(), texto


def test_a_recusa_do_rotulo_repetido_ensina_a_forma_certa():
    """Dizer o que fazer, e nao so que deu errado."""
    from justica_mcp.documentos import DocumentoIndisponivel, escolher_documento_do_evento

    with pytest.raises(DocumentoIndisponivel) as erro:
        escolher_documento_do_evento(REPETIDOS, "CERT1")
    assert "5:CERT1" in str(erro.value) or "evento:rotulo" in str(erro.value)


# ===================================== a integra, antes de dizer que nao ha
#
# Dica do advogado Carlos Aragao, registrada em 30/11/2026, e ela corrige uma
# falha real do caminho escrito hoje.
#
# O eproc abre o processo mas NAO libera os documentos ate se clicar em
# "Acesso integra do processo", no quadro Acoes. Enquanto isso nao acontece,
# os eventos aparecem sem ligacao, com parte dos anexos, ou com "evento nao
# gerou documento" onde deveria haver peca.
#
# A extensao ja sabe clicar nesse link: `_acesso_a_integra`, em `portal.py`.
# Mas so o caminho do DOWNLOAD o usa, e como alternativa. A leitura de peca
# nao o conhecia, entao ela diria "nao achei" onde a resposta certa e "os
# documentos ainda nao foram liberados".
#
# A diferenca nao e de redacao: lida como ausencia, o advogado para de
# procurar uma peca que existe. A regra da propria dica e essa, em palavras:
# nunca dizer que o processo nao tem a peca sem antes ter tentado a integra.

SEM_DOCUMENTO = [
    {"evento": "3", "data_hora": "10/05/2026", "descricao": "Peticao",
     "documentos": []},
    {"evento": "2", "data_hora": "09/05/2026", "descricao": "Juntada",
     "documentos": []},
]


def test_tabela_com_eventos_e_nenhum_documento_fala_da_integra():
    """Eventos existem, documento nenhum: o sinal classico de integra nao
    liberada."""
    from justica_mcp.documentos import DocumentoIndisponivel, escolher_documento_do_evento

    with pytest.raises(DocumentoIndisponivel) as erro:
        escolher_documento_do_evento(SEM_DOCUMENTO, "3")
    texto = str(erro.value).lower()
    assert "integra" in texto, texto
    assert "acesso" in texto, texto


def test_a_recusa_por_falta_de_integra_nao_afirma_que_a_peca_nao_existe():
    """A regra da dica, em teste: nunca dizer que nao ha peca sem ter
    tentado a integra."""
    from justica_mcp.documentos import DocumentoIndisponivel, escolher_documento_do_evento

    with pytest.raises(DocumentoIndisponivel) as erro:
        escolher_documento_do_evento(SEM_DOCUMENTO, "3")
    baixo = str(erro.value).lower()
    # EXIGE A NEGACAO, e nao apenas a ausencia de frases.
    #
    # A primeira versao listava frases proibidas, e passou com o defeito de
    # volta: a minha injecao escreveu "o processo esta sem pecas", forma que a
    # lista nao previa. Lista de proibidas e sempre incompleta; a negacao
    # explicita e verificavel.
    assert "nao diz que o processo" in baixo, baixo
    assert "costuma ser falta de acesso" in baixo, baixo


def test_com_documentos_na_tabela_a_integra_nao_e_mencionada():
    """Mencionar a integra quando ha documentos mandaria o advogado gastar
    uma autenticacao a toa."""
    from justica_mcp.documentos import DocumentoIndisponivel, escolher_documento_do_evento

    with pytest.raises(DocumentoIndisponivel) as erro:
        escolher_documento_do_evento(EVENTOS, "ZZZ9")
    assert "integra" not in str(erro.value).lower()


def test_evento_sem_documento_entre_outros_que_tem_nao_culpa_a_integra():
    """O evento 1 nao tem documento, mas os outros tem: a integra esta
    liberada, e aquele evento e que nao gerou peca."""
    from justica_mcp.documentos import DocumentoIndisponivel, escolher_documento_do_evento

    with pytest.raises(DocumentoIndisponivel) as erro:
        escolher_documento_do_evento(EVENTOS, "1")
    assert "integra" not in str(erro.value).lower()
