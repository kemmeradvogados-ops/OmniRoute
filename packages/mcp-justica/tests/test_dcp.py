"""Visualizador de Processos Eletronicos do Tribunal de Justica do Rio de Janeiro.

Telas lidas em campo em 05 e 06/10/2026: o acompanhamento conduzido pelo
advogado deu a barra de ferramentas, e as fotos que ele enviou deram a caixa
de download, com o texto exato dos tres botoes.

A barra nao da identificador a nenhum botao, e o texto visivel de cada um e o
nome do icone. Quem diz o que o botao faz e o rotulo acessivel.
"""

import pytest

from justica_mcp.dcp import (
    BOTAO_DE_DOWNLOAD, ESCOLHA_CANCELAR, ESCOLHA_INTEGRAL, ESCOLHA_MARCADOS,
    DownloadIndisponivel, achar_botao_de_download, achar_escolha,
    baixar_integra, caixa_de_download_aberta,
)
from conftest import fonte_da_consulta, fonte_do_portal


class _Elemento:
    def __init__(self, pagina, texto="", rotulo=None, visivel=True):
        self.pagina, self.texto, self.rotulo, self.visivel = pagina, texto, rotulo, visivel

    def inner_text(self):
        return self.texto

    def get_attribute(self, nome):
        return {"aria-label": self.rotulo}.get(nome)

    def is_visible(self):
        return self.visivel

    def bounding_box(self):
        return {"x": 10, "y": 10, "width": 40, "height": 40}

    def click(self):
        self.pagina.cliques.append(self.rotulo or self.texto)
        self.pagina.depois_do_clique(self.rotulo or self.texto)


class _Baixado:
    suggested_filename = "0000004-94.2021.8.19.0002.pdf"

    def __init__(self):
        self.gravado_em = None

    def save_as(self, caminho):
        self.gravado_em = caminho
        with open(caminho, "w", encoding="utf-8") as saida:
            saida.write("")


class _Espera:
    def __init__(self, baixado):
        self.value = baixado

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _Visualizador:
    """A tela do visualizador, com a caixa de download fechada no comeco."""

    url = "https://www3.tjrj.jus.br/visproc/#/token"
    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, tem_botao=True, abre_caixa=True, integral=True,
                 entrega_arquivo=True):
        self.cliques = []
        self.abre_caixa, self.integral = abre_caixa, integral
        self.entrega_arquivo = entrega_arquivo
        self.caixa_aberta = False
        self.baixado = _Baixado()
        self.ouvintes = []
        self.fechada = False
        self.barra = []
        if tem_botao:
            self.barra.append(
                _Elemento(self, "download_for_offline", BOTAO_DE_DOWNLOAD))

    # O navegador de verdade nao devolve o arquivo no retorno do clique: ele
    # AVISA, por evento, quando o portal entrega. Falso que entregasse no
    # retorno escondia exatamente o defeito de 09/10/2026.
    def on(self, evento, funcao):
        if evento == "download":
            self.ouvintes.append(funcao)

    def remove_listener(self, evento, funcao):
        if evento == "download" and funcao in self.ouvintes:
            self.ouvintes.remove(funcao)

    def is_closed(self):
        return self.fechada

    def depois_do_clique(self, texto=""):
        if self.abre_caixa:
            self.caixa_aberta = True
        if texto in (ESCOLHA_INTEGRAL, ESCOLHA_MARCADOS) and self.entrega_arquivo:
            for ouvinte in list(self.ouvintes):
                ouvinte(self.baixado)

    def _botoes_da_caixa(self):
        if not self.caixa_aberta:
            return []
        textos = [ESCOLHA_CANCELAR, ESCOLHA_MARCADOS]
        if self.integral:
            textos.append(ESCOLHA_INTEGRAL)
        return [_Elemento(self, t) for t in textos]

    def query_selector_all(self, seletor):
        if seletor.startswith("[aria-label"):
            return list(self.barra)
        if seletor.startswith("[title") or seletor.startswith("[alt"):
            return []
        return self._botoes_da_caixa() + list(self.barra)

    def wait_for_timeout(self, _):
        pass



class _Guarda:
    def __init__(self):
        self.permissoes = []
        self.autorizados = []

    def pode_executar(self, acao, seletor, url=None):
        self.autorizados.append(seletor)


# ---------------- achar o botao da barra ----------------

def test_o_botao_da_barra_e_achado_pelo_rotulo():
    """Texto visivel e o nome do icone; quem diz o que ele faz e o rotulo."""
    tela = _Visualizador()
    assert achar_botao_de_download(tela) is not None


def test_barra_sem_o_botao_devolve_nada():
    assert achar_botao_de_download(_Visualizador(tem_botao=False)) is None


# ---------------- a caixa de download ----------------

def test_a_caixa_so_conta_como_aberta_com_as_duas_escolhas():
    """Titulo e texto solto e pode aparecer noutro lugar; os dois botoes juntos
    so existem nessa caixa."""
    tela = _Visualizador()
    assert caixa_de_download_aberta(tela) is False
    tela.caixa_aberta = True
    assert caixa_de_download_aberta(tela) is True


def test_as_escolhas_sao_achadas_pelo_texto_exato():
    tela = _Visualizador()
    tela.caixa_aberta = True
    assert achar_escolha(tela, ESCOLHA_INTEGRAL) is not None
    assert achar_escolha(tela, ESCOLHA_MARCADOS) is not None
    assert achar_escolha(tela, "Salvar") is None


# ---------------- o download ----------------

def test_o_caminho_completo_grava_o_arquivo(tmp_path):
    tela, guarda = _Visualizador(), _Guarda()
    arquivo = baixar_integra(tela, guarda, tmp_path, "0000004", segundos=5)
    assert arquivo.startswith(str(tmp_path))
    assert tela.cliques == [BOTAO_DE_DOWNLOAD, ESCOLHA_INTEGRAL]


def test_a_escolha_e_sempre_a_integral_nunca_a_dos_marcados(tmp_path):
    """Um PDF parcial guardado como integra e pior que arquivo nenhum, porque
    ninguem volta a conferir o que ja esta na pasta."""
    tela, guarda = _Visualizador(), _Guarda()
    baixar_integra(tela, guarda, tmp_path, "0000004", segundos=5)
    assert ESCOLHA_MARCADOS not in tela.cliques


def test_sem_a_escolha_integral_o_caminho_para(tmp_path):
    tela, guarda = _Visualizador(integral=False), _Guarda()
    with pytest.raises(DownloadIndisponivel, match="Carregados"):
        baixar_integra(tela, guarda, tmp_path, "0000004", segundos=5)
    assert ESCOLHA_MARCADOS not in tela.cliques


def test_a_recusa_explica_por_que_nao_usa_os_marcados(tmp_path):
    tela, guarda = _Visualizador(integral=False), _Guarda()
    with pytest.raises(DownloadIndisponivel) as erro:
        baixar_integra(tela, guarda, tmp_path, "0000004", segundos=5)
    recado = str(erro.value)
    assert "so o que foi marcado" in recado
    assert "pior que arquivo nenhum" in recado


def test_sem_o_botao_da_barra_nada_e_clicado(tmp_path):
    tela, guarda = _Visualizador(tem_botao=False), _Guarda()
    with pytest.raises(DownloadIndisponivel, match="nao esta na barra"):
        baixar_integra(tela, guarda, tmp_path, "0000004", segundos=5)
    assert tela.cliques == []


def test_processo_grande_que_nao_baixa_diz_o_que_fazer(tmp_path):
    """O advogado informou em 06/10/2026 que processo grande as vezes nao baixa
    de uma vez."""
    tela, guarda = _Visualizador(entrega_arquivo=False), _Guarda()
    with pytest.raises(DownloadIndisponivel) as erro:
        baixar_integra(tela, guarda, tmp_path, "0000004", segundos=5)
    recado = str(erro.value)
    assert "nao baixa de uma vez" in recado
    # E a corrida gasta traz o indice junto, para que a proxima ja saiba
    # marcar os documentos em vez de descobrir isso numa rodada so para isso.
    assert "O INDICE DE DOCUMENTOS, para baixar em partes" in recado
    # Neste falso nao ha o botao da caixa de selecao, e o relato diz isso em
    # vez de calar: "nao li o indice" e diferente de "o indice esta vazio".
    assert "Exibir caixa de seleção" in recado


# ---------------- a trava ----------------

def test_a_trava_autoriza_so_os_dois_cliques_deste_caminho(tmp_path):
    tela, guarda = _Visualizador(), _Guarda()
    baixar_integra(tela, guarda, tmp_path, "0000004", segundos=5)
    assert guarda.autorizados == [
        f'[aria-label="{BOTAO_DE_DOWNLOAD}"]', f"texto={ESCOLHA_INTEGRAL}"]
    # A autorizacao nomeia os dois, e nenhum terceiro botao da caixa.
    liberados = guarda.permissoes[0].seletores_clicaveis
    assert ESCOLHA_MARCADOS not in " ".join(liberados)
    assert ESCOLHA_CANCELAR not in " ".join(liberados)


def test_o_arquivo_nao_e_declarado_completo():
    """Quem confere a completude e o acervo, contra o indice."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.baixar_integra)
    assert "NAO e declarado completo aqui" in fonte
    assert "Quem confere a completude e o acervo" in fonte


# ==========================================================================
# Consulta processual do Portal de Servicos
#
# Telas fotografadas em 06/10/2026, versao 5.25.2. O numero NAO e dividido em
# seis campos como no PJe: sao dois, com `.8.19.` escrito fixo entre eles.
# ==========================================================================

from justica_mcp.core.cnj import parse_numero  # noqa: E402
from justica_mcp.dcp import (  # noqa: E402
    BOTAO_PESQUISAR, BOTAO_VISUALIZADOR, CAMPO_INICIO, CAMPO_ORIGEM,
    ConsultaIndisponivel, buscar, conferir_tribunal, endereco_da_consulta,
    partes_do_numero, quadro_da_consulta,
)

PROCESSO = "0000004-94.2021.8.19.0002"
LOGIN = "https://www3.tjrj.jus.br/idserverjus-front/#/login?indGet=true&sgSist=X"


def test_o_endereco_da_consulta_vem_do_de_login():
    assert endereco_da_consulta(LOGIN) == (
        "https://www3.tjrj.jus.br/portalservicos/#/consproc/consultaportal")


def test_sem_endereco_de_login_nao_ha_consulta():
    with pytest.raises(ConsultaIndisponivel, match="Sem endereco"):
        endereco_da_consulta("")


def test_o_numero_e_dividido_em_dois_campos():
    """O primeiro leva sequencial, digito e ano juntos; o segundo so a origem.
    Entre eles o portal escreve `.8.19.` e nao pergunta nada."""
    assert partes_do_numero(parse_numero(PROCESSO)) == ("0000004-94.2021", "0002")


def test_numero_de_outro_tribunal_e_recusado_antes_de_digitar():
    """O portal impoe segmento e tribunal. Mandar numero de outro montaria,
    em silencio, o numero de UM PROCESSO QUE NAO E O PEDIDO."""
    with pytest.raises(ConsultaIndisponivel, match="so serve ao Tribunal de"):
        conferir_tribunal(parse_numero("0000001-78.2020.8.26.0100"))


def test_numero_do_rio_passa():
    conferir_tribunal(parse_numero(PROCESSO))


# ---------------- a tela da consulta ----------------

class _CampoDoNumero:
    def __init__(self, quadro, identificador, nome=None, aceita=True,
                 aceita_teclado=True):
        self.quadro, self.identificador, self.nome = quadro, identificador, nome
        self.aceita, self.valor, self.marcado = aceita, "", False
        self.aceita_teclado = aceita_teclado

    def get_attribute(self, nome):
        return {"id": self.identificador, "name": self.nome}.get(nome)

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 5, "y": 5, "width": 200, "height": 30}

    def click(self):
        self.marcado = True
        self.quadro.cliques.append(self.identificador or self.nome)

    def fill(self, valor):
        if self.aceita or valor == "":
            self.valor = valor

    def type(self, valor, delay=None):
        if self.aceita_teclado:
            self.valor = valor

    def evaluate(self, roteiro):
        if "checked" in roteiro:
            return self.marcado
        if "replace" in roteiro:
            return "".join(c for c in self.valor if c.isdigit())
        return self.valor

    def inner_text(self):
        return ""


class _BotaoDoQuadro:
    def __init__(self, quadro, texto):
        self.quadro, self.texto = quadro, texto

    def inner_text(self):
        return self.texto

    def get_attribute(self, _):
        return None

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 5, "y": 5, "width": 90, "height": 30}

    def click(self):
        self.quadro.cliques.append(self.texto)
        # Clicar em "Entrar" na tela do tipo de usuario TIRA dela: e o que o
        # portal faz, e desde 07/10/2026 e o que a prova positiva exige. Falso
        # que fica parado na mesma tela estaria descrevendo um portal que nao
        # existe, e reprovaria o programa por fazer a coisa certa.
        if self.texto == "Entrar":
            destino = getattr(self.quadro, "destino_do_entrar", None)
            if destino is not None:
                self.quadro.url = destino


class _QuadroDaConsulta:
    url = "https://www3.tjrj.jus.br/consultaprocessual/#/consultaportal"
    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, sem=(), aceita=True, unica_marcada=True,
                 aceita_teclado=True):
        self.cliques = []
        self.sem = set(sem)
        self.inicio = _CampoDoNumero(self, None, "numeroProcesso", aceita,
                                     aceita_teclado)
        self.origem = _CampoDoNumero(self, "inputSufixoUnica3", None, aceita,
                                     aceita_teclado)
        self.unica = _CampoDoNumero(self, "numeracaoUnica")
        self.unica.marcado = unica_marcada
        self.botoes = [_BotaoDoQuadro(self, BOTAO_PESQUISAR),
                       _BotaoDoQuadro(self, "Limpar Filtros")]

    def query_selector_all(self, seletor):
        if seletor == CAMPO_INICIO:
            return [] if CAMPO_INICIO in self.sem else [self.inicio]
        if seletor == CAMPO_ORIGEM:
            return [] if CAMPO_ORIGEM in self.sem else [self.origem]
        return list(self.botoes)

    def query_selector(self, seletor):
        if seletor == "#numeracaoUnica":
            return self.unica
        achados = self.query_selector_all(seletor)
        return achados[0] if achados else None


class _ItemDeMenu:
    def __init__(self, portal, nome, leva_a_consulta=False):
        self.portal, self.nome = portal, nome
        self.leva_a_consulta = leva_a_consulta

    def inner_text(self):
        return self.nome

    def get_attribute(self, _):
        return None

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 5, "y": 5, "width": 120, "height": 30}

    def click(self):
        self.portal.cliques.append(self.nome)
        if self.nome == "menu":
            self.portal.menu_aberto = True
        if self.leva_a_consulta and self.portal.o_menu_funciona:
            self.portal.url = (
                "https://www3.tjrj.jus.br/portalservicos/#/consproc/consultaportal")


class _PortalDeServicos:
    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, quadro, comeca_na_consulta=True, tem_menu=True,
                 o_menu_funciona=True):
        self.quadro = quadro
        self.frames = [self, quadro]
        self.navegou = []
        self.cliques = []
        self.menu_aberto = False
        self.tem_menu = tem_menu
        self.o_menu_funciona = o_menu_funciona
        self.url = ("https://www3.tjrj.jus.br/portalservicos/#/consproc/consultaportal"
                    if comeca_na_consulta
                    else "https://www3.tjrj.jus.br/portalservicos/#/dashboard")

    def goto(self, destino, **kw):
        self.navegou.append(destino)

    def query_selector_all(self, seletor):
        if seletor == "#CONSULTAS":
            return [_ItemDeMenu(self, "menu")] if self.tem_menu else []
        if self.menu_aberto:
            return [_ItemDeMenu(self, "Consultas Processuais", True)]
        return []

    def query_selector(self, seletor):
        achados = self.query_selector_all(seletor)
        return achados[0] if achados else None

    def wait_for_timeout(self, _):
        pass

    def wait_for_load_state(self, *a, **kw):
        pass

    def wait_for_timeout(self, _):
        pass


def test_o_quadro_embutido_e_escolhido_pelo_caminho():
    """O relato da pagina de fora dizia '0 campos': o que importa esta no
    quadro."""
    quadro = _QuadroDaConsulta()
    assert quadro_da_consulta(_PortalDeServicos(quadro)) is quadro


def test_pagina_sem_quadro_devolve_ela_mesma():
    class _Sozinha:
        url = "https://x/y"
        frames = []

    sozinha = _Sozinha()
    assert quadro_da_consulta(sozinha) is sozinha


def test_a_busca_preenche_os_dois_campos_e_pesquisa():
    quadro = _QuadroDaConsulta()
    portal = _PortalDeServicos(quadro)
    buscar(portal, _Guarda(), parse_numero(PROCESSO), LOGIN, 5)
    assert quadro.inicio.valor == "0000004-94.2021"
    assert quadro.origem.valor == "0002"
    assert quadro.cliques[-1] == BOTAO_PESQUISAR


def test_a_numeracao_unica_ja_marcada_nao_e_clicada_de_novo():
    quadro = _QuadroDaConsulta(unica_marcada=True)
    buscar(_PortalDeServicos(quadro), _Guarda(), parse_numero(PROCESSO), LOGIN, 5)
    assert "numeracaoUnica" not in quadro.cliques


def test_numeracao_antiga_marcada_e_corrigida():
    """Digitar o numero unico com 'Antiga' marcada devolve 'nada encontrado',
    que o advogado leria como processo inexistente."""
    quadro = _QuadroDaConsulta(unica_marcada=False)
    buscar(_PortalDeServicos(quadro), _Guarda(), parse_numero(PROCESSO), LOGIN, 5)
    assert "numeracaoUnica" in quadro.cliques


def test_tela_sem_um_dos_campos_para_antes_de_digitar():
    quadro = _QuadroDaConsulta(sem=[CAMPO_ORIGEM])
    with pytest.raises(ConsultaIndisponivel, match="inputSufixoUnica3"):
        buscar(_PortalDeServicos(quadro), _Guarda(), parse_numero(PROCESSO), LOGIN, 1)
    assert quadro.cliques == []


def test_campo_que_so_aceita_teclado_nao_derruba_a_busca():
    """`fill` sozinho desiste em silencio em campo controlado por framework, e
    aqui desistir custaria o login inteiro."""
    quadro = _QuadroDaConsulta(aceita=False)
    buscar(_PortalDeServicos(quadro), _Guarda(), parse_numero(PROCESSO), LOGIN, 5)
    assert quadro.inicio.valor == "0000004-94.2021"
    assert quadro.cliques[-1] == BOTAO_PESQUISAR


def test_campo_que_engole_o_valor_nao_vira_pesquisa():
    """Mascara que recusa o formato deixa o campo vazio sem reclamar, e a busca
    volta 'nada encontrado' por defeito nosso."""
    quadro = _QuadroDaConsulta(aceita=False, aceita_teclado=False)
    with pytest.raises(ConsultaIndisponivel, match="nao confere"):
        buscar(_PortalDeServicos(quadro), _Guarda(), parse_numero(PROCESSO), LOGIN, 5)
    assert BOTAO_PESQUISAR not in quadro.cliques


def test_numero_de_outro_tribunal_nem_chega_a_navegar():
    quadro = _QuadroDaConsulta()
    portal = _PortalDeServicos(quadro)
    with pytest.raises(ConsultaIndisponivel, match="so serve ao Tribunal de"):
        buscar(portal, _Guarda(), parse_numero("0000001-78.2020.8.26.0100"), LOGIN, 5)
    assert portal.navegou == []


# ==========================================================================
# O caminho inteiro, ligado ao comando de consulta
# ==========================================================================

def test_o_dcp_entrou_na_lista_de_sistemas_com_consulta():
    from justica_mcp.portal import SISTEMAS_COM_CONSULTA

    assert "dcp" in SISTEMAS_COM_CONSULTA


def test_consultar_sem_documentos_nao_abre_o_visualizador():
    """Consultar e ler a capa; abrir o visualizador e entrar nos autos, e as
    duas coisas nao se confundem so porque ficam na mesma tela.

    A REGRA e a ordem: a decisao sobre documentos vem ANTES de abrir o
    Visualizador. Ate 29/10/2026 este teste procurava a grafia literal
    `documentos == "nenhum"`, e por isso quebrou quando a comparacao, repetida
    em quatro caminhos, virou a funcao `pediu_documentos`. Guardar a grafia e
    guardar menos do que a regra: a mesma comparacao escrita no PJe como `if
    not documentos` deixava 'nenhum' passar, e nenhum teste de texto viu.
    """
    from justica_mcp import portal

    trecho = fonte_do_portal("dcp")
    assert "pediu_documentos(documentos)" in trecho
    assert (trecho.index("pediu_documentos(documentos)")
            < trecho.index("abrir_visualizador("))
    # E a funcao responde o que esta regra precisa que ela responda.
    assert portal.pediu_documentos("nenhum") is False


def test_o_tamanho_do_arquivo_e_sempre_dito():
    """Um PDF parcial guardado como integra nao se denuncia sozinho."""
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    trecho = fonte_do_portal("dcp")
    assert "Tamanho:" in trecho
    assert "CONFIRA se o arquivo tem o processo inteiro" in trecho
    assert "nao baixa de uma vez" in trecho


def test_a_janela_do_visualizador_e_fechada_mesmo_com_falha():
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    trecho = fonte_do_portal("dcp")
    assert "finally:" in trecho and "_fechar(janela)" in trecho


# ==========================================================================
# A entrada no Portal de Servicos nao se pula
#
# Conferido em campo em 06/10/2026: navegar DIRETO para a consulta devolveu a
# pagina publica do tribunal, em `www.tjrj.jus.br`. A sessao do IdServerJus
# existe, e o Portal de Servicos so e alcancado pela entrega que o formulario
# de selecao de sistemas faz.
# ==========================================================================

from justica_mcp.dcp import (  # noqa: E402
    ABRIR_EM_ABA, BOTAO_ENVIAR, LISTA_DE_SISTEMAS, SIGLA_DO_PORTAL,
    entrar_no_portal_de_servicos, escolher_opcao_do_portal,
)


class _ListaDeSistemas:
    def __init__(self, tela, opcoes):
        self.tela, self.opcoes = tela, opcoes
        self.escolhido = None

    def evaluate(self, _):
        return [list(par) for par in self.opcoes]

    def select_option(self, valor):
        self.escolhido = valor

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 5, "y": 5, "width": 200, "height": 30}


class _OpcaoDeAbertura:
    def __init__(self, tela, identificador):
        self.tela, self.identificador = tela, identificador

    def click(self):
        self.tela.cliques.append(self.identificador)

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 5, "y": 5, "width": 20, "height": 20}


class _AbaNova:
    url = "https://www3.tjrj.jus.br/portalservicos/#/dashboard"

    def wait_for_load_state(self, *a, **kw):
        pass

    def is_closed(self):
        return False


class _EsperaDeAba:
    def __init__(self, tela):
        self.tela = tela

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    @property
    def value(self):
        if not self.tela.abre_aba:
            raise RuntimeError("TimeoutError")
        return _AbaNova()


class _Contexto:
    def __init__(self, tela, abas=None):
        self.tela = tela
        self.pages = list(abas or [tela])

    def expect_page(self, timeout=None):
        if not self.tela.abre_aba:
            raise RuntimeError("TimeoutError: nenhuma aba nova")
        return _EsperaDeAba(self.tela)


class _TelaDeSelecao:
    url = "https://www3.tjrj.jus.br/idserverjus-front/#/selecao-sistemas"
    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, opcoes=None, tem_lista=True, tem_enviar=True,
                 abre_aba=True, outras_abas=None):
        self.cliques = []
        self.abre_aba = abre_aba
        self.context = _Contexto(self, [self] + list(outras_abas or []))
        padrao = [("", "Selecione"), (SIGLA_DO_PORTAL, "Portal de Serviços"),
                  ("PORTALSEGURO", "Portal Seguro")]
        self.lista = (_ListaDeSistemas(self, opcoes if opcoes is not None else padrao)
                      if tem_lista else None)
        self.aba = _OpcaoDeAbertura(self, ABRIR_EM_ABA)
        self.enviar = _BotaoDoQuadro(self, BOTAO_ENVIAR) if tem_enviar else None

    def query_selector(self, seletor):
        achados = self.query_selector_all(seletor)
        return achados[0] if achados else None

    def query_selector_all(self, seletor):
        # Responde por seletor, como o navegador: um fake que devolve o mesmo
        # elemento para tudo faz a lista de sistemas ser achada no botao.
        if seletor == LISTA_DE_SISTEMAS:
            return [self.lista] if self.lista else []
        if seletor == ABRIR_EM_ABA:
            return [self.aba]
        return [self.enviar] if self.enviar else []

    def wait_for_timeout(self, _):
        pass

    def is_closed(self):
        return False


def test_a_opcao_do_portal_e_achada_pela_sigla():
    tela = _TelaDeSelecao()
    assert escolher_opcao_do_portal(tela.lista) == SIGLA_DO_PORTAL


def test_a_opcao_do_portal_e_achada_pelo_nome_quando_a_sigla_muda():
    tela = _TelaDeSelecao(opcoes=[("PS2", "Portal de Serviços"), ("X", "Outro")])
    assert escolher_opcao_do_portal(tela.lista) == "PS2"


def test_duas_opcoes_parecidas_nao_viram_escolha():
    """Escolher no escuro levaria a sessao para outro sistema sem dizer nada."""
    tela = _TelaDeSelecao(opcoes=[("A", "Portal de Serviços"),
                                  ("B", "Portal de Serviços antigo")])
    assert escolher_opcao_do_portal(tela.lista) is None


def test_lista_sem_o_portal_devolve_nada():
    tela = _TelaDeSelecao(opcoes=[("SISENVARQ", "Envio de Arquivos")])
    assert escolher_opcao_do_portal(tela.lista) is None


def test_a_entrada_escolhe_marca_a_aba_e_envia():
    tela, guarda = _TelaDeSelecao(), _Guarda()
    janela = entrar_no_portal_de_servicos(tela, guarda, 5)
    assert tela.lista.escolhido == SIGLA_DO_PORTAL
    assert tela.cliques == [ABRIR_EM_ABA, BOTAO_ENVIAR]
    assert janela is not tela


def test_a_abertura_pedida_e_em_aba_nunca_em_janela_destacada():
    """Aba e o que o navegador entrega de forma previsivel; janela destacada
    pode ser barrada sem aviso nenhum."""
    from justica_mcp.dcp import ABRIR_EM_JANELA

    tela, guarda = _TelaDeSelecao(), _Guarda()
    entrar_no_portal_de_servicos(tela, guarda, 5)
    assert ABRIR_EM_JANELA not in tela.cliques


def test_sem_aba_nova_e_sem_portal_o_comando_recusa():
    """Este teste guardava o contrario ate 06/10/2026.

    Ele exigia `is tela`: sem janela nova, devolver a propria aba de selecao e
    deixar a conferencia do formulario julgar. O acompanhamento conduzido pelo
    advogado mostrou que a aba de origem volta para `www.tjrj.jus.br`, e a
    consulta seguia procurando o processo na pagina publica do tribunal. Parar
    aqui, dizendo onde o programa esta, e melhor que seguir na tela errada.
    """
    tela, guarda = _TelaDeSelecao(abre_aba=False), _Guarda()
    with pytest.raises(ConsultaIndisponivel, match="janela propria"):
        entrar_no_portal_de_servicos(tela, guarda, 5)


def test_sem_aba_nova_a_propria_tela_serve_quando_ELA_e_o_portal():
    """O portal as vezes abre na propria aba, e ai nao ha nada a recusar."""
    tela, guarda = _TelaDeSelecao(abre_aba=False), _Guarda()
    tela.url = "https://www3.tjrj.jus.br/portalservicos/#/usuarios/alterar-perfil"
    assert entrar_no_portal_de_servicos(tela, guarda, 5) is tela


def test_tela_sem_a_lista_para_sem_escolher():
    tela, guarda = _TelaDeSelecao(tem_lista=False), _Guarda()
    with pytest.raises(ConsultaIndisponivel, match="nao tem #sistema"):
        entrar_no_portal_de_servicos(tela, guarda, 1)
    assert tela.cliques == []


def test_tela_sem_o_enviar_para_sem_escolher():
    tela, guarda = _TelaDeSelecao(tem_enviar=False), _Guarda()
    with pytest.raises(ConsultaIndisponivel, match="Enviar"):
        entrar_no_portal_de_servicos(tela, guarda, 5)
    assert tela.lista.escolhido is None


def test_a_consulta_passa_pela_selecao_antes_de_buscar():
    """A entrada pela tela de selecao vem ANTES da busca.

    Conferido em campo em 06/10/2026: navegar direto para a consulta devolveu
    a pagina publica do tribunal. A sessao existe, e o Portal de Servicos so e
    alcancado pela entrega que aquele formulario faz.

    Ate 03/11/2026 este teste procurava a grafia `entrar_no_portal_de_servicos(`,
    com parentese colado, e quebrou quando a entrada passou a receber uma
    segunda chance: a funcao virou ARGUMENTO de `entrar_com_segunda_chance`, e
    o parentese deixou de encostar no nome. A regra nunca mudou, e ficou mais
    forte. Guardar a grafia e guardar menos do que a regra."""
    from justica_mcp import portal  # noqa: F401  (o trecho sai do modulo)

    trecho = fonte_do_portal("dcp")
    assert trecho.index("entrar_no_portal_de_servicos") < trecho.index("buscar_dcp(")
    assert "devolveu a" in trecho and "pagina publica" in trecho


def test_a_entrada_no_portal_tem_segunda_chance():
    """Secao 7.1 da auditoria de 29/10 a 01/11/2026: treze dos catorze
    processos de um lote morreram porque a tela de entrada tinha sumido e
    ninguem tentava de novo."""
    import inspect

    from justica_mcp import portal

    trecho = fonte_do_portal("dcp")
    assert "entrar_com_segunda_chance(" in trecho
    fonte = inspect.getsource(portal.entrar_com_segunda_chance)
    assert "sem novo login" in fonte or "sem digitar credencial" in fonte, (
        "a segunda chance nao pode gastar tentativa da conta compartilhada")


# ==========================================================================
# Tipo de usuario, em `#/usuarios/alterar-perfil`
#
# Tela fotografada em 06/10/2026, logo depois de o Portal de Servicos abrir.
# Duas opcoes, "Usuario Comum" e "Advogado", e o botao "Entrar" so habilita
# depois da escolha.
# ==========================================================================

from justica_mcp.dcp import (  # noqa: E402
    PerfilNaoInformado, escolher_perfil, na_tela_de_perfil, perfis_oferecidos,
)


class _ListaDePerfil:
    def __init__(self, tela, textos):
        self.tela, self.textos = tela, textos
        self.escolhido = None

    def evaluate(self, roteiro):
        if "selectedOptions" in roteiro or roteiro == "e => e.value || ''":
            return self.escolhido or ""
        return list(self.textos)

    def select_option(self, label=None, **kw):
        self.escolhido = label

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 5, "y": 5, "width": 200, "height": 30}


class _CaixaComRotulo:
    """A caixa do tipo de usuario e `input[type=text]`, nao botao: o unico
    rotulo dela e o texto cinza que mostra."""

    def __init__(self, tela, rotulo):
        self.tela, self.rotulo = tela, rotulo
        self.valor = ""

    def get_attribute(self, nome):
        return self.rotulo if nome == "placeholder" else None

    def evaluate(self, _):
        return self.valor

    def inner_text(self):
        return self.valor

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 5, "y": 5, "width": 200, "height": 30}

    def click(self):
        self.tela.cliques.append(self.rotulo)
        if self.tela.abre_no_clique:
            self.tela.aberta = True

    def type(self, texto, delay=None):
        self.tela.digitado = texto
        self.tela.aberta = True
        self.valor = ""


class _ItemDaLista:
    """Opcao empilhada por script, que nao e botao nem `option`."""

    def __init__(self, tela, texto):
        self.tela, self.texto = tela, texto

    def inner_text(self):
        return self.texto

    def get_attribute(self, _):
        return None

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 5, "y": 5, "width": 180, "height": 24}

    def click(self):
        self.tela.cliques.append(self.texto)
        if self.tela.caixa is not None and self.tela.assume_o_valor:
            self.tela.caixa.valor = self.texto


class _ListaAberta:
    """O `ul#resultados` da tela de perfil, presente so quando a lista abriu."""

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 10, "y": 120, "width": 240, "height": 90}


class _TelaDePerfil:
    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, url="https://www3.tjrj.jus.br/portalservicos/#/usuarios/alterar-perfil",
                 com_select=True, textos=("Usuário Comum", "Advogado"),
                 abre_no_clique=True, assume_o_valor=True):
        self.url = url
        self.cliques = []
        self.aberta = False
        self.abre_no_clique = abre_no_clique
        self.assume_o_valor = assume_o_valor
        self.digitado = None
        self.textos = list(textos)
        self.lista = _ListaDePerfil(self, textos) if com_select else None
        self.caixa = (None if com_select
                      else _CaixaComRotulo(self, "Selecione perfil do usuário"))
        self.botoes = [_BotaoDoQuadro(self, "Entrar"),
                       _BotaoDoQuadro(self, "Cancelar")]
        self.destino_do_entrar = (
            "https://www3.tjrj.jus.br/portalservicos/#/dashboard")

    def query_selector_all(self, seletor):
        from justica_mcp.dcp import (CAIXA_DO_PERFIL, CAMPO_DO_PERFIL,
                                     ITEM_DA_LISTA, LISTA_DE_RESULTADOS,
                                     SETA_DO_PERFIL)

        if seletor.startswith("select"):
            return [self.lista] if self.lista else []
        # O `input` de verdade, dentro do custom element. No portal real o
        # MESMO `placeholder` esta no hospedeiro e no campo, e ate 07/10/2026
        # o programa pegava o hospedeiro. Aqui os dois seletores levam ao
        # mesmo objeto: o que o teste exerce e o caminho, nao a casca.
        if seletor == CAMPO_DO_PERFIL:
            return [self.caixa] if self.caixa else []
        if seletor in (CAIXA_DO_PERFIL, SETA_DO_PERFIL):
            return []
        if seletor.startswith("[") and "placeholder" in seletor:
            return [self.caixa] if self.caixa else []
        if seletor.startswith("["):
            return []
        # O `ul` da lista, pelo identificador real lido na tela em 06/10/2026.
        # So existe quando a lista esta aberta: e ele que separa "a lista nao
        # abriu" de "a lista abriu e nao tem essa opcao".
        if seletor == LISTA_DE_RESULTADOS:
            return [_ListaAberta()] if self.aberta else []
        if seletor in (ITEM_DA_LISTA, "li"):
            return ([_ItemDaLista(self, t) for t in self.textos]
                    if self.aberta else [])
        # `option` e lugar de opcao, nao de botao: devolver os botoes aqui
        # fazia "Entrar" e "Cancelar" entrarem no relato das opcoes.
        if seletor == "option":
            return []
        return list(self.botoes)

    def query_selector(self, seletor):
        achados = self.query_selector_all(seletor)
        return achados[0] if achados else None

    def wait_for_timeout(self, _):
        pass

    def wait_for_load_state(self, *a, **kw):
        pass


def test_a_tela_de_perfil_e_reconhecida_pelo_endereco():
    assert na_tela_de_perfil(_TelaDePerfil()) is True


def test_outra_tela_nao_e_confundida_com_a_de_perfil():
    tela = _TelaDePerfil(url="https://www3.tjrj.jus.br/portalservicos/#/dashboard")
    tela.botoes = [_BotaoDoQuadro(tela, "Atualizar")]
    assert na_tela_de_perfil(tela, segundos=1) is False


def test_os_perfis_oferecidos_sao_lidos():
    assert perfis_oferecidos(_TelaDePerfil()) == ["Usuário Comum", "Advogado"]


def test_sem_perfil_informado_o_comando_para_e_lista_as_opcoes():
    """Entrar como 'Usuario Comum' devolveria uma visao reduzida sem avisar, e
    consulta que volta vazia e indistinguivel de processo inexistente."""
    with pytest.raises(PerfilNaoInformado) as erro:
        escolher_perfil(_TelaDePerfil(), _Guarda(), None, 5)
    recado = str(erro.value)
    assert "--perfil" in recado
    assert "Advogado" in recado and "Usuário Comum" in recado
    assert "visao reduzida" in recado


def test_o_perfil_nomeado_pelo_operador_e_escolhido_e_enviado():
    tela, guarda = _TelaDePerfil(), _Guarda()
    escolher_perfil(tela, guarda, "Advogado", 5)
    assert tela.lista.escolhido == "Advogado"
    assert tela.cliques == ["Entrar"]


def test_o_acento_do_perfil_nao_atrapalha():
    tela, guarda = _TelaDePerfil(), _Guarda()
    escolher_perfil(tela, guarda, "Usuario Comum", 5)
    assert tela.lista.escolhido == "Usuário Comum"


def test_perfil_que_nao_casa_com_uma_opcao_para():
    with pytest.raises(PerfilNaoInformado, match="nao casa com UMA opcao"):
        escolher_perfil(_TelaDePerfil(), _Guarda(), "Magistrado", 5)


def test_lista_montada_por_script_e_aberta_pelo_proprio_rotulo():
    """Sem `select`, a tela e aberta pelo rotulo que ela mostra e a opcao e
    clicada por texto exato, que foi o que o operador nomeou."""
    tela, guarda = _TelaDePerfil(com_select=False), _Guarda()
    escolher_perfil(tela, guarda, "Advogado", 5)
    assert tela.cliques == ["Selecione perfil do usuário", "Advogado", "Entrar"]


def test_a_consulta_pergunta_o_perfil_antes_de_buscar():
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    trecho = fonte_do_portal("dcp")
    assert trecho.index("na_tela_de_perfil(pagina)") < trecho.index("buscar_dcp(")
    assert "escolher_perfil(pagina, guarda, perfil, segundos)" in trecho


# ==========================================================================
# O portal abre em JANELA PROPRIA
#
# Conferido em campo em 06/10/2026: o comando anunciava "a lista nao esta
# nela" com o endereco em `www.tjrj.jus.br`, enquanto o Portal de Servicos
# estava aberto e pedindo o tipo de usuario em outra janela, que o advogado
# estava vendo na tela. A aba de origem volta para a pagina publica do
# tribunal, e olhar so nela nunca acha o portal.
# ==========================================================================

from justica_mcp.dcp import MARCA_DO_PORTAL, achar_aba_do_portal  # noqa: E402


def test_o_portal_e_achado_em_outra_aba():
    portal_aberto = _AbaNova()
    tela = _TelaDeSelecao(outras_abas=[portal_aberto])
    assert achar_aba_do_portal(tela, 2) is portal_aberto


def test_sem_aba_do_portal_devolve_nada():
    assert achar_aba_do_portal(_TelaDeSelecao(), 1) is None


def test_a_entrada_usa_a_janela_ja_aberta_sem_selecionar_nada():
    """Se o portal ja esta aberto noutra janela, selecionar de novo seria
    mexer numa tela que ja cumpriu o papel dela."""
    portal_aberto = _AbaNova()
    tela, guarda = _TelaDeSelecao(outras_abas=[portal_aberto]), _Guarda()
    assert entrar_no_portal_de_servicos(tela, guarda, 5) is portal_aberto
    assert tela.cliques == []
    assert tela.lista.escolhido is None


def test_a_aba_de_origem_na_pagina_publica_nao_vira_recusa():
    """O endereco da aba de origem nao diz nada sobre onde o portal esta."""
    publica = _TelaDeSelecao(tem_lista=False,
                             outras_abas=[_AbaNova()])
    publica.url = "https://www.tjrj.jus.br/"
    janela = entrar_no_portal_de_servicos(publica, _Guarda(), 5)
    assert MARCA_DO_PORTAL in janela.url


# ==========================================================================
# A caixa do tipo de usuario e CAMPO, e as opcoes nao sao botoes
#
# Relatorio da tela real, 06/10/2026:
#   CAMPOS NA TELA: (sem id) tipo=text rotulo='Selecione perfil do usuário'
#   BOTOES NA TELA: 'Entrar', 'Cancelar'
# A caixa aparece entre os CAMPOS, nao entre os botoes. Procurar por texto de
# botao nao acha nada ali, porque texto de campo nao e texto de botao.
# ==========================================================================

from justica_mcp.dcp import achar_opcao_na_lista  # noqa: E402


def test_a_caixa_e_achada_pelo_texto_cinza_que_ela_mostra():
    from justica_mcp.portal import elemento_por_rotulo

    tela = _TelaDePerfil(com_select=False)
    achada = elemento_por_rotulo(tela, "Selecione perfil do usuário")
    assert achada is not None


def test_a_opcao_e_achada_mesmo_sem_ser_botao():
    """Lista montada por script empilha `li`, que nao entra na busca por
    elemento clicavel."""
    tela = _TelaDePerfil(com_select=False)
    tela.aberta = True
    assert achar_opcao_na_lista(tela, "Advogado") is not None


def test_a_opcao_nao_casa_por_prefixo():
    """"Advogado" e "Advogado (suspenso)" sao escolhas diferentes, e aceitar
    prefixo escolheria a errada."""
    tela = _TelaDePerfil(com_select=False, textos=("Advogado (suspenso)",))
    tela.aberta = True
    assert achar_opcao_na_lista(tela, "Advogado") is None


def test_lista_fechada_nao_entrega_opcao():
    tela = _TelaDePerfil(com_select=False)
    assert achar_opcao_na_lista(tela, "Advogado") is None


def test_o_caminho_sem_select_abre_a_caixa_escolhe_e_entra():
    tela, guarda = _TelaDePerfil(com_select=False), _Guarda()
    escolher_perfil(tela, guarda, "Advogado", 5)
    assert tela.cliques == ["Selecione perfil do usuário", "Advogado", "Entrar"]


# ==========================================================================
# A lista nao abre instantaneamente, e pode nem abrir no clique
#
# 06/10/2026: a caixa foi clicada, conforme o relato da trava, e a opcao foi
# anunciada como ausente. Olhar meio segundo depois do clique pegava a tela
# ainda sem a lista, que e montada por script e com animacao.
# ==========================================================================

from justica_mcp.dcp import esperar_opcao_na_lista, opcoes_a_vista  # noqa: E402


class _ListaLenta(_TelaDePerfil):
    """A lista so aparece depois de algumas olhadas."""

    def __init__(self, olhadas_ate_abrir, **kw):
        super().__init__(com_select=False, **kw)
        self.olhadas = 0
        self.ate_abrir = olhadas_ate_abrir
        self.aberta = True

    def query_selector_all(self, seletor):
        from justica_mcp.dcp import ITEM_DA_LISTA

        # Os DOIS lugares, e nao so `li`: desde que o identificador real
        # `li[id^=itemAutocomplete]` passou a ser a primeira tentativa, atrasar
        # apenas `li` deixava a opcao aparecer de imediato pelo outro caminho,
        # e a lista "lenta" deixava de ser lenta sem que o nome do teste
        # mudasse.
        if seletor in (ITEM_DA_LISTA, "li"):
            self.olhadas += 1
            if self.olhadas < self.ate_abrir:
                return []
        return super().query_selector_all(seletor)


def test_opcao_que_demora_a_aparecer_e_esperada():
    tela = _ListaLenta(olhadas_ate_abrir=4)
    assert esperar_opcao_na_lista(tela, "Advogado", 5) is not None


def test_opcao_que_nunca_aparece_devolve_nada():
    tela = _ListaLenta(olhadas_ate_abrir=10**9)
    assert esperar_opcao_na_lista(tela, "Advogado", 1) is None


def test_caixa_que_nao_abre_no_clique_recebe_o_nome_digitado():
    """A caixa e `input[type=text]`: pode ser de digitar e filtrar, e nesse
    caso o clique sozinho nao abre lista nenhuma."""
    tela, guarda = _TelaDePerfil(com_select=False, abre_no_clique=False), _Guarda()
    escolher_perfil(tela, guarda, "Advogado", 2)
    assert tela.digitado == "Advogado"
    assert tela.cliques[-1] == "Entrar"


def test_digitar_usa_o_nome_que_o_operador_deu():
    """Digitar nao e escolher por conta propria: e o mesmo valor, por outro
    caminho."""
    tela, guarda = _TelaDePerfil(com_select=False, abre_no_clique=False), _Guarda()
    escolher_perfil(tela, guarda, "Usuario Comum", 2)
    assert tela.digitado == "Usuario Comum"


def test_a_recusa_diz_o_que_a_lista_mostrou():
    tela = _TelaDePerfil(com_select=False, textos=("Usuário Comum",))
    tela.aberta = True
    with pytest.raises(PerfilNaoInformado) as erro:
        escolher_perfil(tela, _Guarda(), "Advogado", 2)
    recado = str(erro.value)
    assert "A lista mostra: Usuário Comum" in recado
    assert "digitado nela" in recado


def test_a_recusa_diz_quando_a_lista_abriu_e_esta_vazia():
    """Lista aberta e sem opcao nenhuma e informacao sobre o PORTAL.

    Ate 06/10/2026 este caso saia com a mesma frase de "a lista nao abriu",
    porque a unica prova era haver ou nao texto de opcao. Com `ul#resultados`,
    lido na tela naquele dia, as duas perguntas se separam.
    """
    tela = _TelaDePerfil(com_select=False, abre_no_clique=False, textos=())
    with pytest.raises(PerfilNaoInformado, match="ESTA aberta e vazia"):
        escolher_perfil(tela, _Guarda(), "Advogado", 2)


def test_a_recusa_diz_quando_a_lista_nao_chegou_a_abrir():
    """Lista que nao abre e defeito MEU, de clique ou de espera.

    O operador nao pode fazer nada a respeito, e precisa saber disso: a frase
    antiga o mandava conferir o nome do perfil, que estava certo o tempo todo.
    """
    tela = _TelaDePerfil(com_select=False, abre_no_clique=False, textos=())

    # Nem o clique nem o que for digitado abrem esta lista.
    tela.caixa.type = lambda texto, delay=None: None

    with pytest.raises(PerfilNaoInformado, match="nao chegou a abrir"):
        escolher_perfil(tela, _Guarda(), "Advogado", 2)


def test_o_relato_das_opcoes_corta_texto_longo():
    """A mesma forma de lista serve para escolher processo, e ali o texto seria
    dado de cliente."""
    tela = _TelaDePerfil(com_select=False, textos=("Advogado", "x" * 80))
    tela.aberta = True
    assert opcoes_a_vista(tela) == ["Advogado"]


# ==========================================================================
# A trava barrando o proprio programa
#
# 06/10/2026: o comando terminou em traceback no meio da escolha do perfil. A
# autorizacao liberava `select` para preencher, e o caminho de digitar usa a
# caixa. A trava fez o que devia; a autorizacao e que estava incompleta.
# ==========================================================================

def test_a_caixa_e_liberada_para_clicar_e_para_preencher():
    """Ela e clicada para abrir a lista e, quando a lista nao abre, recebe o
    nome digitado."""
    from justica_mcp.dcp import SELETOR_DA_CAIXA_DE_PERFIL

    tela, guarda = _TelaDePerfil(com_select=False, abre_no_clique=False), _Guarda()
    escolher_perfil(tela, guarda, "Advogado", 2)
    permissao = guarda.permissoes[0]
    assert SELETOR_DA_CAIXA_DE_PERFIL in permissao.seletores_clicaveis
    assert SELETOR_DA_CAIXA_DE_PERFIL in permissao.seletores_preenchiveis


def test_o_select_continua_liberado_para_preencher():
    from justica_mcp.dcp import SELETOR_DA_CAIXA_DE_PERFIL

    tela, guarda = _TelaDePerfil(), _Guarda()
    escolher_perfil(tela, guarda, "Advogado", 2)
    assert "select" in guarda.permissoes[0].seletores_preenchiveis


def test_trava_barrando_o_programa_nao_vira_traceback():
    """O operador nao tem o que fazer com um traceback, e ele parece defeito
    grave do navegador."""
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    trecho = fonte_do_portal("dcp")
    assert "except NavegacaoBloqueada as exc:" in trecho
    assert "defeito deste programa, nao do portal" in trecho


# ==========================================================================
# Prova positiva antes de enviar
#
# Nas telas fotografadas em 06/10/2026 o botao "Entrar" nasce desabilitado,
# em verde claro, e so fica verde forte depois de o controle assumir o perfil.
# Clicar nele antes disso nao faz nada, e sem conferir o comando seguiria como
# se tivesse entrado.
# ==========================================================================

from justica_mcp.dcp import perfil_assumido_pelo_controle  # noqa: E402


def test_o_select_que_assumiu_o_perfil_e_prova():
    tela, guarda = _TelaDePerfil(), _Guarda()
    escolher_perfil(tela, guarda, "Advogado", 2)
    assert perfil_assumido_pelo_controle(tela, "Advogado") is True


def test_a_caixa_que_assumiu_o_perfil_e_prova():
    tela, guarda = _TelaDePerfil(com_select=False), _Guarda()
    escolher_perfil(tela, guarda, "Advogado", 2)
    assert perfil_assumido_pelo_controle(tela, "Advogado") is True


def test_controle_que_nao_assume_impede_o_envio():
    """Clicar num botao que ainda nao habilitou nao faz nada, e seguir dali
    seria dar o perfil por escolhido sem estar."""
    tela = _TelaDePerfil(com_select=False, assume_o_valor=False)
    with pytest.raises(PerfilNaoInformado, match="nao passou a mostra-la"):
        escolher_perfil(tela, _Guarda(), "Advogado", 2)
    assert "Entrar" not in tela.cliques


def test_a_prova_vem_antes_do_clique_em_entrar():
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.escolher_perfil)
    assert fonte.index("perfil_assumido_pelo_controle(") < fonte.index(
        "clicar_com_jeito(entrar)")


# ==========================================================================
# A consulta se alcanca pelo MENU, nunca por endereco
#
# 06/10/2026: navegar para `#/consproc/consultaportal` com a sessao aberta
# devolveu a pagina publica do tribunal. Rota `#/` nao e endereco novo para o
# navegador, e sim estado interno da aplicacao: mandar o navegador ir ate la
# RECARREGA a pagina, a aplicacao perde o que tinha em memoria e o portal
# manda o visitante para fora.
# ==========================================================================

from justica_mcp.dcp import (  # noqa: E402
    ITEM_DA_CONSULTA, MENU_DE_CONSULTAS, abrir_consulta_pelo_menu,
    ja_esta_na_consulta,
)


def test_a_consulta_e_alcancada_clicando_no_menu():
    portal = _PortalDeServicos(_QuadroDaConsulta(), comeca_na_consulta=False)
    abrir_consulta_pelo_menu(portal, _Guarda(), 5)
    assert portal.cliques == ["menu", ITEM_DA_CONSULTA]
    assert ja_esta_na_consulta(portal)


def test_quem_ja_esta_na_consulta_nao_clica_em_nada():
    portal = _PortalDeServicos(_QuadroDaConsulta(), comeca_na_consulta=True)
    abrir_consulta_pelo_menu(portal, _Guarda(), 5)
    assert portal.cliques == []


def test_a_busca_nao_navega_por_endereco():
    """O `goto` para rota `#/` e justamente o que derrubava a sessao."""
    portal = _PortalDeServicos(_QuadroDaConsulta(), comeca_na_consulta=False)
    buscar(portal, _Guarda(), parse_numero(PROCESSO), LOGIN, 5)
    assert portal.navegou == []


def test_sem_o_menu_a_busca_para_sem_digitar():
    quadro = _QuadroDaConsulta()
    portal = _PortalDeServicos(quadro, comeca_na_consulta=False, tem_menu=False)
    with pytest.raises(ConsultaIndisponivel, match=MENU_DE_CONSULTAS):
        buscar(portal, _Guarda(), parse_numero(PROCESSO), LOGIN, 1)
    assert quadro.cliques == []


def test_clique_que_nao_leva_a_consulta_e_denunciado():
    """Prova positiva de que o clique levou aonde devia, em vez de confiar
    nele."""
    quadro = _QuadroDaConsulta()
    portal = _PortalDeServicos(quadro, comeca_na_consulta=False,
                               o_menu_funciona=False)
    with pytest.raises(ConsultaIndisponivel, match="nao chegou a consulta"):
        buscar(portal, _Guarda(), parse_numero(PROCESSO), LOGIN, 1)
    assert quadro.cliques == []


def test_a_janela_do_portal_e_a_mais_RECENTE():
    """Janela nova e acrescentada ao fim da lista, e a aba de ORIGEM pode
    exibir o endereco do portal por um instante durante a entrega, antes de
    voltar para a pagina publica. Pegando a primeira, o programa ficava com a
    aba que ia embora."""
    origem = _AbaNova()
    origem.url = "https://www3.tjrj.jus.br/portalservicos/"
    nova = _AbaNova()
    tela = _TelaDeSelecao(outras_abas=[origem, nova])
    assert achar_aba_do_portal(tela, 2) is nova


# ==========================================================================
# A janela do portal, conferida em vez de suposta
#
# O acompanhamento conduzido pelo advogado em 06/10/2026 provou tres coisas
# que ate ali eram deducao: o portal abre em JANELA PROPRIA, a aba de origem
# volta para `www.tjrj.jus.br`, e o menu `#CONSULTAS` so existe no painel,
# depois de o tipo de usuario ser escolhido. O caminho terminava em
# `return pagina`, devolvia a aba de origem, e a consulta seguia em cima da
# pagina publica do tribunal.
# ==========================================================================

class _AbaComEndereco:
    def __init__(self, url, contexto=None):
        self.url = url
        self.context = contexto

    def is_closed(self):
        return False

    def wait_for_timeout(self, _ms):
        pass


class _ContextoDeAbas:
    def __init__(self, abas):
        self.pages = abas


def test_a_janela_que_e_o_portal_e_devolvida():
    from justica_mcp.dcp import MARCA_DO_PORTAL, conferir_janela_do_portal

    janela = _AbaComEndereco(f"https://www3.tjrj.jus.br{MARCA_DO_PORTAL}/#/dashboard")
    origem = _AbaComEndereco("https://www.tjrj.jus.br/")
    assert conferir_janela_do_portal(janela, origem) is janela


def test_a_aba_de_origem_serve_quando_o_portal_abriu_nela_mesma():
    from justica_mcp.dcp import MARCA_DO_PORTAL, conferir_janela_do_portal

    origem = _AbaComEndereco(f"https://www3.tjrj.jus.br{MARCA_DO_PORTAL}/#/x")
    assert conferir_janela_do_portal(None, origem) is origem


def test_a_janela_que_nao_e_o_portal_cede_lugar_a_aba_certa():
    """`expect_page` entrega qualquer janela nova, nao necessariamente o portal."""
    from justica_mcp.dcp import MARCA_DO_PORTAL, conferir_janela_do_portal

    certa = _AbaComEndereco(f"https://www3.tjrj.jus.br{MARCA_DO_PORTAL}/#/dashboard")
    propaganda = _AbaComEndereco("https://aviso.example/promo")
    origem = _AbaComEndereco("https://www.tjrj.jus.br/")
    contexto = _ContextoDeAbas([origem, certa, propaganda])
    for aba in (certa, propaganda, origem):
        aba.context = contexto

    assert conferir_janela_do_portal(propaganda, origem) is certa


def test_sem_portal_em_aba_nenhuma_o_comando_recusa_em_vez_de_seguir():
    """Devolver a aba errada e pior que parar: a consulta leria outra tela."""
    from justica_mcp.dcp import ConsultaIndisponivel, conferir_janela_do_portal

    origem = _AbaComEndereco("https://www.tjrj.jus.br/")
    origem.context = _ContextoDeAbas([origem])

    try:
        conferir_janela_do_portal(None, origem, segundos=1)
    except ConsultaIndisponivel as erro:
        recado = str(erro)
        assert "janela propria" in recado
        assert "Nada foi consultado." in recado
        # A recusa diz ONDE o programa esta, senao o operador tenta de novo as cegas.
        assert "https://www.tjrj.jus.br/" in recado
    else:
        raise AssertionError("seguiu com a aba de origem")


def test_a_recusa_nao_leva_parametro_de_aba():
    """E no parametro que viajam identificador de cliente e numero de processo."""
    from justica_mcp.dcp import ConsultaIndisponivel, conferir_janela_do_portal

    origem = _AbaComEndereco("https://www.tjrj.jus.br/busca?processo=0000004&parte=Fulano")
    origem.context = _ContextoDeAbas([origem])

    try:
        conferir_janela_do_portal(None, origem, segundos=1)
    except ConsultaIndisponivel as erro:
        assert "0000004" not in str(erro)
        assert "Fulano" not in str(erro)
    else:
        raise AssertionError("seguiu com a aba de origem")


def test_o_caminho_do_portal_nao_devolve_mais_a_aba_de_origem_as_cegas():
    """O `return pagina` cego foi o que entregou a pagina publica a consulta."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.entrar_no_portal_de_servicos)
    # Os dois finais passam pela conferencia.
    assert fonte.count("conferir_janela_do_portal(") == 2
    # Sobram dois `return pagina`, e CADA UM deles vem logo depois de conferir
    # o endereco: devolvem a aba de origem porque O PORTAL ESTA NELA. O que foi
    # removido era o do fim, que a devolvia sem olhar endereco nenhum.
    linhas = fonte.splitlines()
    devolucoes = [i for i, l in enumerate(linhas) if l.strip() == "return pagina"]
    assert devolucoes, "o caminho deixou de poder devolver a propria aba"
    for i in devolucoes:
        anteriores = "\n".join(linhas[max(0, i - 3):i])
        assert "MARCA_DO_PORTAL in (pagina.url" in anteriores, (
            f"a linha {i + 1} devolve a aba de origem sem conferir o endereco")


# ==========================================================================
# O menu da consulta so existe DEPOIS do tipo de usuario
# ==========================================================================

def test_a_recusa_do_menu_diz_que_ele_so_existe_depois_do_perfil():
    from justica_mcp.dcp import (ConsultaIndisponivel, MENU_DE_CONSULTAS,
                                 TELA_DE_PERFIL, abrir_consulta_pelo_menu)

    class _SemMenu:
        url = "https://www3.tjrj.jus.br/portalservicos/#/usuarios/alterar-perfil"

        def query_selector(self, _s):
            return None

        def query_selector_all(self, _s):
            return []

        def wait_for_timeout(self, _ms):
            pass

    class _Guarda:
        permissoes = []

        def pode_executar(self, *a, **k):
            pass

    try:
        abrir_consulta_pelo_menu(_SemMenu(), _Guarda(), segundos=1)
    except ConsultaIndisponivel as erro:
        recado = str(erro)
        assert MENU_DE_CONSULTAS in recado
        assert TELA_DE_PERFIL in recado
        assert "TIPO DE USUARIO" in recado
    else:
        raise AssertionError("nao recusou")


# ==========================================================================
# Os identificadores reais da lista de perfil
# ==========================================================================

def test_a_opcao_do_perfil_e_achada_pelo_identificador_real():
    """`li#itemAutocomplete0`, lido na tela em 06/10/2026."""
    from justica_mcp.dcp import ITEM_DA_LISTA, achar_opcao_na_lista

    class _Item:
        def __init__(self, texto):
            self.texto = texto

        def inner_text(self):
            return self.texto

        def is_visible(self):
            return True

        def bounding_box(self):
            return {"x": 10, "y": 10, "width": 180, "height": 30}

    comum, advogado = _Item("Usuário Comum"), _Item("Advogado")

    class _Tela:
        url = "https://www3.tjrj.jus.br/portalservicos/#/usuarios/alterar-perfil"
        pedidos = []

        def query_selector_all(self, seletor):
            _Tela.pedidos.append(seletor)
            return [comum, advogado] if seletor == ITEM_DA_LISTA else []

        def evaluate(self, _s):
            return {"width": 1280, "height": 800}

    assert achar_opcao_na_lista(_Tela(), "Advogado") is advogado
    # O identificador real e a PRIMEIRA tentativa, e nao a ultima.
    assert _Tela.pedidos[0] == ITEM_DA_LISTA


def test_a_recusa_separa_lista_que_nao_abriu_de_lista_sem_a_opcao():
    """Sao duas falhas diferentes: uma e minha, a outra e do portal."""
    from justica_mcp.dcp import LISTA_DE_RESULTADOS, lista_de_opcoes_aberta

    class _Lista:
        def is_visible(self):
            return True

        def bounding_box(self):
            return {"x": 10, "y": 10, "width": 200, "height": 80}

    class _Aberta:
        def query_selector_all(self, seletor):
            return [_Lista()] if seletor == LISTA_DE_RESULTADOS else []

        def evaluate(self, _s):
            return {"width": 1280, "height": 800}

    class _Fechada:
        def query_selector_all(self, _s):
            return []

        def evaluate(self, _s):
            return {"width": 1280, "height": 800}

    assert lista_de_opcoes_aberta(_Aberta()) is True
    assert lista_de_opcoes_aberta(_Fechada()) is False


# ==========================================================================
# A aba que o programa segura NAO e estavel
#
# Corrida de 06/10/2026: `expect_page` entregou uma janela em
# `/portalservicos/`, sem rota nenhuma. O endereco conferia no instante em
# que foi olhado. Um segundo depois aquela janela era `www.tjrj.jus.br`, e o
# portal de verdade estava em OUTRA, ja em `#/usuarios/alterar-perfil`. O
# comando levou a pagina publica do tribunal por tres passos e parou
# anunciando, a cada um, um defeito que nao existia.
# ==========================================================================

class _AbaDeRota(_AbaComEndereco):
    """Aba que muda de endereco depois de ser olhada N vezes."""

    def __init__(self, inicial, depois, olhadas_ate_mudar, contexto=None):
        super().__init__(inicial, contexto)
        self._depois = depois
        self._olhadas = 0
        self._ate_mudar = olhadas_ate_mudar

    @property
    def url(self):
        self._olhadas += 1
        return self._valor if self._olhadas <= self._ate_mudar else self._depois

    @url.setter
    def url(self, valor):
        self._valor = valor


def test_a_raiz_do_portal_nao_e_aceita_quando_ha_uma_rota():
    from justica_mcp.dcp import conferir_janela_do_portal

    passagem = _AbaComEndereco("https://www3.tjrj.jus.br/portalservicos/")
    certa = _AbaComEndereco(
        "https://www3.tjrj.jus.br/portalservicos/#/usuarios/alterar-perfil")
    origem = _AbaComEndereco("https://www.tjrj.jus.br/")
    contexto = _ContextoDeAbas([origem, passagem, certa])
    for aba in (origem, passagem, certa):
        aba.context = contexto

    # A janela de passagem casa com `/portalservicos`, e e justamente ela que
    # vai embora. A que ja assumiu rota e a que fica.
    assert conferir_janela_do_portal(passagem, origem) is certa


def test_a_raiz_ainda_serve_quando_rota_nenhuma_aparece():
    """Recusar seria pior: o portal pode so estar demorando a montar."""
    from justica_mcp.dcp import conferir_janela_do_portal

    raiz = _AbaComEndereco("https://www3.tjrj.jus.br/portalservicos/")
    origem = _AbaComEndereco("https://www.tjrj.jus.br/")
    contexto = _ContextoDeAbas([origem, raiz])
    for aba in (origem, raiz):
        aba.context = contexto

    assert conferir_janela_do_portal(raiz, origem, segundos=1) is raiz


def test_a_rota_e_distinguida_da_raiz():
    from justica_mcp.dcp import tem_rota_do_portal

    assert tem_rota_do_portal(
        "https://www3.tjrj.jus.br/portalservicos/#/dashboard") is True
    assert tem_rota_do_portal("https://www3.tjrj.jus.br/portalservicos/") is False
    assert tem_rota_do_portal("https://www.tjrj.jus.br/") is False
    assert tem_rota_do_portal(None) is False


def test_o_portal_e_reencontrado_quando_a_aba_segurada_foi_embora():
    """O coracao do defeito: a pagina que o programa segura mudou sozinha."""
    from justica_mcp.dcp import reencontrar_o_portal

    foi_embora = _AbaComEndereco("https://www.tjrj.jus.br/")
    certa = _AbaComEndereco(
        "https://www3.tjrj.jus.br/portalservicos/#/usuarios/alterar-perfil")
    contexto = _ContextoDeAbas([foi_embora, certa])
    for aba in (foi_embora, certa):
        aba.context = contexto

    assert reencontrar_o_portal(foi_embora, segundos=1) is certa


def test_reencontrar_nao_recusa_quando_nao_acha():
    """Quem recusa e o passo seguinte, que sabe o que procurava."""
    from justica_mcp.dcp import reencontrar_o_portal

    sozinha = _AbaComEndereco("https://www.tjrj.jus.br/")
    sozinha.context = _ContextoDeAbas([sozinha])

    assert reencontrar_o_portal(sozinha, segundos=1) is sozinha


def test_a_aba_escolhida_e_trazida_para_a_frente():
    """Em janela visivel, o Chromium nao calcula posicao de aba que esta atras,
    e o clique do Playwright depende disso."""
    from justica_mcp.dcp import reencontrar_o_portal

    class _AbaQueAnota(_AbaComEndereco):
        def __init__(self, url):
            super().__init__(url)
            self.veio_para_a_frente = False

        def bring_to_front(self):
            self.veio_para_a_frente = True

    certa = _AbaQueAnota(
        "https://www3.tjrj.jus.br/portalservicos/#/usuarios/alterar-perfil")
    certa.context = _ContextoDeAbas([certa])

    assert reencontrar_o_portal(certa, segundos=1) is certa
    assert certa.veio_para_a_frente is True


def test_navegador_que_recusa_o_foco_nao_derruba_a_consulta():
    """Perder a consulta por causa do foco seria desproporcional."""
    from justica_mcp.dcp import trazer_para_a_frente

    class _Recusa:
        def bring_to_front(self):
            raise RuntimeError("sem suporte")

    aba = _Recusa()
    assert trazer_para_a_frente(aba) is aba


def test_o_caminho_reencontra_o_portal_a_cada_fronteira():
    """Guarda de fonte: carregar a pagina entre passos foi o defeito."""
    import inspect

    from justica_mcp import portal

    import ast
    import textwrap

    # A REGRA, e nao o numero de fronteiras. Ate 04/11/2026 este teste CONTAVA
    # duas ocorrencias, que era como se dizia "nas duas fronteiras" quando
    # havia duas. A escolha tardia do perfil criou uma terceira fronteira, que
    # tambem reencontra o portal, e a contagem acusou algo que estava certo.
    #
    # O que importa e que TODA escolha de perfil seja seguida de um
    # reencontro: e depois dela que o portal troca de janela, e foi carregar a
    # pagina entre passos o defeito que este teste existe para impedir.
    #
    # Conferido por LINHA, e nao por vizinhanca: o reencontro pode estar
    # dentro do mesmo `try` da escolha, e olhar so os irmaos nao o veria.
    arvore = ast.parse(textwrap.dedent(inspect.getsource(portal._consultar_dcp)))
    chamadas = [n for n in ast.walk(arvore) if isinstance(n, ast.Call)]
    escolhas = [n.lineno for n in chamadas
                if ast.unparse(n.func).endswith("escolher_perfil")]
    reencontros = [n.lineno for n in chamadas
                   if ast.unparse(n.func).endswith("reencontrar_o_portal")]

    assert len(escolhas) >= 2, (
        "o caminho do DCP precisa escolher o perfil na entrada E quando o "
        "portal o pede tarde")
    for onde in escolhas:
        assert any(r > onde for r in reencontros), (
            f"escolha de perfil na linha {onde} sem reencontrar o portal "
            "depois dela")
    # E a PRIMEIRA vem antes de a tela de perfil ser olhada: perguntar "e a
    # tela de perfil?" na janela errada responde "nao" com confianca.
    olhadas = [n.lineno for n in chamadas
               if ast.unparse(n.func).endswith("na_tela_de_perfil")]
    assert olhadas, "ninguem mais confere a tela de perfil"
    assert min(reencontros) < min(olhadas), (
        "a tela de perfil foi olhada antes de o portal ser reencontrado")


# ==========================================================================
# "e possivel listar as opcoes que aparecem?"
#
# Pergunta do advogado em 06/10/2026, depois de a escolha do perfil falhar
# duas vezes. As buscas desta familia exigem elemento VISIVEL e DENTRO da
# janela; quando nao acham nada, as duas exigencias ficam indistinguiveis de
# "nao existe". Sao tres respostas diferentes, com tres consertos
# diferentes, e ate aqui saiam todas com a mesma frase.
# ==========================================================================

class _ElementoDeTela:
    def __init__(self, texto, visivel=True, caixa=None):
        self.texto, self._visivel = texto, visivel
        self._caixa = caixa if caixa is not None else {
            "x": 10, "y": 100, "width": 200, "height": 28}

    def inner_text(self):
        return self.texto

    def is_visible(self):
        return self._visivel

    def bounding_box(self):
        return self._caixa


class _TelaCrua:
    """Tela que devolve exatamente o que lhe for registrado, por seletor."""

    viewport_size = {"width": 1280, "height": 800}
    url = "https://www3.tjrj.jus.br/portalservicos/#/usuarios/alterar-perfil"

    def __init__(self, por_seletor):
        self.por_seletor = por_seletor

    def query_selector_all(self, seletor):
        return list(self.por_seletor.get(seletor, []))

    def query_selector(self, seletor):
        achados = self.query_selector_all(seletor)
        return achados[0] if achados else None

    def evaluate(self, _s):
        return self.viewport_size

    def wait_for_timeout(self, _ms):
        pass


def test_o_relato_diz_o_que_nao_esta_no_documento():
    from justica_mcp.dcp import LISTA_DE_RESULTADOS, relatar_a_lista_de_perfil

    linhas = relatar_a_lista_de_perfil(_TelaCrua({}))
    texto = "\n".join(linhas)
    assert f"{LISTA_DE_RESULTADOS}): nao esta no documento" in texto


def test_o_relato_separa_fora_da_janela_de_oculto():
    """As duas coisas pedem consertos diferentes e saiam com a mesma frase."""
    from justica_mcp.dcp import ITEM_DA_LISTA, relatar_a_lista_de_perfil

    abaixo_da_dobra = _ElementoDeTela(
        "Advogado", caixa={"x": 10, "y": 2400, "width": 200, "height": 28})
    escondido = _ElementoDeTela("Usuário Comum", visivel=False)

    linhas = relatar_a_lista_de_perfil(
        _TelaCrua({ITEM_DA_LISTA: [abaixo_da_dobra, escondido]}))
    texto = "\n".join(linhas)

    assert "'Advogado': visivel" in texto
    assert "FORA da janela" in texto
    assert "'Usuário Comum': oculto" in texto


def test_o_relato_corta_texto_longo():
    """A mesma forma de lista serve para escolher processo, e ali o texto seria
    dado de cliente."""
    from justica_mcp.dcp import ITEM_DA_LISTA, relatar_a_lista_de_perfil

    linhas = relatar_a_lista_de_perfil(
        _TelaCrua({ITEM_DA_LISTA: [_ElementoDeTela("x" * 80)]}))
    assert not any("xxxx" in l for l in linhas)
    # E ainda assim DIZ que ha um elemento ali, com o estado dele.
    assert any("1 no documento" in l for l in linhas)


def test_a_opcao_abaixo_da_dobra_e_achada_so_com_a_regra_afrouxada():
    from justica_mcp.dcp import ITEM_DA_LISTA, achar_opcao_na_lista

    abaixo = _ElementoDeTela(
        "Advogado", caixa={"x": 10, "y": 2400, "width": 200, "height": 28})
    tela = _TelaCrua({ITEM_DA_LISTA: [abaixo]})

    assert achar_opcao_na_lista(tela, "Advogado") is None
    assert achar_opcao_na_lista(tela, "Advogado", exigir_posicao=False) is abaixo


def test_o_campo_espelho_continua_recusado_mesmo_com_a_regra_afrouxada():
    """A regra de posicao existe por um motivo real e nao foi dispensada: o
    campo empurrado para `left:-9999px` e OCULTO, e a visibilidade continua
    sendo exigida nos dois modos."""
    from justica_mcp.dcp import ITEM_DA_LISTA, achar_opcao_na_lista

    espelho = _ElementoDeTela(
        "Advogado", visivel=False,
        caixa={"x": -9999, "y": 10, "width": 200, "height": 28})
    tela = _TelaCrua({ITEM_DA_LISTA: [espelho]})

    assert achar_opcao_na_lista(tela, "Advogado") is None
    assert achar_opcao_na_lista(tela, "Advogado", exigir_posicao=False) is None


def test_a_recusa_carrega_o_estado_da_tela():
    from justica_mcp.dcp import PerfilNaoInformado, escolher_perfil

    tela = _TelaPerfilSemLista()
    try:
        escolher_perfil(tela, _Guarda(), "Advogado", 2)
    except PerfilNaoInformado as erro:
        recado = str(erro)
        assert "O QUE EXISTE NA TELA DO TIPO DE USUARIO" in recado
        assert "nao esta no documento" in recado
    else:
        raise AssertionError("nao recusou")


class _TelaPerfilSemLista(_TelaDePerfil):
    """Caixa que existe e lista que nunca abre, em lugar nenhum."""

    def __init__(self):
        super().__init__(com_select=False, abre_no_clique=False)
        self.caixa.type = lambda texto, delay=None: None

    def query_selector_all(self, seletor):
        from justica_mcp.dcp import ITEM_DA_LISTA, LISTA_DE_RESULTADOS

        if seletor in (ITEM_DA_LISTA, LISTA_DE_RESULTADOS, "li", "[role=option]"):
            return []
        return super().query_selector_all(seletor)


# ==========================================================================
# `aria-expanded` e o caminho de teclado
#
# Sugestoes trazidas pelo advogado em 07/10/2026, de uma analise externa.
# Duas delas acrescentam sinal que o relato nao tinha. Uma terceira partia de
# premissa errada sobre este codigo (que a digitacao usava `fill`), e por
# isso nao foi aplicada: a digitacao sempre foi tecla a tecla.
# ==========================================================================

class _CaixaQueAnotaTeclas:
    def __init__(self, atributos=None, falha_em=None):
        self.teclas = []
        self.atributos = atributos or {}
        self.falha_em = falha_em

    def press(self, tecla):
        if tecla == self.falha_em:
            raise RuntimeError("sem suporte")
        self.teclas.append(tecla)

    def get_attribute(self, nome):
        return self.atributos.get(nome)

    def evaluate(self, _codigo):
        return "INPUT"


class _PaginaMuda:
    def wait_for_timeout(self, _ms):
        pass


def test_o_teclado_tenta_seta_e_enter_nessa_ordem():
    from justica_mcp.dcp import escolher_pelo_teclado

    caixa = _CaixaQueAnotaTeclas()
    assert escolher_pelo_teclado(caixa, _PaginaMuda()) is True
    assert caixa.teclas == ["ArrowDown", "Enter"]


def test_o_teclado_que_falha_nao_mente_que_escolheu():
    from justica_mcp.dcp import escolher_pelo_teclado

    caixa = _CaixaQueAnotaTeclas(falha_em="ArrowDown")
    assert escolher_pelo_teclado(caixa, _PaginaMuda()) is False


def test_o_estado_da_caixa_traz_o_aria_expanded():
    """A leitura que separa 'o clique nao abriu' de 'o meu seletor esta errado'."""
    from justica_mcp.dcp import estado_da_caixa

    linha = estado_da_caixa(_CaixaQueAnotaTeclas(
        {"aria-expanded": "true", "aria-controls": "resultados",
         "role": "combobox"}))
    assert "aria-expanded='true'" in linha
    assert "aria-controls='resultados'" in linha
    assert "role='combobox'" in linha


def test_o_estado_da_caixa_nao_quebra_sem_caixa():
    from justica_mcp.dcp import estado_da_caixa

    assert "nao foi encontrada" in estado_da_caixa(None)


def test_o_estado_da_caixa_nao_le_o_valor_digitado():
    """Em tela de escolha de PROCESSO a mesma funcao leria dado de cliente."""
    from justica_mcp.dcp import PERGUNTAS_A_CAIXA

    assert "value" not in PERGUNTAS_A_CAIXA


def test_a_marcacao_do_componente_e_relatada_e_limpa():
    from justica_mcp.dcp import CAIXA_DO_PERFIL, envoltorio_da_caixa

    class _Envoltorio:
        def evaluate(self, _c):
            return ('<app-dropdown id="dropdownPerfil" class="ng-star-inserted">'
                    '\n   <input placeholder="Selecione perfil do usuario">'
                    ' 0000004-94.2021.8.19.0002</app-dropdown>')

    class _Tela:
        def query_selector(self, seletor):
            return _Envoltorio() if seletor == CAIXA_DO_PERFIL else None

    lido = envoltorio_da_caixa(_Tela())
    assert "app-dropdown" in lido
    assert "ng-star-inserted" in lido
    # Numero de processo nao viaja em relato, nem dentro de marcacao.
    assert "0000004" not in lido


def test_a_marcacao_diz_quando_o_componente_nao_existe():
    from justica_mcp.dcp import CAIXA_DO_PERFIL, envoltorio_da_caixa

    class _Vazia:
        def query_selector(self, _s):
            return None

    assert CAIXA_DO_PERFIL in envoltorio_da_caixa(_Vazia())
    assert "nao esta no documento" in envoltorio_da_caixa(_Vazia())


def test_a_digitacao_do_perfil_e_tecla_a_tecla_e_nao_fill():
    """Guarda de fonte, contra uma correcao que seria regressao.

    A analise de 07/10/2026 apontou `fill()` como causa provavel, deduzindo-o
    do rotulo 'preencher' do relato da trava. O rotulo e meu; a chamada sempre
    foi `type(..., delay=40)`, que dispara keydown, keypress, input e keyup por
    caractere. Se alguem "consertar" isto trocando por `fill`, o componente
    deixa de receber os eventos e o defeito nasce de verdade.
    """
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.escolher_perfil)
    assert "caixa.type(" in fonte
    assert "delay=" in fonte
    assert "caixa.fill(" not in fonte


def test_o_clique_na_opcao_so_acontece_quando_ha_opcao():
    """O caminho de teclado nao tem opcao para clicar."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.escolher_perfil)
    assert "if opcao is not None:" in fonte
    assert fonte.index("if opcao is not None:") < fonte.index("opcao.click()")


# ==========================================================================
# Relato que depende de QUAL recusa foi nao e relato: e sorte
#
# 07/10/2026: o caminho de teclado deu certo o bastante para pular o ramo que
# relatava, e a recusa que de fato aconteceu, a da prova positiva, nao
# trazia diagnostico nenhum. A corrida custou uma tentativa de login e
# contou MENOS que a anterior teria contado.
# ==========================================================================

def test_toda_recusa_da_escolha_de_perfil_carrega_o_diagnostico():
    """Guarda de fonte, porque o defeito era uma recusa ter ficado de fora."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.escolher_perfil)
    # As duas recusas que acontecem com a caixa na tela.
    assert fonte.count("relato_da_escolha(pagina") == 2
    # E a da prova positiva e uma delas.
    prova = fonte.index("perfil_assumido_pelo_controle(pagina")
    assert "relato_da_escolha(pagina" in fonte[prova:]


def test_a_caixa_somente_de_leitura_e_denunciada():
    """`type()` numa caixa somente de leitura NAO levanta erro e NAO escreve.

    O relato dizia 'preencher' e nada acontecia, e a prova positiva recusava
    porque o valor nunca chegou a existir. Sem esta pergunta, as duas coisas
    ficavam indistinguiveis de digitacao que o componente ignorou.
    """
    from justica_mcp.dcp import estado_da_caixa

    class _SomenteLeitura:
        def evaluate(self, codigo):
            if "tagName" in codigo:
                return "INPUT"
            return "readOnly" in codigo

        def get_attribute(self, nome):
            return "true" if nome == "readonly" else None

        def inner_text(self):
            return ""

    linha = estado_da_caixa(_SomenteLeitura(), "Advogado")
    assert "readonly='true'" in linha
    assert "readOnly=True (propriedade)" in linha


def test_a_propriedade_e_perguntada_mesmo_sem_o_atributo():
    """Componente montado por script marca `readOnly` sem escrever o atributo."""
    from justica_mcp.dcp import estado_da_caixa

    class _SemAtributo:
        def evaluate(self, codigo):
            if "tagName" in codigo:
                return "INPUT"
            return "readOnly" in codigo

        def get_attribute(self, _nome):
            return None

        def inner_text(self):
            return ""

    assert "readOnly=True (propriedade)" in estado_da_caixa(_SemAtributo(), "X")


def test_o_relato_diz_se_o_que_foi_digitado_entrou_sem_imprimir_o_valor():
    from justica_mcp.dcp import valor_da_caixa_frente_ao_pedido

    class _Caixa:
        def __init__(self, valor):
            self.valor = valor

        def evaluate(self, _c):
            return self.valor

    assert "VAZIO" in valor_da_caixa_frente_ao_pedido(_Caixa(""), "Advogado")
    assert "IGUAL" in valor_da_caixa_frente_ao_pedido(_Caixa("Advogado"), "Advogado")
    # Acento nao decide: "Usuário" e "Usuario" sao o mesmo nome.
    assert "IGUAL" in valor_da_caixa_frente_ao_pedido(
        _Caixa("Usuário Comum"), "Usuario Comum")


def test_o_valor_diferente_e_contado_e_nao_impresso():
    """A mesma caixa, noutra tela, teria numero de processo ou nome de parte."""
    from justica_mcp.dcp import valor_da_caixa_frente_ao_pedido

    class _Caixa:
        def evaluate(self, _c):
            return "0000004-94.2021.8.19.0002"

    lido = valor_da_caixa_frente_ao_pedido(_Caixa(), "Advogado")
    assert "0000004" not in lido
    assert "25 caractere(s)" in lido


def test_o_relato_nao_quebra_quando_a_caixa_sumiu():
    from justica_mcp.dcp import estado_da_caixa

    assert "nao foi encontrada" in estado_da_caixa(None, "Advogado")


# ==========================================================================
# "Entrar nao esta na tela", com "Entrar" na tela logo abaixo
#
# 07/10/2026. A escolha do perfil finalmente funcionou: a lista abriu, a
# opcao foi clicada, a prova positiva passou. O comando entao recusou
# dizendo que o botao de enviar nao estava na tela, e o relato impresso na
# linha seguinte listava 'Entrar' entre os botoes visiveis.
#
# Nao havia contradicao, havia meio segundo: a escolha do perfil redesenha o
# formulario, e `elemento_visivel` olha UMA vez. E a mesma classe de defeito
# que ja apareceu neste projeto na tela de login, na de selecao de sistemas
# e na da consulta, agora numa funcao nova.
# ==========================================================================

class _BotaoDeTela:
    def __init__(self, texto, visivel=True, habilitado=True, dentro=True):
        self.texto, self._visivel = texto, visivel
        self._habilitado, self._dentro = habilitado, dentro
        self.rolou = False
        self.clicado = False

    def inner_text(self):
        return self.texto

    def get_attribute(self, _n):
        return None

    def is_visible(self):
        return self._visivel

    def is_enabled(self):
        return self._habilitado

    def bounding_box(self):
        return ({"x": 10, "y": 300, "width": 90, "height": 34} if self._dentro
                else {"x": 10, "y": 3000, "width": 90, "height": 34})

    def scroll_into_view_if_needed(self, timeout=None):
        # `timeout` existe na assinatura do Playwright; o duble aceita porque a
        # busca por texto passa prazo, para nao ficar presa 30 segundos por
        # candidato quando a tela tem dezenas deles.
        self.rolou = True

    def click(self):
        self.clicado = True


class _TelaQueDemora:
    """O botao so aparece depois de algumas olhadas, como o formulario que
    esta sendo redesenhado."""

    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, botao, olhadas_ate_aparecer):
        self.botao, self.olhadas = botao, 0
        self.ate_aparecer = olhadas_ate_aparecer

    def query_selector_all(self, _seletor):
        self.olhadas += 1
        return [] if self.olhadas < self.ate_aparecer else [self.botao]

    def query_selector(self, seletor):
        achados = self.query_selector_all(seletor)
        return achados[0] if achados else None

    def evaluate(self, _c):
        return self.viewport_size

    def wait_for_timeout(self, _ms):
        pass


def test_o_botao_que_demora_a_ser_redesenhado_e_esperado():
    from justica_mcp.dcp import achar_o_entrar

    botao = _BotaoDeTela("Entrar")
    assert achar_o_entrar(_TelaQueDemora(botao, 4), segundos=5) is botao


def test_o_botao_empurrado_para_baixo_da_dobra_e_alcancado():
    """A lista aberta empurra o rodape do formulario para fora da janela. Um
    botao fora da janela nao esta ausente: esta a um rolar de distancia."""
    from justica_mcp.dcp import achar_o_entrar

    botao = _BotaoDeTela("Entrar", dentro=False)
    achado = achar_o_entrar(_TelaQueDemora(botao, 1), segundos=1)
    assert achado is botao
    assert botao.rolou is True


def test_o_botao_que_nunca_aparece_devolve_nada():
    from justica_mcp.dcp import achar_o_entrar

    assert achar_o_entrar(_TelaQueDemora(_BotaoDeTela("Entrar"), 10**9),
                          segundos=1) is None


def test_a_recusa_do_entrar_lista_os_botoes_a_vista():
    from justica_mcp.dcp import botoes_a_vista

    class _Tela:
        def query_selector_all(self, _s):
            return [_BotaoDeTela("Entrar", habilitado=False),
                    _BotaoDeTela("Cancelar"),
                    _BotaoDeTela("", visivel=True)]

    lido = botoes_a_vista(_Tela())
    assert "Entrar (desabilitado)" in lido
    assert "Cancelar" in lido
    # Botao mudo nao entra: nao diz nada a quem le.
    assert "" not in lido


def test_o_relato_dos_botoes_corta_texto_longo():
    """Noutra tela, o rotulo de um botao e o proprio andamento do processo."""
    from justica_mcp.dcp import botoes_a_vista

    class _Tela:
        def query_selector_all(self, _s):
            return [_BotaoDeTela("Alternar 45 - Juntada - Extrato - dia 27/04/2018")]

    assert botoes_a_vista(_Tela()) == []


def test_o_entrar_nao_e_mais_procurado_com_uma_olhada_so():
    """Guarda de fonte contra a regressao exata de 07/10/2026."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.escolher_perfil)
    assert "achar_o_entrar(pagina" in fonte
    assert "elemento_visivel(pagina, alvo_do_entrar)" not in fonte


# ==========================================================================
# O botao achado pela ARVORE ACESSIVEL
#
# Rede sugerida em 07/10/2026 e que as duas buscas por texto nao cobrem:
# `_por_texto_exato` olha `inner_text` e `value` de uma lista fixa de
# etiquetas, entao perde o botao cujo nome vem de `aria-label`, e perde
# qualquer elemento com `role=button` que nao seja `<button>`.
# ==========================================================================

class _LocalizadorDePapel:
    """O que `get_by_role` devolve: um localizador, nao um elemento."""

    def __init__(self, candidatos):
        self.candidatos = candidatos

    def count(self):
        return len(self.candidatos)

    def nth(self, i):
        return self.candidatos[i]


class _TelaComArvoreAcessivel:
    """Tela onde a busca por TEXTO nao acha nada e a por PAPEL acha."""

    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, por_papel, pedidos=None):
        self.por_papel = por_papel
        self.pedidos = pedidos if pedidos is not None else []

    def query_selector_all(self, _seletor):
        return []

    def query_selector(self, _seletor):
        return None

    def evaluate(self, _c):
        return self.viewport_size

    def wait_for_timeout(self, _ms):
        pass

    def get_by_role(self, papel, name=None, exact=None):
        self.pedidos.append((papel, name, exact))
        return _LocalizadorDePapel(self.por_papel)


def test_o_entrar_e_aceito_quando_so_a_arvore_acessivel_o_acha():
    """O caso que esta rede existe para cobrir."""
    from justica_mcp.dcp import achar_o_entrar

    botao = _BotaoDeTela("Entrar")
    tela = _TelaComArvoreAcessivel([botao])

    assert achar_o_entrar(tela, segundos=1) is botao
    # E foi pedido pelo nome exato, nao por prefixo: "Entrar" e "Entrar como
    # convidado" sao escolhas diferentes.
    assert tela.pedidos[0] == ("button", "Entrar", True)


def test_entre_varios_candidatos_fica_o_visivel_e_nao_o_primeiro():
    from justica_mcp.dcp import achar_pela_arvore_acessivel

    escondido = _BotaoDeTela("Entrar", visivel=False)
    aparente = _BotaoDeTela("Entrar")

    achado = achar_pela_arvore_acessivel(
        _TelaComArvoreAcessivel([escondido, aparente]), "Entrar")
    assert achado is aparente


def test_a_posicao_nao_desempata_na_arvore_acessivel():
    """Escolher pelo lugar na tela seria escolher no escuro."""
    from justica_mcp.dcp import achar_pela_arvore_acessivel

    fora_da_janela = _BotaoDeTela("Entrar", dentro=False)
    dentro = _BotaoDeTela("Entrar")

    # O primeiro VISIVEL vence, mesmo estando fora da area util.
    achado = achar_pela_arvore_acessivel(
        _TelaComArvoreAcessivel([fora_da_janela, dentro]), "Entrar")
    assert achado is fora_da_janela


def test_navegador_sem_arvore_acessivel_nao_quebra():
    """Quadro embutido e os falsos dos testes nao tem `get_by_role`."""
    from justica_mcp.dcp import achar_pela_arvore_acessivel

    assert achar_pela_arvore_acessivel(object(), "Entrar") is None


def test_a_busca_por_texto_continua_vindo_primeiro():
    """Guarda de fonte: a arvore e rede, nao substituicao. Afrouxar
    `_por_texto_exato` ou `_na_tela` afetaria outros portais."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.achar_clicavel)
    assert fonte.index("esperar_elemento(") < fonte.index(
        "achar_pela_arvore_acessivel(pagina, nome)")


def test_o_diagnostico_descreve_cada_candidato_ao_botao():
    from justica_mcp.dcp import relato_dos_candidatos

    class _ComAriaLabel(_BotaoDeTela):
        def __init__(self):
            super().__init__("", dentro=False)

        def get_attribute(self, nome):
            return "Entrar" if nome == "aria-label" else None

        def evaluate(self, _c):
            return "DIV"

    class _Tela:
        def query_selector_all(self, _s):
            return [_ComAriaLabel(), _BotaoDeTela("Cancelar")]

    linhas = relato_dos_candidatos(_Tela())
    assert len(linhas) == 1
    assert "tag='DIV'" in linhas[0]
    assert "aria-label='Entrar'" in linhas[0]
    assert "caixa=x10 y3000" in linhas[0]
    assert "visivel=True" in linhas[0]


def test_o_diagnostico_diz_quando_nao_ha_candidato_nenhum():
    from justica_mcp.dcp import relato_dos_candidatos

    class _Vazia:
        def query_selector_all(self, _s):
            return []

    assert "nenhum elemento com o nome EXATO" in relato_dos_candidatos(_Vazia())[0]


def test_o_diagnostico_separa_tela_vazia_de_tela_ilegivel():
    """Sao respostas diferentes: a primeira diz que o item nao esta la, a
    segunda que nao se sabe."""
    from justica_mcp.dcp import relato_dos_candidatos

    class _Ilegivel:
        def query_selector_all(self, _s):
            raise RuntimeError("Execution context was destroyed")

    assert "nao foi possivel ler" in relato_dos_candidatos(_Ilegivel())[0]


def test_a_autorizacao_da_trava_continua_sendo_por_texto():
    """A arvore acessivel muda como o botao e ACHADO, nao como ele e
    autorizado: a trava segue nomeando `texto=Entrar`."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.escolher_perfil)
    assert 'alvo_do_entrar = f"{PREFIXO_DE_TEXTO}{BOTAO_ENTRAR_NO_PERFIL}"' in fonte
    assert "pode_executar(Acao.CLICAR, alvo_do_entrar" in fonte


# ==========================================================================
# O 'Entrar' de zero por zero
#
# Diagnostico de 07/10/2026, trazido pelo proprio relato que eu tinha
# acabado de construir:
#
#   tag='A'; visivel=False; habilitado=True; texto='Entrar';
#   caixa=x460 y499 l0 a0
#
# Um `<a>` renderizado, no lugar certo da tela, com largura e altura zero.
# `is_visible()` do Playwright devolve falso para caixa vazia, e TODAS as
# tres buscas anteriores exigem `is_visible()`. Elas falharam juntas e
# nenhuma estava errada sobre o que procurava.
#
# E corrige uma leitura minha do dia anterior: eu disse que o relato provava
# que 'Entrar' estava NA TELA, logo era tempo. O relato filtra por POSICAO
# (`na_tela`), nao por visibilidade, entao ele nunca disse isso.
# ==========================================================================

class _AncoraSemTamanho:
    def __init__(self, texto="Entrar", habilitado=True):
        self.texto, self._habilitado = texto, habilitado
        self.clicado_pelo_documento = False
        self.clicado_pelo_mouse = False

    def inner_text(self):
        return self.texto

    def get_attribute(self, _n):
        return None

    def is_visible(self):
        return False

    def is_enabled(self):
        return self._habilitado

    def bounding_box(self):
        return {"x": 460, "y": 499, "width": 0, "height": 0}

    def evaluate(self, codigo):
        if "click" in codigo:
            self.clicado_pelo_documento = True
            return None
        if "tagName" in codigo:
            return "A"
        return "<a>Entrar</a>"

    def click(self):
        self.clicado_pelo_mouse = True

    def scroll_into_view_if_needed(self):
        pass


def test_a_ancora_sem_tamanho_e_achada_quando_as_outras_redes_falham():
    from justica_mcp.dcp import candidato_sem_tamanho

    ancora = _AncoraSemTamanho()

    class _Tela:
        def query_selector_all(self, _s):
            return [_BotaoDeTela("Cancelar"), ancora]

    assert candidato_sem_tamanho(_Tela()) is ancora


def test_o_desabilitado_nao_serve_nem_sem_tamanho():
    """Habilitado e a unica coisa que ainda se exige: clicar no desabilitado
    nao faz nada e o comando seguiria como se tivesse entrado."""
    from justica_mcp.dcp import candidato_sem_tamanho

    class _Tela:
        def query_selector_all(self, _s):
            return [_AncoraSemTamanho(habilitado=False)]

    assert candidato_sem_tamanho(_Tela()) is None


def test_o_nome_errado_nao_serve_nem_sem_tamanho():
    from justica_mcp.dcp import candidato_sem_tamanho

    class _Tela:
        def query_selector_all(self, _s):
            return [_AncoraSemTamanho(texto="Cancelar")]

    assert candidato_sem_tamanho(_Tela()) is None


def test_o_clique_sem_tamanho_e_disparado_no_proprio_elemento():
    """`click()` do Playwright mira o centro da caixa, e nao ha centro."""
    from justica_mcp.dcp import clicar_pelo_documento

    ancora = _AncoraSemTamanho()
    assert clicar_pelo_documento(ancora) is True
    assert ancora.clicado_pelo_documento is True
    assert ancora.clicado_pelo_mouse is False


def test_o_clique_pelo_documento_que_falha_nao_mente():
    from justica_mcp.dcp import clicar_pelo_documento

    class _Recusa:
        def evaluate(self, _c):
            raise RuntimeError("sem suporte")

    assert clicar_pelo_documento(_Recusa()) is False


def test_a_saida_da_tela_de_perfil_e_conferida_pelo_endereco():
    from justica_mcp.dcp import saiu_da_tela_de_perfil

    class _Tela:
        def __init__(self, url):
            self.url = url

        def wait_for_timeout(self, _ms):
            pass

    assert saiu_da_tela_de_perfil(
        _Tela("https://www3.tjrj.jus.br/portalservicos/#/dashboard"), 1) is True
    assert saiu_da_tela_de_perfil(
        _Tela("https://www3.tjrj.jus.br/portalservicos/#/usuarios/alterar-perfil"),
        1) is False


def test_clicar_no_invisivel_so_vale_com_prova_depois():
    """Guarda de fonte. Clicar num elemento que o Playwright considera
    invisivel e aceitavel SOMENTE porque a tela e conferida em seguida: sem
    isso, seria uma acao declarada feita sem nada que a comprove."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.escolher_perfil)
    assert "clicar_com_jeito(entrar)" in fonte
    assert "saiu_da_tela_de_perfil(pagina" in fonte
    # A prova vem DEPOIS do clique, e nao ha caminho que a pule.
    assert fonte.index("clicar_com_jeito(entrar)") < fonte.index(
        "saiu_da_tela_de_perfil(pagina")
    # E a busca geral ainda alcanca o elemento sem tamanho.
    assert "candidato_sem_tamanho(pagina, nome)" in inspect.getsource(
        dcp.achar_clicavel)


def test_o_diagnostico_traz_a_marcacao_do_candidato():
    """E o que falta para entender POR QUE a caixa e de zero por zero."""
    from justica_mcp.dcp import relato_dos_candidatos

    class _Tela:
        def query_selector_all(self, _s):
            return [_AncoraSemTamanho()]

    linha = relato_dos_candidatos(_Tela())[0]
    assert "marcacao=" in linha
    assert "caixa=x460 y499 l0 a0" in linha


def test_o_envio_que_nao_tira_da_tela_de_perfil_e_recusado():
    """A prova positiva do ENVIO, e nao so da escolha.

    Clicar num elemento que o Playwright considera invisivel so se justifica
    com conferencia depois. Sem ela, isto seria uma acao declarada feita sem
    nada que a comprove, que e o oposto do que este programa faz.
    """
    tela = _TelaDePerfil(com_select=False)
    tela.destino_do_entrar = None  # o portal nao sai da tela

    with pytest.raises(PerfilNaoInformado, match="nao tirou a tela"):
        escolher_perfil(tela, _Guarda(), "Advogado", 2)


# ==========================================================================
# A sequencia foi descoberta TRES vezes antes de virar uma funcao so
#
#   06/10  a opcao do perfil        nao vinha em `option`, e sim em `li`
#   07/10  o botao 'Entrar'         tinha caixa de zero por zero
#   07/10  'Consultas Processuais'  estava fora da janela, com 26 outros
#
# Sao sintomas diferentes da mesma coisa: o elemento EXISTE e nao satisfaz
# alguma exigencia da busca. Cada exigencia tem razao de ser, e nenhuma foi
# removida das buscas gerais de `portal.py`, que protegem outras telas e
# outros portais. O que mudou e que aqui se tenta mais de uma.
# ==========================================================================

def test_a_busca_geral_alcanca_o_que_esta_fora_da_janela():
    from justica_mcp.dcp import achar_clicavel

    item = _BotaoDeTela("Consultas Processuais", dentro=False)

    class _Tela:
        viewport_size = {"width": 1280, "height": 800}

        def query_selector_all(self, _s):
            return [item]

        def query_selector(self, _s):
            return None

        def evaluate(self, _c):
            return self.viewport_size

        def wait_for_timeout(self, _ms):
            pass

    achado = achar_clicavel(_Tela(), "Consultas Processuais", segundos=1)
    assert achado is item
    assert item.rolou is True


def test_a_busca_geral_alcanca_o_que_nao_tem_tamanho():
    from justica_mcp.dcp import achar_clicavel

    ancora = _AncoraSemTamanho(texto="Consultas Processuais")

    class _Tela:
        viewport_size = {"width": 1280, "height": 800}

        def query_selector_all(self, _s):
            return [ancora]

        def query_selector(self, _s):
            return None

        def evaluate(self, _c):
            return self.viewport_size

        def wait_for_timeout(self, _ms):
            pass

    assert achar_clicavel(_Tela(), "Consultas Processuais", segundos=1) is ancora


def test_o_clique_escolhe_o_jeito_e_diz_qual_foi():
    """Dizer qual foi importa: clique de documento nao passa pelas mesmas
    conferencias do navegador, e quem chama precisa relatar isso."""
    from justica_mcp.dcp import clicar_com_jeito

    comum = _BotaoDeTela("Entrar")
    assert clicar_com_jeito(comum) == "mouse"

    ancora = _AncoraSemTamanho()
    assert clicar_com_jeito(ancora) == "documento"
    assert ancora.clicado_pelo_documento is True


def test_o_clique_que_nao_acontece_de_jeito_nenhum_e_declarado():
    from justica_mcp.dcp import clicar_com_jeito

    class _Teimoso:
        def bounding_box(self):
            return None

        def evaluate(self, _c):
            raise RuntimeError("sem suporte")

    assert clicar_com_jeito(_Teimoso()) == "nenhum"


def test_o_item_do_menu_usa_a_mesma_busca_que_o_entrar():
    """Guarda de fonte contra o conserto pontual: as tres telas sao a mesma
    pergunta, e eu a respondi tres vezes antes de perceber."""
    import inspect

    from justica_mcp import dcp

    menu = inspect.getsource(dcp.abrir_consulta_pelo_menu)
    assert "achar_clicavel(pagina, ITEM_DA_CONSULTA" in menu
    assert "clicar_com_jeito(item)" in menu
    assert inspect.getsource(dcp.achar_o_entrar).count("achar_clicavel(") == 1


def test_a_arvore_acessivel_tenta_botao_link_e_item_de_menu():
    """Item de menu nao e `button`: no portal ele veio como `A`."""
    from justica_mcp.dcp import PAPEIS_CLICAVEIS, achar_pela_arvore_acessivel

    assert PAPEIS_CLICAVEIS == ("button", "link", "menuitem")

    item = _BotaoDeTela("Consultas Processuais")
    pedidos = []

    class _So_Link:
        def get_by_role(self, papel, name=None, exact=None):
            pedidos.append(papel)
            return _LocalizadorDePapel([item] if papel == "link" else [])

    achado = achar_pela_arvore_acessivel(_So_Link(), "Consultas Processuais")
    assert achado is item
    assert pedidos == ["button", "link"]


# ==========================================================================
# O menu deste portal NAO e feito de botoes
#
# 08/10/2026. A escolha do perfil passou pela SEGUNDA vez, e o diagnostico
# do item do menu respondeu de uma vez:
#
#   CANDIDATOS AO ITEM:
#   nenhum clicavel com o nome 'Consultas Processuais' na tela
#
# Verdade sobre botoes e ancoras, e falso sobre a tela. O acompanhamento de
# 06/10 ja tinha mostrado `div#CONSULTAS`, `li#CONSULTAS` e `span#CONSULTAS`,
# e eu li aquilo como detalhe do menu de primeiro nivel em vez de como a
# forma do menu INTEIRO.
#
# Por isso a escolha do perfil funcionava e o item do menu nao: a escolha usa
# a busca ampla desde 06/10, e as buscas de clicavel so olhavam `button` e
# `a`. Eram duas buscas para a mesma pergunta, e so uma sabia a resposta.
# ==========================================================================

class _ItemEmEtiquetaMuda:
    """O item como o portal o monta: `li`, sem semantica de clique.

    Nome proprio porque `_ItemDeMenu` ja existe neste arquivo, com outra
    assinatura. Falso novo que reusa nome de falso antigo o sobrescreve em
    silencio e quebra os testes do outro, que foi o que aconteceu aqui.
    """

    def __init__(self, texto, dentro=True):
        self.texto, self._dentro = texto, dentro
        self.clicado = False

    def inner_text(self):
        return self.texto

    def get_attribute(self, _n):
        return None

    def is_visible(self):
        return True

    def is_enabled(self):
        return True

    def bounding_box(self):
        return ({"x": 20, "y": 200, "width": 180, "height": 32} if self._dentro
                else {"x": 20, "y": 2600, "width": 180, "height": 32})

    def evaluate(self, codigo):
        if "tagName" in codigo:
            return "LI"
        return "LI#itemMenu@200,20"

    def click(self):
        self.clicado = True

    def scroll_into_view_if_needed(self):
        pass


def _tela_de_menu(itens, so_em=("li",)):
    class _Tela:
        viewport_size = {"width": 1280, "height": 800}
        url = "https://www3.tjrj.jus.br/portalservicos/#/tela-menu"

        def query_selector_all(self, seletor):
            return list(itens) if seletor in so_em else []

        def query_selector(self, seletor):
            achados = self.query_selector_all(seletor)
            return achados[0] if achados else None

        def evaluate(self, _c):
            return self.viewport_size

        def wait_for_timeout(self, _ms):
            pass

    return _Tela()


def test_o_item_de_menu_em_li_e_alcancado():
    from justica_mcp.dcp import achar_clicavel

    item = _ItemEmEtiquetaMuda("Consultas Processuais")
    achado = achar_clicavel(_tela_de_menu([item]), "Consultas Processuais", 1)
    assert achado is item


def test_o_item_de_menu_em_li_fora_da_janela_tambem():
    from justica_mcp.dcp import achar_clicavel

    item = _ItemEmEtiquetaMuda("Consultas Processuais", dentro=False)
    achado = achar_clicavel(_tela_de_menu([item]), "Consultas Processuais", 1)
    assert achado is item


def test_o_item_em_div_tambem_e_alcancado():
    """O acompanhamento de 06/10 mostrou `div#CONSULTAS` junto de `li` e
    `span`: o portal monta o mesmo item em mais de uma etiqueta."""
    from justica_mcp.dcp import achar_clicavel

    item = _ItemEmEtiquetaMuda("Consultas Processuais")
    achado = achar_clicavel(
        _tela_de_menu([item], so_em=("div",)), "Consultas Processuais", 1)
    assert achado is item


def test_o_nome_diferente_continua_sendo_recusado():
    """Ampliar onde se procura nao e afrouxar o QUE se procura: 'Consultas
    Processuais' e 'Consultas Processuais Antigas' sao itens diferentes."""
    from justica_mcp.dcp import achar_clicavel

    item = _ItemEmEtiquetaMuda("Consultas Processuais Antigas")
    assert achar_clicavel(
        _tela_de_menu([item]), "Consultas Processuais", 1) is None


def test_o_diagnostico_enxerga_o_item_que_nao_e_botao():
    """A frase antiga mandava procurar no lugar errado."""
    from justica_mcp.dcp import relato_dos_candidatos

    item = _ItemEmEtiquetaMuda("Consultas Processuais")
    linhas = relato_dos_candidatos(
        _tela_de_menu([item]), "Consultas Processuais")
    assert len(linhas) == 1
    assert "tag='LI'" in linhas[0]


def test_a_opcao_do_perfil_e_o_item_do_menu_usam_a_MESMA_busca():
    """Guarda de fonte. Eram duas buscas para a mesma pergunta, e so uma
    sabia a resposta."""
    import inspect

    from justica_mcp import dcp

    assert "achar_por_texto_em_qualquer_lugar(pagina, texto, exigir_posicao)" \
        in inspect.getsource(dcp.achar_opcao_na_lista)
    assert "achar_por_texto_em_qualquer_lugar(pagina, nome, exigir)" \
        in inspect.getsource(dcp.achar_clicavel)


# ==========================================================================
# O item nao estava invisivel: estava num grupo FECHADO
#
# 08/10/2026, com a marcacao finalmente no relato:
#
#   tag='LI'; visivel=False; habilitado=True; texto='Consultas Processuais';
#   caixa=nenhuma;
#   marcacao='<li class="collapse submenu ng-star-inserted">Consultas
#             Processuais</li>'
#
# `collapse` sem `show` quer dizer `display: none`, e por isso a caixa veio
# NENHUMA em vez de zero por zero. Sao coisas diferentes: o 'Entrar' da tela
# de perfil ocupa lugar e nao tem tamanho; este item nao esta sendo
# desenhado. O primeiro so precisa de outro jeito de clique; este precisa que
# o grupo seja ABERTO, que e o que o operador faz com o mouse.
# ==========================================================================

class _ItemRecolhido:
    def __init__(self, classes="collapse submenu ng-star-inserted"):
        self.classes = classes

    def get_attribute(self, nome):
        return self.classes if nome == "class" else None

    def inner_text(self):
        return "Consultas Processuais"

    def is_visible(self):
        return "show" in self.classes.split()

    def is_enabled(self):
        return True

    def bounding_box(self):
        return None

    def evaluate(self, codigo):
        if "tagName" in codigo:
            return "LI"
        return "LI#@0,0"


def test_o_grupo_fechado_e_reconhecido():
    from justica_mcp.dcp import esta_recolhido

    assert esta_recolhido(_ItemRecolhido()) is True
    # Aberto nao e recolhido, nas duas marcas que as bibliotecas usam.
    assert esta_recolhido(_ItemRecolhido("collapse submenu show")) is False
    assert esta_recolhido(_ItemRecolhido("collapse submenu in")) is False
    # E quem nao e de grupo nenhum tambem nao.
    assert esta_recolhido(_ItemRecolhido("submenu")) is False
    assert esta_recolhido(object()) is False


def test_recolhido_nao_se_confunde_com_sem_tamanho():
    """O 'Entrar' da tela de perfil OCUPA lugar e nao tem tamanho; o item do
    menu nao esta sendo desenhado. Sao dois consertos diferentes."""
    from justica_mcp.dcp import esta_recolhido

    assert esta_recolhido(_AncoraSemTamanho()) is False


def test_o_grupo_e_aberto_antes_de_o_item_ser_procurado_de_novo():
    from justica_mcp.dcp import abrir_o_grupo_do_menu

    class _MenuQueAbre:
        viewport_size = {"width": 1280, "height": 800}
        url = "https://www3.tjrj.jus.br/portalservicos/#/tela-menu"

        def __init__(self):
            self.aberto = False
            self.cliques = 0
            self.cabecalho = _BotaoDeTela("CONSULTAS")

        def query_selector_all(self, seletor):
            from justica_mcp.dcp import MENU_DE_CONSULTAS

            if seletor == MENU_DE_CONSULTAS:
                return [self.cabecalho]
            if seletor == "li":
                return [_ItemEmEtiquetaMuda("Consultas Processuais")] \
                    if self.aberto else []
            return []

        def query_selector(self, seletor):
            achados = self.query_selector_all(seletor)
            return achados[0] if achados else None

        def evaluate(self, _c):
            return self.viewport_size

        def wait_for_timeout(self, _ms):
            self.cliques += 1
            self.aberto = True

    tela = _MenuQueAbre()
    assert abrir_o_grupo_do_menu(tela, _Guarda(), segundos=1) is True
    assert tela.cabecalho.clicado is True


def test_o_grupo_que_nao_abre_e_declarado():
    from justica_mcp.dcp import abrir_o_grupo_do_menu

    class _MenuTeimoso:
        viewport_size = {"width": 1280, "height": 800}
        url = "https://www3.tjrj.jus.br/portalservicos/#/tela-menu"

        def query_selector_all(self, seletor):
            from justica_mcp.dcp import MENU_DE_CONSULTAS

            return [_BotaoDeTela("CONSULTAS")] if seletor == MENU_DE_CONSULTAS else []

        def query_selector(self, seletor):
            achados = self.query_selector_all(seletor)
            return achados[0] if achados else None

        def evaluate(self, _c):
            return self.viewport_size

        def wait_for_timeout(self, _ms):
            pass

    assert abrir_o_grupo_do_menu(_MenuTeimoso(), _Guarda(), segundos=1) is False


def test_sem_cabecalho_nao_ha_o_que_abrir():
    from justica_mcp.dcp import abrir_o_grupo_do_menu

    class _SemMenu:
        viewport_size = {"width": 1280, "height": 800}
        url = "https://www3.tjrj.jus.br/portalservicos/#/tela-menu"

        def query_selector_all(self, _s):
            return []

        def query_selector(self, _s):
            return None

        def evaluate(self, _c):
            return self.viewport_size

    assert abrir_o_grupo_do_menu(_SemMenu(), _Guarda(), segundos=1) is False


def test_o_relato_diz_que_o_candidato_esta_recolhido():
    """Sem isto, "visivel=False; caixa=nenhuma" parecia o mesmo caso do
    'Entrar', e o conserto seria o errado."""
    from justica_mcp.dcp import relato_dos_candidatos

    class _Tela:
        def query_selector_all(self, seletor):
            return [_ItemRecolhido()] if seletor == "li" else []

    linha = relato_dos_candidatos(_Tela(), "Consultas Processuais")[0]
    assert "RECOLHIDO (grupo fechado)" in linha


def test_a_rede_sem_tamanho_tambem_olha_etiqueta_muda():
    """Ate 08/10/2026 ela olhava so `button` e `a`, e por isso nao alcancava
    o item do menu."""
    from justica_mcp.dcp import candidato_sem_tamanho

    item = _ItemRecolhido()

    class _Tela:
        def query_selector_all(self, seletor):
            return [item] if seletor == "li" else []

    assert candidato_sem_tamanho(_Tela(), "Consultas Processuais") is item


# ==========================================================================
# A tela de justificativa, entre o clique e o Visualizador
#
# Lida em campo em 08/10/2026. Clicar em "Processo Eletronico - Visualizador"
# NAO abre janela: abre um formulario, no mesmo quadro:
#
#   <input type=password id=senhaProvisoria
#          rotulo='Senha para visualizar o processo eletronico*'>
#   <textarea id=motivo rotulo='Motivo*' maxlength=499>
#   botao 'Visualizar Processo'
#
# Instrucao do advogado, por escrito: digitar 'consulta' no motivo, tecla a
# tecla. A senha NAO e preenchida, e nem entra na lista de preenchiveis da
# trava: e credencial de acesso aos autos, e inventa-la seria exatamente o
# que este projeto nao faz.
# ==========================================================================

class _CampoDoMotivo:
    def __init__(self, aceita=True):
        self.digitado = ""
        self.clicado = False
        self.aceita = aceita
        self.delays = []

    def click(self):
        self.clicado = True

    def type(self, texto, delay=None):
        if not self.aceita:
            raise RuntimeError("somente leitura")
        self.digitado += texto
        self.delays.append(delay)

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 10, "y": 300, "width": 400, "height": 90}


class _QuadroComJustificativa:
    viewport_size = {"width": 1280, "height": 800}
    url = "https://www3.tjrj.jus.br/consultaprocessual/#/consultar/detalhes-processo"

    def __init__(self, com_senha=True, com_botao=True, campo=None):
        self.campo = campo if campo is not None else _CampoDoMotivo()
        self.com_senha = com_senha
        self.botao = _BotaoDeTela("Visualizar Processo") if com_botao else None
        self.visualizador = _BotaoDeTela("Processo Eletrônico - Visualizador")

    def query_selector_all(self, seletor):
        from justica_mcp.dcp import (BOTAO_VISUALIZADOR, CAMPO_DA_SENHA_PROVISORIA,
                                     CAMPO_DO_MOTIVO)
        from justica_mcp.portal import PREFIXO_DE_TEXTO

        if seletor == CAMPO_DO_MOTIVO:
            return [self.campo]
        if seletor == CAMPO_DA_SENHA_PROVISORIA:
            return [_BotaoDeTela("")] if self.com_senha else []
        if seletor.startswith(PREFIXO_DE_TEXTO):
            return []
        achados = []
        if self.botao is not None:
            achados.append(self.botao)
        achados.append(self.visualizador)
        return achados

    def query_selector(self, seletor):
        achados = self.query_selector_all(seletor)
        return achados[0] if achados else None

    def evaluate(self, _c):
        return self.viewport_size

    def wait_for_timeout(self, _ms):
        pass


class _PaginaComQuadro:
    """A pagina de fora, que hospeda o quadro e a janela nova."""

    url = "https://www3.tjrj.jus.br/portalservicos/#/consproc/consultaportal"
    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, quadro, abre_na_confirmacao=True):
        self.quadro = quadro
        self.frames = [self, quadro]
        self.abre_na_confirmacao = abre_na_confirmacao
        self.context = self
        self.janela = object()

    def expect_page(self, timeout=None):
        quadro = self.quadro
        pagina = self

        class _Espera:
            def __enter__(_s):
                return _s

            def __exit__(_s, *a):
                # A janela so abre na confirmacao, nunca no primeiro clique.
                if not (pagina.abre_na_confirmacao and quadro.campo.digitado):
                    raise RuntimeError("TimeoutError: nenhuma janela nova")
                return False

            @property
            def value(_s):
                return pagina.janela

        return _Espera()

    def query_selector_all(self, _s):
        return []

    def query_selector(self, _s):
        return None

    def evaluate(self, _c):
        return self.viewport_size

    def wait_for_timeout(self, _ms):
        pass


def test_o_motivo_e_digitado_tecla_a_tecla_e_o_processo_abre():
    from justica_mcp.dcp import abrir_visualizador

    quadro = _QuadroComJustificativa()
    pagina = _PaginaComQuadro(quadro)

    janela = abrir_visualizador(pagina, _Guarda(), 2, motivo="consulta")

    assert janela is pagina.janela
    assert quadro.campo.digitado == "consulta"
    # Tecla a tecla, como o advogado pediu, e nao `fill`.
    assert quadro.campo.delays and all(d for d in quadro.campo.delays)
    assert quadro.botao.clicado is True


def test_sem_motivo_o_comando_para_em_vez_de_inventar_um():
    """Declarar o motivo do acesso aos autos e ato do advogado."""
    from justica_mcp.dcp import MotivoNaoInformado, abrir_visualizador

    quadro = _QuadroComJustificativa()
    with pytest.raises(MotivoNaoInformado, match="--motivo"):
        abrir_visualizador(_PaginaComQuadro(quadro), _Guarda(), 2, motivo="   ")
    assert quadro.campo.digitado == ""


def test_a_senha_provisoria_nao_entra_nos_preenchiveis_da_trava():
    """Ela e credencial de acesso aos autos, dada ao titular. A trava barra o
    proprio programa se algum caminho futuro tentar preenche-la."""
    from justica_mcp.dcp import CAMPO_DA_SENHA_PROVISORIA, abrir_visualizador

    quadro = _QuadroComJustificativa()
    guarda = _Guarda()
    abrir_visualizador(_PaginaComQuadro(quadro), guarda, 2, motivo="consulta")

    for permissao in guarda.permissoes:
        assert CAMPO_DA_SENHA_PROVISORIA not in (
            permissao.seletores_preenchiveis or ())


def test_o_programa_nunca_digita_na_senha_provisoria():
    """Guarda de fonte, que e o que sobrevive a um refatoramento distraido."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp)
    assert "CAMPO_DA_SENHA_PROVISORIA" in fonte
    for linha in fonte.splitlines():
        if "CAMPO_DA_SENHA_PROVISORIA" in linha:
            assert ".type(" not in linha and ".fill(" not in linha


def test_sem_o_botao_de_confirmar_o_comando_para_e_relata():
    from justica_mcp.dcp import ConsultaIndisponivel, abrir_visualizador

    quadro = _QuadroComJustificativa(com_botao=False)
    with pytest.raises(ConsultaIndisponivel, match="CANDIDATOS AO BOTAO"):
        abrir_visualizador(_PaginaComQuadro(quadro), _Guarda(), 2,
                           motivo="consulta")


def test_sem_justificativa_e_sem_janela_o_recado_diz_as_duas_coisas():
    from justica_mcp.dcp import ConsultaIndisponivel, abrir_visualizador

    class _QuadroSeco(_QuadroComJustificativa):
        def query_selector_all(self, seletor):
            from justica_mcp.dcp import CAMPO_DO_MOTIVO

            if seletor == CAMPO_DO_MOTIVO:
                return []
            return super().query_selector_all(seletor)

    quadro = _QuadroSeco()
    with pytest.raises(ConsultaIndisponivel, match="nao pediu justificativa"):
        abrir_visualizador(_PaginaComQuadro(quadro, abre_na_confirmacao=False),
                           _Guarda(), 2, motivo="consulta")


# ==========================================================================
# DOIS botoes chamados "Visualizar Processo"
#
# Relato de 08/10/2026: a tela do processo tem dois botoes com esse nome
# exato. A busca por nome devolve o primeiro do documento, e o que vale e o
# do dialogo da justificativa. O advogado disse qual: "o botao visualizar
# processo a ser clicado e o abaixo da caixa motivo".
#
# Duas formas de achar o mesmo botao, e a primeira nao depende de posicao.
# ==========================================================================

class _CampoComDialogo(_CampoDoMotivo):
    """Campo que sabe responder qual botao esta no dialogo dele."""

    def __init__(self, botao_do_dialogo=None, y=300):
        super().__init__()
        self._do_dialogo = botao_do_dialogo
        self._y = y

    def bounding_box(self):
        return {"x": 10, "y": self._y, "width": 400, "height": 90}

    def evaluate_handle(self, _js, _alvo=None):
        dono = self._do_dialogo

        class _Punho:
            def as_element(self):
                return dono

        return _Punho()


def test_o_botao_e_escolhido_pelo_dialogo_e_nao_pela_ordem():
    from justica_mcp.dcp import BOTAO_VISUALIZAR_PROCESSO, botao_do_mesmo_dialogo

    certo = _BotaoDeTela("Visualizar Processo")
    campo = _CampoComDialogo(botao_do_dialogo=certo)

    assert botao_do_mesmo_dialogo(campo, BOTAO_VISUALIZAR_PROCESSO) is certo


def test_dialogo_que_nao_desempata_devolve_nada():
    """Chutar entre dois seria escolher no escuro."""
    from justica_mcp.dcp import BOTAO_VISUALIZAR_PROCESSO, botao_do_mesmo_dialogo

    campo = _CampoComDialogo(botao_do_dialogo=None)
    assert botao_do_mesmo_dialogo(campo, BOTAO_VISUALIZAR_PROCESSO) is None
    # E campo que nem sabe responder tambem nao quebra.
    assert botao_do_mesmo_dialogo(object(), BOTAO_VISUALIZAR_PROCESSO) is None


def test_a_regra_do_advogado_escolhe_o_de_baixo():
    """"O botao visualizar processo a ser clicado e o abaixo da caixa motivo"."""
    from justica_mcp.dcp import BOTAO_VISUALIZAR_PROCESSO, botao_abaixo_do_campo

    de_cima = _BotaoDeTela("Visualizar Processo")
    de_cima.bounding_box = lambda: {"x": 10, "y": 120, "width": 160, "height": 34}
    logo_abaixo = _BotaoDeTela("Visualizar Processo")
    logo_abaixo.bounding_box = lambda: {"x": 10, "y": 420, "width": 160, "height": 34}
    bem_abaixo = _BotaoDeTela("Visualizar Processo")
    bem_abaixo.bounding_box = lambda: {"x": 10, "y": 900, "width": 160, "height": 34}

    class _Tela:
        def query_selector_all(self, _s):
            return [de_cima, bem_abaixo, logo_abaixo]

    campo = _CampoComDialogo(y=300)
    # "Logo abaixo" e o de menor distancia entre os que comecam abaixo, e nao
    # qualquer um que esteja mais para baixo.
    assert botao_abaixo_do_campo(_Tela(), campo,
                                 BOTAO_VISUALIZAR_PROCESSO) is logo_abaixo


def test_sem_nenhum_abaixo_a_regra_espacial_devolve_nada():
    from justica_mcp.dcp import BOTAO_VISUALIZAR_PROCESSO, botao_abaixo_do_campo

    acima = _BotaoDeTela("Visualizar Processo")
    acima.bounding_box = lambda: {"x": 10, "y": 100, "width": 160, "height": 34}

    class _Tela:
        def query_selector_all(self, _s):
            return [acima]

    assert botao_abaixo_do_campo(_Tela(), _CampoComDialogo(y=300),
                                 BOTAO_VISUALIZAR_PROCESSO) is None


def test_a_estrutura_vem_antes_da_posicao():
    """Posicao e a ultima coisa em que se confia para desempatar: ela muda com
    o tamanho da janela."""
    from justica_mcp.dcp import achar_o_visualizar_processo

    pelo_dialogo = _BotaoDeTela("Visualizar Processo")
    outro = _BotaoDeTela("Visualizar Processo")
    outro.bounding_box = lambda: {"x": 10, "y": 420, "width": 160, "height": 34}

    class _Tela:
        def query_selector_all(self, _s):
            return [outro]

    achado, criterio = achar_o_visualizar_processo(
        _Tela(), _CampoComDialogo(botao_do_dialogo=pelo_dialogo), 1)
    assert achado is pelo_dialogo
    assert "dialogo" in criterio


def test_a_escolha_entre_homonimos_nunca_e_calada():
    """Guarda de fonte: o criterio vai para o relato."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.abrir_visualizador)
    assert "achar_o_visualizar_processo(" in fonte
    assert "escolhido {criterio}" in fonte


# ==========================================================================
# "O portal disse" sobre um rodape permanente
# ==========================================================================

def test_o_aviso_permanente_nao_entra_na_recusa_como_se_fosse_erro():
    """Em 08/10/2026 ele saiu DUAS vezes dentro de uma recusa, depois de "O
    portal disse:", como se fosse a explicacao da falha. Dizer isso sobre um
    rodape permanente manda procurar onde nao ha."""
    from justica_mcp.dcp import _recados_do_quadro

    aviso = ("As informações aqui contidas não produzem efeitos legais. "
             "Somente a publicação no DJERJ oficializa despachos e decisões.")

    class _Quadro:
        def query_selector_all(self, seletor):
            if seletor != ".alert":
                return []

            class _Recado:
                def __init__(self, texto):
                    self.texto = texto

                def is_visible(self):
                    return True

                def inner_text(self):
                    return self.texto

            return [_Recado(aviso), _Recado(aviso),
                    _Recado("Senha provisoria obrigatoria"),
                    _Recado("Senha provisoria obrigatoria")]

    recados = _recados_do_quadro(_Quadro())
    # O aviso sai; o recado de verdade fica, uma vez so.
    assert recados == ["Senha provisoria obrigatoria"]


# ==========================================================================
# Baixar em PARTES: a leitura do indice
#
# 08/10/2026, com o Visualizador finalmente aberto e a integra nao baixando:
# "o erro foi do proprio site. Nessas situacoes colocar duas opcoes, baixar
# alguma peca especifica ou baixar de 300 em 300 paginas".
#
# As duas precisam MARCAR itens do indice, e o indice nunca foi lido com a
# caixa de selecao aberta. Entao a corrida que falha passa a traze-lo, em vez
# de so falhar: a tentativa ja foi gasta de qualquer jeito.
# ==========================================================================

def test_do_rotulo_do_item_so_o_NUMERO_e_aproveitado():
    """O resto e o proprio andamento do processo, e foi o que vazou para uma
    conversa em 06/10/2026."""
    from justica_mcp.dcp import pagina_inicial_do_item

    assert pagina_inicial_do_item(
        "Alternar 45 - Juntada - Extrato da GRERJ - dia 27/04/2018") == 45
    assert pagina_inicial_do_item("Alternar 7 - Peticao") == 7
    # Sem acento e sem depender de maiusculas.
    assert pagina_inicial_do_item("ALTERNAR 12 - algo") == 12
    # O que nao e item do indice nao vira numero nenhum.
    assert pagina_inicial_do_item("Baixar o processo atual em PDF") is None
    assert pagina_inicial_do_item("Alternar todos") is None
    assert pagina_inicial_do_item("") is None
    assert pagina_inicial_do_item(None) is None


def test_o_relato_do_indice_nao_imprime_o_andamento():
    """A regra que falhou uma vez e a que precisa de teste."""
    from justica_mcp.dcp import relatar_o_indice

    class _Item:
        def __init__(self, rotulo):
            self.rotulo = rotulo

        def get_attribute(self, nome):
            return self.rotulo if nome == "aria-label" else None

        def query_selector_all(self, _s):
            return []

        def evaluate_handle(self, _js):
            raise RuntimeError("sem pai")

    class _Indice:
        def query_selector_all(self, seletor):
            if seletor != "[aria-label]":
                return []
            return [_Item("Alternar 45 - Juntada - Extrato da GRERJ - dia 27/04/2018"),
                    _Item("Alternar 46 - Sentenca - dia 03/05/2019"),
                    _Item("Baixar o processo atual em PDF")]

    linhas = relatar_o_indice(_Indice())
    texto = "\n".join(linhas)

    assert "2 item(ns) no indice" in texto
    assert "45, 46" in texto
    # Nada do andamento sai, em linha nenhuma.
    assert "Juntada" not in texto
    assert "GRERJ" not in texto
    assert "Sentenca" not in texto
    assert "27/04/2018" not in texto


def test_o_relato_diz_onde_esta_a_marca_de_selecao():
    """E o que falta saber para marcar um documento especifico."""
    from justica_mcp.dcp import relatar_o_indice

    class _Marca:
        pass

    class _Item:
        def get_attribute(self, nome):
            return "Alternar 45 - algo" if nome == "aria-label" else None

        def query_selector_all(self, seletor):
            return [_Marca()] if seletor == "input[type=checkbox]" else []

        def evaluate_handle(self, _js):
            raise RuntimeError("sem pai")

    class _Indice:
        def query_selector_all(self, seletor):
            return [_Item()] if seletor == "[aria-label]" else []

    linhas = relatar_o_indice(_Indice())
    assert any("input[type=checkbox] x1 dentro" in l for l in linhas)


def test_o_relato_diz_quando_nao_ha_marca_nenhuma():
    from justica_mcp.dcp import relatar_o_indice

    class _Item:
        def get_attribute(self, nome):
            return "Alternar 45 - algo" if nome == "aria-label" else None

        def query_selector_all(self, _s):
            return []

        def evaluate_handle(self, _js):
            raise RuntimeError("sem pai")

    class _Indice:
        def query_selector_all(self, seletor):
            return [_Item()] if seletor == "[aria-label]" else []

    linhas = relatar_o_indice(_Indice())
    assert any("nenhuma marca de selecao perto dele" in l for l in linhas)


def test_indice_vazio_e_dito_com_todas_as_letras():
    from justica_mcp.dcp import relatar_o_indice

    class _Vazio:
        def query_selector_all(self, _s):
            return []

    assert "nao tem item nenhum" in relatar_o_indice(_Vazio())[0]


def test_a_falha_da_integra_traz_o_indice_junto():
    """Guarda de fonte: a corrida ja foi gasta, e o mapa sai nela."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.baixar_integra)
    assert "abrir_caixa_de_selecao(pagina, guarda)" in fonte
    assert "relatar_o_indice(pagina)" in fonte
    assert "O INDICE DE DOCUMENTOS, para baixar em partes" in fonte


# ==========================================================================
# O numero ao lado do documento e a PAGINA em que ele comeca
#
# Correcao do advogado em 08/10/2026, com a tela do indice: "ao lado do nome
# do documento vem o numero da pagina que inicia o documento". Eu vinha
# lendo aquele numero como SEQUENCIA, e nao e.
#
# A tela confirma, porque os numeros saltam: 3, 12, 13, 14, 15, 16, 23, 25,
# 31, 33, 48, 66, 69, 70, 74, 75, 77, 92, 93. Sequencia nao salta de 16 para
# 23; pagina inicial, sim.
#
# A diferenca decide tudo o que vem depois: com ela, "de 300 em 300 paginas"
# vira conta exata, e nao chute por quantidade de documentos.
# ==========================================================================

# As paginas iniciais da tela que o advogado mandou em 08/10/2026.
INDICE_REAL = [3, 12, 13, 14, 15, 16, 23, 25, 31, 33, 48, 66, 69, 70, 74, 75,
               77, 92, 93]


def test_a_pagina_inicial_sai_como_numero_e_nao_como_texto():
    """E numero porque vai ser somado e comparado, nao exibido."""
    from justica_mcp.dcp import pagina_inicial_do_item

    assert pagina_inicial_do_item("Alternar 92 - Extrato da GRERJ") == 92
    assert isinstance(pagina_inicial_do_item("Alternar 3 - algo"), int)


def test_o_indice_inteiro_cabe_em_um_lote_de_300():
    """O processo da tela vai da pagina 3 a 93: 300 paginas o cobrem."""
    from justica_mcp.dcp import lotes_por_pagina

    assert lotes_por_pagina(INDICE_REAL) == [list(range(len(INDICE_REAL)))]


def test_os_lotes_sao_cortados_pela_distancia_entre_paginas():
    from justica_mcp.dcp import lotes_por_pagina

    # Com 30 paginas por lote, o corte cai onde a distancia chega a 30.
    lotes = lotes_por_pagina(INDICE_REAL, 30)
    assert [[INDICE_REAL[i] for i in lote] for lote in lotes] == [
        [3, 12, 13, 14, 15, 16, 23, 25, 31],
        [33, 48],
        [66, 69, 70, 74, 75, 77, 92, 93],
    ]


def test_documento_que_nao_cabe_em_lote_nenhum_vai_sozinho():
    """Acervo com buraco silencioso e pior que download que falha na cara do
    operador."""
    from justica_mcp.dcp import lotes_por_pagina

    # Um salto maior que o lote inteiro.
    assert lotes_por_pagina([1, 2, 900, 901], 100) == [[0, 1], [2, 3]]


def test_lote_vazio_e_lote_de_um_nao_quebram():
    from justica_mcp.dcp import lotes_por_pagina

    assert lotes_por_pagina([]) == []
    assert lotes_por_pagina(None) == []
    assert lotes_por_pagina([7]) == [[0]]
    # Tamanho absurdo nao divide por zero nem devolve lote vazio.
    assert lotes_por_pagina([1, 2, 3], 0) == [[0], [1], [2]]


def test_a_pagina_sem_numero_nao_entra_na_conta():
    """Item cujo rotulo nao traz pagina nao pode deslocar os lotes."""
    from justica_mcp.dcp import lotes_por_pagina

    assert lotes_por_pagina([1, None, 2, "x", 3], 100) == [[0, 2, 4]]


def test_o_relato_do_indice_ja_mostra_os_lotes():
    """Para que a proxima corrida nao precise ser gasta so para contar."""
    from justica_mcp.dcp import relatar_o_indice

    class _Item:
        def __init__(self, pagina):
            self.pagina = pagina

        def get_attribute(self, nome):
            return (f"Alternar {self.pagina} - andamento que nao pode sair"
                    if nome == "aria-label" else None)

        def query_selector_all(self, _s):
            return []

        def evaluate_handle(self, _js):
            raise RuntimeError("sem pai")

    class _Indice:
        def query_selector_all(self, seletor):
            return ([_Item(p) for p in (1, 400, 800)]
                    if seletor == "[aria-label]" else [])

    texto = "\n".join(relatar_o_indice(_Indice()))
    assert "comecam nas paginas: 1, 400, 800" in texto
    assert "em lotes de 300 paginas dariam 3 download(s)" in texto
    # E o andamento continua fora.
    assert "andamento" not in texto


# ==========================================================================
# Baixar em PARTES: as duas opcoes pedidas
#
# Conferido em campo em 08/10/2026, com o Visualizador aberto no processo do
# advogado: 164 documentos, ultima pagina 1541, e a marca de selecao de cada
# item e um `input[type=checkbox]` que fica no elemento PAI dele. Em lotes de
# 300 paginas aquele processo dava 4 downloads.
#
# As duas formas nascem do mesmo mecanismo: marcar itens e usar "Salvar
# Documentos Selecionados". A diferenca e so quais itens se marca.
# ==========================================================================

class _Marca:
    """A caixa de marcacao, como o Angular Material a monta: `input`
    escondido atras de um desenho, que nao aceita clique de mouse."""

    def __init__(self, aceita_documento=True):
        self.marcada = False
        self.aceita_documento = aceita_documento

    def bounding_box(self):
        return None  # escondida: clique de mouse nao tem onde cair

    def evaluate(self, codigo):
        if "checked" in codigo and "click" not in codigo:
            return self.marcada
        if "click" in codigo:
            if not self.aceita_documento:
                raise RuntimeError("nao aceita")
            self.marcada = not self.marcada
            return None
        return None


class _ItemComMarca:
    def __init__(self, inicio, marca=None):
        self.inicio = inicio
        self.marca = marca if marca is not None else _Marca()
        self.pai = self

    def get_attribute(self, nome):
        if nome == "aria-label":
            return f"Alternar {self.inicio} - andamento que nao pode sair"
        return None

    def query_selector_all(self, seletor):
        if seletor == "input[type=checkbox]" and self.marca is not None:
            return [self.marca]
        return []

    def evaluate_handle(self, _js):
        dono = self

        class _Punho:
            def as_element(self):
                return dono

        return _Punho()


class _BotaoDaBarra(_BotaoDeTela):
    """Botao da barra do Visualizador: texto e nome de icone, quem diz o que
    ele faz e o `aria-label`."""

    def __init__(self, rotulo, tela=None):
        super().__init__("download_for_offline")
        self.rotulo = rotulo
        self.tela = tela

    def get_attribute(self, nome):
        return self.rotulo if nome == "aria-label" else None

    def click(self):
        super().click()
        if self.tela is not None:
            self.tela.caixa_aberta = True


class _BotaoDaCaixaDeSelecao:
    """O botao que liga as marcas, e que TROCA de rotulo quando elas ligam."""

    def __init__(self, tela):
        self.tela = tela

    def get_attribute(self, nome):
        from justica_mcp.dcp import (BOTAO_CAIXA_DE_SELECAO,
                                     BOTAO_OCULTAR_SELECAO)

        if nome != "aria-label":
            return None
        return (BOTAO_OCULTAR_SELECAO if self.tela.selecao_aberta
                else BOTAO_CAIXA_DE_SELECAO)

    def inner_text(self):
        return "check_circle_outline"

    def is_visible(self):
        return True

    def is_enabled(self):
        return True

    def bounding_box(self):
        return {"x": 5, "y": 5, "width": 32, "height": 32}

    def scroll_into_view_if_needed(self):
        pass

    def click(self):
        self.tela.selecao_aberta = not self.tela.selecao_aberta


class _ArquivoBaixado:
    """O que o navegador entrega junto com o aviso de download."""

    suggested_filename = "processo.pdf"

    def save_as(self, caminho):
        import pathlib

        pathlib.Path(caminho).write_bytes(b"%PDF-1.4 teste")


class _EscolhaDaCaixa(_BotaoDeTela):
    """A escolha da caixa de download: clicar nela faz o portal entregar."""

    def __init__(self, texto, tela):
        super().__init__(texto)
        self.tela = tela

    def click(self):
        super().click()
        self.tela.anunciar_o_download()


class _VisualizadorComIndice:
    """O Visualizador com o indice aberto e a caixa de selecao ligada."""

    viewport_size = {"width": 1280, "height": 800}
    url = "https://www3.tjrj.jus.br/visproc/#/xyz"

    def __init__(self, inicios, entrega=True, tem_caixa=True):
        self.itens = [_ItemComMarca(i) for i in inicios]
        self.entrega = entrega
        self.tem_caixa = tem_caixa
        self.downloads = 0
        self.marcados_por_download = []
        # A caixa de download so mostra as escolhas depois de o botao da barra
        # ser clicado, como no portal.
        self.caixa_aberta = False
        from justica_mcp.dcp import (BOTAO_CAIXA_DE_SELECAO, BOTAO_DE_DOWNLOAD,
                                     ESCOLHA_MARCADOS)
        # Os botoes da barra sao achados pelo ROTULO ACESSIVEL, nao pelo
        # texto: o texto deles e o nome do icone ("download_for_offline").
        self.botao = _BotaoDaBarra(BOTAO_DE_DOWNLOAD, self)
        # O botao da caixa de selecao TROCA de rotulo quando a caixa abre, como
        # no portal. Falso que nao troca esconderia o defeito de 08/10/2026.
        self.caixa = _BotaoDaCaixaDeSelecao(self)
        self.selecao_aberta = False
        self.escolha = _EscolhaDaCaixa(ESCOLHA_MARCADOS, self)
        self._marcados = ESCOLHA_MARCADOS
        self.ouvintes = []
        self.fechada = False

    # O navegador avisa por evento; o arquivo nao volta do clique.
    def on(self, evento, funcao):
        if evento == "download":
            self.ouvintes.append(funcao)

    def remove_listener(self, evento, funcao):
        if evento == "download" and funcao in self.ouvintes:
            self.ouvintes.remove(funcao)

    def is_closed(self):
        return self.fechada

    def anunciar_o_download(self):
        """O que o navegador faz quando o portal termina de gerar o PDF."""
        if not self.entrega:
            return
        self.downloads += 1
        self.marcados_por_download.append(
            [i.inicio for i in self.itens if i.marca.marcada])
        for ouvinte in list(self.ouvintes):
            ouvinte(_ArquivoBaixado())

    def query_selector_all(self, seletor):
        from justica_mcp.dcp import BOTAO_CAIXA_DE_SELECAO, BOTAO_DE_DOWNLOAD
        from justica_mcp.portal import PREFIXO_DE_TEXTO

        from justica_mcp.portal import ALVOS_CLICAVEIS

        if seletor == "[aria-label]":
            return list(self.itens) + [self.botao, self.caixa]
        # `_por_texto_exato` pergunta pelos clicaveis e compara o texto; e
        # assim que a escolha da caixa de download e achada.
        if seletor == ALVOS_CLICAVEIS:
            return [self.escolha] if self.caixa_aberta else []
        return []

    def query_selector(self, seletor):
        achados = self.query_selector_all(seletor)
        return achados[0] if achados else None

    def evaluate(self, _c):
        return self.viewport_size

    def wait_for_timeout(self, _ms):
        pass



def _rotulo_da_caixa(tela, rotulo):
    """`elemento_por_rotulo` procura por atributo; os botoes falsos respondem
    pelo texto. Esta ponte evita reescrever os falsos antigos."""
    return None


def test_a_marca_do_item_e_achada_no_PAI_dele():
    """Conferido em 08/10/2026: `input[type=checkbox] x1 no pai`."""
    from justica_mcp.dcp import marca_do_item

    item = _ItemComMarca(92)
    assert marca_do_item(item) is item.marca


def test_marcar_confere_que_ficou_marcado():
    """Lote com documento de menos vira um PDF incompleto que ninguem volta a
    conferir."""
    from justica_mcp.dcp import esta_marcado, marcar_item

    marca = _Marca()
    assert esta_marcado(marca) is False

    class _Tela:
        def wait_for_timeout(self, _ms):
            pass

    assert marcar_item(marca, _Tela()) is True
    assert esta_marcado(marca) is True
    # Marcar o que ja esta marcado nao desmarca.
    assert marcar_item(marca, _Tela()) is True
    assert esta_marcado(marca) is True


def test_a_marca_que_nao_aceita_clique_e_denunciada():
    from justica_mcp.dcp import marcar_item

    class _Tela:
        def wait_for_timeout(self, _ms):
            pass

    assert marcar_item(_Marca(aceita_documento=False), _Tela()) is False


def test_desmarcar_limpa_o_lote_anterior():
    """Marca que sobra entra no PDF seguinte, e dois arquivos com o mesmo
    documento dentro nao se denunciam sozinhos."""
    from justica_mcp.dcp import desmarcar_tudo, esta_marcado

    marcas = [_Marca(), _Marca(), _Marca()]
    for m in marcas:
        m.marcada = True

    class _Tela:
        def wait_for_timeout(self, _ms):
            pass

    assert desmarcar_tudo(marcas, _Tela()) == 3
    assert all(esta_marcado(m) is False for m in marcas)


def test_o_indice_com_paginas_junta_pagina_item_e_marca():
    from justica_mcp.dcp import indice_com_paginas

    tela = _VisualizadorComIndice([3, 93, 97])
    lido = indice_com_paginas(tela)

    assert [p for p, _, _ in lido] == [3, 93, 97]
    assert all(marca is not None for _, _, marca in lido)


def test_o_item_sem_pagina_legivel_fica_de_fora_da_conta():
    """Documento que some em silencio e o defeito que isto existe para nao ter:
    por isso ele fica de fora da CONTA, e nao da lista de problemas."""
    from justica_mcp.dcp import indice_com_paginas

    class _SemPagina(_ItemComMarca):
        def get_attribute(self, nome):
            return "Baixar o processo atual em PDF" if nome == "aria-label" else None

    tela = _VisualizadorComIndice([3, 93])
    tela.itens.append(_SemPagina(0))

    assert [p for p, _, _ in indice_com_paginas(tela)] == [3, 93]


def test_a_peca_pedida_pela_pagina_e_a_unica_marcada(tmp_path):
    """A pagina e a que aparece ao lado do nome no indice: e ela que
    identifica o documento para quem olha a tela."""
    from justica_mcp.dcp import baixar_uma_peca

    tela = _VisualizadorComIndice([3, 93, 97, 99])
    arquivo = baixar_uma_peca(tela, _Guarda(), tmp_path, "0000004", 93,
                              segundos=2)

    assert tela.downloads == 1
    assert tela.marcados_por_download == [[93]]
    assert "pagina93" in arquivo


def test_pagina_que_nao_existe_no_indice_e_recusada_com_a_lista(tmp_path):
    from justica_mcp.dcp import DownloadIndisponivel, baixar_uma_peca

    tela = _VisualizadorComIndice([3, 93, 97])
    with pytest.raises(DownloadIndisponivel) as erro:
        baixar_uma_peca(tela, _Guarda(), tmp_path, "0000004", 500, segundos=2)

    recado = str(erro.value)
    assert "Nenhum documento comeca na pagina 500" in recado
    assert "3, 93, 97" in recado
    assert tela.downloads == 0


def test_duas_pecas_na_mesma_pagina_param_em_vez_de_chutar(tmp_path):
    """Baixar o errado seria pior que nao baixar."""
    from justica_mcp.dcp import DownloadIndisponivel, baixar_uma_peca

    tela = _VisualizadorComIndice([3, 93, 93])
    with pytest.raises(DownloadIndisponivel, match="2 documentos comecam"):
        baixar_uma_peca(tela, _Guarda(), tmp_path, "0000004", 93, segundos=2)
    assert tela.downloads == 0


def test_os_lotes_saem_na_ordem_e_sem_repetir_documento(tmp_path):
    """Cada documento entra em UM arquivo. Marca que sobra do lote anterior
    entra no PDF seguinte, e isso nao se denuncia sozinho."""
    from justica_mcp.dcp import baixar_em_lotes

    tela = _VisualizadorComIndice([1, 50, 100, 400, 450, 900])
    arquivos = baixar_em_lotes(tela, _Guarda(), tmp_path, "0000004",
                               tamanho=300, segundos=2)

    assert tela.downloads == 3
    assert tela.marcados_por_download == [[1, 50, 100], [400, 450], [900]]
    assert len(arquivos) == 3
    assert "lote1-paginas1a100" in arquivos[0]
    assert "lote3-paginas900a900" in arquivos[2]


def test_um_lote_que_falha_nao_derruba_os_que_deram_certo(tmp_path):
    """Eles ja estao em disco e valem."""
    from justica_mcp.dcp import baixar_em_lotes

    tela = _VisualizadorComIndice([1, 400, 900])
    # O documento do meio nao aceita marcacao.
    tela.itens[1].marca.aceita_documento = False

    arquivos = baixar_em_lotes(tela, _Guarda(), tmp_path, "0000004",
                               tamanho=300, segundos=2)

    assert len(arquivos) == 2
    assert tela.marcados_por_download == [[1], [900]]


def test_sem_nenhum_lote_gravado_o_comando_recusa(tmp_path):
    from justica_mcp.dcp import DownloadIndisponivel, baixar_em_lotes

    tela = _VisualizadorComIndice([1, 400], entrega=False)
    with pytest.raises(DownloadIndisponivel, match="Nenhum lote foi gravado"):
        baixar_em_lotes(tela, _Guarda(), tmp_path, "0000004", 300, segundos=2)


def test_o_indice_vazio_para_antes_de_marcar_qualquer_coisa(tmp_path):
    from justica_mcp.dcp import DownloadIndisponivel, baixar_em_lotes

    tela = _VisualizadorComIndice([])
    with pytest.raises(DownloadIndisponivel, match="nao apareceu em 2s"):
        baixar_em_lotes(tela, _Guarda(), tmp_path, "0000004", 300, segundos=2,
                        segundos_do_indice=2)
    assert tela.downloads == 0


def test_o_caminho_da_selecao_usa_SALVAR_SELECIONADOS_e_nao_CARREGADOS():
    """Guarda de fonte. 'Carregados' traz o processo integral; se o caminho
    dos lotes o usasse, cada lote seria o processo inteiro e ninguem notaria
    pelos arquivos."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.baixar_marcados)
    assert "ESCOLHA_MARCADOS" in fonte
    assert "ESCOLHA_INTEGRAL" not in fonte


# ==========================================================================
# O PADRAO: integra, depois lotes, depois um a um
#
# A historia desta decisao, porque ela ja mudou duas vezes e as duas por
# medicao, nao por gosto.
#
# Em 08/10/2026, depois de ver as duas opcoes prontas, o advogado pediu: "eu
# queria isso como padrao para problemas como esse". O padrao passou a tentar a
# integra e cair para os lotes. Cair sozinho era seguro porque a parte nao se
# disfarca de inteiro: cada arquivo nasce com a faixa de paginas no nome, e o
# comando diz que caiu. O risco que este projeto evita e o CONTRARIO, um PDF
# parcial gravado como integra, e esse continua impossivel.
#
# Em 20/10/2026, no mesmo processo e na mesma corrida, mediu-se:
#
#   integra (35 documentos)          nada em 900s
#   lote de 25 documentos, 300 pag.  nada em 900s
#   1 documento de 131 paginas       gravado
#
# A instrucao de 08/10 foi dada quando ninguem sabia que NENHUM dos dois vem.
# O padrao passou a ir direto ao um a um. A integra e os lotes continuam
# inteiros para quem os pedir de proposito: nada foi tirado, mudou a aposta do
# padrao. Gastar 900s num caminho nunca visto entregar, e depois mais 900s
# noutro igual, e meia hora da vida de quem roda o comando.
# ==========================================================================

def test_a_queda_para_os_lotes_saiu_do_padrao():
    """Guarda de fonte do que mudou em 21/10/2026. O aviso 'INTEGRA NAO VEIO'
    pertencia ao padrao antigo e nao deve voltar sozinho num conserto
    futuro."""
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    assert "INTEGRA NAO VEIO" not in fonte


def test_o_nome_do_arquivo_de_lote_carrega_a_faixa_de_paginas(tmp_path):
    """E o que impede uma parte de ser confundida com o processo inteiro."""
    from justica_mcp.dcp import baixar_em_lotes

    tela = _VisualizadorComIndice([1, 400])
    arquivos = baixar_em_lotes(tela, _Guarda(), tmp_path, "0000004",
                               tamanho=300, segundos=2)

    assert all("lote" in a and "paginas" in a for a in arquivos)
    # E nenhum deles se chama "integra".
    assert not any("integra" in a for a in arquivos)


# ==========================================================================
# A tela do processo que ainda nao chegou
#
# 08/10/2026. Esta etapa ja tinha funcionado DUAS vezes e falhou, com o
# quadro ainda em `#/consultaportal` em vez de `#/consultar/detalhes-processo`:
# a busca tinha sido enviada e a tela do processo ainda nao tinha chegado.
#
# E a mesma classe de defeito que ja apareceu na tela de login, na de selecao
# de sistemas, no menu e no botao de enviar o perfil. Eu disse mais de uma
# vez que ia generaliza-la, e aqui ela reapareceu numa funcao que eu mesmo
# mexi no mesmo dia.
# ==========================================================================

class _QuadroQueDemora:
    """O quadro que so vira a tela do processo depois de algumas olhadas."""

    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, olhadas_ate_chegar):
        self.olhadas = 0
        self.ate_chegar = olhadas_ate_chegar
        self.botao = _BotaoDeTela("Processo Eletrônico - Visualizador")

    @property
    def url(self):
        return ("https://www3.tjrj.jus.br/consultaprocessual/#/consultar/"
                "detalhes-processo" if self.olhadas >= self.ate_chegar
                else "https://www3.tjrj.jus.br/consultaprocessual/#/consultaportal")

    def query_selector_all(self, _seletor):
        self.olhadas += 1
        return [self.botao] if self.olhadas >= self.ate_chegar else []

    def query_selector(self, seletor):
        achados = self.query_selector_all(seletor)
        return achados[0] if achados else None

    def evaluate(self, _c):
        return self.viewport_size


class _PaginaDoQuadroLento:
    url = "https://www3.tjrj.jus.br/portalservicos/#/consproc/consultaportal"
    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, quadro):
        self.quadro = quadro
        self.frames = [self, quadro]

    def query_selector_all(self, _s):
        return []

    def query_selector(self, _s):
        return None

    def evaluate(self, _c):
        return self.viewport_size

    def wait_for_timeout(self, _ms):
        pass


def test_a_tela_do_processo_e_esperada_e_nao_olhada_uma_vez():
    from justica_mcp.dcp import esperar_a_tela_do_processo

    quadro = _QuadroQueDemora(olhadas_ate_chegar=4)
    _achado, botao = esperar_a_tela_do_processo(
        _PaginaDoQuadroLento(quadro), segundos=5)

    assert botao is quadro.botao


def test_a_tela_que_nunca_chega_e_dita_com_o_endereco_do_quadro():
    """Para que a recusa diga EM QUE TELA parou, em vez de so que nao achou."""
    from justica_mcp.dcp import ConsultaIndisponivel, abrir_visualizador

    quadro = _QuadroQueDemora(olhadas_ate_chegar=10**9)
    with pytest.raises(ConsultaIndisponivel) as erro:
        abrir_visualizador(_PaginaDoQuadroLento(quadro), _Guarda(), 1)

    recado = str(erro.value)
    assert "nao apareceu na tela do processo" in recado
    assert "consultaportal" in recado
    assert "a pesquisa nao chegou a devolver o processo" in recado


def test_o_quadro_e_reconsultado_a_cada_volta():
    """Quando a aplicacao troca de rota, o quadro que se tinha em maos pode
    nao ser mais o que esta na tela."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.esperar_a_tela_do_processo)
    # A reconsulta esta DENTRO do laco, e nao so antes dele.
    corpo = fonte[fonte.index("while True:"):]
    assert "quadro_da_consulta(pagina)" in corpo


def test_o_visualizador_nao_olha_mais_uma_vez_so():
    """Guarda de fonte contra a regressao exata de 08/10/2026."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.abrir_visualizador)
    assert "esperar_a_tela_do_processo(pagina, segundos)" in fonte
    assert 'elemento_visivel(quadro, f"texto={BOTAO_VISUALIZADOR}")' not in fonte


# ==========================================================================
# O botao que troca de nome quando a caixa abre
#
# 08/10/2026. O download em lotes recusou dizendo que "Exibir caixa de
# seleção" nao estava na barra, e o relato da mesma corrida mostrava
# `rotulo='Ocultar caixa de seleção'`. Nao havia contradicao: o botao e o
# mesmo e troca de rotulo, e quem tinha aberto a caixa fui EU, no
# reconhecimento do indice que roda quando a integra falha.
#
# Chamar duas vezes nao pode desfazer o que a primeira fez.
# ==========================================================================

def test_abrir_a_caixa_duas_vezes_nao_a_fecha():
    from justica_mcp.dcp import abrir_caixa_de_selecao, caixa_de_selecao_aberta

    tela = _VisualizadorComIndice([3, 93])
    guarda = _Guarda()

    assert abrir_caixa_de_selecao(tela, guarda) is True
    assert caixa_de_selecao_aberta(tela) is True
    # A segunda chamada nao clica em nada, e a caixa continua aberta.
    assert abrir_caixa_de_selecao(tela, guarda) is True
    assert caixa_de_selecao_aberta(tela) is True


def test_a_abertura_tem_prova_positiva():
    """Marcar documento numa caixa fechada nao marca nada."""
    from justica_mcp.dcp import abrir_caixa_de_selecao

    tela = _VisualizadorComIndice([3])
    # Um botao que aceita o clique e nao abre coisa nenhuma.
    tela.caixa.click = lambda: None

    assert abrir_caixa_de_selecao(tela, _Guarda()) is False


def test_os_lotes_funcionam_com_a_caixa_JA_aberta(tmp_path):
    """O caminho exato de 08/10/2026: o reconhecimento abriu, os lotes vieram
    depois."""
    from justica_mcp.dcp import abrir_caixa_de_selecao, baixar_em_lotes

    tela = _VisualizadorComIndice([1, 400, 900])
    guarda = _Guarda()
    abrir_caixa_de_selecao(tela, guarda)  # como faz o reconhecimento

    arquivos = baixar_em_lotes(tela, guarda, tmp_path, "0000004", 300,
                               segundos=2)
    assert len(arquivos) == 3


# ==========================================================================
# Prazo de TELA e prazo de ARQUIVO sao grandezas diferentes
#
# 08/10/2026, a corrida mais longe de todas. As 164 marcacoes deram certo,
# nos quatro lotes: 45 de 45, 32 de 32, 53 de 53, 34 de 34. Os quatro
# downloads morreram em 45 segundos.
#
# O 45 vem de `--segundos`, que e prazo de tela, e estava passando por cima
# de `TETO_DO_DOWNLOAD`, que existe exatamente para isto. O portal nao tem o
# PDF pronto: ele o GERA quando se pede. A tela que nao monta em 45s esta
# quebrada; o PDF de 300 paginas que nao chega em 45s esta so sendo gerado.
# ==========================================================================

def test_o_prazo_do_arquivo_nunca_e_menor_que_o_teto():
    from justica_mcp.dcp import TETO_DO_DOWNLOAD, espera_do_arquivo

    assert TETO_DO_DOWNLOAD >= 300
    # O prazo de tela nao encurta o de arquivo.
    assert espera_do_arquivo(45) == TETO_DO_DOWNLOAD
    assert espera_do_arquivo(0) == TETO_DO_DOWNLOAD
    # Mas um prazo MAIOR, pedido de proposito, vale.
    assert espera_do_arquivo(900) == 900


def test_prazo_ilegivel_nao_vira_espera_zero():
    """Espera zero faria todo download falhar na hora, sem explicacao."""
    from justica_mcp.dcp import TETO_DO_DOWNLOAD, espera_do_arquivo

    assert espera_do_arquivo(None) == TETO_DO_DOWNLOAD
    assert espera_do_arquivo("muito") == TETO_DO_DOWNLOAD


def test_o_download_usa_o_prazo_de_arquivo_e_nao_o_de_tela():
    """Guarda de fonte contra a regressao exata de 08/10/2026."""
    import inspect

    from justica_mcp import dcp

    for funcao in (dcp.baixar_marcados, dcp.baixar_integra):
        fonte = _fonte_com_delegacao(funcao)
        assert "espera_do_arquivo(segundos)" in fonte
        assert "timeout=segundos * 1000" not in fonte


def test_a_espera_longa_e_anunciada_antes_de_comecar():
    """Sem isso, cinco minutos de silencio parecem travamento."""
    import inspect

    from justica_mcp import dcp

    fonte = _fonte_com_delegacao(dcp.baixar_marcados)
    assert "Esperando ate" in fonte
    assert "gera o PDF" in fonte


# ==========================================================================
# UM lote so
#
# Pedido do advogado em 08/10/2026: "queria que o teste fosse so de um grupo
# mesmo". E uma falha que estava a vista: a propria recusa dizia "repita o
# comando para os que faltam", e o programa nao tinha como repetir um lote.
#
# A divisao nao muda: o lote 2 de quatro tem as mesmas paginas, baixado
# sozinho ou no meio dos outros. Se mudasse, repetir um lote que falhou
# traria outro pedaco do processo, e os arquivos em disco deixariam de se
# encaixar.
# ==========================================================================

def test_um_lote_so_traz_as_MESMAS_paginas_que_traria_no_conjunto(tmp_path):
    from justica_mcp.dcp import baixar_em_lotes

    paginas = [1, 50, 100, 400, 450, 900]

    todos = _VisualizadorComIndice(paginas)
    baixar_em_lotes(todos, _Guarda(), tmp_path, "0000004", 300, segundos=2)

    sozinho = _VisualizadorComIndice(paginas)
    baixar_em_lotes(sozinho, _Guarda(), tmp_path, "0000004", 300, segundos=2,
                    apenas=2)

    assert todos.marcados_por_download[1] == sozinho.marcados_por_download[0]
    assert sozinho.downloads == 1


def test_o_primeiro_lote_e_o_de_numero_1():
    """Contado a partir de 1, como o relato o mostra ("Lote 1/4")."""
    from justica_mcp.dcp import baixar_em_lotes
    import tempfile

    tela = _VisualizadorComIndice([1, 50, 400])
    with tempfile.TemporaryDirectory() as pasta:
        baixar_em_lotes(tela, _Guarda(), pasta, "0000004", 300, segundos=2,
                        apenas=1)
    assert tela.marcados_por_download == [[1, 50]]


def test_lote_que_nao_existe_para_e_diz_quantos_ha(tmp_path):
    from justica_mcp.dcp import DownloadIndisponivel, baixar_em_lotes

    tela = _VisualizadorComIndice([1, 400])
    with pytest.raises(DownloadIndisponivel, match="tem 2 lote"):
        baixar_em_lotes(tela, _Guarda(), tmp_path, "0000004", 300, segundos=2,
                        apenas=9)
    assert tela.downloads == 0


# ---------------- a espera pelo arquivo, de olhos abertos ----------------
#
# Em 09/10/2026 o lote 1 foi marcado certo, 45 de 45, a espera de 300s comecou,
# o terminal ficou mudo e no fim a janela nao estava mais aberta. Nenhum
# arquivo chegou ao disco em nenhuma tentativa, nunca. Estes testes guardam as
# tres mudancas que isso obrigou: gravar no aviso, dizer o que aconteceu e
# falar durante a espera.


class _JanelaQueMorreAoEntregar(_Visualizador):
    """O navegador anuncia o download e a janela se fecha em seguida."""

    def depois_do_clique(self, texto=""):
        super().depois_do_clique(texto)
        if texto == ESCOLHA_MARCADOS:
            self.fechada = True


def test_o_arquivo_fica_no_disco_mesmo_com_a_janela_morrendo_depois():
    """Gravar dentro do aviso, e nao depois da espera, e o que salva a copia.

    Com `expect_download` o arquivo so era gravado quando a espera terminava:
    janela que morre no meio da geracao nao deixava nada no disco, nem quando o
    portal ja tinha entregue.
    """
    import tempfile

    from justica_mcp.dcp import baixar_marcados

    tela = _JanelaQueMorreAoEntregar()
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = baixar_marcados(tela, _Guarda(), pasta, "lote-1")
    assert tela.baixado.gravado_em == arquivo


def test_janela_fechada_na_espera_diz_isso_e_nao_prazo_vencido():
    """Prazo vencido e janela fechada sao coisas diferentes, e so o operador
    sabe qual das duas aconteceu com ele. O recado precisa dizer qual foi."""
    import tempfile

    from justica_mcp.dcp import baixar_marcados

    tela = _Visualizador(entrega_arquivo=False)
    tela.fechada = True
    with tempfile.TemporaryDirectory() as pasta:
        with pytest.raises(DownloadIndisponivel) as erro:
            baixar_marcados(tela, _Guarda(), pasta, "lote-1")
    recado = str(erro.value)
    assert "se fechou" in recado
    assert "Nenhum arquivo chegou" not in recado


def test_prazo_vencido_com_a_janela_viva_diz_prazo_vencido():
    import tempfile

    from justica_mcp.dcp import baixar_marcados

    tela = _Visualizador(entrega_arquivo=False)
    with tempfile.TemporaryDirectory() as pasta:
        with pytest.raises(DownloadIndisponivel) as erro:
            baixar_marcados(tela, _Guarda(), pasta, "lote-1")
    recado = str(erro.value)
    assert "Nenhum arquivo chegou" in recado
    assert "se fechou" not in recado


def test_a_espera_tira_o_ouvinte_quando_acaba():
    """Ouvinte que fica para tras faz o lote 2 ser gravado tambem pelo ouvinte
    do lote 1, por cima do caminho errado."""
    import tempfile

    from justica_mcp.dcp import baixar_marcados

    tela = _Visualizador()
    with tempfile.TemporaryDirectory() as pasta:
        baixar_marcados(tela, _Guarda(), pasta, "lote-1")
        assert tela.ouvintes == []
        baixar_marcados(tela, _Guarda(), pasta, "lote-2")
        assert tela.ouvintes == []


def test_a_espera_fala_enquanto_espera(capsys, monkeypatch):
    """Espera muda de cinco minutos e um convite para fechar a janela."""
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "INTERVALO_DO_AVISO", 0)
    tela = _Visualizador(entrega_arquivo=False)
    dcp.esperar_a_descarga(tela, [], 300)
    saida = capsys.readouterr().out
    assert "Nao feche a janela" in saida
    assert "de 300s" in saida


def test_o_dcp_nao_espera_download_de_olhos_fechados():
    """`expect_download` nao enxerga a janela morrer nem fala durante a espera,
    e so grava o arquivo quando a espera termina. Nenhum dos tres serve aqui."""
    from pathlib import Path

    from justica_mcp import dcp

    fonte = Path(dcp.__file__).read_text(encoding="utf-8")
    # O nome pode aparecer em comentario, contando a licao. O que nao pode
    # voltar e a CHAMADA.
    assert ".expect_download(" not in fonte


def test_janela_fechada_interrompe_os_lotes_seguintes():
    """Insistir numa tela que nao existe mais troca o recado certo por uma fila
    de erros de leitura."""
    import tempfile

    from justica_mcp.dcp import baixar_em_lotes

    tela = _VisualizadorComIndice([1, 60, 120, 180], entrega=False)
    tela.fechada = True
    with tempfile.TemporaryDirectory() as pasta:
        with pytest.raises(DownloadIndisponivel) as erro:
            baixar_em_lotes(tela, _Guarda(), pasta, "x", tamanho=50)
    assert "se fechou" in str(erro.value)
    assert tela.downloads == 0


# ---------------- a espera OLHA a tela ----------------
#
# Em 09/10/2026 o clique saiu, a janela ficou viva os 300s inteiros e nenhum
# arquivo foi anunciado. O relato de depois mostrou o Visualizador normal e
# nada do que aconteceu no meio. No e-SAJ a licao ja tinha sido dada em
# 22/09/2026: o portal nao entrega no primeiro botao.


def test_novidade_na_tela_e_so_o_que_apareceu():
    from justica_mcp.dcp import novidades_na_tela

    antes = [("download_for_offline", "Baixar o processo atual em PDF")]
    agora = antes + [("Salvar o documento", "")]
    assert novidades_na_tela(antes, agora) == ["'Salvar o documento'"]


def test_tela_sem_mudanca_nao_gera_novidade():
    from justica_mcp.dcp import novidades_na_tela

    tela = [("a", ""), ("b", "rotulo")]
    assert novidades_na_tela(tela, tela) == []


def test_a_novidade_nao_despeja_o_indice_do_processo():
    """Item de arvore vem aos montes e o rotulo dele e o andamento. Vira
    contagem, sem rotulo nenhum, como no relato de tela."""
    from justica_mcp.dcp import novidades_na_tela

    antes = []
    agora = [("expand_more", f"Alternar {n} - Juntada - dia 27/04/2018")
             for n in (3, 12, 45, 60)]
    linhas = novidades_na_tela(antes, agora)
    assert linhas == ["'expand_more' x4 (itens de lista: rotulos omitidos, "
                      "sao conteudo do processo)"]
    assert "Juntada" not in " ".join(linhas)


def test_controles_da_tela_nao_derruba_a_espera_quando_a_leitura_falha():
    """Tela navegando ou fechada nao pode transformar o aviso em traceback."""
    from justica_mcp.dcp import controles_da_tela

    class _TelaQueRecusa:
        def evaluate(self, _js):
            raise RuntimeError("execution context was destroyed")

    assert controles_da_tela(_TelaQueRecusa()) == []


def test_a_espera_conta_o_que_apareceu_na_tela(capsys, monkeypatch):
    from justica_mcp import dcp

    class _TelaQueMostraOutroBotao:
        def __init__(self):
            self.voltas = 0

        def is_closed(self):
            return False

        def wait_for_timeout(self, _ms):
            self.voltas += 1

        def evaluate(self, _js):
            if self.voltas == 0:
                return [["download_for_offline", "Baixar o processo atual em PDF"]]
            return [["download_for_offline", "Baixar o processo atual em PDF"],
                    ["Salvar o documento", ""]]

    monkeypatch.setattr(dcp, "INTERVALO_DO_AVISO", 0)
    tela = _TelaQueMostraOutroBotao()
    dcp.esperar_a_descarga(tela, [], 300)
    saida = capsys.readouterr().out
    assert "[APARECEU NA TELA] 'Salvar o documento'" in saida


# ---------------- a leitura da tela do processo ----------------
#
# Ate 13/10/2026 o caminho do DCP ia da busca direto para os documentos: a
# consulta nao devolvia capa nem movimentacao, nao gravava arquivo e nao
# alimentava a comparacao de novidades, entao processo do Rio de Janeiro ficava
# fora do monitoramento.
#
# A leitura e GENERICA, e os testes dizem isso em todo lugar: a tela do
# processo do Portal de Servicos nunca foi vista por este programa, e o que
# esta sendo guardado aqui e a regra de ESTRUTURA, nao um seletor do portal.


def _navegador_de_teste():
    """O executavel do Chromium instalado, ou None quando nao ha nenhum.

    Delegado ao `conftest`. Ate 29/11/2026 esta lista vivia aqui e em
    `test_telas.py`, as duas presas a versao 1194 do navegador. O ambiente
    passou para a 1243 e os dois arquivos ficaram pulando em silencio."""
    from conftest import navegador_de_teste

    return navegador_de_teste()


TELA_DE_EXEMPLO = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Detalhes do processo</title></head><body>
<div id="detalhes-processo">
  <dl><dt>Classe:</dt><dd>Procedimento Comum Civel</dd>
      <dt>Assunto</dt><dd>Adjudicacao Compulsoria</dd></dl>
  <table id="tbDados">
    <tr><th>Comarca:</th><td>Niteroi</td></tr>
    <tr><th>Competencia</th><td>2a Vara Civel</td></tr>
  </table>
  <span>Juiz: Fulano de Tal</span>
  <div><label>Valor da causa:</label><span>R$ 100.000,00</span></div>
  <table id="tbMovimentos">
    <tr><th>Data</th><th>Movimento</th></tr>
    <tr><td>27/04/2018</td><td>Juntada de Peticao</td></tr>
    <tr><td>03/05/2018 14:22</td><td>Conclusao ao Juiz</td></tr>
    <tr><td>27/04/2018</td><td>Juntada de Peticao</td></tr>
  </table>
  <ul><li>15/06/2019 - Sentenca publicada</li><li>sem data nenhuma</li></ul>
  <span id="rodape-9">Classe: Procedimento Comum Civel</span>
</div></body></html>"""


def _ler_em_navegador(html):
    """Roda a leitura num Chromium de verdade, contra o HTML dado."""
    import tempfile

    from playwright.sync_api import sync_playwright

    from justica_mcp.dcp import extrair

    executavel = _navegador_de_teste()
    with tempfile.TemporaryDirectory() as pasta:
        from pathlib import Path as _P

        arquivo = _P(pasta) / "tela.html"
        arquivo.write_text(html, encoding="utf-8")
        with sync_playwright() as p:
            navegador = p.chromium.launch(executable_path=executavel,
                                          args=["--no-sandbox"])
            try:
                pagina = navegador.new_page()
                pagina.goto(arquivo.as_uri())
                return extrair(pagina)
            finally:
                navegador.close()


semNavegador = pytest.mark.skipif(
    _navegador_de_teste() is None,
    reason="nenhum Chromium instalado nesta maquina")


@semNavegador
def test_a_leitura_acha_a_capa_em_navegador_de_verdade():
    """Falso de pagina nao prova regra de DOM: isto roda num Chromium."""
    dados = _ler_em_navegador(TELA_DE_EXEMPLO)
    principais = dados["principais"]
    assert principais["Classe"] == "Procedimento Comum Civel"
    assert principais["Assunto"] == "Adjudicacao Compulsoria"
    assert principais["Comarca"] == "Niteroi"
    assert principais["Competencia"] == "2a Vara Civel"
    assert principais["Juiz"] == "Fulano de Tal"
    assert principais["Valor da causa"] == "R$ 100.000,00"


@semNavegador
def test_a_tabela_de_movimentos_NAO_entra_na_capa():
    """Sem esta regra a capa virava a tabela de movimentos: cada data um
    'rotulo', e a hora '14:22' ainda virava o par '03/05/2018 14' -> '22'."""
    dados = _ler_em_navegador(TELA_DE_EXEMPLO)
    for rotulo in dados["principais"]:
        assert not rotulo[:1].isdigit(), rotulo
    assert "Data" not in dados["principais"]


@semNavegador
def test_as_movimentacoes_saem_com_data_hora_e_sem_repetir():
    dados = _ler_em_navegador(TELA_DE_EXEMPLO)
    assert dados["movimentacoes"] == [
        {"data": "27/04/2018", "hora": "", "descricao": "Juntada de Peticao",
         "origem": "linha que comeca por data"},
        {"data": "03/05/2018", "hora": "14:22", "descricao": "Conclusao ao Juiz",
         "origem": "linha que comeca por data"},
        {"data": "15/06/2019", "hora": "", "descricao": "Sentenca publicada",
         "origem": "linha que comeca por data"},
    ]


@semNavegador
def test_a_estrutura_da_tela_sai_sem_conteudo_nenhum():
    """E ela que permite apertar esta leitura depois, contra a tela real. Por
    isso traz tamanho de tabela e familia de identificador, nunca celula."""
    import json

    dados = _ler_em_navegador(TELA_DE_EXEMPLO)
    estrutura = dados["estrutura"]
    movimentos = [t for t in estrutura["tabelas"] if t["id"] == "tbMovimentos"][0]
    assert movimentos["linhas"] == 4 and movimentos["colunas"] == 2
    # Cabecalho e vocabulario da TELA, nao dado de processo: e por ele que se
    # descobre em que coluna mora a data.
    assert movimentos["cabecalhos"] == ["Data", "Movimento"]
    # Tres celulas de data na coluna 0: duas iguais, que a leitura junta num
    # movimento so, e a terceira com hora. A contagem e de CELULA, nao de
    # movimento, e e assim que ela serve para achar a coluna da data.
    assert movimentos["linhas_com_data_por_coluna"] == {"0": 3}
    assert estrutura["familias"]["span#rodape-N"] == 1
    texto = json.dumps(estrutura, ensure_ascii=False)
    for conteudo in ("Niteroi", "Fulano", "Juntada", "100.000"):
        assert conteudo not in texto, conteudo


@semNavegador
def test_tela_vazia_devolve_a_mesma_forma():
    dados = _ler_em_navegador("<!doctype html><html><body></body></html>")
    assert dados["principais"] == {}
    assert dados["partes"] == []
    assert dados["movimentacoes"] == []
    assert dados["totais"] == {"principais": 0, "partes": 0, "mandados": 0,
                               "movimentacoes": 0, "documentos_listados": 0}


def test_a_leitura_se_declara_nao_conferida():
    """A tela do processo do Portal de Servicos nunca foi vista por este
    programa. Quem abrir o arquivo daqui a seis meses nao tem como saber disso
    de outro jeito."""
    from justica_mcp.dcp import AVISO_DA_LEITURA, _leitura_vazia

    leitura = _leitura_vazia()["leitura"]
    assert leitura["confirmada_em_tela_real"] is False
    assert leitura["metodo"] == "generica"
    assert leitura["aviso"] == AVISO_DA_LEITURA
    assert "nunca viu" in AVISO_DA_LEITURA


def test_tela_ilegivel_nao_derruba_a_consulta():
    """A consulta ja foi feita e a tentativa ja foi gasta. Uma leitura que
    estoura joga tudo isso fora."""
    from justica_mcp.dcp import extrair

    class _TelaQueRecusa:
        def evaluate(self, _js):
            raise RuntimeError("execution context was destroyed")

    dados = extrair(_TelaQueRecusa())
    assert dados["totais"] == {"principais": 0, "partes": 0, "mandados": 0,
                               "movimentacoes": 0, "documentos_listados": 0}
    assert "RuntimeError" in dados["leitura"]["falha"]


def test_o_resumo_do_terminal_so_tem_contagem():
    """Resultado com dado de cliente vai para arquivo, nunca para o terminal.
    O e-SAJ imprime classe e assunto; esta tela nao."""
    from justica_mcp.dcp import resumo_seguro

    dados = {
        "principais": {"Classe": "Procedimento Comum Civel",
                       "Juiz": "Fulano de Tal"},
        "movimentacoes": [{"data": "27/04/2018", "hora": "",
                           "descricao": "Juntada de Peticao"}],
        "estrutura": {"tabelas": [{"id": "x"}], "familias": {"div#a": 2}},
        "totais": {"principais": 2, "movimentacoes": 1},
        "leitura": {"falha": None},
    }
    texto = " ".join(resumo_seguro(dados))
    assert "rotulos lidos: 2" in texto
    assert "movimentacoes: 1" in texto
    for conteudo in ("Procedimento", "Fulano", "Juntada"):
        assert conteudo not in texto, conteudo


def test_o_resumo_diz_quando_nada_foi_lido():
    from justica_mcp.dcp import resumo_seguro

    vazio = {"principais": {}, "movimentacoes": [],
             "estrutura": {"tabelas": [], "familias": {}},
             "totais": {"principais": 0, "movimentacoes": 0},
             "leitura": {"falha": None}}
    assert "nada foi lido" in " ".join(resumo_seguro(vazio))


def test_o_resumo_avisa_quando_a_tela_nao_foi_confirmada():
    """Em 13/10/2026 a leitura devolveu sete rotulos e nenhuma movimentacao sem
    dizer de que tela eles vieram. O formulario de busca mora no mesmo quadro e
    tem rotulos parecidos com os de uma capa."""
    from justica_mcp.dcp import resumo_seguro

    dados = {
        "principais": {"a": "b"}, "movimentacoes": [],
        "estrutura": {"tabelas": [], "familias": {}},
        "totais": {"principais": 7, "movimentacoes": 0},
        "leitura": {"falha": None, "tela_do_processo_confirmada": False,
                    "endereco_do_quadro": "https://www3.tjrj.jus.br/#/consultaportal"},
    }
    texto = " ".join(resumo_seguro(dados))
    assert "NAO foi confirmada" in texto
    assert "consultaportal" in texto


def test_o_resumo_cala_quando_a_tela_foi_confirmada():
    from justica_mcp.dcp import resumo_seguro

    dados = {
        "principais": {}, "movimentacoes": [{"data": "01/01/2020", "hora": "",
                                             "descricao": "x"}],
        "estrutura": {"tabelas": [], "familias": {}},
        "totais": {"principais": 3, "movimentacoes": 1},
        "leitura": {"falha": None, "tela_do_processo_confirmada": True,
                    "endereco_do_quadro": "https://www3.tjrj.jus.br/#/detalhes-processo"},
    }
    assert "NAO foi confirmada" not in " ".join(resumo_seguro(dados))


def test_o_javascript_da_leitura_e_texto_cru():
    """Sem `r\"\"\"`, o Python interpreta as escapadas que sao do JavaScript:
    `\\s` e `\\d` viram aviso de escapada invalida e `\\u0000` vira um caractere
    nulo de verdade dentro do codigo enviado ao navegador."""
    import re

    from justica_mcp.dcp import JS_DA_TELA_DO_PROCESSO

    assert "\\s+" in JS_DA_TELA_DO_PROCESSO
    assert "\\d{2}" in JS_DA_TELA_DO_PROCESSO
    assert "\u0000" not in JS_DA_TELA_DO_PROCESSO
    assert re.search(r"JS_DA_TELA_DO_PROCESSO = r\"\"\"", _fonte_do_dcp())


def _fonte_do_dcp() -> str:
    from pathlib import Path

    from justica_mcp import dcp

    return Path(dcp.__file__).read_text(encoding="utf-8")


# ---------------- a data nem sempre abre a linha ----------------
#
# Em 13/10/2026 a tela do processo do Portal de Servicos foi lida, confirmada
# como a tela certa, e devolveu quatro tabelas e NENHUMA movimentacao. Coluna
# de sequencia antes da data e arranjo comum, e a regra de entao so enxergava
# linha que comecasse por data.

TELA_COM_SEQUENCIA = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Processo</title></head><body><div id="detalhes-processo">
  <span>Classe:</span><span>Procedimento Comum Civel</span>
  <table id="tbMovimentos">
    <tr><th>Seq.</th><th>Data</th><th>Movimento</th></tr>
    <tr><td>1</td><td>27/04/2018</td><td>Juntada de Peticao pela parte autora</td></tr>
    <tr><td>2</td><td>03/05/2018</td><td>Conclusao ao Juiz</td></tr>
  </table>
  <table id="tbPartes">
    <tr><th>Tipo</th><th>Nome</th></tr>
    <tr><td>Autor</td><td>Fulano de Tal</td></tr>
  </table>
</div></body></html>"""


@semNavegador
def test_a_data_em_coluna_que_nao_e_a_primeira_tambem_e_movimentacao():
    dados = _ler_em_navegador(TELA_COM_SEQUENCIA)
    assert [(m["data"], m["descricao"]) for m in dados["movimentacoes"]] == [
        ("27/04/2018", "Juntada de Peticao pela parte autora"),
        ("03/05/2018", "Conclusao ao Juiz"),
    ]


@semNavegador
def test_cada_movimentacao_diz_de_que_regra_veio():
    """Duas regras acham linhas diferentes. Quem conferir o arquivo nao pode
    ter de adivinhar qual delas achou cada uma."""
    dados = _ler_em_navegador(TELA_COM_SEQUENCIA)
    for movimento in dados["movimentacoes"]:
        assert movimento["origem"] == (
            "celula de data na tabela tbMovimentos [Seq. | Data | Movimento]")


@semNavegador
def test_a_estrutura_diz_em_que_coluna_mora_a_data():
    """E este numero que permite trocar a regra generica por uma precisa."""
    dados = _ler_em_navegador(TELA_COM_SEQUENCIA)
    tabelas = {t["id"]: t for t in dados["estrutura"]["tabelas"]}
    assert tabelas["tbMovimentos"]["cabecalhos"] == ["Seq.", "Data", "Movimento"]
    assert tabelas["tbMovimentos"]["linhas_com_data_por_coluna"] == {"1": 2}
    assert tabelas["tbPartes"]["linhas_com_data_por_coluna"] == {}


@semNavegador
def test_os_rotulos_candidatos_sao_da_tela_e_nao_do_processo():
    """Folha terminada em dois pontos e nome de campo. O valor fica de fora."""
    dados = _ler_em_navegador(TELA_COM_SEQUENCIA)
    rotulos = dados["estrutura"]["rotulos_candidatos"]
    assert rotulos == ["Classe:"]
    for conteudo in ("Fulano", "Procedimento", "Juntada"):
        assert conteudo not in " ".join(rotulos), conteudo


@semNavegador
def test_o_bloco_de_estrutura_pode_ser_mostrado_a_terceiros():
    """Ele existe para ser mostrado: e por ele que esta leitura se aperta
    contra a tela real. Em 13/10/2026 ele carregava VALOR de celula, porque a
    primeira linha de uma tabela de capa e 'Comarca:' e 'Niteroi', nao um
    cabecalho. So vale como cabecalho a linha cujas celulas sao TODAS TH."""
    import json

    dados = _ler_em_navegador(TELA_DE_EXEMPLO)
    tabelas = {t["id"]: t for t in dados["estrutura"]["tabelas"]}
    assert tabelas["tbDados"]["cabecalhos"] == []
    assert tabelas["tbMovimentos"]["cabecalhos"] == ["Data", "Movimento"]
    texto = json.dumps(dados["estrutura"], ensure_ascii=False)
    for conteudo in ("Niteroi", "Fulano", "Juntada", "100.000", "Procedimento"):
        assert conteudo not in texto, conteudo


# ---------------- a estrutura da tela real, lida em 13/10/2026 ----------------
#
# O bloco de estrutura existe para poder ser MOSTRADO: e por ele que esta
# leitura se aperta contra a tela real. Tudo que entra nele e vocabulario da
# tela, e ainda assim passa por `sem_dado_de_processo`, porque na tela real do
# Portal de Servicos o titulo de secao e "Processo n. <numero>": o proprio
# vocabulario da tela carrega o numero do processo dentro dele.

TELA_NO_FORMATO_DO_PORTAL = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"><title>Processo</title></head>
<body><div id="detalhes-processo">
  <h5 id="processo-n-0-0-0">Processo n. 0000000-00.0000.0.00.0000</h5>
  <h4 id="descri-o-detalhada">Descricao Detalhada</h4>
  <h4 id="todos-os-personagens">Todos os Personagens</h4>
  <label id="Data da juntada: ">Data da juntada:</label>
  <button aria-label="Ver historico">historico</button>
  <button>Visualizar Processo</button>
  <button aria-label="Alternar 3 - Peticao Inicial">expand_more</button>
  <button aria-label="Alternar 12 - CPF do autor">expand_more</button>
  <button aria-label="Alternar 45 - Juntada de GRERJ">expand_more</button>
  <table id="tbMandados">
    <tr><th>Numero do Mandado</th><th>Data de Envio</th><th>Status</th></tr>
    <tr><td>123</td><td>27/04/2018</td><td>Devolvido</td></tr>
  </table>
</div></body></html>"""


@semNavegador
def test_as_secoes_da_tela_saem_sem_o_numero_do_processo():
    dados = _ler_em_navegador(TELA_NO_FORMATO_DO_PORTAL)
    titulos = [s["titulo"] for s in dados["estrutura"]["secoes"]]
    assert "Descricao Detalhada" in titulos
    assert "Todos os Personagens" in titulos
    assert "Processo n. <numero de processo>" in titulos
    assert "0000000-00" not in " ".join(titulos)


@semNavegador
def test_botao_que_se_repete_aos_montes_nao_mostra_rotulo():
    """No Visualizador o rotulo do item de arvore e o proprio andamento. Aqui
    vale a mesma regra do relato de tela: grupo grande vira contagem."""
    dados = _ler_em_navegador(TELA_NO_FORMATO_DO_PORTAL)
    botoes = {b["texto"]: b for b in dados["estrutura"]["botoes"]}
    assert botoes["expand_more"]["quantas"] == 3
    assert botoes["expand_more"]["rotulos"] == []
    assert botoes["historico"]["rotulos"] == ["Ver historico"]
    import json
    texto = json.dumps(dados["estrutura"], ensure_ascii=False)
    for conteudo in ("Peticao Inicial", "CPF do autor", "GRERJ"):
        assert conteudo not in texto, conteudo


@semNavegador
def test_o_movimento_diz_de_que_tabela_veio_pelo_cabecalho():
    """Em 13/10/2026 a segunda passada achou UMA movimentacao, e ela vinha do
    Historico de Mandados. Sem o cabecalho na origem isso passaria por
    andamento do processo."""
    dados = _ler_em_navegador(TELA_NO_FORMATO_DO_PORTAL)
    origem = dados["movimentacoes"][0]["origem"]
    assert "tbMandados" in origem
    assert "Numero do Mandado" in origem


@semNavegador
def test_o_bloco_de_estrutura_so_tem_as_CHAVES_do_que_foi_lido():
    """Rotulo e vocabulario da tela; valor e dado de processo."""
    dados = _ler_em_navegador(TELA_DE_EXEMPLO)
    lidos = dados["estrutura"]["rotulos_lidos"]
    assert "Classe" in lidos and "Comarca" in lidos
    for valor in ("Procedimento Comum Civel", "Niteroi", "Fulano de Tal"):
        assert valor not in " ".join(lidos), valor


# ---------------- partes, e o botao que carrega o historico ----------------
#
# A estrutura da tela real, lida em 13/10/2026, respondeu as duas duvidas que
# estavam abertas. A tela mostra UM movimento, o ultimo, com os rotulos "Data
# da juntada:", "Descricao da Juntada:" e "Tipo do Movimento"; o resto do
# historico esta atras do botao "Todos Os Movimentos". E a tabela "Tipo /
# Personagem" estava entrando na capa, fazendo de "Autor" e "Reu" campos dela.

TELA_COMO_A_DO_PORTAL = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"><title>Processo</title></head>
<body><div id="detalhes-processo">
  <h5>Processo n: 0000000-00.0000.0.00.0000</h5>
  <h4 id="descri-o-detalhada">Descricao Detalhada</h4>
  <label id="Data da juntada: ">Data da juntada:</label><span>27/04/2018</span>
  <label id="Descricao da Juntada: ">Descricao da Juntada:</label><span>Juntada de Peticao</span>
  <button>Todos Os Movimentos</button>
  <table id="pn_id_1-table" class="p-datatable-table">
    <tr><th>Tipo</th><th>Personagem</th></tr>
    <tr><td>Autor</td><td>Fulano de Tal</td></tr>
    <tr><td>R&eacute;u</td><td>Empresa Beltrano Ltda</td></tr>
    <tr><td>Advogado</td><td>Sicrano de Tal</td></tr>
  </table>
  <div id="tblImprimirPersonGrade"><table class="ng-tns-c1">
    <tr><th>Tipo</th><th>Personagem</th></tr>
    <tr><td>Autor</td><td>Fulano de Tal</td></tr>
  </table></div>
</div></body></html>"""


@semNavegador
def test_as_partes_saem_da_tabela_tipo_personagem():
    """Primeiro trecho desta leitura que nao e generico: o cabecalho foi lido
    da tela de verdade."""
    dados = _ler_em_navegador(TELA_COMO_A_DO_PORTAL)
    assert dados["partes"] == [
        {"tipo": "Autor", "nome": "Fulano de Tal"},
        {"tipo": "Réu", "nome": "Empresa Beltrano Ltda"},
        {"tipo": "Advogado", "nome": "Sicrano de Tal"},
    ]
    assert dados["totais"]["partes"] == 3


@semNavegador
def test_a_copia_de_impressao_nao_duplica_a_parte():
    """A tela real traz `tblImprimirPersonGrade` com a mesma tabela dentro."""
    dados = _ler_em_navegador(TELA_COMO_A_DO_PORTAL)
    nomes = [p["nome"] for p in dados["partes"]]
    assert nomes.count("Fulano de Tal") == 1


@semNavegador
def test_as_partes_NAO_entram_na_capa_do_processo():
    """Em 13/10/2026 'Autor', 'Reu', 'Advogado' e 'Representante Legal'
    estavam entre os sete rotulos lidos como se fossem campos da capa."""
    dados = _ler_em_navegador(TELA_COMO_A_DO_PORTAL)
    for parte in ("Autor", "Réu", "Advogado"):
        assert parte not in dados["principais"], parte
    # "Data da juntada" tambem nao e campo da capa: e rotulo de MOVIMENTO, e
    # sai em `movimentacoes`, nao em `principais`.
    assert "Data da juntada" not in dados["principais"]
    assert dados["movimentacoes"][0]["data"] == "27/04/2018"


@semNavegador
def test_tabela_sem_cabecalho_continua_valendo_como_rotulo_e_valor():
    """A regra nova nao pode cegar a capa: tabela de capa tem TH e TD na mesma
    linha, nao uma linha inteira de TH."""
    dados = _ler_em_navegador(TELA_DE_EXEMPLO)
    assert dados["principais"]["Comarca"] == "Niteroi"
    assert dados["principais"]["Competencia"] == "2a Vara Civel"


def test_o_botao_do_historico_e_o_lido_na_tela_real():
    from justica_mcp.dcp import BOTAO_TODOS_OS_MOVIMENTOS

    assert BOTAO_TODOS_OS_MOVIMENTOS == "Todos Os Movimentos"


def test_sem_o_botao_do_historico_a_leitura_avisa():
    """Entregar o ultimo andamento como se fosse o historico faria o advogado
    concluir que nao ha andamento anterior."""
    from justica_mcp.dcp import mostrar_todos_os_movimentos

    class _QuadroSemBotao:
        url = "https://www3.tjrj.jus.br/#/consultar/detalhes-processo"

        def evaluate(self, _js):
            return {"pares": [], "partes": [], "movimentacoes": [],
                    "tabelas": [], "familias": {}, "rotulosCandidatos": [],
                    "secoes": [], "botoes": []}

        def query_selector_all(self, _seletor):
            return []

    situacao = mostrar_todos_os_movimentos(_QuadroSemBotao(), _Guarda())
    # A redacao mudou em 28/10/2026, quando se descobriu que o mesmo comando
    # tem duas caras e que a recusa precisava nomear as duas. O que o teste
    # guarda e o mesmo: sem o comando na tela, a leitura AVISA.
    assert "nem o botao" in situacao["situacao"]
    assert "nem o icone" in situacao["situacao"]
    assert "incompleto" in situacao["situacao"]


def test_a_prova_do_historico_e_a_contagem_crescer_nao_o_clique():
    """O clique nao prova nada. O que prova e a tela passar a mostrar mais."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.mostrar_todos_os_movimentos)
    assert "depois > antes" in fonte
    assert "a contagem nao mudou" in fonte


def test_o_resumo_conta_o_que_o_botao_do_historico_fez():
    from justica_mcp.dcp import resumo_seguro

    dados = {
        "principais": {}, "partes": [], "movimentacoes": [],
        "estrutura": {"tabelas": [], "familias": {}, "rotulos_candidatos": []},
        "totais": {"principais": 3, "partes": 4, "mandados": 0,
                               "movimentacoes": 141},
        "leitura": {"falha": None, "tela_do_processo_confirmada": True,
                    "todos_os_movimentos": "clicado, 1 -> 141 movimentacao(oes)"},
    }
    texto = " ".join(resumo_seguro(dados))
    assert "partes: 4" in texto
    assert "'Todos Os Movimentos': clicado, 1 -> 141" in texto


# ---------------- o movimento desta tela e um BLOCO DE ROTULOS ----------------
#
# Depois do clique em "Todos Os Movimentos", em 13/10/2026, a estrutura mostrou
# o que estava acontecendo: "Data da juntada:" e "Descricao da Juntada:"
# passaram de 1 para 4 ocorrencias, "Data:" e "Descricao:" apareceram 3 vezes
# cada, e os titulos "Descricao Detalhada" passaram de 2 para 11. O historico
# chegou. A leitura e que procurava movimento em tabela, e aqui ele nao esta em
# tabela nenhuma. Pior: os dez blocos colapsavam em UM, porque o rotulo repetido
# era descartado como se fosse o mesmo campo da capa.

TELA_COM_MOVIMENTOS_EM_BLOCOS = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"><title>Processo</title></head>
<body><div id="detalhes-processo">
  <h5>Processo n: 0000000-00.0000.0.00.0000</h5>
  <div id="modal-geral">
    <h4 id="descri-o-detalhada">Descricao Detalhada</h4>
    <label id="Data: ">Data: </label><span>27/04/2018</span>
    <label id="Descricao: ">Descricao: </label><span>Juntada de Peticao</span>
    <label id="Data da juntada: ">Data da juntada: </label><span>28/04/2018</span>
  </div>
  <div id="modal-geral">
    <h4 id="descri-o-detalhada">Descricao Detalhada</h4>
    <label id="Data: ">Data: </label><span>03/05/2018</span>
    <label id="Descricao: ">Descricao: </label><span>Conclusao ao Juiz</span>
  </div>
  <div id="modal-geral">
    <h4 id="descri-o-detalhada">Descricao Detalhada</h4>
    <label id="Data do expediente:">Data do expediente:</label><span>15/06/2019</span>
    <label id="Descricao da Juntada: ">Descricao da Juntada: </label><span>Sentenca publicada</span>
  </div>
  <table id="pn_id_1-table"><tr><th>Tipo</th><th>Personagem</th></tr>
    <tr><td>Autor</td><td>Fulano de Tal</td></tr></table>
</div></body></html>"""


@semNavegador
def test_cada_bloco_de_rotulos_e_uma_movimentacao():
    dados = _ler_em_navegador(TELA_COM_MOVIMENTOS_EM_BLOCOS)
    assert [(m["data"], m["descricao"]) for m in dados["movimentacoes"]] == [
        ("27/04/2018", "Juntada de Peticao"),
        ("03/05/2018", "Conclusao ao Juiz"),
        ("15/06/2019", "Sentenca publicada"),
    ]
    for movimento in dados["movimentacoes"]:
        assert movimento["origem"] == "bloco de rotulos da tela"


@semNavegador
def test_bloco_com_rotulos_DIFERENTES_nao_se_funde_ao_anterior():
    """A primeira versao separava os blocos so pela repeticao de rotulo, e
    perdia o movimento cujos rotulos nao repetiam os do anterior: 'Data do
    expediente' e 'Descricao da Juntada' entravam no bloco de 'Data' e
    'Descricao' como se fossem o mesmo movimento."""
    dados = _ler_em_navegador(TELA_COM_MOVIMENTOS_EM_BLOCOS)
    assert dados["totais"]["movimentacoes"] == 3
    descricoes = [m["descricao"] for m in dados["movimentacoes"]]
    assert "Sentenca publicada" in descricoes


@semNavegador
def test_os_rotulos_de_movimento_NAO_viram_campos_da_capa():
    """Enquanto viravam, o ultimo movimento ocupava o lugar do processo e os
    outros nove sumiam, porque a capa guarda o PRIMEIRO valor de cada rotulo."""
    dados = _ler_em_navegador(TELA_COM_MOVIMENTOS_EM_BLOCOS)
    for rotulo in ("Data", "Descricao", "Data da juntada", "Data do expediente",
                   "Tipo do Movimento"):
        assert rotulo not in dados["principais"], rotulo


TELA_COM_MOVIMENTOS_SEM_CONTAINER = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"><title>Processo</title></head><body><div>
  <label>Data: </label><span>27/04/2018</span>
  <label>Descricao: </label><span>Juntada de Peticao</span>
  <label>Data: </label><span>03/05/2018</span>
  <label>Descricao: </label><span>Conclusao ao Juiz</span>
</div></body></html>"""


@semNavegador
def test_tela_que_poe_tudo_num_container_so_ainda_separa_os_movimentos():
    """Agrupar pelo container nao basta sozinho: ha tela que nao tem container
    por movimento. A repeticao do rotulo separa esses."""
    dados = _ler_em_navegador(TELA_COM_MOVIMENTOS_SEM_CONTAINER)
    assert [(m["data"], m["descricao"]) for m in dados["movimentacoes"]] == [
        ("27/04/2018", "Juntada de Peticao"),
        ("03/05/2018", "Conclusao ao Juiz"),
    ]


# ---------------- o valor do rotulo vem por quatro caminhos ----------------
#
# Na corrida de 13/10/2026 os blocos nao viraram movimentacao nenhuma. A
# leitura procurava o valor em dois lugares: o elemento irmao seguinte e o
# texto do pai COMECANDO pelo rotulo. Na tela real nenhum dos dois serve: o
# valor pode ser texto solto, e o texto do pai comeca pelo titulo "Descricao
# Detalhada", nao pelo rotulo.

TELA_COM_VALOR_EM_TEXTO_SOLTO = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"><title>P</title></head><body><div id="detalhes-processo">
  <div id="modal-geral">
    <h4 id="descri-o-detalhada">Descricao Detalhada</h4>
    <div><label>Data: </label>27/04/2018</div>
    <div><label>Descricao: </label>Juntada de Peticao</div>
  </div>
  <div id="modal-geral">
    <h4 id="descri-o-detalhada">Descricao Detalhada</h4>
    <div><label>Data: </label>03/05/2018</div>
    <div><label>Descricao: </label>Conclusao ao Juiz</div>
  </div>
</div></body></html>"""

TELA_COM_TUDO_NO_MESMO_NIVEL = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"><title>P</title></head><body><div id="detalhes-processo">
  <div id="modal-geral">
    <h4 id="descri-o-detalhada">Descricao Detalhada</h4>
    <label>Data: </label>27/04/2018
    <label>Descricao: </label>Juntada de Peticao
    <label>Data da juntada: </label>28/04/2018
  </div>
  <div id="modal-geral">
    <h4 id="descri-o-detalhada">Descricao Detalhada</h4>
    <label>Data: </label>03/05/2018
    <label>Descricao: </label>Conclusao ao Juiz
  </div>
</div></body></html>"""


@semNavegador
def test_valor_em_texto_solto_depois_do_rotulo_e_lido():
    """`nextElementSibling` pula texto solto, e era so nele que a leitura
    procurava."""
    dados = _ler_em_navegador(TELA_COM_VALOR_EM_TEXTO_SOLTO)
    assert [(m["data"], m["descricao"]) for m in dados["movimentacoes"]] == [
        ("27/04/2018", "Juntada de Peticao"),
        ("03/05/2018", "Conclusao ao Juiz"),
    ]


@semNavegador
def test_rotulo_e_valor_no_mesmo_nivel_nao_se_contaminam():
    """Com tudo no mesmo nivel, o texto depois de um rotulo contem o proximo
    rotulo e o valor dele. O valor precisa parar antes disso."""
    dados = _ler_em_navegador(TELA_COM_TUDO_NO_MESMO_NIVEL)
    descricoes = [m["descricao"] for m in dados["movimentacoes"]]
    assert descricoes == ["Juntada de Peticao", "Conclusao ao Juiz"]
    for descricao in descricoes:
        assert ":" not in descricao, descricao


@semNavegador
def test_data_e_descricao_do_mesmo_movimento_caem_no_mesmo_bloco():
    """Exigir so a descricao no ancestral nao servia: numa tela que poe cada
    rotulo na sua propria caixa, a caixa da descricao ja basta por si e a da
    data nao, entao os dois caiam em blocos diferentes e nenhum virava
    movimentacao."""
    dados = _ler_em_navegador(TELA_COM_VALOR_EM_TEXTO_SOLTO)
    diagnostico = dados["estrutura"]["diagnostico_dos_blocos"]
    assert diagnostico["blocos_formados"] == 2
    for chaves in diagnostico["chaves_por_bloco"]:
        assert "data" in chaves and "descricao" in chaves


@semNavegador
def test_o_diagnostico_diz_onde_a_leitura_dos_blocos_parou():
    """Nao achar rotulo, nao formar bloco e formar bloco com valor vazio sao
    tres defeitos diferentes, com tres consertos diferentes."""
    dados = _ler_em_navegador(TELA_COM_MOVIMENTOS_EM_BLOCOS)
    diagnostico = dados["estrutura"]["diagnostico_dos_blocos"]
    assert diagnostico["rotulos_de_movimento_na_tela"] == 7
    assert diagnostico["blocos_formados"] == 3
    assert diagnostico["chaves_sem_valor_por_bloco"] == [[], [], []]


@semNavegador
def test_o_diagnostico_nao_carrega_valor_nenhum():
    """Ele existe para ser mostrado, como o resto do bloco de estrutura."""
    import json

    dados = _ler_em_navegador(TELA_COM_MOVIMENTOS_EM_BLOCOS)
    texto = json.dumps(dados["estrutura"]["diagnostico_dos_blocos"],
                       ensure_ascii=False)
    for conteudo in ("Juntada", "Conclusao", "27/04", "Fulano"):
        assert conteudo not in texto, conteudo


# ---------------- a espera para quando a tela PARA de montar ----------------
#
# Em 13/10/2026 esta espera devolveu "clicado, 2 -> 3" e saiu. A tela ainda
# estava montando: o portal escreve os movimentos um apos o outro, e sair na
# primeira mudanca entrega tres de um historico que tem muito mais. Parar cedo
# demais aqui e o mesmo erro de entregar o pedaco como se fosse o todo, so que
# disfarcado de sucesso.


class _QuadroQueMontaAosPoucos:
    """A tela cresce a cada leitura e depois estabiliza, como o portal."""

    url = "https://www3.tjrj.jus.br/#/consultar/detalhes-processo"

    def __init__(self, contagens, sem_parar=False):
        self.contagens = list(contagens)
        self.sem_parar = sem_parar
        self.lidas = 0
        self.clicado = False

    def _quantas(self):
        if self.lidas < len(self.contagens):
            return self.contagens[self.lidas]
        # Depois da lista, ou estabiliza no ultimo, ou segue crescendo para
        # sempre, que e como se testa o prazo vencendo com a tela montando.
        ultimo = self.contagens[-1]
        return (ultimo + self.lidas - len(self.contagens) + 1
                if self.sem_parar else ultimo)

    def evaluate(self, _js):
        quantas = self._quantas()
        self.lidas += 1
        return {
            "pares": [], "partes": [], "tabelas": [], "familias": {},
            "rotulosCandidatos": [], "secoes": [], "botoes": [],
            "diagnostico": {},
            "movimentacoes": [[f"0{n}/01/2020", "", f"movimento {n}", "bloco"]
                              for n in range(1, quantas + 1)],
        }

    # `texto=` pergunta pelos clicaveis e compara o texto de cada um.
    def query_selector_all(self, seletor):
        from justica_mcp.dcp import BOTAO_TODOS_OS_MOVIMENTOS
        from justica_mcp.portal import ALVOS_CLICAVEIS

        if seletor == ALVOS_CLICAVEIS:
            return [_BotaoDeTela(BOTAO_TODOS_OS_MOVIMENTOS)]
        return []

    def evaluate_do_clique(self, _c):
        return self.viewport_size

    viewport_size = {"width": 1280, "height": 800}

    def wait_for_timeout(self, _ms):
        pass


def test_a_espera_vai_ate_a_contagem_parar_de_crescer():
    from justica_mcp.dcp import mostrar_todos_os_movimentos

    # 2 antes do clique, depois 3, 5, 9, 9, 9: a leitura tem de chegar a 9.
    quadro = _QuadroQueMontaAosPoucos([2, 3, 5, 9, 9, 9, 9, 9])
    situacao = mostrar_todos_os_movimentos(quadro, _Guarda())
    assert situacao["antes"] == 2
    assert situacao["depois"] == 9
    assert "2 -> 9" in situacao["situacao"]
    assert "parou de crescer" in situacao["situacao"]


def test_a_espera_avisa_quando_o_prazo_acaba_com_a_tela_crescendo():
    """Prazo vencido com a tela ainda montando nao e o mesmo que tela pronta,
    e o advogado precisa saber qual dos dois foi."""
    from justica_mcp.dcp import mostrar_todos_os_movimentos

    quadro = _QuadroQueMontaAosPoucos([2, 3], sem_parar=True)
    situacao = mostrar_todos_os_movimentos(quadro, _Guarda(), segundos=2)
    assert "ainda crescendo" in situacao["situacao"]


def test_sair_na_primeira_mudanca_seria_entregar_o_pedaco():
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.mostrar_todos_os_movimentos)
    assert "estaveis >= LEITURAS_ESTAVEIS" in fonte
    assert "agora > depois" in fonte


# ---------------- a conta do que foi descartado, e a forma da caixa --------
#
# Em 13/10/2026 o diagnostico disse: 18 rotulos de movimento na tela, 11 blocos
# formados, nenhum sem valor, e tres movimentacoes na saida. Oito sumiram em
# silencio. Faltavam duas coisas: a conta do descarte, por motivo, e a forma da
# caixa que o clique faz aparecer, onde a lista de verdade deve estar.

TELA_COM_BLOCOS_INCOMPLETOS = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"><title>P</title></head><body><div id="detalhes-processo">
  <div id="modal-geral">
    <label>Data: </label>27/04/2018
    <label>Descricao: </label>Juntada de Peticao
  </div>
  <div id="modal-geral">
    <label>Data: </label>27/04/2018
    <label>Descricao: </label>Juntada de Peticao
  </div>
  <div id="modal-geral">
    <label>Data do expediente:</label>15/06/2019
  </div>
</div></body></html>"""


@semNavegador
def test_o_diagnostico_conta_o_que_foi_descartado_e_por_que():
    """Bloco sem descricao e bloco repetido somem pelos mesmos motivos e com
    consertos diferentes. A conta e o que separa os dois."""
    dados = _ler_em_navegador(TELA_COM_BLOCOS_INCOMPLETOS)
    diagnostico = dados["estrutura"]["diagnostico_dos_blocos"]
    assert dados["totais"]["movimentacoes"] == 1
    assert diagnostico["descartadas_por_repetir"] == 1
    assert diagnostico["descartadas_sem_descricao"] >= 1


TELA_COM_CAIXA_DE_MOVIMENTACAO = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"><title>P</title></head><body>
<div id="movimentacaoProcessoC" class="container ng-star-inserted">
  <input id="buscarMovimentacao1">
  <div class="linha item"><span class="d">27/04/2018</span><span class="t">Juntada de Peticao</span></div>
  <div class="linha item"><span class="d">03/05/2018</span><span class="t">Conclusao ao Juiz</span></div>
  <div class="linha item"><span class="d">15/06/2019</span><span class="t">Sentenca publicada</span></div>
  <div class="rodape"><button>1</button><button>2</button></div>
</div></body></html>"""


@semNavegador
def test_a_forma_da_caixa_de_movimentacao_aparece_no_relato():
    """A lista pode nao ser tabela, nem linha que comeca por data, nem bloco de
    rotulo. Sem saber a forma dela nao da para escrever a leitura certa."""
    dados = _ler_em_navegador(TELA_COM_CAIXA_DE_MOVIMENTACAO)
    caixas = {c["id"]: c for c in dados["estrutura"]["caixas_de_movimentacao"]}
    caixa = caixas["movimentacaoProcessoC"]
    assert caixa["assinatura"] == "div.container.ng-star-inserted"
    assert caixa["por_nivel"][0]["div.linha.item"] == 3
    assert caixa["folhas_que_comecam_por_data"] == 3


@semNavegador
def test_a_forma_da_caixa_nao_carrega_texto_nenhum():
    """Como o resto do bloco de estrutura, ela existe para ser mostrada."""
    import json

    dados = _ler_em_navegador(TELA_COM_CAIXA_DE_MOVIMENTACAO)
    texto = json.dumps(dados["estrutura"]["caixas_de_movimentacao"],
                       ensure_ascii=False)
    for conteudo in ("Juntada", "Conclusao", "Sentenca", "27/04", "2018"):
        assert conteudo not in texto, conteudo


@semNavegador
def test_o_identificador_numerado_da_caixa_sai_agrupado():
    dados = _ler_em_navegador(TELA_COM_CAIXA_DE_MOVIMENTACAO)
    ids = [c["id"] for c in dados["estrutura"]["caixas_de_movimentacao"]]
    assert "buscarMovimentacaoN" in ids


# ---------------- o movimento e um `app-movimento`, e a lista e paginada ----
#
# O esqueleto da tela real, lido em 13/10/2026 dentro de
# `div#movimentacaoProcessoC`:
#
#   div.row.mt-4                     x10
#     div.col-12.ng-tns-...          x10
#       app-movimento.ng-tns-...     x10
#   p-paginator.p-element            x1
#   folhas que comecam por data      10
#
# Dez componentes, dez folhas com data e um paginador. Os botoes "1", "2" e "3"
# que apareciam no relato eram a paginacao, e agora isso e leitura de tela.

TELA_COM_COMPONENTES = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"><title>P</title></head>
<body><div id="movimentacaoProcessoC" class="row box-conteudo">
  <div class="row mt-4"><div class="col-12"><app-movimento>
    <span class="data">27/04/2018</span>
    <span class="desc">Juntada de Peticao pela parte autora</span>
    <label>Tipo do Movimento:</label><span>Juntada</span>
  </app-movimento></div></div>
  <div class="row mt-4"><div class="col-12"><app-movimento>
    <span class="data">03/05/2018 14:22</span>
    <span class="desc">Conclusao ao Juiz</span>
  </app-movimento></div></div>
  <div class="row mt-4"><div class="col-12"><app-movimento>
    <span class="data">03/05/2018</span>
    <span class="desc">Conclusao ao Juiz</span>
  </app-movimento></div></div>
  <div class="margin-paginator"><p-paginator><div class="p-paginator p-component">
    <button class="p-paginator-page">1</button>
    <button class="p-paginator-page">2</button>
  </div></p-paginator></div>
</div></body></html>"""


@semNavegador
def test_cada_app_movimento_e_uma_movimentacao():
    dados = _ler_em_navegador(TELA_COM_COMPONENTES)
    assert dados["estrutura"]["componentes_de_movimento"] == 3
    assert [(m["data"], m["hora"]) for m in dados["movimentacoes"]] == [
        ("27/04/2018", ""), ("03/05/2018", "14:22"), ("03/05/2018", ""),
    ]
    for movimento in dados["movimentacoes"]:
        assert movimento["origem"] == "app-movimento"


@semNavegador
def test_dois_andamentos_iguais_no_mesmo_dia_sobrevivem():
    """A deduplicacao das passadas genericas apagaria o segundo, e dois
    andamentos do mesmo dia com a mesma descricao existem."""
    dados = _ler_em_navegador(TELA_COM_COMPONENTES)
    iguais = [m for m in dados["movimentacoes"]
              if m["descricao"] == "Conclusao ao Juiz"]
    assert len(iguais) == 2


@semNavegador
def test_o_rotulo_dentro_do_componente_nao_vira_descricao():
    dados = _ler_em_navegador(TELA_COM_COMPONENTES)
    for movimento in dados["movimentacoes"]:
        assert not movimento["descricao"].endswith(":")


class _QuadroPaginado:
    """Tres paginas de movimentos, com o paginador da tela real."""

    url = "https://www3.tjrj.jus.br/#/consultar/detalhes-processo"

    def __init__(self, paginas, trava_na=None):
        self.paginas = paginas
        self.atual = 0
        self.trava_na = trava_na
        self.clicadas = []

    def evaluate(self, _js):
        return {
            "pares": [], "partes": [], "tabelas": [], "familias": {},
            "rotulosCandidatos": [], "secoes": [], "botoes": [],
            "diagnostico": {}, "caixasDeMovimentacao": [], "movimentacoes": [],
            "movimentosDoComponente": [
                [data, "", descricao, "app-movimento"]
                for data, descricao in self.paginas[self.atual]
            ],
        }

    def query_selector_all(self, seletor):
        from justica_mcp.dcp import SELETOR_DA_PAGINA

        if seletor != SELETOR_DA_PAGINA:
            return []
        return [_BotaoDePagina(self, n) for n in range(1, len(self.paginas) + 1)]

    def wait_for_timeout(self, _ms):
        pass


class _BotaoDePagina:
    def __init__(self, quadro, numero):
        self.quadro, self.numero = quadro, numero

    def inner_text(self):
        return str(self.numero)

    def get_attribute(self, _n):
        return None

    def is_visible(self):
        return True

    def is_enabled(self):
        return True

    def bounding_box(self):
        return {"x": 10, "y": 10, "width": 30, "height": 30}

    def scroll_into_view_if_needed(self):
        pass

    def click(self):
        self.quadro.clicadas.append(self.numero)
        if self.quadro.trava_na == self.numero:
            return
        self.quadro.atual = self.numero - 1


def test_a_paginacao_junta_todas_as_paginas_na_ordem():
    from justica_mcp.dcp import percorrer_as_paginas_de_movimentos

    quadro = _QuadroPaginado([
        [("01/01/2020", "um"), ("02/01/2020", "dois")],
        [("03/01/2020", "tres"), ("04/01/2020", "quatro")],
        [("05/01/2020", "cinco")],
    ])
    resultado = percorrer_as_paginas_de_movimentos(quadro, _Guarda())
    assert resultado["paginas"] == 3
    assert [m["descricao"] for m in resultado["movimentacoes"]] == [
        "um", "dois", "tres", "quatro", "cinco"]
    # O 1 no fim e a volta: quem pagina devolve a tela como a encontrou.
    assert quadro.clicadas == [2, 3, 1]


def test_pagina_que_nao_chega_encerra_a_volta_e_avisa():
    """Clicar a toa gasta tempo e esconde que o historico pode estar
    incompleto."""
    from justica_mcp.dcp import percorrer_as_paginas_de_movimentos

    quadro = _QuadroPaginado([
        [("01/01/2020", "um")],
        [("02/01/2020", "dois")],
        [("03/01/2020", "tres")],
    ], trava_na=3)
    resultado = percorrer_as_paginas_de_movimentos(quadro, _Guarda(), segundos=4)
    assert "pode estar incompleto" in resultado["situacao"]
    assert [m["descricao"] for m in resultado["movimentacoes"]] == ["um", "dois"]


def test_andamento_repetido_em_OUTRA_pagina_nao_e_descartado():
    """Em 13/10/2026 o programa leu 207 componentes e gravou 201: ele usava a
    mesma chave para dizer 'a pagina virou' e para descartar repetido, e seis
    andamentos sumiram em silencio."""
    from justica_mcp.dcp import percorrer_as_paginas_de_movimentos

    quadro = _QuadroPaginado([
        [("01/01/2020", "Juntada"), ("01/01/2020", "Juntada")],
        [("02/01/2020", "Conclusao"), ("01/01/2020", "Juntada")],
    ])
    resultado = percorrer_as_paginas_de_movimentos(quadro, _Guarda())
    assert len(resultado["movimentacoes"]) == 4
    repetidos = [m for m in resultado["movimentacoes"]
                 if m["descricao"] == "Juntada"]
    assert len(repetidos) == 3


def test_a_assinatura_da_pagina_serve_so_para_saber_se_ela_trocou():
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.percorrer_as_paginas_de_movimentos)
    assert "acumulado.extend(nova)" in fonte
    doc = inspect.getdoc(dcp._assinatura_da_pagina)
    assert "Nao serve para descartar movimento" in doc


def test_tela_sem_paginador_nao_e_tratada_como_erro():
    from justica_mcp.dcp import percorrer_as_paginas_de_movimentos

    class _SemPaginador(_QuadroPaginado):
        def query_selector_all(self, _seletor):
            return []

    resultado = percorrer_as_paginas_de_movimentos(
        _SemPaginador([[("01/01/2020", "um")]]), _Guarda())
    assert resultado["paginas"] == 1
    assert "nao tem paginacao" in resultado["situacao"]
    assert len(resultado["movimentacoes"]) == 1


# ---------------- quem pagina devolve a tela como a encontrou ----------------
#
# Em 13/10/2026 a paginacao deixou a tela na pagina 21 e a etapa seguinte, que
# abre o Visualizador, nao achou mais o botao dela: o relato mostrou so os
# botoes '19', '20' e '21'. Consertar a leitura e quebrar o download e trocar
# um defeito por outro.


def test_a_paginacao_volta_para_a_primeira_pagina():
    from justica_mcp.dcp import percorrer_as_paginas_de_movimentos

    quadro = _QuadroPaginado([
        [("01/01/2020", "um")],
        [("02/01/2020", "dois")],
        [("03/01/2020", "tres")],
    ])
    resultado = percorrer_as_paginas_de_movimentos(quadro, _Guarda())
    assert quadro.clicadas == [2, 3, 1]
    assert quadro.atual == 0
    assert "voltou para a pagina 1" in resultado["situacao"]


def test_a_volta_acontece_mesmo_quando_a_paginacao_falha():
    """A tela nao pode ficar na pagina errada so porque o percurso parou."""
    from justica_mcp.dcp import percorrer_as_paginas_de_movimentos

    quadro = _QuadroPaginado([
        [("01/01/2020", "um")],
        [("02/01/2020", "dois")],
        [("03/01/2020", "tres")],
    ], trava_na=3)
    resultado = percorrer_as_paginas_de_movimentos(quadro, _Guarda(), segundos=4)
    assert quadro.clicadas[-1] == 1
    assert "voltou para a pagina 1" in resultado["situacao"]


# ---------------- esperar o INDICE montar ----------------
#
# Em 13/10/2026 a leitura do indice rodou com o Visualizador recem-aberto e
# devolveu lista vazia: o relato mostrou 12 botoes, contra os 543 das corridas
# em que o indice existia. O comando parou dizendo "o indice nao foi lido", que
# e verdade e nao ajuda, porque o indice ia aparecer um segundo depois. Custou
# uma tentativa de autenticacao inteira.


class _IndiceQueMontaAosPoucos:
    """O Visualizador recem-aberto: o indice chega depois."""

    viewport_size = {"width": 1280, "height": 800}
    url = "https://www3.tjrj.jus.br/visproc/#/xyz"

    def __init__(self, contagens):
        self.contagens = list(contagens)
        self.lidas = 0

    def query_selector_all(self, seletor):
        if seletor != "[aria-label]":
            return []
        indice = min(self.lidas, len(self.contagens) - 1)
        quantos = self.contagens[indice]
        self.lidas += 1
        return [_ItemComMarca(n) for n in range(1, quantos + 1)]

    def wait_for_timeout(self, _ms):
        pass


def test_a_leitura_do_indice_espera_ele_montar():
    from justica_mcp.dcp import esperar_o_indice

    # Zero nas primeiras leituras, como no Visualizador recem-aberto.
    tela = _IndiceQueMontaAosPoucos([0, 0, 4, 9, 9, 9, 9, 9])
    assert len(esperar_o_indice(tela, segundos=30)) == 9


def test_indice_que_nunca_chega_devolve_vazio_sem_travar():
    from justica_mcp.dcp import esperar_o_indice

    tela = _IndiceQueMontaAosPoucos([0])
    assert esperar_o_indice(tela, segundos=2) == []


def test_o_indice_e_relido_depois_de_estabilizar():
    """Os elementos guardados nas voltas anteriores podem ter sido trocados
    pela propria montagem da tela."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.esperar_o_indice)
    assert fonte.rstrip().endswith("return indice_com_paginas(pagina)")


def test_os_dois_caminhos_de_download_esperam_o_indice():
    """Uma peca e os lotes leem o mesmo indice, e os dois rodam logo depois de
    o Visualizador abrir."""
    import inspect

    from justica_mcp import dcp

    for funcao in (dcp.baixar_uma_peca, dcp.baixar_em_lotes):
        fonte = inspect.getsource(funcao)
        assert "esperar_o_indice(pagina, segundos_do_indice)" in fonte, (
            funcao.__name__)
        assert "indice = indice_com_paginas(pagina)" not in fonte


# ---------------- a falha do indice traz o reconhecimento ----------------
#
# Em 13/10/2026 o indice nao chegou em 45s e o relato mostrou 12 botoes, contra
# os 543 das corridas em que ele existia. Isso ja nao parece demora: parece
# arvore que nao esta no documento. Descobrir onde ela esta custava outra
# tentativa de autenticacao, que e o recurso mais caro deste programa.

TELA_DO_VISUALIZADOR = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"><title>Visualizador</title></head><body>
<div class="barra ferramentas">
  <button aria-label="Ocultar Menu">menu_open</button>
  <button aria-label="Ocultar caixa de selecao">unpublished</button>
  <button aria-label="Baixar o processo atual em PDF">download_for_offline</button>
</div>
<div class="arvore indices">
  <div class="item ng-star-inserted"><button aria-label="Alternar 3 - Peticao">expand_more</button>
    <input type="checkbox"></div>
  <div class="item ng-star-inserted"><button aria-label="Alternar 12 - CPF">expand_more</button>
    <input type="checkbox"></div>
</div></body></html>"""


def _forma_em_navegador(html):
    import tempfile
    from pathlib import Path as _P

    from playwright.sync_api import sync_playwright

    from justica_mcp.dcp import relatar_a_forma_do_visualizador

    with tempfile.TemporaryDirectory() as pasta:
        arquivo = _P(pasta) / "tela.html"
        arquivo.write_text(html, encoding="utf-8")
        with sync_playwright() as p:
            navegador = p.chromium.launch(
                executable_path=_navegador_de_teste(), args=["--no-sandbox"])
            try:
                pagina = navegador.new_page()
                pagina.goto(arquivo.as_uri())
                return relatar_a_forma_do_visualizador(pagina)
            finally:
                navegador.close()


@semNavegador
def test_a_forma_do_visualizador_mostra_onde_a_arvore_esta():
    linhas = _forma_em_navegador(TELA_DO_VISUALIZADOR)
    texto = " | ".join(linhas)
    assert "2 caixa(s) de marcacao" in texto
    assert "Alternar x2" in texto
    assert "div.arvore.indices x1" in texto


@semNavegador
def test_a_forma_nao_carrega_conteudo_do_processo():
    """So a PRIMEIRA palavra de cada rotulo, que e verbo de tela. O resto do
    rotulo do item de indice e o proprio andamento."""
    linhas = _forma_em_navegador(TELA_DO_VISUALIZADOR)
    texto = " | ".join(linhas)
    for conteudo in ("Peticao", "CPF", " 3 ", " 12 "):
        assert conteudo not in texto, conteudo


@semNavegador
def test_tela_sem_arvore_nenhuma_tambem_se_descreve():
    linhas = _forma_em_navegador(
        """<!doctype html><html><body><div class="barra">
        <button aria-label="Ocultar Menu">menu_open</button>
        </div></body></html>""")
    texto = " | ".join(linhas)
    assert "0 caixa(s) de marcacao" in texto
    assert "Alternar" not in texto


def test_a_forma_ilegivel_nao_derruba_a_recusa():
    """A recusa ja esta acontecendo; um erro aqui a transformaria em traceback."""
    from justica_mcp.dcp import relatar_a_forma_do_visualizador

    class _TelaQueRecusa:
        def evaluate(self, _js):
            raise RuntimeError("execution context was destroyed")

    linhas = relatar_a_forma_do_visualizador(_TelaQueRecusa())
    assert "nao pode ser lida" in linhas[0]


def test_a_recusa_do_indice_carrega_a_forma_da_tela():
    import inspect

    from justica_mcp import dcp

    for funcao in (dcp.baixar_uma_peca, dcp.baixar_em_lotes):
        fonte = inspect.getsource(funcao)
        assert "relatar_a_forma_do_visualizador(pagina)" in fonte, funcao.__name__


# ---------------- a janela do Visualizador vai para a FRENTE ----------------
#
# Esta escrito em `trazer_para_a_frente`, a partir do que o advogado observou
# em 06/10/2026: o Chromium nao desenha nem calcula posicao de aba que esta
# atras. O Visualizador abre em janela propria e monta o indice por script, e
# ate 14/10/2026 ninguem a trazia para a frente. O indice de 164 documentos nao
# aparecia em 45s de espera, com a tela mostrando 12 botoes.


class _JanelaNova:
    def __init__(self, falha_ao_focar=False):
        self.frentes = 0
        self.esperou = False
        self.falha_ao_focar = falha_ao_focar

    def bring_to_front(self):
        self.frentes += 1
        if self.falha_ao_focar:
            raise RuntimeError("o navegador recusou o foco")

    def wait_for_load_state(self, _estado, timeout=None):
        self.esperou = True


def test_a_janela_nova_e_trazida_para_a_frente():
    from justica_mcp.dcp import _assentar_a_janela

    janela = _JanelaNova()
    assert _assentar_a_janela(janela, 10) is janela
    assert janela.esperou is True
    # Antes e depois de carregar: a carga pode devolver o foco a janela de origem.
    assert janela.frentes == 2


def test_foco_recusado_nao_derruba_a_consulta():
    """Perder a consulta por causa do foco seria desproporcional."""
    from justica_mcp.dcp import _assentar_a_janela

    janela = _JanelaNova(falha_ao_focar=True)
    assert _assentar_a_janela(janela, 10) is janela
    assert janela.esperou is True


# ==========================================================================
# A recusa carrega o reconhecimento
#
# "O botao 'Pesquisar' nao esta na tela" e verdadeira em quatro situacoes
# diferentes: o botao nao existe, existe oculto, existe com outro texto, ou
# existe visivel e fora da janela. Sem distinguir as quatro, cada corrida gasta
# uma tentativa do advogado para descartar uma delas. Em 09/10/2026 foram tres
# corridas ate chegar na quarta, que era o caso.
# ==========================================================================

class _BotaoDeQuadro:
    def __init__(self, texto, caixa, visivel=True):
        self._texto, self._caixa, self._visivel = texto, caixa, visivel

    def inner_text(self):
        return self._texto

    def get_attribute(self, nome):
        return None

    def is_visible(self):
        return self._visivel

    def bounding_box(self):
        return self._caixa


class _QuadroDeBotoes:
    viewport_size = {"width": 1280, "height": 720}

    def __init__(self, botoes):
        self._botoes = botoes

    def query_selector_all(self, seletor):
        return list(self._botoes)


def test_a_recusa_conta_os_botoes_visiveis_e_os_que_cabem():
    from justica_mcp.dcp import onde_estao_os_botoes

    quadro = _QuadroDeBotoes([
        _BotaoDeQuadro("Pesquisar", {"x": 300, "y": 1340, "width": 90, "height": 36}),
        _BotaoDeQuadro("Pesquisar", {"x": 300, "y": 2600, "width": 90, "height": 36}),
        _BotaoDeQuadro("Pesquisar", None, visivel=False),
        _BotaoDeQuadro("Voltar", {"x": 10, "y": 10, "width": 90, "height": 36}),
    ])
    relato = onde_estao_os_botoes(quadro, "Pesquisar")
    assert "4 elemento(s) clicavel(is)" in relato
    assert "3 com este texto" in relato
    assert "2 visivel(is)" in relato
    assert "0 dentro da janela de 1280x720" in relato
    assert "y=1340" in relato


def test_a_recusa_diz_quando_o_texto_nao_existe_na_tela():
    """Nenhum elemento com o texto e outro defeito: ou a tela mudou, ou a
    consulta nao chegou a se montar. Nao se conserta posicao nesse caso."""
    from justica_mcp.dcp import onde_estao_os_botoes

    quadro = _QuadroDeBotoes(
        [_BotaoDeQuadro("Voltar", {"x": 10, "y": 10, "width": 90, "height": 36})])
    relato = onde_estao_os_botoes(quadro, "Pesquisar")
    assert "0 com este texto" in relato
    assert "Nenhum elemento tem este texto" in relato


def test_a_recusa_nao_derruba_a_mensagem_quando_a_tela_e_ilegivel():
    """O reconhecimento e um acrescimo a recusa. Se ele falhar, a recusa ainda
    tem de sair: levantar erro aqui trocaria uma mensagem util por um rastro."""
    from justica_mcp.dcp import onde_estao_os_botoes

    class _QuadroQuebrado:
        viewport_size = {"width": 1280, "height": 720}

        def query_selector_all(self, seletor):
            raise RuntimeError("quadro desapareceu")

    assert "Nao foi possivel reconhecer a tela" in onde_estao_os_botoes(
        _QuadroQuebrado(), "Pesquisar")


def test_a_recusa_do_botao_de_pesquisa_carrega_o_reconhecimento():
    """Guarda de fonte: a mensagem que parou tres corridas e esta."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.conferir_forma_do_formulario)
    assert "onde_estao_os_botoes(quadro, BOTAO_PESQUISAR)" in fonte


def test_o_reconhecimento_da_recusa_nao_imprime_rotulo_de_item():
    """Em grupo grande, rotulo de botao e conteudo do processo. O relato da
    recusa conta e posiciona, e nao transcreve."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.onde_estao_os_botoes)
    assert "aria-label" not in fonte
    assert "inner_text()" in fonte


def test_a_recusa_diz_se_ha_para_onde_rolar():
    """Fora da janela tem dois consertos diferentes: rolar, quando o desenho
    continua adiante, ou encolher a tela, quando ele esta cortado. A recusa
    tem de dizer qual dos dois, senao a frase cobre os dois e nao resolve
    nenhum."""
    from justica_mcp.dcp import onde_estao_os_botoes

    class _QuadroQueMede(_QuadroDeBotoes):
        def evaluate(self, js):
            return {"desenhoL": 2140, "desenhoA": 1830, "visivelL": 1522,
                    "visivelA": 744, "rolagemX": 0, "rolagemY": 0}

    quadro = _QuadroQueMede([
        _BotaoDeQuadro("Pesquisar", {"x": 1921, "y": 404, "width": 90, "height": 36}),
    ])
    relato = onde_estao_os_botoes(quadro, "Pesquisar")
    assert "x=1921" in relato
    assert "passa 618 de largura" in relato


# ==========================================================================
# A lista de resultado, e o passo que faltava
#
# Ate 16/10/2026 o programa preenchia o numero, clicava em `Pesquisar` e ja
# esperava o botao do Visualizador. A recusa dizia "a pesquisa nao chegou a
# devolver o processo", e era falso: a tela gravada depois da pesquisa trouxe
# uma `p-datatable` com cabecalhos de processo, um paginador embaixo e CINCO
# clicaveis cujo texto visivel e um numero de processo. A busca sempre
# funcionou; faltava abrir o processo na lista.
#
# O numero e conferido digito por digito antes do clique. A busca devolveu
# cinco linhas para um numero exato, e abrir o processo errado e abrir o
# processo de outra pessoa.
# ==========================================================================

# O endereco da PAGINA, que e o que a permissao desta tela nomeia. O quadro
# embutido mora noutro caminho do mesmo dominio, e confundir os dois foi o que
# barrou o clique em 16/10/2026.
ENDERECO_DA_PAGINA = "https://www3.tjrj.jus.br/portalservicos/#/consproc/consultaportal"
ENDERECO_DO_QUADRO = "https://www3.tjrj.jus.br/consultaprocessual/#/consultaportal"


class _NumeroFalso:
    def __init__(self, digitos="00000018620138190078"):
        self.apenas_digitos = digitos
        self.formatado = "0000001-86.2013.8.19.0078"


class _LinhaDeResultado:
    def __init__(self, texto, visivel=True, erro_ao_clicar=False):
        self._texto, self._visivel = texto, visivel
        self._erro = erro_ao_clicar
        self.cliques = 0
        self.rolou = False

    def inner_text(self):
        return self._texto

    def get_attribute(self, _n):
        return None

    def is_visible(self):
        return self._visivel

    def scroll_into_view_if_needed(self, timeout=None):
        self.rolou = True

    def click(self):
        if self._erro:
            raise RuntimeError("a linha sumiu")
        self.cliques += 1


class _QuadroComLista:
    url = "https://www3.tjrj.jus.br/consultaprocessual/#/consultaportal"

    def __init__(self, linhas):
        self._linhas = linhas

    def query_selector_all(self, _s):
        return list(self._linhas)

    def wait_for_timeout(self, _ms):
        pass


class _GuardaQueLibera:
    def __init__(self):
        self.pedidos = []

    def pode_executar(self, acao, alvo, url=""):
        self.pedidos.append((str(acao), alvo))
        return True


def test_a_linha_que_confere_e_a_unica_escolhida():
    """Cinco linhas, uma com o numero pedido. Abrir outra e abrir o processo
    de outra pessoa, e isso nao se desfaz."""
    from justica_mcp.dcp import processos_na_lista

    certa = _LinhaDeResultado("0000001-86.2013.8.19.0078")
    linhas = [
        _LinhaDeResultado("0011111-11.2015.8.19.0001"),
        certa,
        _LinhaDeResultado("0022222-22.2016.8.19.0002"),
    ]
    achados = processos_na_lista(_QuadroComLista(linhas), _NumeroFalso())
    assert achados == [certa]


def test_numero_que_e_pedaco_de_outro_nao_confere():
    """Comparacao exata, nunca por conter."""
    from justica_mcp.dcp import processos_na_lista

    linhas = [_LinhaDeResultado("10000001-86.2013.8.19.00789")]
    assert processos_na_lista(_QuadroComLista(linhas), _NumeroFalso()) == []


def test_linha_invisivel_nao_entra():
    from justica_mcp.dcp import processos_na_lista

    linhas = [_LinhaDeResultado("0000001-86.2013.8.19.0078", visivel=False)]
    assert processos_na_lista(_QuadroComLista(linhas), _NumeroFalso()) == []


def test_a_lista_e_ESPERADA_e_nao_olhada_uma_vez():
    """Aplicacao de pagina unica devolve a tela vazia e preenche depois. Esta
    classe de defeito ja apareceu seis vezes neste mesmo portal."""
    from justica_mcp.dcp import esperar_a_lista_de_resultado

    certa = _LinhaDeResultado("0000001-86.2013.8.19.0078")

    class _QuadroQueDemora(_QuadroComLista):
        def __init__(self):
            super().__init__([])
            self.voltas = 0

        def query_selector_all(self, _s):
            self.voltas += 1
            return [certa] if self.voltas >= 3 else []

    quadro = _QuadroQueDemora()
    assert esperar_a_lista_de_resultado(quadro, _NumeroFalso(), 5) == [certa]
    assert quadro.voltas >= 3


def test_sem_linha_nenhuma_a_busca_nao_levanta_erro():
    """Ha tela em que a busca por numero unico cai direto no processo. Sem
    lista, quem diz se chegou e o passo seguinte."""
    from justica_mcp.dcp import abrir_o_processo_da_lista

    resposta = abrir_o_processo_da_lista(
        _QuadroComLista([]), _GuardaQueLibera(), _NumeroFalso(),
        ENDERECO_DA_PAGINA, segundos=1)
    assert resposta["clicado"] is False
    assert "nenhuma linha" in resposta["situacao"]


def test_abrir_o_processo_passa_pela_trava_antes_de_clicar():
    from justica_mcp.dcp import ALVO_DO_RESULTADO, abrir_o_processo_da_lista

    certa = _LinhaDeResultado("0000001-86.2013.8.19.0078")
    guarda = _GuardaQueLibera()
    resposta = abrir_o_processo_da_lista(
        _QuadroComLista([certa]), guarda, _NumeroFalso(),
        ENDERECO_DA_PAGINA, segundos=1)

    assert resposta["clicado"] is True
    assert certa.cliques == 1
    assert any(alvo == ALVO_DO_RESULTADO for _, alvo in guarda.pedidos)


def test_mais_de_uma_linha_com_o_mesmo_numero_e_dita_em_voz_alta(capsys):
    """Acontece quando o processo aparece em graus ou serventias diferentes.
    Abre a primeira e avisa, para o advogado conferir se era a que queria."""
    from justica_mcp.dcp import abrir_o_processo_da_lista

    duas = [_LinhaDeResultado("0000001-86.2013.8.19.0078"),
            _LinhaDeResultado("0000001-86.2013.8.19.0078")]
    resposta = abrir_o_processo_da_lista(
        _QuadroComLista(duas), _GuardaQueLibera(), _NumeroFalso(),
        ENDERECO_DA_PAGINA, segundos=1)

    assert resposta["linhas"] == 2
    assert duas[0].cliques == 1 and duas[1].cliques == 0
    assert "2 linhas trazem este mesmo numero" in capsys.readouterr().out


def test_clique_que_falha_e_relatado_e_nao_derruba():
    from justica_mcp.dcp import abrir_o_processo_da_lista

    linha = _LinhaDeResultado("0000001-86.2013.8.19.0078", erro_ao_clicar=True)
    resposta = abrir_o_processo_da_lista(
        _QuadroComLista([linha]), _GuardaQueLibera(), _NumeroFalso(),
        ENDERECO_DA_PAGINA, segundos=1)
    assert resposta["clicado"] is False
    assert "nao aceitou o clique" in resposta["situacao"]


def test_a_busca_abre_o_processo_da_lista():
    """Guarda de fonte: o passo nao pode sumir num refatoramento. Foi a falta
    dele que produziu quatro corridas dizendo que a pesquisa nao devolvia."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.buscar)
    assert "abrir_o_processo_da_lista(" in fonte
    assert fonte.index("pesquisar.click()") < fonte.index("abrir_o_processo_da_lista(")


def test_a_trava_nomeia_a_linha_do_resultado():
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.buscar)
    assert "ALVO_DO_RESULTADO" in fonte


# A procura pela linha deixou de ser por ETIQUETA e passou a ser por TEXTO
# PROPRIO. Em 16/10/2026 a tela gravada mostrou cinco linhas de resultado
# impressas como `.ng-tns-c816854197-0`, sem etiqueta a vista, e a procura
# entre `button`/`a` nao achou nenhuma delas numa tela que tinha cinco.

class _QuadroQueMarca(_QuadroComLista):
    """Duble do quadro que sabe marcar, como o navegador de verdade."""

    def __init__(self, linhas, marcaveis=None, erro=False):
        super().__init__(linhas)
        self._marcaveis = marcaveis if marcaveis is not None else []
        self._erro = erro
        self.marcou = 0

    def evaluate(self, js, *args):
        if "data-justica-linha" in js:
            if self._erro:
                raise RuntimeError("script barrado")
            self.marcou += 1
            return len(self._marcaveis)
        return {"tabelas": 1, "linhas": 5, "paginadores": 1}

    def query_selector_all(self, seletor):
        if seletor == "[data-justica-linha]":
            return list(self._marcaveis)
        return list(self._linhas)


def test_a_linha_e_achada_mesmo_sem_ser_botao_nem_ligacao():
    """Celula de `p-datatable` com tratador de clique nao e `button` nem `a`."""
    from justica_mcp.dcp import processos_na_lista

    celula = _LinhaDeResultado("0000001-86.2013.8.19.0078")
    quadro = _QuadroQueMarca(linhas=[], marcaveis=[celula])
    assert processos_na_lista(quadro, _NumeroFalso()) == [celula]
    assert quadro.marcou == 1


def test_sem_marca_nenhuma_cai_no_caminho_de_reserva():
    from justica_mcp.dcp import processos_na_lista

    certa = _LinhaDeResultado("0000001-86.2013.8.19.0078")
    quadro = _QuadroQueMarca(linhas=[certa], marcaveis=[])
    assert processos_na_lista(quadro, _NumeroFalso()) == [certa]


def test_script_barrado_nao_impede_o_caminho_de_reserva():
    from justica_mcp.dcp import processos_na_lista

    certa = _LinhaDeResultado("0000001-86.2013.8.19.0078")
    quadro = _QuadroQueMarca(linhas=[certa], marcaveis=[], erro=True)
    assert processos_na_lista(quadro, _NumeroFalso()) == [certa]


def test_a_recusa_conta_a_lista_sem_mostrar_conteudo():
    """"Nao achei o numero" cobre lista vazia e lista cheia que nao bate. Sao
    defeitos diferentes, e contar separa os dois sem mostrar linha nenhuma."""
    from justica_mcp.dcp import resumo_da_lista

    relato = resumo_da_lista(_QuadroQueMarca(linhas=[], marcaveis=[]))
    assert "1 tabela(s)" in relato
    assert "5 linha(s)" in relato
    assert "1 paginador(es)" in relato


def test_o_marcador_procura_pelo_texto_PROPRIO_e_nao_pelo_dos_filhos():
    """Guarda de fonte: com `textContent`, a tabela inteira casaria com o
    numero de uma celula e o clique iria parar na tabela."""
    from justica_mcp.dcp import JS_DAS_LINHAS_DO_RESULTADO

    assert "nodeType === 3" in JS_DAS_LINHAS_DO_RESULTADO
    assert "textContent" not in JS_DAS_LINHAS_DO_RESULTADO
    assert "removeAttribute" in JS_DAS_LINHAS_DO_RESULTADO


import pytest as _pytest_dcp

semNavegadorDcp = _pytest_dcp.mark.skipif(
    _navegador_de_teste() is None, reason="sem Chromium instalado")


TELA_DA_LISTA = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Resultado</title></head><body>
<div id="pn_id_1" class="p-datatable"><div class="p-datatable-wrapper">
<table id="pn_id_1-table" class="p-datatable-table">
  <thead class="p-datatable-thead"><tr>
    <th>Código CNJ</th><th>Nome Comarca</th><th>Classe</th></tr></thead>
  <tbody class="p-datatable-tbody">
    <tr><td class="ng-tns-c816854197-0">0011111-11.2015.8.19.0001</td>
        <td>Comarca A</td><td>Classe A</td></tr>
    <tr><td class="ng-tns-c816854197-0">0000001-86.2013.8.19.0078</td>
        <td>Comarca B</td><td>Classe B</td></tr>
    <tr><td class="ng-tns-c816854197-0">0022222-22.2016.8.19.0002</td>
        <td>Comarca C</td><td>Classe C</td></tr>
  </tbody>
</table></div><p-paginator></p-paginator></div>
</body></html>"""


def _marcar_em_navegador(html, digitos):
    """Roda o marcador num Chromium de verdade e devolve (quantas, etiquetas)."""
    import tempfile
    from pathlib import Path as _P

    from playwright.sync_api import sync_playwright

    from justica_mcp.dcp import JS_DAS_LINHAS_DO_RESULTADO

    executavel = _navegador_de_teste()
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = _P(pasta) / "lista.html"
        arquivo.write_text(html, encoding="utf-8")
        with sync_playwright() as p:
            navegador = p.chromium.launch(executable_path=executavel,
                                          args=["--no-sandbox"])
            try:
                pagina = navegador.new_page()
                pagina.goto(arquivo.as_uri())
                quantas = pagina.evaluate(JS_DAS_LINHAS_DO_RESULTADO, digitos)
                achados = pagina.query_selector_all("[data-justica-linha]")
                etiquetas = [e.evaluate("e => e.tagName.toLowerCase()")
                             for e in achados]
                return quantas, etiquetas, pagina
            finally:
                navegador.close()


@semNavegadorDcp
def test_na_tela_de_verdade_so_a_CELULA_do_numero_e_marcada():
    """Com `textContent`, `table`, `tbody`, `tr` e `td` casariam todos, e o
    clique iria parar na tabela inteira. Com texto proprio, so a celula."""
    quantas, etiquetas, _ = _marcar_em_navegador(
        TELA_DA_LISTA, "00000018620138190078")
    assert quantas == 1
    assert etiquetas == ["td"]


@semNavegadorDcp
def test_na_tela_de_verdade_o_numero_de_outra_linha_nao_e_marcado():
    quantas, _, _ = _marcar_em_navegador(TELA_DA_LISTA, "00111111120158190001")
    assert quantas == 1
    quantas, _, _ = _marcar_em_navegador(TELA_DA_LISTA, "99999999920999990000")
    assert quantas == 0


def test_a_trava_e_consultada_com_o_endereco_da_PAGINA_e_nao_do_quadro():
    """A permissao desta tela foi escrita a partir de `pagina.url`, e o quadro
    embutido mora noutro caminho do mesmo dominio. Pedir autorizacao com o
    endereco do quadro faz a trava nao achar permissao nenhuma e barrar o
    clique, com a lista na tela e a linha certa ja encontrada."""
    from justica_mcp.dcp import abrir_o_processo_da_lista

    certa = _LinhaDeResultado("0000001-86.2013.8.19.0078")
    quadro = _QuadroComLista([certa])
    quadro.url = ENDERECO_DO_QUADRO

    class _GuardaQueAnotaOEndereco:
        def __init__(self):
            self.enderecos = []

        def pode_executar(self, acao, alvo, url=""):
            self.enderecos.append(url)
            return True

    guarda = _GuardaQueAnotaOEndereco()
    abrir_o_processo_da_lista(quadro, guarda, _NumeroFalso(),
                              ENDERECO_DA_PAGINA, segundos=1)
    assert guarda.enderecos == [ENDERECO_DA_PAGINA]
    assert ENDERECO_DO_QUADRO not in guarda.enderecos


def test_a_busca_informa_o_endereco_da_pagina_ao_abrir_a_linha():
    """Guarda de fonte: quem chama tem de passar `pagina.url`."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.buscar)
    assert "abrir_o_processo_da_lista(atual, guarda, numero, pagina.url" in fonte


# ==========================================================================
# A tela do Visualizador se monta DEPOIS de abrir
#
# Oitava vez desta classe de defeito neste portal. Em 16/10/2026 a janela do
# Visualizador abriu, foi lida no mesmo instante, e o relato saiu com
# "CAMPOS NA TELA (0 de 0)" e "BOTOES NA TELA (0 de 0)". Nao e tela sem botao:
# e tela que ainda nao existe. A recusa culpou a barra por nao ter um botao que
# ainda nao tinha sido desenhado.
# ==========================================================================

class _VisualizadorQueMonta:
    """A tela cresce a cada leitura, como aplicacao de pagina unica de
    verdade, e depois para."""

    def __init__(self, medidas):
        self._medidas = list(medidas)
        self.leituras = 0

    def evaluate(self, js, *args):
        self.leituras += 1
        if self._medidas:
            atual = self._medidas.pop(0)
        else:
            atual = self._ultima
        self._ultima = atual
        return {"controles": atual, "nos": atual * 10, "comRotulo": atual}

    def wait_for_timeout(self, _ms):
        pass


def test_a_tela_vazia_nao_e_tomada_por_tela_pronta():
    """Zero controle e tela que ainda nao existe."""
    from justica_mcp.dcp import esperar_o_visualizador_montar

    tela = _VisualizadorQueMonta([0, 0, 0, 12, 12, 12, 12])
    medida = esperar_o_visualizador_montar(tela, segundos=5)
    assert medida["controles"] == 12


def test_a_espera_so_termina_quando_a_tela_PARA_de_crescer():
    """A barra aparece antes do indice. Desistir no primeiro controle visto
    leva a procurar botao numa barra pela metade."""
    from justica_mcp.dcp import esperar_o_visualizador_montar

    tela = _VisualizadorQueMonta([3, 9, 40, 543, 543, 543, 543])
    medida = esperar_o_visualizador_montar(tela, segundos=5)
    assert medida["controles"] == 543


def test_a_espera_tem_prazo_e_devolve_o_que_achou():
    from justica_mcp.dcp import esperar_o_visualizador_montar

    class _NuncaMonta:
        def evaluate(self, js, *args):
            return {"controles": 0, "nos": 1, "comRotulo": 0}

        def wait_for_timeout(self, _ms):
            import time
            time.sleep(0.05)

    medida = esperar_o_visualizador_montar(_NuncaMonta(), segundos=1)
    assert medida["controles"] == 0


def test_tela_ilegivel_nao_derruba_a_espera():
    from justica_mcp.dcp import medida_do_visualizador

    class _Muda:
        def evaluate(self, js, *args):
            raise RuntimeError("janela fechada")

    assert medida_do_visualizador(_Muda())["controles"] == 0


def test_a_caixa_de_selecao_espera_a_barra_antes_de_recusar():
    """Guarda de fonte: procurar o botao antes de a barra existir foi o que
    parou a corrida de 16/10/2026 com o Visualizador ja aberto."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.abrir_caixa_de_selecao)
    assert "esperar_o_visualizador_montar(" in fonte
    # A ordem e procurar, esperar, procurar de novo: quem ja tem a barra
    # pronta nao paga espera nenhuma, e quem nao tem ganha a espera antes da
    # recusa.
    depois_da_espera = fonte.split("esperar_o_visualizador_montar(")[1]
    assert "elemento_por_rotulo(pagina, BOTAO_CAIXA_DE_SELECAO)" in depois_da_espera


def test_a_janela_recem_aberta_e_esperada_antes_de_ser_gravada():
    """Gravar uma tela vazia nao serve para nada, e foi o que a corrida de
    16/10/2026 guardou."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp._assentar_a_janela)
    assert "esperar_o_visualizador_montar(" in fonte
    assert (fonte.index("esperar_o_visualizador_montar(")
            < fonte.index('gravar_a_tela(frente or janela'))


def test_a_medida_do_visualizador_vem_sempre_com_as_tres_chaves():
    """Quem le a medida le por chave. Uma tela que devolva outra coisa nao
    pode derrubar a espera com KeyError: a espera existe justamente para telas
    que ainda nao sao o que deveriam ser."""
    from justica_mcp.dcp import medida_do_visualizador

    class _TelaQueDevolveOutraCoisa:
        def evaluate(self, js, *args):
            return {"outra": "coisa"}

    medida = medida_do_visualizador(_TelaQueDevolveOutraCoisa())
    assert medida == {"controles": 0, "nos": 0, "comRotulo": 0}


def test_quem_ja_tem_a_barra_pronta_nao_paga_espera():
    """A espera e para a tela que ainda nao existe. Impo-la a toda chamada
    custaria trinta segundos em cada uma das quatro que existem."""
    from justica_mcp.dcp import BOTAO_CAIXA_DE_SELECAO, abrir_caixa_de_selecao

    class _BarraPronta:
        url = "https://www3.tjrj.jus.br/visproc/#/abc"

        def __init__(self):
            self.mediu = 0
            self.botao = _BotaoDeTela("")

        def evaluate(self, js, *args):
            # So a MEDIDA do visualizador conta. A tela responde a outras
            # perguntas no caminho, como o tamanho da janela.
            if "comRotulo" in js:
                self.mediu += 1
                return {"controles": 9, "nos": 90, "comRotulo": 9}
            return {"width": 1920, "height": 1080}

        def query_selector_all(self, seletor):
            return [self.botao] if "aria-label" in seletor else []

        def query_selector(self, _s):
            return None

        def wait_for_timeout(self, _ms):
            pass

    tela = _BarraPronta()
    tela.botao.get_attribute = lambda nome: (
        BOTAO_CAIXA_DE_SELECAO if nome == "aria-label" else None)

    guarda = _GuardaQueLibera()
    guarda.permissoes = []
    try:
        abrir_caixa_de_selecao(tela, guarda)
    except Exception:
        pass
    assert tela.mediu == 0, "nao se mede uma barra que ja respondeu"


# ==========================================================================
# ANUNCIAR NAO E TER GRAVADO
#
# 19/10/2026, a primeira corrida em que o portal chegou a entregar o arquivo:
#
#   Marcado 1 documento, o que comeca na pagina 1342.
#   Esperando ate 300s pelo arquivo.
#   [PAROU] 'Salvar Documentos Selecionados' foi clicado e nenhum arquivo foi
#           gravado. O navegador anunciou o download e nada ficou no disco.
#
# Sem erro de gravacao nenhum, que e a assinatura de uma gravacao interrompida
# no meio. O ouvinte grava dentro do proprio aviso, `save_as` bloqueia, e o
# Playwright sincrono roda sobre greenlets: a chamada que bloqueia devolve o
# controle ao laco principal com a gravacao em curso. O laco via a lista cheia,
# dava a espera por encerrada e derrubava a corrida levando junto a gravacao.
# ==========================================================================

class _JanelaDaDescarga:
    """A janela durante a espera. A cada volta pode mexer na lista de avisos,
    como o ouvinte do navegador faria."""

    def __init__(self, roteiro, fechada=False):
        self._roteiro = list(roteiro)
        self._fechada = fechada
        self.voltas = 0

    def evaluate(self, _js):
        return []

    def is_closed(self):
        return self._fechada

    def wait_for_timeout(self, _ms):
        self.voltas += 1
        if self._roteiro:
            self._roteiro.pop(0)()


def test_o_aviso_sozinho_nao_encerra_a_espera():
    """Aviso recebido com gravacao em curso: o arquivo ainda esta a caminho do
    disco, e desistir aqui joga fora cinco minutos de espera."""
    from justica_mcp.dcp import esperar_a_descarga

    capturados = []
    registro = {"baixado": object(), "arquivo": None, "erro": None}

    def chega_o_aviso():
        capturados.append(registro)

    def termina_a_gravacao():
        registro["arquivo"] = "C:/destino/peca.pdf"

    janela = _JanelaDaDescarga([chega_o_aviso, lambda: None, termina_a_gravacao])
    assert esperar_a_descarga(janela, capturados, 10, recuo="") is None
    assert janela.voltas >= 3, "a espera continuou ate a gravacao terminar"


def test_a_gravacao_que_falha_encerra_a_espera_dizendo():
    from justica_mcp.dcp import esperar_a_descarga

    capturados = []

    def chega_o_aviso_e_falha():
        capturados.append({"baixado": object(), "arquivo": None,
                           "erro": "OSError: disco cheio"})

    parada = esperar_a_descarga(
        _JanelaDaDescarga([chega_o_aviso_e_falha]), capturados, 10, recuo="")
    assert parada is not None
    assert "gravacao falhou" in parada


def test_prazo_vencido_com_gravacao_em_curso_e_dito_com_todas_as_letras():
    """E diferente de "nenhum arquivo chegou": aqui o portal entregou e a
    gravacao nao terminou a tempo."""
    from justica_mcp.dcp import esperar_a_descarga

    capturados = [{"baixado": object(), "arquivo": None, "erro": None}]
    parada = esperar_a_descarga(
        _JanelaDaDescarga([]), capturados, 1, recuo="")
    assert parada is not None
    assert "anunciou o download" in parada
    assert "nao terminou" in parada


def test_janela_fechada_com_gravacao_em_curso_nao_interrompe_a_espera():
    """O aviso ja chegou e o arquivo pode estar a caminho do disco."""
    from justica_mcp.dcp import esperar_a_descarga

    # O aviso JA chegou e a gravacao esta em curso quando a janela se fecha.
    registro = {"baixado": object(), "arquivo": None, "erro": None}
    capturados = [registro]

    def termina_a_gravacao():
        registro["arquivo"] = "C:/destino/peca.pdf"

    janela = _JanelaDaDescarga([termina_a_gravacao], fechada=True)
    assert esperar_a_descarga(janela, capturados, 10, recuo="") is None


def test_janela_fechada_sem_aviso_nenhum_continua_sendo_parada():
    from justica_mcp.dcp import esperar_a_descarga

    parada = esperar_a_descarga(
        _JanelaDaDescarga([], fechada=True), [], 10, recuo="")
    assert parada is not None
    assert "se fechou" in parada


def test_gravacao_terminou_exige_arquivo_ou_erro_em_TODOS():
    from justica_mcp.dcp import gravacao_terminou

    assert gravacao_terminou([]) is False
    assert gravacao_terminou([{"arquivo": None, "erro": None}]) is False
    assert gravacao_terminou([{"arquivo": "x", "erro": None}]) is True
    assert gravacao_terminou([{"arquivo": None, "erro": "falhou"}]) is True
    assert gravacao_terminou([{"arquivo": "x", "erro": None},
                              {"arquivo": None, "erro": None}]) is False


# ==========================================================================
# O resgate pela pasta do navegador
#
# 19/10/2026, com a espera ja consertada: a janela do Visualizador se FECHA
# sozinha quatro segundos depois do pedido, e `save_as` morre com
# TargetClosedError. E comportamento do Chromium: janela aberta por
# `window.open` que navega para um endereco que vira download fica sem
# conteudo, e o navegador a fecha.
#
# O conserto nao e manter a janela viva, porque quem a fecha nao e este
# programa. E parar de depender dela.
# ==========================================================================

def test_o_instantaneo_registra_nome_e_tamanho():
    from justica_mcp.dcp import instantaneo_da_pasta

    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as pasta:
        (Path(pasta) / "velho.pdf").write_bytes(b"abc")
        assert instantaneo_da_pasta(pasta) == {"velho.pdf": 3}


def test_o_instantaneo_de_pasta_que_nao_existe_e_vazio():
    from justica_mcp.dcp import instantaneo_da_pasta

    assert instantaneo_da_pasta("/nao/existe/em/lugar/nenhum") == {}


def test_arquivo_pela_metade_nao_e_dado_por_novo():
    """Copiar um `.crdownload` traz PDF cortado, e PDF cortado guardado como
    peca e pior que peca nenhuma."""
    import tempfile
    from pathlib import Path

    from justica_mcp.dcp import arquivos_novos

    with tempfile.TemporaryDirectory() as pasta:
        (Path(pasta) / "baixando.pdf.crdownload").write_bytes(b"meio")
        assert arquivos_novos(pasta, {}) == []


def test_o_que_ja_estava_la_nao_e_dado_por_novo():
    import tempfile
    from pathlib import Path

    from justica_mcp.dcp import arquivos_novos, instantaneo_da_pasta

    with tempfile.TemporaryDirectory() as pasta:
        (Path(pasta) / "velho.pdf").write_bytes(b"abc")
        antes = instantaneo_da_pasta(pasta)
        assert arquivos_novos(pasta, antes) == []
        (Path(pasta) / "novo.pdf").write_bytes(b"conteudo")
        achados = arquivos_novos(pasta, antes)
        assert [p.name for p in achados] == ["novo.pdf"]


def test_o_arquivo_que_CRESCEU_conta_como_novo():
    """O navegador pode reaproveitar o nome. Tamanho diferente e arquivo
    diferente."""
    import tempfile
    from pathlib import Path

    from justica_mcp.dcp import arquivos_novos, instantaneo_da_pasta

    with tempfile.TemporaryDirectory() as pasta:
        alvo = Path(pasta) / "mesmo-nome.pdf"
        alvo.write_bytes(b"abc")
        antes = instantaneo_da_pasta(pasta)
        alvo.write_bytes(b"conteudo bem maior")
        assert [p.name for p in arquivos_novos(pasta, antes)] == ["mesmo-nome.pdf"]


def test_o_resgate_copia_o_arquivo_com_o_nome_do_portal():
    import tempfile
    from pathlib import Path

    from justica_mcp.dcp import resgatar_descarga

    with tempfile.TemporaryDirectory() as navegador, \
            tempfile.TemporaryDirectory() as destino:
        (Path(navegador) / "a1b2c3").write_bytes(b"%PDF-1.4 conteudo")
        caminho = resgatar_descarga(navegador, {}, destino, "peca",
                                    "Documento.pdf", espera=3, recuo="")
        assert caminho is not None
        final = Path(caminho)
        assert final.name == "peca-Documento.pdf"
        assert final.read_bytes() == b"%PDF-1.4 conteudo"


def test_o_resgate_usa_o_nome_do_navegador_quando_nao_ha_sugerido():
    import tempfile
    from pathlib import Path

    from justica_mcp.dcp import resgatar_descarga

    with tempfile.TemporaryDirectory() as navegador, \
            tempfile.TemporaryDirectory() as destino:
        (Path(navegador) / "a1b2c3.pdf").write_bytes(b"conteudo")
        caminho = resgatar_descarga(navegador, {}, destino, "peca", None,
                                    espera=3, recuo="")
        assert Path(caminho).name == "peca-a1b2c3.pdf"


def test_o_resgate_devolve_nada_quando_nao_ha_arquivo_novo():
    import tempfile

    from justica_mcp.dcp import resgatar_descarga

    with tempfile.TemporaryDirectory() as navegador, \
            tempfile.TemporaryDirectory() as destino:
        assert resgatar_descarga(navegador, {}, destino, "peca", None,
                                 espera=1, recuo="") is None


def test_o_resgate_nao_copia_arquivo_vazio():
    """Arquivo de zero byte e download que comecou e nao andou."""
    import tempfile
    from pathlib import Path

    from justica_mcp.dcp import resgatar_descarga

    with tempfile.TemporaryDirectory() as navegador, \
            tempfile.TemporaryDirectory() as destino:
        (Path(navegador) / "vazio.pdf").write_bytes(b"")
        assert resgatar_descarga(navegador, {}, destino, "peca", None,
                                 espera=1, recuo="") is None


def test_o_nome_sugerido_vem_do_aviso():
    from justica_mcp.dcp import nome_sugerido

    assert nome_sugerido([]) is None
    assert nome_sugerido([{"sugerido": None}, {"sugerido": "Peca.pdf"}]) == "Peca.pdf"


def test_o_ouvinte_guarda_o_nome_ANTES_de_tentar_gravar():
    """Se a janela morrer no meio da gravacao, o resgate ainda precisa saber
    como chamar o arquivo: na pasta do navegador os nomes sao sequencias."""
    from justica_mcp.dcp import escutar_descargas

    class _Baixado:
        suggested_filename = "Documento.pdf"

    class _JanelaQueAvisa:
        def __init__(self):
            self.ouvintes = {}

        def on(self, evento, funcao):
            self.ouvintes[evento] = funcao

        def remove_listener(self, evento, funcao):
            self.ouvintes.pop(evento, None)

    janela = _JanelaQueAvisa()
    capturados = []

    def gravar_que_falha(_b):
        raise RuntimeError("Target page, context or browser has been closed")

    escutar_descargas(janela, capturados, gravar_que_falha)
    janela.ouvintes["download"](_Baixado())

    assert capturados[0]["sugerido"] == "Documento.pdf"
    assert capturados[0]["arquivo"] is None
    assert "closed" in capturados[0]["erro"]


def test_os_dois_caminhos_de_download_tentam_o_resgate():
    """Guarda de fonte: falhar sem procurar na pasta do navegador foi o que
    perdeu o arquivo que o portal ja tinha entregue."""
    import inspect

    from justica_mcp import dcp

    for funcao in (dcp.baixar_marcados, dcp.baixar_integra):
        fonte = _fonte_com_delegacao(funcao)
        assert "resgatar_descarga(" in fonte, funcao.__name__
        assert "instantaneo_da_pasta(" in fonte, funcao.__name__
        # O instantaneo tem de ser tirado ANTES do pedido, senao o arquivo
        # novo ja estaria la quando se olha pela primeira vez.
        assert (fonte.index("instantaneo_da_pasta(")
                < fonte.index("resgatar_descarga(")), funcao.__name__


# ==========================================================================
# A terceira redea: pedir o arquivo DE NOVO, pelo endereco
#
# 19/10/2026, depois do resgate pela pasta: a pasta do navegador ficou vazia. O
# Chromium nao termina a transferencia quando a janela que a iniciou morre, ele
# a CANCELA. Nao ha arquivo a resgatar, e as duas primeiras redeas nao tinham
# como pegar este caso.
#
# O que sobrevive a janela e o endereco do download. Com ele o arquivo e pedido
# outra vez pelo canal de requisicoes do CONTEXTO, que compartilha os biscoitos
# da sessao e nao depende de pagina aberta.
# ==========================================================================

class _RespostaDoPedido:
    def __init__(self, corpo=b"%PDF-1.4", ok=True, status=200, erro=None):
        self._corpo, self.ok, self.status = corpo, ok, status
        self._erro = erro

    def body(self):
        if self._erro:
            raise RuntimeError(self._erro)
        return self._corpo


class _CanalDePedidos:
    def __init__(self, resposta=None, erro=None):
        self._resposta = resposta or _RespostaDoPedido()
        self._erro = erro
        self.pedidos = []

    def get(self, url, timeout=None):
        self.pedidos.append(url)
        if self._erro:
            raise RuntimeError(self._erro)
        return self._resposta


class _ContextoDoNavegador:
    def __init__(self, canal=None):
        self.request = canal or _CanalDePedidos()


def test_o_arquivo_e_pedido_de_novo_pelo_endereco(tmp_path):
    from justica_mcp.dcp import baixar_pelo_endereco

    contexto = _ContextoDoNavegador(
        _CanalDePedidos(_RespostaDoPedido(b"%PDF-1.4 conteudo")))
    caminho = baixar_pelo_endereco(
        contexto, "https://www3.tjrj.jus.br/visproc/pdf/abc", tmp_path,
        "peca", "Documento.pdf", recuo="")

    assert caminho is not None
    from pathlib import Path
    assert Path(caminho).name == "peca-Documento.pdf"
    assert Path(caminho).read_bytes() == b"%PDF-1.4 conteudo"
    assert contexto.request.pedidos == ["https://www3.tjrj.jus.br/visproc/pdf/abc"]


def test_endereco_blob_nao_e_pedido_de_novo(tmp_path, capsys):
    """`blob:` nomeia um pedaco de memoria da janela que morreu."""
    from justica_mcp.dcp import baixar_pelo_endereco

    contexto = _ContextoDoNavegador()
    assert baixar_pelo_endereco(contexto, "blob:https://www3.tjrj.jus.br/abc",
                                tmp_path, "peca", None, recuo="") is None
    assert contexto.request.pedidos == [], "nem se tenta pedir um blob"
    assert "blob:" in capsys.readouterr().out


def test_resposta_de_erro_nao_vira_arquivo(tmp_path, capsys):
    from justica_mcp.dcp import baixar_pelo_endereco

    contexto = _ContextoDoNavegador(
        _CanalDePedidos(_RespostaDoPedido(ok=False, status=403)))
    assert baixar_pelo_endereco(contexto, "https://x/y", tmp_path, "peca",
                                None, recuo="") is None
    assert "403" in capsys.readouterr().out


def test_resposta_vazia_nao_vira_arquivo(tmp_path, capsys):
    """Arquivo de zero byte guardado como peca e pior que peca nenhuma."""
    from justica_mcp.dcp import baixar_pelo_endereco

    contexto = _ContextoDoNavegador(_CanalDePedidos(_RespostaDoPedido(b"")))
    assert baixar_pelo_endereco(contexto, "https://x/y", tmp_path, "peca",
                                None, recuo="") is None
    assert "vazio" in capsys.readouterr().out


def test_pedido_que_falha_nao_derruba_a_corrida(tmp_path, capsys):
    from justica_mcp.dcp import baixar_pelo_endereco

    contexto = _ContextoDoNavegador(_CanalDePedidos(erro="rede caiu"))
    assert baixar_pelo_endereco(contexto, "https://x/y", tmp_path, "peca",
                                None, recuo="") is None
    assert "falhou" in capsys.readouterr().out


def test_sem_contexto_ou_sem_endereco_nao_se_tenta(tmp_path):
    from justica_mcp.dcp import baixar_pelo_endereco

    assert baixar_pelo_endereco(None, "https://x/y", tmp_path, "p", None) is None
    assert baixar_pelo_endereco(_ContextoDoNavegador(), None, tmp_path,
                                "p", None) is None


def test_o_aviso_guarda_o_endereco_do_download():
    from justica_mcp.dcp import endereco_de_descarga, escutar_descargas

    class _Baixado:
        suggested_filename = "Doc.pdf"
        url = "https://www3.tjrj.jus.br/visproc/pdf/abc"

    class _Janela:
        def __init__(self):
            self.ouvintes = {}

        def on(self, evento, funcao):
            self.ouvintes[evento] = funcao

        def remove_listener(self, evento, funcao):
            self.ouvintes.pop(evento, None)

    janela, capturados = _Janela(), []
    escutar_descargas(janela, capturados,
                      lambda _b: (_ for _ in ()).throw(RuntimeError("closed")))
    janela.ouvintes["download"](_Baixado())
    assert endereco_de_descarga(capturados) == "https://www3.tjrj.jus.br/visproc/pdf/abc"


def test_a_recusa_diz_o_TIPO_do_endereco_e_nao_o_endereco():
    """Depois da busca e no endereco que viaja o numero do processo. O que sai
    e so o esquema, que e o que decide o conserto seguinte."""
    from justica_mcp.dcp import recado_do_endereco

    assert "nenhum" in recado_do_endereco([])
    recado = recado_do_endereco(
        [{"url": "https://www3.tjrj.jus.br/visproc/pdf/0000001862013"}])
    assert "'https'" in recado
    assert "0000001" not in recado
    assert "'blob'" in recado_do_endereco([{"url": "blob:https://x/abc"}])



def _fonte_com_delegacao(funcao):
    """A fonte da funcao, mais a do ajudante a que ela delega.

    Em 30/11/2026 o pedido do arquivo marcado saiu de dentro de
    `baixar_marcados` para `pedir_os_marcados`, porque a LEITURA sem gravar
    passou a precisar do mesmo pedido e copia-lo seria o quinto caso de
    informacao duplicada da semana.

    As guardas abaixo liam a fonte de uma funcao so e passaram a acusar falta
    de chamadas que apenas MUDARAM DE LUGAR. O comportamento nao mudou: as
    tres redeas continuam em `baixar_marcados`, e o contexto e o instantaneo
    da pasta sao os mesmos, vindos do ajudante.

    Seguir a delegacao mantem a guarda valendo para o que ela existe: nenhuma
    redea pode sumir. Sem isto, a alternativa seria afrouxa-la, e guarda
    afrouxada para caber num refatoramento nao guarda mais nada.
    """
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(funcao)
    if "pedir_os_marcados(" in fonte:
        # O AJUDANTE VEM ANTES, porque e antes que ele roda. Uma destas
        # guardas confere ORDEM, que o instantaneo da pasta seja tirado antes
        # do resgate, e concatenar no fim inverteria a leitura e faria a
        # guarda acusar uma inversao que nao existe.
        fonte = inspect.getsource(dcp.pedir_os_marcados) + fonte
    return fonte


def test_as_tres_redeas_estao_nos_dois_caminhos_de_download():
    """Guarda de fonte, na ordem: canal, pasta do navegador, endereco."""
    import inspect

    from justica_mcp import dcp

    for funcao in (dcp.baixar_marcados, dcp.baixar_integra):
        fonte = _fonte_com_delegacao(funcao)
        assert "arquivo_capturado(" in fonte, funcao.__name__
        assert "resgatar_descarga(" in fonte, funcao.__name__
        assert "baixar_pelo_endereco(" in fonte, funcao.__name__
        assert (fonte.index("resgatar_descarga(")
                < fonte.index("baixar_pelo_endereco(")), funcao.__name__
        # O contexto e guardado enquanto a pagina ainda responde.
        assert "contexto_de(pagina)" in fonte, funcao.__name__


def test_os_dois_caminhos_dizem_QUAL_redea_entregou():
    """Em 19/10/2026 o arquivo chegou pela primeira redea, depois de duas
    corridas em que ela falhou com a janela fechando no meio. Sem dizer qual
    entregou, nao da para saber de uma corrida para outra se o conserto pegou
    ou se foi questao de tempo."""
    import inspect

    from justica_mcp import dcp

    for funcao in (dcp.baixar_marcados, dcp.baixar_integra):
        fonte = inspect.getsource(funcao)
        assert "Gravado pelo canal do navegador" in fonte, funcao.__name__


# ==========================================================================
# LER O BLOB, que e a unica coisa que existe
#
# 19/10/2026, teste do documento grande, 131 paginas contra as 2 que tinham
# funcionado:
#
#   O endereco do download e `blob:`.
#   A janela parou de responder com a gravacao em curso, 13s depois do pedido.
#
# O Visualizador MONTA o PDF na memoria da propria janela. Nao ha arquivo no
# servidor para pedir de novo, nao ha arquivo na pasta porque o Chromium
# cancela a transferencia, e o canal morre com a janela. O documento de duas
# paginas so passou porque a gravacao terminou antes de a janela cair.
# ==========================================================================

import base64 as _base64


class _PaginaComBlob:
    """A janela com a ponte aberta: responde abrir, pedaco e fechar.

    Em pedacos desde 21/10/2026, como a janela de verdade. A travessia de uma
    vez so derrubou o processo Node do Playwright no documento 65 de 340.
    """

    def __init__(self, conteudo=b"%PDF-1.7 documento", erro=None, tamanho=None):
        self._conteudo, self._erro = conteudo, erro
        self._tamanho = tamanho
        self.pedidos = []
        self.fatias = 0
        self.fechou = False

    def evaluate(self, js, pedido=None):
        self.pedidos.append(pedido)
        from justica_mcp.dcp import (JS_DA_PONTE_FECHAR, JS_DA_PONTE_PEDACO)

        if js is JS_DA_PONTE_FECHAR:
            self.fechou = True
            return True
        if js is JS_DA_PONTE_PEDACO:
            self.fatias += 1
            inicio = int(pedido["inicio"])
            fim = min(len(self._conteudo), inicio + int(pedido["quanto"]))
            if inicio >= fim:
                return {"erro": "pedaco fora do conteudo"}
            return {"ate": fim, "base64": _base64.b64encode(
                self._conteudo[inicio:fim]).decode("ascii")}
        if self._erro:
            saida = {"erro": self._erro}
            if self._tamanho:
                saida["tamanho"] = self._tamanho
            return saida
        return {"tamanho": len(self._conteudo), "tipo": "application/pdf"}


def test_o_conteudo_do_blob_e_lido_de_dentro_da_pagina():
    from justica_mcp.dcp import ler_o_blob

    pagina = _PaginaComBlob(b"%PDF-1.7 documento grande")
    lido = ler_o_blob(pagina, "blob:https://www3.tjrj.jus.br/abc")
    assert lido["bytes"] == b"%PDF-1.7 documento grande"
    assert lido["tamanho"] == len(b"%PDF-1.7 documento grande")
    assert pagina.pedidos[0]["url"] == "blob:https://www3.tjrj.jus.br/abc"


def test_endereco_que_nao_e_blob_nao_e_lido_assim():
    from justica_mcp.dcp import ler_o_blob

    pagina = _PaginaComBlob()
    assert "nao e um blob" in ler_o_blob(pagina, "https://x/y")["erro"]
    assert pagina.pedidos == []
    assert "nao e um blob" in ler_o_blob(pagina, None)["erro"]


def test_blob_vazio_ou_grande_demais_vira_recado_e_nao_arquivo():
    from justica_mcp.dcp import ler_o_blob

    vazio = ler_o_blob(_PaginaComBlob(erro="o blob esta vazio"), "blob:x")
    assert "vazio" in vazio["erro"]

    grande = ler_o_blob(
        _PaginaComBlob(erro="blob maior que o teto", tamanho=999999999),
        "blob:x")
    assert "999999999 byte(s)" in grande["erro"]


def test_pagina_que_morreu_no_meio_da_leitura_vira_recado():
    """Nunca levanta: isto roda dentro do aviso de download, e erro aqui nao
    pode derrubar o aviso."""
    from justica_mcp.dcp import ler_o_blob

    class _PaginaMorta:
        def evaluate(self, js, pedido=None):
            raise RuntimeError("Target page, context or browser has been closed")

    assert "nao respondeu" in ler_o_blob(_PaginaMorta(), "blob:x")["erro"]


def test_o_aviso_le_o_blob_ANTES_de_tentar_o_canal():
    """Tentar primeiro o canal, que ja falhou duas vezes com a janela caindo,
    gastaria justamente os segundos que a janela ainda tem."""
    from justica_mcp.dcp import escutar_descargas

    ordem = []

    class _Baixado:
        suggested_filename = "Peca.pdf"
        url = "blob:https://www3.tjrj.jus.br/abc"

        def __init__(self, pagina):
            self.page = pagina

    class _PaginaQueAnota(_PaginaComBlob):
        def evaluate(self, js, pedido=None):
            ordem.append("blob")
            return super().evaluate(js, pedido)

        def on(self, evento, funcao):
            self.ouvintes[evento] = funcao

        def remove_listener(self, evento, funcao):
            self.ouvintes.pop(evento, None)

    pagina = _PaginaQueAnota(b"%PDF-1.7 conteudo")
    pagina.ouvintes = {}
    capturados = []

    def gravar(_b):
        ordem.append("canal")
        raise RuntimeError("Target page, context or browser has been closed")

    escutar_descargas(pagina, capturados, gravar)
    pagina.ouvintes["download"](_Baixado(pagina))

    assert ordem[0] == "blob", "a janela e lida antes de qualquer gravacao"
    assert ordem[-1] == "canal"
    assert "canal" not in ordem[:-1], "o canal so e tentado depois da ponte"
    assert capturados[0]["bytes"] == b"%PDF-1.7 conteudo"
    assert capturados[0]["arquivo"] is None


def test_o_conteudo_lido_e_gravado_com_o_nome_do_portal(tmp_path):
    from justica_mcp.dcp import gravar_o_conteudo

    capturados = [{"bytes": b"%PDF-1.7 conteudo", "sugerido": "Peca.pdf"}]
    caminho = gravar_o_conteudo(capturados, tmp_path, "peca", recuo="")
    from pathlib import Path
    assert Path(caminho).name == "peca-Peca.pdf"
    assert Path(caminho).read_bytes() == b"%PDF-1.7 conteudo"


def test_sem_conteudo_nao_ha_o_que_gravar(tmp_path):
    from justica_mcp.dcp import gravar_o_conteudo

    assert gravar_o_conteudo([], tmp_path, "peca", recuo="") is None
    assert gravar_o_conteudo([{"bytes": None}], tmp_path, "p", recuo="") is None


def test_a_espera_termina_quando_o_CONTEUDO_chega():
    """Com o conteudo em maos, esperar mais e esperar por nada."""
    from justica_mcp.dcp import esperar_a_descarga

    capturados = [{"arquivo": None, "erro": None, "bytes": b"%PDF"}]
    assert esperar_a_descarga(
        _JanelaDaDescarga([]), capturados, 10, recuo="") is None


def test_a_recusa_diz_por_que_a_leitura_do_blob_falhou():
    from justica_mcp.dcp import recado_do_blob

    assert recado_do_blob([]) == ""
    assert recado_do_blob([{"erro_do_blob": "o blob esta vazio"}]) == (
        " A leitura do conteudo da janela falhou: o blob esta vazio.")


def test_as_quatro_redeas_estao_nos_dois_caminhos_e_nesta_ordem():
    """Guarda de fonte: canal, conteudo da janela, pasta do navegador,
    endereco. O conteudo vem antes das duas ultimas porque e o unico que
    alcanca o arquivo montado na memoria da pagina."""
    import inspect

    from justica_mcp import dcp

    for funcao in (dcp.baixar_marcados, dcp.baixar_integra):
        fonte = inspect.getsource(funcao)
        for passo in ("arquivo_capturado(", "gravar_o_conteudo(",
                      "resgatar_descarga(", "baixar_pelo_endereco("):
            assert passo in fonte, f"{funcao.__name__}: {passo}"
        assert (fonte.index("gravar_o_conteudo(")
                < fonte.index("resgatar_descarga(")), funcao.__name__


TELA_QUE_MONTA_BLOB = """<!doctype html><html><head><meta charset="utf-8">
<title>Monta blob</title></head><body>
<script>
  // O mesmo que o Visualizador faz: monta o arquivo na memoria da janela e
  // entrega um endereco `blob:`, que so existe enquanto esta pagina viver.
  const miolo = new Uint8Array(200000);
  for (let i = 0; i < miolo.length; i++) miolo[i] = i % 251;
  const cabeca = new TextEncoder().encode('%PDF-1.7\\n');
  const todo = new Uint8Array(cabeca.length + miolo.length);
  todo.set(cabeca, 0);
  todo.set(miolo, cabeca.length);
  const pedaco = new Blob([todo], {type: 'application/pdf'});
  window.enderecoDoBlob = URL.createObjectURL(pedaco);
</script>
</body></html>"""


@semNavegadorDcp
def test_na_tela_de_verdade_o_blob_volta_byte_a_byte():
    """A prova de que a ponte em base64 nao corrompe o arquivo: 200009 bytes
    com conteudo conhecido, conferidos um a um."""
    import tempfile
    from pathlib import Path as _P

    from playwright.sync_api import sync_playwright

    from justica_mcp.dcp import ler_o_blob

    executavel = _navegador_de_teste()
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = _P(pasta) / "blob.html"
        arquivo.write_text(TELA_QUE_MONTA_BLOB, encoding="utf-8")
        with sync_playwright() as p:
            navegador = p.chromium.launch(executable_path=executavel,
                                          args=["--no-sandbox"])
            try:
                pagina = navegador.new_page()
                pagina.goto(arquivo.as_uri())
                url = pagina.evaluate("() => window.enderecoDoBlob")
                assert url.startswith("blob:")
                lido = ler_o_blob(pagina, url)
            finally:
                navegador.close()

    assert "erro" not in lido, lido.get("erro")
    dados = lido["bytes"]
    assert len(dados) == 200009
    assert dados.startswith(b"%PDF-1.7\n")
    assert dados[9:] == bytes(i % 251 for i in range(200000))
    assert lido["tipo"] == "application/pdf"


@semNavegadorDcp
def test_na_tela_de_verdade_a_ponte_em_fatias_pequenas_nao_corrompe():
    """A mesma prova, com fatia forcada a 7 mil bytes: 29 travessias do mesmo
    arquivo, remontado byte a byte. E assim que a ponte roda em campo desde
    21/10/2026, so que com fatia de 4 MiB."""
    import tempfile
    from pathlib import Path as _P

    from playwright.sync_api import sync_playwright

    from justica_mcp.dcp import ler_o_blob

    executavel = _navegador_de_teste()
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = _P(pasta) / "blob.html"
        arquivo.write_text(TELA_QUE_MONTA_BLOB, encoding="utf-8")
        with sync_playwright() as p:
            navegador = p.chromium.launch(executable_path=executavel,
                                          args=["--no-sandbox"])
            try:
                pagina = navegador.new_page()
                pagina.goto(arquivo.as_uri())
                url = pagina.evaluate("() => window.enderecoDoBlob")
                lido = ler_o_blob(pagina, url, pedaco=7000)
                # A ponte foi fechada: a janela nao fica segurando o conteudo.
                sobrou = pagina.evaluate(
                    "() => typeof window.__justicaPonte !== 'undefined' "
                    "&& window.__justicaPonte !== null")
            finally:
                navegador.close()

    assert "erro" not in lido, lido.get("erro")
    assert len(lido["bytes"]) == 200009
    assert lido["bytes"][9:] == bytes(i % 251 for i in range(200000))
    assert sobrou is False, "a memoria da janela foi solta"


@semNavegadorDcp
def test_na_tela_de_verdade_o_teto_do_blob_e_respeitado():
    """Acima do teto a travessia em base64 custaria memoria demais, e a recusa
    diz o tamanho para o operador saber que o arquivo existe."""
    import tempfile
    from pathlib import Path as _P

    from playwright.sync_api import sync_playwright

    from justica_mcp.dcp import ler_o_blob

    executavel = _navegador_de_teste()
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = _P(pasta) / "blob.html"
        arquivo.write_text(TELA_QUE_MONTA_BLOB, encoding="utf-8")
        with sync_playwright() as p:
            navegador = p.chromium.launch(executable_path=executavel,
                                          args=["--no-sandbox"])
            try:
                pagina = navegador.new_page()
                pagina.goto(arquivo.as_uri())
                url = pagina.evaluate("() => window.enderecoDoBlob")
                lido = ler_o_blob(pagina, url, teto=1000)
            finally:
                navegador.close()

    assert "maior que o teto" in lido["erro"]
    assert "200009" in lido["erro"]


# ==========================================================================
# As cinco linhas, e por que escolher a primeira em silencio nao serve
#
# 19/10/2026: a leitura do historico voltou com 162 movimentacoes em 17
# paginas. Em 13/10, antes de este passo existir, foram 207 em 21.
# Movimentacao de processo nao diminui, entao ou a paginacao trunca, ou a
# linha aberta hoje nao e a mesma tela daquele dia.
#
# Cinco linhas com o mesmo numero costumam ser o processo em graus ou
# serventias diferentes, e cada uma tem historico proprio. Abrir a primeira
# calado entrega o historico DAQUELA linha como se fosse o do processo.
# ==========================================================================

class _QuadroQueDescreve(_QuadroComLista):
    def __init__(self, linhas, descricoes=None):
        super().__init__(linhas)
        self._descricoes = descricoes or []

    def evaluate(self, js, *args):
        if "data-justica-linha" in js and "closest" in js:
            return [list(d) for d in self._descricoes]
        if "data-justica-linha" in js:
            return 0
        return {"tabelas": 1, "linhas": 5, "paginadores": 1}


def test_a_linha_escolhida_e_a_que_o_operador_pediu():
    from justica_mcp.dcp import abrir_o_processo_da_lista

    linhas = [_LinhaDeResultado("0000001-86.2013.8.19.0078") for _ in range(5)]
    resposta = abrir_o_processo_da_lista(
        _QuadroQueDescreve(linhas), _GuardaQueLibera(), _NumeroFalso(),
        ENDERECO_DA_PAGINA, segundos=1, escolhida=3)

    assert resposta["clicado"] is True
    assert resposta["escolhida"] == 3
    assert linhas[2].cliques == 1
    assert sum(l.cliques for l in linhas) == 1, "so uma linha e aberta"


def test_linha_fora_da_faixa_nao_abre_nada_e_diz_quantas_ha():
    """Abrir outra por engano seria abrir o processo errado."""
    from justica_mcp.dcp import abrir_o_processo_da_lista

    linhas = [_LinhaDeResultado("0000001-86.2013.8.19.0078") for _ in range(5)]
    resposta = abrir_o_processo_da_lista(
        _QuadroQueDescreve(linhas), _GuardaQueLibera(), _NumeroFalso(),
        ENDERECO_DA_PAGINA, segundos=1, escolhida=9)

    assert resposta["clicado"] is False
    assert "--linha 9 nao existe" in resposta["situacao"]
    assert "5 linha(s)" in resposta["situacao"]
    assert all(l.cliques == 0 for l in linhas)


def test_as_linhas_sao_DESCRITAS_quando_ha_mais_de_uma(capsys):
    from justica_mcp.dcp import abrir_o_processo_da_lista

    linhas = [_LinhaDeResultado("0000001-86.2013.8.19.0078") for _ in range(3)]
    descricoes = [["Comarca A", "1a Vara"], ["Comarca B", "2a Vara"],
                  ["Comarca C", "3a Vara"]]
    abrir_o_processo_da_lista(
        _QuadroQueDescreve(linhas, descricoes), _GuardaQueLibera(),
        _NumeroFalso(), ENDERECO_DA_PAGINA, segundos=1, escolhida=2)

    saida = capsys.readouterr().out
    assert "3 linhas trazem este mesmo numero" in saida
    assert "a de numero 2 foi aberta" in saida
    assert "--linha" in saida
    assert "Comarca A | 1a Vara" in saida
    assert "2: Comarca B | 2a Vara <- aberta" in saida


def test_uma_linha_so_nao_vira_aviso(capsys):
    """Aviso que aparece sempre deixa de ser aviso."""
    from justica_mcp.dcp import abrir_o_processo_da_lista

    uma = [_LinhaDeResultado("0000001-86.2013.8.19.0078")]
    abrir_o_processo_da_lista(
        _QuadroQueDescreve(uma), _GuardaQueLibera(), _NumeroFalso(),
        ENDERECO_DA_PAGINA, segundos=1)
    assert "trazem este mesmo numero" not in capsys.readouterr().out


def test_a_descricao_das_linhas_nao_derruba_nada_quando_falha():
    from justica_mcp.dcp import descrever_as_linhas

    class _QuadroMudo:
        def evaluate(self, js):
            raise RuntimeError("janela fechou")

    assert descrever_as_linhas(_QuadroMudo()) == []


def test_a_escolha_da_linha_chega_do_comando_ate_a_busca():
    """Guarda de fonte: a opcao do operador tem de atravessar as camadas."""
    import inspect

    from justica_mcp import dcp, portal

    assert "linha: int = 1" in inspect.getsource(dcp.buscar)
    assert "segundos, linha)" in inspect.getsource(dcp.buscar)
    fonte = fonte_da_consulta()
    # O nome e longo de proposito: `linha` colidia com o `for linha in ...` da
    # funcao aninhada que o le. Ver o teste da funcao aninhada em
    # `tests/test_portal.py`.
    assert "linha_do_resultado: int = 1" in fonte
    assert "buscar_dcp(pagina, guarda, numero, url, segundos," in fonte
    assert "linha_do_resultado)" in fonte


# ==========================================================================
# O paginador sabe quantas paginas tem, e o programa nunca perguntou
#
# 19/10/2026: 162 movimentacoes em 17 paginas; em 13/10 foram 207 em 21. As
# cinco linhas mostraram que sao instancias do mesmo processo e que a aberta e
# a de primeiro grau, o que explica telas diferentes e NAO explica a diferenca
# de numeros, porque movimentacao nao diminui.
#
# Enquanto a contagem for so a soma do que o programa visitou, "visitei 17
# paginas" e "havia 17 paginas" sao a mesma frase.
# ==========================================================================

def test_o_estado_do_paginador_e_lido_como_a_tela_o_mostra():
    from justica_mcp.dcp import estado_do_paginador

    class _QuadroComPaginador:
        def evaluate(self, js):
            return {"botoesDePagina": 5, "ultimoBotao": "17",
                    "textoDoPaginador": "Pagina 17 de 17",
                    "temProximo": True, "proximoHabilitado": False}

    estado = estado_do_paginador(_QuadroComPaginador())
    assert estado["botoesDePagina"] == 5
    assert estado["ultimoBotao"] == "17"


def test_paginador_ilegivel_nao_derruba_a_leitura():
    from justica_mcp.dcp import estado_do_paginador

    class _QuadroMudo:
        def evaluate(self, js):
            raise RuntimeError("janela fechou")

    assert estado_do_paginador(_QuadroMudo()) == {}


def test_o_relato_do_paginador_diz_o_que_a_tela_mostrava():
    from justica_mcp.dcp import relatar_o_paginador

    linha = relatar_o_paginador({
        "botoesDePagina": 5, "ultimoBotao": "17",
        "textoDoPaginador": "Pagina 17 de 17",
        "temProximo": True, "proximoHabilitado": False})
    assert "5 botao(oes) de pagina" in linha
    assert "o ultimo e '17'" in linha
    assert "proxima pagina desabilitada" in linha
    assert "Pagina 17 de 17" in linha

    assert "nao pode ser lido" in relatar_o_paginador({})


def test_proxima_pagina_habilitada_no_fim_e_dita():
    """Se o botao de proxima pagina continua habilitado quando a leitura
    terminou, havia mais pagina e a contagem esta curta."""
    from justica_mcp.dcp import relatar_o_paginador

    linha = relatar_o_paginador({
        "botoesDePagina": 5, "ultimoBotao": "17",
        "temProximo": True, "proximoHabilitado": True})
    assert "proxima pagina habilitada" in linha


def test_o_relato_do_paginador_passa_pelo_filtro():
    """Texto de paginador costuma ser numero, mas o filtro e a rede de
    seguranca e vale aqui como em todo lugar."""
    from justica_mcp.dcp import relatar_o_paginador

    linha = relatar_o_paginador(
        {"textoDoPaginador": "Processo 0000001-86.2013.8.19.0078"})
    assert "0000001" not in linha
    assert "<numero de processo>" in linha


def test_a_paginacao_relata_o_paginador_no_fim():
    """Guarda de fonte: a leitura tem de dizer o que a tela mostrava quando
    ela parou, e gravar a tela, senao a proxima duvida custa outra corrida."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.percorrer_as_paginas_de_movimentos)
    assert "estado_do_paginador(quadro)" in fonte
    assert "historico-percorrido" in fonte
    assert "len(acumulado)" in fonte


# ==========================================================================
# Dois consertos do que a corrida da integra expos, em 20/10/2026
#
# 1. No lote 2 a leitura do blob nao gravou NEM reportou erro. A leitura e uma
#    chamada que bloqueia, o Playwright sincrono roda sobre greenlets, e ela
#    devolve o controle ao laco principal: com a janela morrendo nesse
#    intervalo, o trecho nunca retoma e a recusa sai muda sobre a unica redea
#    que importava.
#
# 2. A integra e o lote de 25 documentos ficaram 900s sem nenhum aviso. O botao
#    virou `downloading` nos primeiros 60s e voltou ao normal. O portal comecou
#    e desistiu, e a espera seguiu 14 minutos olhando uma tela que ja tinha
#    respondido. Duas vezes, 12 minutos cada, do tempo do advogado.
# ==========================================================================

def test_a_leitura_do_blob_pela_metade_e_dita():
    from justica_mcp.dcp import recado_do_blob

    recado = recado_do_blob([{"blob_comecou": True, "blob_terminou": False}])
    assert "comecou e nao terminou" in recado
    assert "a janela morreu no meio dela" in recado


def test_a_leitura_que_terminou_bem_nao_vira_queixa():
    from justica_mcp.dcp import recado_do_blob

    assert recado_do_blob(
        [{"blob_comecou": True, "blob_terminou": True}]) == ""


def test_a_marca_da_leitura_e_posta_antes_e_tirada_depois():
    """E a unica coisa que sobrevive a janela morrer no meio da leitura."""
    from justica_mcp.dcp import escutar_descargas

    class _Baixado:
        suggested_filename = "Peca.pdf"
        url = "blob:https://www3.tjrj.jus.br/abc"

    class _PaginaQueMorreNoMeio:
        def __init__(self):
            self.ouvintes = {}

        def evaluate(self, js, pedido=None):
            raise RuntimeError("Target page, context or browser has been closed")

        def on(self, evento, funcao):
            self.ouvintes[evento] = funcao

        def remove_listener(self, evento, funcao):
            self.ouvintes.pop(evento, None)

    pagina = _PaginaQueMorreNoMeio()
    capturados = []
    escutar_descargas(pagina, capturados, lambda _b: "/destino/x.pdf")
    pagina.ouvintes["download"](_Baixado())

    # Aqui a leitura ERRA e termina, entao a marca de metade nao fica.
    assert capturados[0]["blob_comecou"] is True
    assert capturados[0]["blob_terminou"] is True
    assert "nao respondeu" in capturados[0]["erro_do_blob"]


def test_o_indicador_de_geracao_e_lido_da_tela():
    from justica_mcp.dcp import gerando_o_arquivo

    class _TelaGerando:
        def evaluate(self, js):
            return True

    class _TelaParada:
        def evaluate(self, js):
            return False

    class _TelaMorta:
        def evaluate(self, js):
            raise RuntimeError("fechou")

    assert gerando_o_arquivo(_TelaGerando()) is True
    assert gerando_o_arquivo(_TelaParada()) is False
    assert gerando_o_arquivo(_TelaMorta()) is False


class _JanelaComIndicador(_JanelaDaDescarga):
    """A janela mostra o indicador por algumas voltas e depois o esconde."""

    def __init__(self, voltas_com_indicador, fechada=False):
        super().__init__([], fechada=fechada)
        self._restam = voltas_com_indicador
        self.leituras_do_indicador = 0

    def evaluate(self, js):
        if "downloading" in js:
            self.leituras_do_indicador += 1
            if self._restam > 0:
                self._restam -= 1
                return True
            return False
        return []


def test_indicador_que_aparece_e_some_encerra_a_espera():
    """Esperar depois dele e esperar por nada."""
    from justica_mcp.dcp import esperar_a_descarga

    janela = _JanelaComIndicador(voltas_com_indicador=2)
    parada = esperar_a_descarga(janela, [], 600, recuo="")

    assert parada is not None
    assert "comecou a montar o arquivo e desistiu" in parada
    assert "nao traria o arquivo" in parada
    assert janela.voltas < 20, "nao esperou o prazo inteiro"


def test_indicador_que_nunca_apareceu_nao_encerra_nada_cedo():
    """Sem indicador nenhum, a espera e a de sempre: pode ser que o portal
    ainda nem tenha comecado."""
    from justica_mcp.dcp import esperar_a_descarga

    janela = _JanelaComIndicador(voltas_com_indicador=0)
    parada = esperar_a_descarga(janela, [], 1, recuo="")
    assert "Nenhum arquivo chegou" in parada


def test_a_espera_olha_o_indicador_a_cada_volta():
    """Guarda de fonte: olhar so no aviso de 20 em 20 segundos deixaria o
    indicador sumir sem ninguem ver."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.esperar_a_descarga)
    assert "gerando_o_arquivo(pagina)" in fonte
    assert (fonte.index("gerando_o_arquivo(pagina)")
            < fonte.index("proximo_aviso = agora + INTERVALO_DO_AVISO"))


# ==========================================================================
# Um documento por vez, que e o unico tamanho que este portal entrega
#
# Medido em 20/10/2026, mesmo processo, mesma corrida:
#
#   integra (35 documentos)          nenhum aviso de download em 900s
#   lote de 25 documentos, 300 pag.  nenhum aviso de download em 900s
#   lote de 10 documentos            aviso em 8s, janela morreu na leitura
#   1 documento de 131 paginas       11545434 bytes, gravado
#   1 documento de 2 paginas         60744 bytes, gravado
#
# Depois de cada download a janela do Visualizador morre, como a corrida dos
# lotes mostrou. Por isso o percurso recebe um jeito de reabri-la, e o indice e
# lido de novo a cada reabertura.
# ==========================================================================

def test_documento_ja_em_disco_e_reconhecido(tmp_path):
    from justica_mcp.dcp import ja_baixado

    assert ja_baixado(tmp_path, "proc", 1342) is None
    (tmp_path / "proc-pagina1342-Documento.pdf").write_bytes(b"%PDF")
    achado = ja_baixado(tmp_path, "proc", 1342)
    assert achado is not None and achado.endswith("Documento.pdf")


def test_arquivo_vazio_nao_conta_como_ja_baixado(tmp_path):
    """Arquivo de zero byte e download que comecou e nao andou. Pular por causa
    dele deixaria o buraco para sempre."""
    from justica_mcp.dcp import ja_baixado

    (tmp_path / "proc-pagina1342-Documento.pdf").write_bytes(b"")
    assert ja_baixado(tmp_path, "proc", 1342) is None


def test_pagina_parecida_nao_conta_como_ja_baixada(tmp_path):
    from justica_mcp.dcp import ja_baixado

    (tmp_path / "proc-pagina13420-Outro.pdf").write_bytes(b"%PDF")
    assert ja_baixado(tmp_path, "proc", 1342) is None


class _JanelaDoPercurso:
    """O Visualizador durante o percurso um a um: morre a cada download."""

    def __init__(self, paginas, morre_depois_de_baixar=True):
        self.paginas = list(paginas)
        self._morre = morre_depois_de_baixar
        self.fechada = False
        self.url = "https://www3.tjrj.jus.br/visproc/#/abc"

    def is_closed(self):
        return self.fechada


def _montar_percurso(monkeypatch, janela, baixados, paginas, falhar_em=()):
    """Troca as pecas que falam com o navegador por dubles."""
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "permitir_o_download_marcado", lambda *a: None)
    monkeypatch.setattr(dcp, "abrir_caixa_de_selecao", lambda *a: True)
    monkeypatch.setattr(dcp, "_paginas_do_indice",
                        lambda *a, **k: list(paginas))

    def _baixar(janela_atual, guarda, destino, chave, inicio, *resto):
        if inicio in falhar_em:
            raise dcp.DownloadIndisponivel("o portal nao entregou")
        from pathlib import Path
        caminho = Path(destino) / f"{chave}-pagina{inicio}-Doc.pdf"
        caminho.write_bytes(b"%PDF-1.7 conteudo")
        baixados.append(inicio)
        janela_atual.fechada = True  # a janela morre depois de cada download
        return str(caminho)

    monkeypatch.setattr(dcp, "baixar_uma_peca", _baixar)


def test_o_percurso_baixa_todos_reabrindo_a_janela(tmp_path, monkeypatch):
    from justica_mcp.dcp import baixar_um_a_um

    janela = _JanelaDoPercurso([1342, 1344, 1346])
    baixados, reaberturas = [], []
    _montar_percurso(monkeypatch, janela, baixados, [1342, 1344, 1346])

    def reabrir():
        reaberturas.append(1)
        nova = _JanelaDoPercurso([])
        return nova

    resposta = baixar_um_a_um(janela, _GuardaQueLibera(), tmp_path, "proc",
                              reabrir, segundos=1)

    assert baixados == [1342, 1344, 1346]
    assert len(resposta["arquivos"]) == 3
    assert len(reaberturas) == 2, "reabre entre um documento e o seguinte"
    assert resposta["falhas"] == []


def test_o_que_ja_esta_em_disco_e_pulado(tmp_path, monkeypatch):
    """Repetir o comando para terminar o que faltou e a instrucao que as
    recusas dao. Sem pular, ela custaria tudo de novo."""
    from justica_mcp.dcp import baixar_um_a_um

    (tmp_path / "proc-pagina1344-Doc.pdf").write_bytes(b"%PDF-1.7 antigo")
    janela = _JanelaDoPercurso([1342, 1344, 1346])
    baixados = []
    _montar_percurso(monkeypatch, janela, baixados, [1342, 1344, 1346])

    resposta = baixar_um_a_um(janela, _GuardaQueLibera(), tmp_path, "proc",
                              lambda: _JanelaDoPercurso([]), segundos=1)

    assert 1344 not in baixados
    assert resposta["pulados"] == [1344]
    assert len(resposta["arquivos"]) == 2


def test_documento_que_falha_nao_derruba_os_outros(tmp_path, monkeypatch):
    from justica_mcp.dcp import baixar_um_a_um

    janela = _JanelaDoPercurso([1342, 1344, 1346])
    baixados = []
    _montar_percurso(monkeypatch, janela, baixados, [1342, 1344, 1346],
                     falhar_em=(1344,))

    resposta = baixar_um_a_um(janela, _GuardaQueLibera(), tmp_path, "proc",
                              lambda: _JanelaDoPercurso([]), segundos=1)

    assert baixados == [1342, 1346]
    assert len(resposta["arquivos"]) == 2
    assert len(resposta["falhas"]) == 1
    assert "pagina 1344" in resposta["falhas"][0]


def test_visualizador_que_nao_reabre_interrompe_e_diz(tmp_path, monkeypatch):
    from justica_mcp.dcp import baixar_um_a_um

    janela = _JanelaDoPercurso([1342, 1344])
    baixados = []
    _montar_percurso(monkeypatch, janela, baixados, [1342, 1344])

    def reabrir():
        raise RuntimeError("o botao do Visualizador sumiu")

    resposta = baixar_um_a_um(janela, _GuardaQueLibera(), tmp_path, "proc",
                              reabrir, segundos=1)

    assert baixados == [1342]
    assert len(resposta["arquivos"]) == 1
    assert "nao reabriu" in resposta["falhas"][0]
    assert "nem chegaram a ser tentados" in resposta["falhas"][0]
    # O NOME da excecao nao basta. Em 20/10/2026 a corrida relatou
    # `TargetClosedError` e pronto, e nao deu para saber se tinha morrido a
    # aba, o contexto ou o navegador. A mensagem e as abas vivas dizem.
    assert "o botao do Visualizador sumiu" in resposta["falhas"][0]
    assert "ABAS VIVAS NO NAVEGADOR" in resposta["falhas"][0]


def test_indice_grande_demais_nao_comeca_sem_alguem_decidir(tmp_path, monkeypatch):
    """Baixar um a um leva um download por documento. Acima do teto isso vira
    horas, e nao comeca sozinho."""
    from justica_mcp.dcp import DownloadIndisponivel, baixar_um_a_um

    janela = _JanelaDoPercurso([])
    _montar_percurso(monkeypatch, janela, [], list(range(1, 400)))

    try:
        baixar_um_a_um(janela, _GuardaQueLibera(), tmp_path, "proc",
                       lambda: janela, segundos=1, teto=200)
    except DownloadIndisponivel as erro:
        assert "399 documentos" in str(erro)
        assert "teto de 200" in str(erro)
    else:
        raise AssertionError("deveria ter recusado")


# ==========================================================================
# A ABA DO PORTAL tambem pode morrer
#
# Eu tinha escrito em `baixar_um_a_um` que depois de cada download "a janela
# do Visualizador morre e e reaberta", e dei a aba do portal por viva. Em
# 20/10/2026 o reabrir morreu com `TargetClosedError` na terceira peca: a aba
# capturada no comeco da consulta tambem nao respondia mais. Suposicao minha,
# desmentida em campo.
# ==========================================================================


class _AbaQueMorre:
    """Aba que pode morrer, e que sabe quem sao as vizinhas."""

    def __init__(self, endereco, fechada=False, vizinhas=None):
        self.url = endereco
        self.fechada = fechada
        self.na_frente = False
        self._vizinhas = vizinhas

    @property
    def context(self):
        if self._vizinhas is None:
            raise AssertionError(
                "aba viva nao deve custar uma ida ao navegador")
        return _ContextoDeAbas([self] + list(self._vizinhas))

    def is_closed(self):
        return self.fechada

    def bring_to_front(self):
        self.na_frente = True

    def wait_for_timeout(self, _):
        if self.fechada:
            raise RuntimeError("TargetClosedError")


class _ContextoDeAbas:
    def __init__(self, abas):
        self.pages = list(abas)


def test_aba_viva_volta_sem_procurar_no_navegador():
    """Enquanto a aba segurada responde, ela E a certa: procurar outra seria
    gastar ida ao navegador para trocar o certo pelo mesmo."""
    from justica_mcp.dcp import aba_do_portal_viva

    aba = _AbaQueMorre("https://www3.tjrj.jus.br/portalservicos/#/consultar")
    assert aba_do_portal_viva(aba, 1) is aba


def test_aba_morta_e_trocada_pela_do_portal_que_esta_viva():
    from justica_mcp.dcp import aba_do_portal_viva

    viva = _AbaQueMorre(
        "https://www3.tjrj.jus.br/portalservicos/#/consultar/detalhes-processo")
    morta = _AbaQueMorre("https://www3.tjrj.jus.br/portalservicos/#/consultar",
                         fechada=True, vizinhas=[viva])
    achada = aba_do_portal_viva(morta, 1)
    assert achada is viva
    assert viva.na_frente, "a aba precisa estar na frente para aceitar clique"


def test_sem_aba_do_portal_viva_a_recusa_diz_que_abas_existem():
    """`TargetClosedError` sozinho nao distingue aba morta de navegador morto.
    A recusa precisa dizer o que sobrou aberto."""
    from justica_mcp.dcp import ConsultaIndisponivel, aba_do_portal_viva

    outra = _AbaQueMorre("https://www.tjrj.jus.br/inicio")
    morta = _AbaQueMorre("https://www3.tjrj.jus.br/portalservicos/#/consultar",
                         fechada=True, vizinhas=[outra])
    with pytest.raises(ConsultaIndisponivel) as erro:
        aba_do_portal_viva(morta, 1)
    assert "ABAS VIVAS NO NAVEGADOR" in str(erro.value)
    assert "www.tjrj.jus.br/inicio" in str(erro.value)


def test_navegador_inteiro_caido_e_dito_com_todas_as_letras():
    from justica_mcp.dcp import ConsultaIndisponivel, aba_do_portal_viva

    morta = _AbaQueMorre("https://www3.tjrj.jus.br/portalservicos/#/consultar",
                         fechada=True, vizinhas=[])
    with pytest.raises(ConsultaIndisponivel) as erro:
        aba_do_portal_viva(morta, 1)
    assert "o navegador inteiro caiu" in str(erro.value)


def test_o_endereco_da_aba_na_recusa_vai_sem_parametros():
    """E nos parametros que viajam identificador de cliente e numero de
    processo."""
    from justica_mcp.dcp import ConsultaIndisponivel, aba_do_portal_viva

    outra = _AbaQueMorre(
        "https://www.tjrj.jus.br/inicio?numeroProcesso=00000018620138190078")
    morta = _AbaQueMorre("https://www3.tjrj.jus.br/portalservicos/#/consultar",
                         fechada=True, vizinhas=[outra])
    with pytest.raises(ConsultaIndisponivel) as erro:
        aba_do_portal_viva(morta, 1)
    assert "00000018620138190078" not in str(erro.value)


def test_o_reabrir_procura_a_aba_do_portal_em_vez_de_reusar_a_capturada():
    """Guarda de fonte. Passar `pagina` direto para `abrir_visualizador` e
    exatamente o defeito de 20/10/2026, e e o que um `return` curto refaz."""
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    trecho = fonte.split("def reabrir_o_visualizador()")[1].split("resposta =")[0]
    assert "aba_do_portal_viva(pagina)" in trecho
    assert "abrir_visualizador(pagina," not in trecho


def test_a_recusa_nao_cai_quando_o_endereco_nao_pode_ser_lido():
    """`getattr(x, "url", "")` protege contra atributo que falta, nao contra
    leitura que levanta. Quando levanta, a excecao crua toma o lugar da
    explicacao, que e justamente o que a recusa existia para dar."""
    from justica_mcp.dcp import endereco_do_objeto

    class _QuadroMorto:
        @property
        def url(self):
            raise RuntimeError("TargetClosedError")

    texto = endereco_do_objeto(_QuadroMorto())
    assert "nao respondeu" in texto


def test_o_endereco_do_objeto_sai_sem_parametros():
    from justica_mcp.dcp import endereco_do_objeto

    class _Quadro:
        url = ("https://www3.tjrj.jus.br/portalservicos/#/consultar"
               "?numeroProcesso=00000018620138190078")

    texto = endereco_do_objeto(_Quadro())
    assert "00000018620138190078" not in texto
    assert "portalservicos" in texto


def test_a_recusa_do_botao_do_visualizador_usa_a_leitura_que_nao_levanta():
    """Guarda de fonte: a linha que explica a falha nao pode ser a linha que
    causa outra."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.abrir_visualizador)
    trecho = fonte.split("gravar_a_tela(quadro, \"recusa-botao-visualizador\")")[1]
    trecho = trecho.split("alvo = ")[0]
    assert "endereco_do_objeto(quadro)" in trecho
    assert "getattr(quadro" not in trecho


def test_o_percurso_nao_reabre_janela_que_continua_viva(tmp_path, monkeypatch):
    """Em 20/10/2026 os 33 documentos vieram na MESMA janela, sem reabertura
    nenhuma. Eu tinha escrito, e o programa chegou a imprimir, que ela morria
    depois de cada download: era generalizacao da corrida dos lotes, onde a
    janela morria em selecao grande, feita sem ter visto o caso de um
    documento."""
    from justica_mcp.dcp import baixar_um_a_um

    janela = _JanelaDoPercurso([1342, 1344, 1346])
    baixados, reaberturas = [], []
    _montar_percurso(monkeypatch, janela, baixados, [1342, 1344, 1346])

    from justica_mcp import dcp

    # A janela sobrevive, que e o que o portal fez em campo.
    def _baixar_sem_matar(janela_atual, guarda, destino, chave, inicio, *resto):
        caminho = tmp_path / f"{chave}-pagina{inicio}-Doc.pdf"
        caminho.write_bytes(b"%PDF-1.7 conteudo")
        baixados.append(inicio)
        return str(caminho)

    monkeypatch.setattr(dcp, "baixar_uma_peca", _baixar_sem_matar)

    resposta = baixar_um_a_um(janela, _GuardaQueLibera(), tmp_path, "proc",
                              lambda: reaberturas.append(1) or janela,
                              segundos=1)

    assert baixados == [1342, 1344, 1346]
    assert reaberturas == [], "janela viva nao se reabre"
    assert resposta["falhas"] == []


def test_o_programa_nao_anuncia_morte_de_janela_como_se_fosse_certa():
    """Guarda de fonte. A frase impressa dizia que a janela morria depois de
    cada download, e isso e falso. Anunciar como certo o que e contingencia
    manda o operador esperar o que nao vai acontecer."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.baixar_um_a_um)
    assert "morre e e reaberta" not in fonte
    assert "Se a janela do Visualizador morrer no meio" in fonte


# ==========================================================================
# O indice nao pode esconder o que ele descartou
#
# A auditoria da pasta em 20/10/2026 mostrou 624 folhas gravadas das quais
# 264 estavam contadas duas vezes, e 26 paginas numeradas pelo indice que nao
# estao em arquivo nenhum. O percurso tinha anunciado "35 documento(s) no
# indice" como se 35 fosse o indice inteiro: 35 era o que sobrava depois de um
# filtro mudo.
# ==========================================================================


class _ItemDoIndice:
    def __init__(self, inicio, com_marca=True):
        self.inicio = inicio
        self.com_marca = com_marca


def _indice_falso(monkeypatch, itens):
    from justica_mcp import dcp

    monkeypatch.setattr(
        dcp, "esperar_o_indice",
        lambda *a, **k: [(i.inicio, object(), object() if i.com_marca else None)
                         for i in itens])


def test_item_sem_caixa_de_marcacao_e_anunciado(monkeypatch, capsys):
    from justica_mcp.dcp import _paginas_do_indice

    _indice_falso(monkeypatch, [
        _ItemDoIndice(1342), _ItemDoIndice(1349, com_marca=False),
        _ItemDoIndice(1354),
    ])
    paginas = _paginas_do_indice(object(), 1)
    assert paginas == [1342, 1354]
    saida = capsys.readouterr().out
    assert "3 item(ns)" in saida
    assert "1 deles NAO tem caixa de marcacao" in saida
    assert "1349" in saida


def test_indice_inteiro_marcavel_tambem_e_dito(monkeypatch, capsys):
    """O numero tem de ser o do INDICE, e nao o do que sobrou do filtro."""
    from justica_mcp.dcp import _paginas_do_indice

    _indice_falso(monkeypatch, [_ItemDoIndice(1342), _ItemDoIndice(1344)])
    assert _paginas_do_indice(object(), 1) == [1342, 1344]
    assert "2 item(ns), todos com caixa de marcacao" in capsys.readouterr().out


def test_a_reabertura_nao_repete_o_relato_do_indice(monkeypatch, capsys):
    from justica_mcp.dcp import _paginas_do_indice

    _indice_falso(monkeypatch, [_ItemDoIndice(1342)])
    _paginas_do_indice(object(), 1, relatar=False)
    assert capsys.readouterr().out == ""


# ==========================================================================
# CENSO do indice
#
# O advogado confirmou em 20/10/2026 que o arquivo da pagina 1666 vai de 1666
# a 1676 e ENCERRA o documento. Entao o download esta certo, e o que falta na
# pasta sao certidoes de publicacao e atos ordinatorios que o programa nunca
# pediu: o buraco esta na leitura do indice.
# ==========================================================================


_CENSO_DE_CAMPO = {"rotulados": 58, "alternar": 41, "comNumero": 35,
                   "entrada": 347, "papel": 0, "matCaixa": 346,
                   "matPseudo": 0,
                   "moldes": {"AAAAAA 9": 5,
                              "AAAAAAAAA 9999999A99A9999A9A99A9999": 1}}


def test_o_censo_so_devolve_contagem_e_molde():
    """Nome de documento e conteudo do processo e nao sai em relato nenhum."""
    from justica_mcp.dcp import CHAVES_DO_CENSO, censo_do_indice

    class _Tela:
        def evaluate(self, _):
            return dict(_CENSO_DE_CAMPO, nomes=["Peticao Inicial"])

    censo = censo_do_indice(_Tela())
    assert set(censo) == set(CHAVES_DO_CENSO) | {"moldes"}
    assert all(isinstance(censo[c], int) for c in CHAVES_DO_CENSO)
    assert censo["moldes"] == _CENSO_DE_CAMPO["moldes"]


def test_o_molde_nao_carrega_letra_do_rotulo():
    """O molde troca TODO caractere que nao e algarismo por 'A'. Se uma letra
    sobrevivesse, o nome do documento comecaria a vazar pelo relato."""
    import re

    from justica_mcp.dcp import JS_DO_CENSO_DO_INDICE

    assert "replace(/[^0-9\\s]/g, 'A')" in JS_DO_CENSO_DO_INDICE
    assert re.search(r"moldes\[m\]", JS_DO_CENSO_DO_INDICE)


def test_o_censo_nao_levanta_quando_a_tela_nao_responde():
    from justica_mcp.dcp import CHAVES_DO_CENSO, censo_do_indice

    class _Morta:
        def evaluate(self, _):
            raise RuntimeError("TargetClosedError")

    censo = censo_do_indice(_Morta())
    assert all(censo[c] == 0 for c in CHAVES_DO_CENSO)
    assert censo["moldes"] == {}


def test_item_descartado_por_nao_comecar_com_numero_e_denunciado():
    """O numero do campo: 41 itens com rotulo 'Alternar', 35 com pagina
    legivel. Seis sumiram sem uma palavra."""
    from justica_mcp.dcp import relatar_o_censo

    junto = " ".join(relatar_o_censo(_CENSO_DE_CAMPO, 35))
    assert "6 item(ns) do indice" in junto
    assert "DESCARTADOS" in junto
    assert "'AAAAAA 9' x5" in junto
    # O molde do rotulo INTEIRO, porque o do primeiro termo so dizia que ele
    # nao era numero. Com o rotulo inteiro da para ver se a pagina esta nele.
    assert "rotulo inteiro" in junto
    assert "a pagina esta no rotulo" in junto


def test_o_censo_nao_soma_seletores_que_se_aninham():
    """231 caixas viraram 693 porque `mat-checkbox` contem um `input`. Somar
    seletor aninhado nao mede nada, e o numero errado saiu em campo."""
    from justica_mcp.dcp import relatar_o_censo

    junto = " ".join(relatar_o_censo(_CENSO_DE_CAMPO, 35))
    assert "693" not in junto
    assert "NAO se somam" in junto
    assert "input=347" in junto


def test_indice_todo_legivel_nao_gera_acusacao():
    from justica_mcp.dcp import relatar_o_censo

    linhas = relatar_o_censo(
        dict(_CENSO_DE_CAMPO, alternar=35, comNumero=35, moldes={}), 35)
    assert not any("ATENCAO" in linha for linha in linhas)


def test_o_percurso_imprime_o_censo(monkeypatch, capsys):
    from justica_mcp import dcp
    from justica_mcp.dcp import _paginas_do_indice

    _indice_falso(monkeypatch, [_ItemDoIndice(1342), _ItemDoIndice(1344)])
    monkeypatch.setattr(dcp, "censo_do_indice", lambda _: _CENSO_DE_CAMPO)
    _paginas_do_indice(object(), 1)
    saida = capsys.readouterr().out
    assert "input=347" in saida
    assert "6 item(ns) do indice" in saida


# ==========================================================================
# As LINHAS do indice
#
# O molde do rotulo inteiro, em 20/10/2026, derrubou a hipotese dos seis
# descartados: 'AAAAAA 9' x5 e 'AAAAAAAAA 9999999A99A9999A9A99A9999' x1. O
# segundo e, digito por digito, a numeracao unica (7-2-4-1-2-4). Sao a raiz da
# arvore e cinco nos de agrupamento, nao documentos.
#
# O numero que sobra: 58 elementos com rotulo contra centenas de caixas de
# marcacao. A maioria das linhas do indice nao tem rotulo acessivel.
# ==========================================================================

_LINHAS_DE_CAMPO = {"caixas": 347, "sobAlternar": 41, "foraDeAlternar": 306,
                    "comNumeroNoInicio": 306, "semLinha": 0, "formatos": 12,
                    "moldesDeLinha": {"9999 A AAAAAAAA AA AAAAAAAAAA": 120,
                                      "9999 A AAA": 40}}


def test_o_molde_do_rotulo_inteiro_mostra_a_numeracao_unica():
    """7-2-4-1-2-4 e a numeracao unica. Ver nela um documento perdido era o
    erro; o molde serve justamente para nao repeti-lo."""
    import re

    molde = "9999999A99A9999A9A99A9999"
    assert [len(g) for g in re.findall(r"9+", molde)] == [7, 2, 4, 1, 2, 4]


def test_o_censo_das_linhas_so_devolve_contagem_e_molde():
    from justica_mcp.dcp import CHAVES_DAS_LINHAS, censo_das_linhas

    class _Tela:
        def evaluate(self, _):
            return dict(_LINHAS_DE_CAMPO, textos=["Certidao de publicacao"])

    censo = censo_das_linhas(_Tela())
    assert set(censo) == set(CHAVES_DAS_LINHAS) | {"moldesDeLinha"}
    assert all(isinstance(censo[c], int) for c in CHAVES_DAS_LINHAS)


def test_o_censo_das_linhas_nao_levanta():
    from justica_mcp.dcp import CHAVES_DAS_LINHAS, censo_das_linhas

    class _Morta:
        def evaluate(self, _):
            raise RuntimeError("TargetClosedError")

    censo = censo_das_linhas(_Morta())
    assert all(censo[c] == 0 for c in CHAVES_DAS_LINHAS)
    assert censo["moldesDeLinha"] == {}


def test_linha_com_caixa_fora_de_alternar_e_denunciada():
    from justica_mcp.dcp import relatar_as_linhas

    junto = " ".join(relatar_as_linhas(_LINHAS_DE_CAMPO))
    assert "FORA de qualquer no 'Alternar': 306" in junto
    assert "comecando por algarismo: 306" in junto
    assert "o leitor do indice nunca olha para elas" in junto


def test_sem_linha_fora_de_alternar_nao_ha_acusacao():
    from justica_mcp.dcp import relatar_as_linhas

    linhas = relatar_as_linhas(
        dict(_LINHAS_DE_CAMPO, caixas=41, sobAlternar=41, foraDeAlternar=0,
             comNumeroNoInicio=0, formatos=0, moldesDeLinha={}))
    assert len(linhas) == 1
    assert "ATENCAO" not in linhas[0]


_CONTA_DE_CAMPO = {"marcadas": 340, "caixas": 347, "semLinha": 0,
                   "semNumero": 7}


def test_o_percurso_imprime_a_conta_do_leitor(monkeypatch, capsys):
    """Monitor, nao diagnostico: quantas caixas a tela tem e de quantas o
    leitor tirou pagina."""
    from justica_mcp import dcp
    from justica_mcp.dcp import _paginas_do_indice

    _indice_falso(monkeypatch, [_ItemDoIndice(1342), _ItemDoIndice(1344)])
    monkeypatch.setattr(dcp, "contagem_do_leitor", lambda _: _CONTA_DE_CAMPO)
    _paginas_do_indice(object(), 1)
    saida = capsys.readouterr().out
    assert "340 de 347 caixa(s) com pagina na linha" in saida
    assert "7 sem numero" in saida


def test_os_censos_so_saem_quando_o_leitor_pela_caixa_nao_acha_nada(
        monkeypatch, capsys):
    """Os censos acharam o defeito e o defeito foi consertado. Imprimi-los a
    cada corrida passou a anunciar como problema o que ja nao e, e a linha
    sobre "aqui estao as folhas que faltam" ficou FALSA no instante em que
    essas linhas passaram a ser lidas."""
    from justica_mcp import dcp
    from justica_mcp.dcp import _paginas_do_indice

    _indice_falso(monkeypatch, [_ItemDoIndice(1342)])
    monkeypatch.setattr(dcp, "censo_do_indice", lambda _: _CENSO_DE_CAMPO)
    monkeypatch.setattr(dcp, "censo_das_linhas", lambda _: _LINHAS_DE_CAMPO)

    monkeypatch.setattr(dcp, "contagem_do_leitor", lambda _: _CONTA_DE_CAMPO)
    _paginas_do_indice(object(), 1)
    com_leitor = capsys.readouterr().out
    assert "folhas que faltam" not in com_leitor
    assert "DESCARTADOS" not in com_leitor

    monkeypatch.setattr(dcp, "contagem_do_leitor",
                        lambda _: dict(_CONTA_DE_CAMPO, marcadas=0))
    _paginas_do_indice(object(), 1)
    sem_leitor = capsys.readouterr().out
    assert "DESCARTADOS" in sem_leitor
    assert "FORA de qualquer no 'Alternar'" in sem_leitor


# ==========================================================================
# O leitor do indice parte da CAIXA DE MARCACAO
#
# Medido em 20/10/2026: 347 linhas com caixa, 42 sob um no 'Alternar' e 305
# fora dele, as 305 comecando por algarismo. Pelo rotulo o leitor via 35.
# Baixava 35. O advogado apontou que as folhas que faltavam eram certidoes de
# publicacao e atos ordinatorios, e certidao e folha de arvore: nao tem no que
# abre e fecha, logo nao tem rotulo 'Alternar'.
# ==========================================================================


class _CaixaMarcada:
    def __init__(self, pagina):
        self._pagina = pagina

    def get_attribute(self, nome):
        from justica_mcp.dcp import MARCA_DA_PAGINA

        return str(self._pagina) if nome == MARCA_DA_PAGINA else None


class _TelaComCaixas:
    def __init__(self, paginas, quebra=False):
        self._paginas = list(paginas)
        self._quebra = quebra
        self.avaliou = 0

    def evaluate(self, _):
        self.avaliou += 1
        if self._quebra:
            raise RuntimeError("TargetClosedError")
        return {"marcadas": len(self._paginas), "caixas": len(self._paginas),
                "semLinha": 0, "semNumero": 0}

    def query_selector_all(self, seletor):
        from justica_mcp.dcp import ALVO_DAS_LINHAS_MARCAVEIS

        if seletor != ALVO_DAS_LINHAS_MARCAVEIS:
            return []
        return [_CaixaMarcada(p) for p in self._paginas]


def test_as_linhas_vem_pela_caixa_de_marcacao():
    from justica_mcp.dcp import linhas_marcaveis

    tela = _TelaComCaixas([1342, 1351, 1354])
    lidas = linhas_marcaveis(tela)
    assert [p for p, _ in lidas] == [1342, 1351, 1354]
    assert tela.avaliou == 1, "a arvore e marcada no navegador, uma vez"


def test_tela_que_nao_responde_devolve_lista_vazia():
    from justica_mcp.dcp import linhas_marcaveis

    assert linhas_marcaveis(_TelaComCaixas([1342], quebra=True)) == []


def test_o_indice_usa_a_caixa_e_nao_o_rotulo(monkeypatch):
    """Era aqui que 305 documentos sumiam."""
    from justica_mcp import dcp

    chamou_o_antigo = []
    monkeypatch.setattr(dcp, "itens_do_indice",
                        lambda _: chamou_o_antigo.append(1) or [])
    indice = dcp.indice_com_paginas(_TelaComCaixas([1342, 1351]))
    assert [t[0] for t in indice] == [1342, 1351]
    assert all(t[2] is not None for t in indice), "a caixa E a marca"
    assert not chamou_o_antigo, "pela caixa nao se cai no caminho do rotulo"


def test_sem_caixa_marcavel_o_caminho_do_rotulo_continua():
    """Trocar um indice pequeno por indice nenhum seria piorar."""
    from justica_mcp import dcp

    class _SemCaixa(_TelaComCaixas):
        def __init__(self):
            super().__init__([])

    class _Item:
        def get_attribute(self, _):
            return "Alternar 1342 - Documento"

        def query_selector_all(self, _):
            return []

    tela = _SemCaixa()
    original = dcp.itens_do_indice
    try:
        dcp.itens_do_indice = lambda _: [_Item()]
        indice = dcp.indice_com_paginas(tela)
    finally:
        dcp.itens_do_indice = original
    assert [t[0] for t in indice] == [1342]


def test_o_teto_do_percurso_diz_como_subir():
    from justica_mcp.dcp import DownloadIndisponivel, baixar_um_a_um

    janela = _JanelaDoPercurso([])
    import pytest as _p

    from justica_mcp import dcp

    monkey = _p.MonkeyPatch()
    try:
        monkey.setattr(dcp, "permitir_o_download_marcado", lambda *a: None)
        monkey.setattr(dcp, "abrir_caixa_de_selecao", lambda *a: True)
        monkey.setattr(dcp, "_paginas_do_indice",
                       lambda *a, **k: list(range(1, 348)))
        with _p.raises(DownloadIndisponivel) as erro:
            baixar_um_a_um(janela, _GuardaQueLibera(), ".", "proc",
                           lambda: janela, segundos=1, teto=200)
    finally:
        monkey.undo()
    assert "347 documentos" in str(erro.value)
    assert "um-a-um:347" in str(erro.value)


def test_o_comando_aceita_o_teto_no_proprio_documentos():
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    trecho = fonte.split('escolha.startswith("um-a-um:")')[1].split(
        'elif escolha.startswith("lote:")')[0]
    assert "teto=teto_do_percurso" in trecho
    assert "nao e um numero de" in trecho


# ==========================================================================
# O leitor do indice numa ARVORE DE VERDADE
#
# Em 21/10/2026 o leitor novo marcou 305 das 347 caixas. As 42 que faltaram sao
# exatamente os nos que TEM FILHOS: com os filhos abertos, o `textContent` do
# no devolve o indice inteiro, e o numero da pagina deixa de abrir o texto.
# Entre esses nos esta o documento de uma folha so que traz o seguinte junto,
# como as paginas 1356 e 1493 mostraram em disco, entao perde-los nao e
# detalhe.
# ==========================================================================

ARVORE_DO_INDICE = """<!doctype html><html lang="pt-BR"><head>
<meta charset="utf-8"><title>Indice</title></head><body>
<mat-tree>
  <mat-nested-tree-node>
    <div class="mat-tree-node">
      <button aria-label="Alternar 1356 - Peticao">expand_more</button>
      <mat-checkbox><input type="checkbox" id="pai"></mat-checkbox>
      <span>1356 - Peticao Inicial</span>
    </div>
    <div role="group">
      <mat-tree-node class="mat-tree-node">
        <mat-checkbox><input type="checkbox" id="filho"></mat-checkbox>
        <span>1357 - Anexo da peticao</span>
      </mat-tree-node>
    </div>
  </mat-nested-tree-node>
  <mat-tree-node class="mat-tree-node">
    <mat-checkbox><input type="checkbox" id="folha"></mat-checkbox>
    <span>1351 - Certidao de publicacao de ato ordinatorio</span>
  </mat-tree-node>
  <mat-tree-node class="mat-tree-node">
    <mat-checkbox><input type="checkbox" id="semnumero"></mat-checkbox>
    <span>Volume 1</span>
  </mat-tree-node>
</mat-tree>
</body></html>"""


def _ler_arvore_em_navegador(html):
    """Roda o leitor do indice num Chromium de verdade."""
    import tempfile
    from pathlib import Path as _P

    from playwright.sync_api import sync_playwright

    from justica_mcp.dcp import linhas_marcaveis

    executavel = _navegador_de_teste()
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = _P(pasta) / "indice.html"
        arquivo.write_text(html, encoding="utf-8")
        with sync_playwright() as p:
            navegador = p.chromium.launch(executable_path=executavel,
                                          args=["--no-sandbox"])
            try:
                pagina = navegador.new_page()
                pagina.goto(arquivo.as_uri())
                lidas = linhas_marcaveis(pagina)
                return [(n, c.get_attribute("id")) for n, c in lidas]
            finally:
                navegador.close()


@semNavegadorDcp
def test_na_arvore_de_verdade_o_no_com_filhos_tambem_e_lido():
    lidas = _ler_arvore_em_navegador(ARVORE_DO_INDICE)
    assert lidas == [(1356, "pai"), (1357, "filho"), (1351, "folha")], (
        "o no com filhos, o filho dele e a folha solta, todos pela caixa")


@semNavegadorDcp
def test_na_arvore_de_verdade_linha_sem_numero_fica_de_fora():
    """'Volume 1' e no de agrupamento, nao documento: a pagina nao abre o
    texto da linha."""
    paginas = [n for n, _ in _ler_arvore_em_navegador(ARVORE_DO_INDICE)]
    assert 1 not in paginas


@semNavegadorDcp
def test_o_no_com_filhos_nao_herda_a_pagina_do_filho():
    """Se o leitor usasse `textContent`, o pai leria o indice inteiro e o
    numero do filho poderia acabar no lugar do dele."""
    lidas = dict((c, n) for n, c in _ler_arvore_em_navegador(ARVORE_DO_INDICE))
    assert lidas["pai"] == 1356
    assert lidas["filho"] == 1357


def test_o_leitor_do_indice_nao_usa_textContent_cru():
    """Guarda de fonte, da mesma familia da que existe para a lista de
    resultado: foi `textContent` que perdeu as 42 linhas com filho."""
    from justica_mcp.dcp import JS_DAS_LINHAS_MARCAVEIS

    assert "nodeType === 3" in JS_DAS_LINHAS_MARCAVEIS
    assert "textContent" not in JS_DAS_LINHAS_MARCAVEIS
    assert "removeAttribute" in JS_DAS_LINHAS_MARCAVEIS


# ==========================================================================
# O PADRAO tem de apontar para o caminho que entrega
#
# Medido em 20/10/2026, no mesmo processo e na mesma corrida:
#
#   integra (35 documentos)          nada em 900s
#   lote de 25 documentos, 300 pag.  nada em 900s
#   1 documento de 131 paginas       gravado
#
# O padrao `auto` tentava a integra e caia para os lotes: os dois caminhos que
# nunca foram vistos entregar. Quem rodasse o comando sem saber do `um-a-um`
# gastava meia hora e nao levava arquivo nenhum.
#
# A desistencia do portal, que existe desde 20/10/2026, nao salva nesse caso:
# ela so dispara quando o indicador de geracao CHEGA A APARECER, e na integra
# ele nunca apareceu.
# ==========================================================================


def _trecho_do_padrao():
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    depois = fonte.split('elif escolha.startswith("lotes")')[1]
    padrao = depois.split("\n        else:\n")[1]
    return padrao.split("except DownloadIndisponivel as exc:")[0]


def test_o_padrao_baixa_um_documento_por_vez():
    trecho = _trecho_do_padrao()
    assert "baixar_um_a_um as _um_a_um" in trecho
    assert "_um_a_um(" in trecho


def test_o_padrao_nao_aposta_mais_na_integra_nem_nos_lotes():
    trecho = _trecho_do_padrao()
    assert "baixar_integra(" not in trecho
    assert "baixar_em_lotes(" not in trecho


def test_a_integra_e_os_lotes_continuam_disponiveis_de_proposito():
    """Nada foi tirado: o que mudou foi a aposta do padrao. Quem quiser tentar
    a integra pede a integra."""
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    assert "baixar_integra(" in fonte
    assert "baixar_em_lotes(" in fonte


def test_o_padrao_respeita_o_teto_de_documentos():
    """`auto` e o padrao: ele nao pode comecar horas de download sozinho. Sem
    teto passado, vale o da funcao, e a recusa diz como subi-lo."""
    trecho = _trecho_do_padrao()
    assert "teto=" not in trecho.split("_um_a_um(")[1].split(")")[0]


def test_o_padrao_diz_na_tela_o_que_escolheu_e_por_que():
    """Mudanca de padrao que nao se anuncia e mudanca que ninguem percebe."""
    trecho = _trecho_do_padrao()
    assert "um download por documento" in trecho
    assert "20/10/2026" in trecho
    assert "--documentos integra" in trecho


def test_a_ajuda_do_comando_nao_promete_mais_a_integra_como_padrao():
    import inspect

    from justica_mcp import cli

    fonte = inspect.getsource(cli.main)
    trecho = fonte.split('cp.add_argument("--documentos"')[1][:600]
    assert "integra se nao ha copia" not in trecho
    assert "um download por documento" in trecho


# ==========================================================================
# PECA QUE CAI DENTRO DA ANTERIOR
#
# Medido em 20/10/2026: quatro pecas eram subconjunto exato da anterior, sempre
# com a mesma pagina final, somando 264 folhas repetidas de 624. O documento de
# uma folha so traz o seguinte inteiro junto.
#
# O percurso AVISA e baixa assim mesmo. Pular seria mais rapido, e a conteneza
# aqui e INFERIDA da faixa de paginas: ninguem leu o conteudo das duas para
# comparar. Se a inferencia errar uma vez, falta uma peca numa pasta que nao
# mostra buraco nenhum, porque a anterior cobre a faixa. Falta invisivel e o
# pior resultado possivel deste programa.
# ==========================================================================

def pdf_com_textos(textos):
    """Um PDF minimo e valido, uma folha por texto. Texto vazio = folha sem
    camada de texto, que e o que uma folha digitalizada parece."""
    objetos = []
    n_paginas = len(textos)
    ids_paginas = [3 + 2 * i for i in range(n_paginas)]
    objetos.append(b"<</Type/Catalog/Pages 2 0 R>>")
    kids = b" ".join(b"%d 0 R" % i for i in ids_paginas)
    objetos.append(b"<</Type/Pages/Kids[" + kids + b"]/Count %d>>" % n_paginas)
    for i, texto in enumerate(textos):
        conteudo_id = ids_paginas[i] + 1
        objetos.append(
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents %d 0 R"
            b"/Resources<</Font<</F1 %d 0 R>>>>>>" % (conteudo_id, 3 + 2 * n_paginas))
        if texto:
            escapado = texto.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            fluxo = ("BT /F1 12 Tf 72 720 Td (%s) Tj ET" % escapado).encode("latin-1")
        else:
            fluxo = b""
        objetos.append(b"<</Length %d>>stream\n" % len(fluxo) + fluxo + b"\nendstream")
    objetos.append(b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>")

    saida = bytearray(b"%PDF-1.4\n")
    posicoes = []
    for numero, corpo in enumerate(objetos, start=1):
        posicoes.append(len(saida))
        saida += b"%d 0 obj" % numero + corpo + b"endobj\n"
    inicio_xref = len(saida)
    saida += b"xref\n0 %d\n" % (len(objetos) + 1)
    saida += b"0000000000 65535 f \n"
    for pos in posicoes:
        saida += b"%010d 00000 n \n" % pos
    saida += (b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n"
              % (len(objetos) + 1, inicio_xref))
    return bytes(saida)


def _percurso_que_grava_folhas(monkeypatch, tmp_path, janela, baixados,
                               paginas, folhas_por_peca):
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "permitir_o_download_marcado", lambda *a: None)
    monkeypatch.setattr(dcp, "abrir_caixa_de_selecao", lambda *a: True)
    monkeypatch.setattr(dcp, "_paginas_do_indice",
                        lambda *a, **k: list(paginas))

    def _baixar(janela_atual, guarda, destino, chave, inicio, *resto):
        from pathlib import Path as _P

        caminho = _P(destino) / f"{chave}-pagina{inicio}-Doc.pdf"
        folhas = folhas_por_peca.get(inicio, 1)
        caminho.write_bytes(pdf_com_textos(["folha com texto aqui"] * folhas))
        baixados.append(inicio)
        return str(caminho)

    monkeypatch.setattr(dcp, "baixar_uma_peca", _baixar)


def test_a_peca_contida_e_avisada_e_baixada_assim_mesmo(tmp_path, monkeypatch,
                                                        capsys):
    from justica_mcp.dcp import baixar_um_a_um

    janela = _JanelaDoPercurso([])
    baixados = []
    # 1356 com tres folhas cobre 1356 a 1358; 1357 cai dentro dela.
    _percurso_que_grava_folhas(monkeypatch, tmp_path, janela, baixados,
                               [1356, 1357, 1488], {1356: 3, 1357: 2, 1488: 1})

    resposta = baixar_um_a_um(janela, _GuardaQueLibera(), tmp_path, "proc",
                              lambda: janela, segundos=1)

    assert baixados == [1356, 1357, 1488], "nenhuma peca deixou de ser baixada"
    assert resposta["repetidas"] == [1357]
    saida = capsys.readouterr().out
    assert "cai dentro do que ja veio (coberto ate 1358)" in saida
    assert "a conteneza e inferida da faixa, nao do conteudo" in saida
    assert "[REPETICAO] 1 peca(s)" in saida


def test_peca_que_apenas_encosta_nao_e_avisada(tmp_path, monkeypatch, capsys):
    """1342 com duas folhas cobre 1342 e 1343. 1344 comeca onde a outra acaba e
    nao esta dentro dela: avisar aqui seria alarme falso em todo processo."""
    from justica_mcp.dcp import baixar_um_a_um

    janela = _JanelaDoPercurso([])
    _percurso_que_grava_folhas(monkeypatch, tmp_path, janela, [],
                               [1342, 1344], {1342: 2, 1344: 2})
    resposta = baixar_um_a_um(janela, _GuardaQueLibera(), tmp_path, "proc",
                              lambda: janela, segundos=1)
    assert resposta["repetidas"] == []
    assert "REPETICAO" not in capsys.readouterr().out


def test_o_que_ja_estava_em_disco_tambem_conta_na_cobertura(tmp_path,
                                                            monkeypatch):
    """Repetir o comando nao pode perder o aviso: a peca pulada tambem cobre
    paginas."""
    from justica_mcp.dcp import baixar_um_a_um

    (tmp_path / "proc-pagina1356-Doc.pdf").write_bytes(
        pdf_com_textos(["folha com texto aqui"] * 3))
    janela = _JanelaDoPercurso([])
    _percurso_que_grava_folhas(monkeypatch, tmp_path, janela, [],
                               [1356, 1357], {1357: 2})
    resposta = baixar_um_a_um(janela, _GuardaQueLibera(), tmp_path, "proc",
                              lambda: janela, segundos=1)
    assert resposta["pulados"] == [1356]
    assert resposta["repetidas"] == [1357]


def test_arquivo_que_nao_abre_nao_derruba_o_percurso(tmp_path, monkeypatch):
    """Perder um aviso e aceitavel; perder o percurso por causa dele, nao."""
    from justica_mcp.dcp import _ate_onde_vai

    ruim = tmp_path / "nao-e-pdf.pdf"
    ruim.write_bytes(b"isto nao e um PDF")
    assert _ate_onde_vai(str(ruim), 1356, 1300) == 1300


def test_o_percurso_nao_pula_peca_por_inferencia():
    """Peca contida e BAIXADA, salvo opcao expressa do advogado.

    Pular por faixa inferida poria falta INVISIVEL na pasta, porque a peca
    anterior cobre o buraco, e falta invisivel e o pior resultado possivel
    deste programa.

    Ate 04/11/2026 este teste exigia que nao houvesse `continue` nenhum no
    bloco, e quebrou quando a opcao `sem-contidos` voltou (secao 7.5 da
    auditoria). A regra nao mudou: por OMISSAO nada e pulado. O que mudou e
    que agora existe um caminho de pulo, e ele precisa estar guardado por
    duas condicoes ao mesmo tempo, a opcao expressa e a faixa inteira ja em
    disco. Guardar "nenhum continue" era guardar menos do que a regra.
    """
    import ast
    import inspect
    import textwrap

    from justica_mcp import dcp

    fonte = textwrap.dedent(inspect.getsource(dcp.baixar_um_a_um))
    arvore = ast.parse(fonte)

    # Por omissao nunca se pula.
    assert inspect.signature(dcp.baixar_um_a_um).parameters[
        "pular_contidos"].default is False

    bloco = None
    for no in ast.walk(arvore):
        if isinstance(no, ast.If) and "inicio <= coberto_ate" in ast.unparse(no.test):
            bloco = no
            break
    assert bloco is not None, "o bloco da peca contida sumiu"
    assert "repetidas.append" in ast.unparse(bloco)

    saidas = [n for n in ast.walk(bloco) if isinstance(n, ast.Continue)]
    for saida in saidas:
        guardas = [n for n in ast.walk(bloco)
                   if isinstance(n, ast.If)
                   and saida in list(ast.walk(n))
                   and n is not bloco]
        condicoes = " ".join(ast.unparse(g.test) for g in guardas)
        assert "pular_contidos" in condicoes, (
            "pulo sem a opcao expressa do advogado: " + condicoes)
        assert "faixa_toda_coberta" in condicoes, (
            "pulo sem conferir a faixa INTEIRA; foi esse o defeito de 30/10: "
            + condicoes)


# ==========================================================================
# O QUE A TELA DO PROCESSO OFERECE, e o que esta leitura aproveita
#
# Relato de estrutura da tela real, 21/10/2026. Ele desmentiu o que eu
# supunha: os tres unicos rotulos que a leitura generica acha na tela inteira
# sao "Destinatario:", "Data da remessa:" e "Prazo:", e eles NAO sao a capa.
# A capa mora na secao "Descricao Detalhada", onde esta leitura nao acha nada.
#
# A tela tambem oferece secoes que ninguem estava lendo, e uma delas e material
# de prazo: "Historico de Mandados", tabela de nove colunas com data de envio,
# data de recebimento e data de devolucao.
# ==========================================================================

SECOES_DA_TELA_REAL = [
    ("h4", "Descrição Detalhada"),
    ("h4", "Todos os Personagens"),
    ("h4", "Lista de Alterações / Exclusões Personagens"),
    ("h4", "Histórico de Mandados"),
    ("h4", "Petições Pendentes de Análise ou Juntada"),
    ("h4", "Visualização de documentos do processo eletrônico"),
    ("h4", "Visualização Detalhada dos Autos do Processo"),
    ("h4", "Informações da Migração"),
    ("h4", "Mensagem Processo do PJe"),
    ("h4", "Aviso"),
]


def test_as_secoes_nao_lidas_nomeiam_a_capa():
    """A capa esta em 'Descricao Detalhada' e nao e lida. Quem abre o arquivo
    precisa ver isso escrito, nao deduzir de um total baixo."""
    from justica_mcp.dcp import secoes_nao_lidas

    nao_lidas = secoes_nao_lidas(SECOES_DA_TELA_REAL)
    assert "Descrição Detalhada" in nao_lidas
    assert "Petições Pendentes de Análise ou Juntada" in nao_lidas
    assert "Informações da Migração" in nao_lidas


def test_o_que_a_leitura_cobre_fica_fora_das_nao_lidas():
    from justica_mcp.dcp import secoes_nao_lidas

    nao_lidas = secoes_nao_lidas(SECOES_DA_TELA_REAL)
    assert "Todos os Personagens" not in nao_lidas
    assert "Histórico de Mandados" not in nao_lidas


def test_secao_que_e_passagem_para_outra_tela_nao_conta_como_nao_lida():
    """'Visualizacao Detalhada dos Autos' e botao para o Visualizador, nao dado
    a ler nesta tela. Lista-la como pendencia seria alarme permanente."""
    from justica_mcp.dcp import secoes_nao_lidas

    nao_lidas = secoes_nao_lidas(SECOES_DA_TELA_REAL)
    assert "Visualização Detalhada dos Autos do Processo" not in nao_lidas
    assert "Aviso" not in nao_lidas


def test_a_conferencia_e_por_bloco_e_nao_uma_bandeira_so():
    """A bandeira unica custava nos dois sentidos: fazia desconfiar das partes
    e das movimentacoes, que SAO lidas por cabecalho e rotulo conferidos, e nao
    apontava a capa, que e a unica errada."""
    from justica_mcp.dcp import _leitura_vazia

    conferido = _leitura_vazia()["leitura"]["conferido"]
    assert conferido["partes"] is True
    assert conferido["mandados"] is True
    assert conferido["movimentacoes"] is True
    assert conferido["principais"] is False


def test_o_recado_diz_por_que_a_capa_nao_vale():
    from justica_mcp.dcp import _leitura_vazia

    recado = _leitura_vazia()["leitura"]["o_que_nao_foi_conferido"]
    # A ORIENTACAO MUDOU EM 29/10/2026, e a mudanca e o conserto.
    #
    # Ate aqui o recado mandava procurar a capa do primeiro grau na secao
    # "Descricao Detalhada", e este teste guardava essa frase. A tela real
    # mostrou que o titulo aparece DEZ vezes, dentro de `div#modal-geral`, e e
    # o cabecalho de uma janela por movimento: a orientacao mirava errado.
    #
    # O que o recado diz agora e util de verdade: quais sao os rotulos da capa
    # de cada grau, para quem conferir saber o que procurar.
    assert "Descricao Detalhada" not in recado
    assert "capa do segundo grau tem" in recado
    assert "a do primeiro tem" in recado
    assert "Nao use `principais` como capa" in recado


def test_o_resumo_de_terminal_avisa_que_a_capa_nao_vale():
    from justica_mcp.dcp import _leitura_vazia, resumo_seguro

    dados = _leitura_vazia()
    dados["estrutura"]["secoes_nao_lidas"] = ["Descrição Detalhada"]
    junto = " ".join(resumo_seguro(dados))
    assert "mandados: 0" in junto
    assert "NAO aproveita" in junto
    # A redacao mudou em 28/10/2026, quando o veredicto da capa passou a olhar
    # para o que foi lido: "conferida" virou "reconhecida", porque reconhecer
    # os rotulos nao e conferir os valores. O que este teste guarda continua
    # sendo o mesmo: o resumo de terminal avisa quando a capa nao vale.
    assert "`principais` (a capa) NAO foi reconhecida" in junto
    assert "ATENCAO: " in junto


def test_o_historico_de_mandados_casa_pela_primeira_coluna():
    """O proprio portal escreve 'Central Destinataria' numa copia da tabela e
    'Central Destinaria' noutra. Casar por um cabecalho que o portal escreve de
    dois jeitos e casar com um deles so."""
    from justica_mcp.dcp import JS_DA_TELA_DO_PROCESSO

    bloco = JS_DA_TELA_DO_PROCESSO.split("const mandados = [];")[1].split(
        "const folhas =")[0]
    codigo = "\n".join(linha for linha in bloco.splitlines()
                       if not linha.strip().startswith("//"))
    assert "cabecalho[0] !== 'numero do mandado'" in codigo
    assert "cabecalho[1] !==" not in codigo, (
        "casar pela segunda coluna casaria com uma das duas grafias so")


TELA_COM_MANDADOS = """<!doctype html><html lang="pt-BR"><head>
<meta charset="utf-8"><title>Processo</title></head><body>
<h4>Todos os Personagens</h4>
<table><tr><th>Tipo</th><th>Personagem</th></tr>
  <tr><td>Autor</td><td>Fulano de Tal</td></tr>
  <tr><td>Reu</td><td>Beltrano Sociedade Anonima</td></tr>
</table>
<h4>Histórico de Mandados</h4>
<table><tr>
  <th>Número do Mandado</th><th>Nome da Central Destinatária</th>
  <th>Data de Envio do Documento</th><th>Status</th></tr>
  <tr><td>2024.001</td><td>Central de Buzios</td>
      <td>10/03/2024</td><td>Devolvido</td></tr>
</table>
<h4>Histórico de Mandados</h4>
<table><tr>
  <th>Número do Mandado</th><th>Nome da Central Destinária</th>
  <th>Data de Envio do Documento</th><th>Status</th></tr>
  <tr><td>2024.002</td><td>Central da Capital</td>
      <td>11/03/2024</td><td>Cumprido</td></tr>
</table>
</body></html>"""


def _extrair_em_navegador(html):
    import tempfile
    from pathlib import Path as _P

    from playwright.sync_api import sync_playwright

    from justica_mcp.dcp import extrair

    executavel = _navegador_de_teste()
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = _P(pasta) / "processo.html"
        arquivo.write_text(html, encoding="utf-8")
        with sync_playwright() as p:
            navegador = p.chromium.launch(executable_path=executavel,
                                          args=["--no-sandbox"])
            try:
                pagina = navegador.new_page()
                pagina.goto(arquivo.as_uri())
                return extrair(pagina)
            finally:
                navegador.close()


@semNavegadorDcp
def test_na_tela_de_verdade_os_mandados_saem_das_duas_grafias():
    """O portal escreve 'Central Destinataria' numa copia da tabela e
    'Central Destinaria' noutra. As duas sao Historico de Mandados."""
    dados = _extrair_em_navegador(TELA_COM_MANDADOS)
    numeros = [m.get("Número do Mandado") for m in dados["mandados"]]
    assert numeros == ["2024.001", "2024.002"]


@semNavegadorDcp
def test_na_tela_de_verdade_o_mandado_carrega_as_datas():
    """Data de envio, de recebimento e de devolucao sao material de prazo, e
    nao estavam sendo lidas por ninguem."""
    dados = _extrair_em_navegador(TELA_COM_MANDADOS)
    primeiro = dados["mandados"][0]
    assert primeiro["Data de Envio do Documento"] == "10/03/2024"
    assert primeiro["Status"] == "Devolvido"


@semNavegadorDcp
def test_na_tela_de_verdade_a_tabela_de_partes_nao_vira_mandado():
    """As duas leituras casam por cabecalho, e os cabecalhos sao outros."""
    dados = _extrair_em_navegador(TELA_COM_MANDADOS)
    assert [p["tipo"] for p in dados["partes"]] == ["Autor", "Reu"]
    assert all("Tipo" not in m for m in dados["mandados"])


@semNavegadorDcp
def test_na_tela_de_verdade_a_secao_nao_lida_e_apontada():
    dados = _extrair_em_navegador(TELA_COM_MANDADOS)
    nao_lidas = dados["estrutura"]["secoes_nao_lidas"]
    assert "Todos os Personagens" not in nao_lidas
    assert "Histórico de Mandados" not in nao_lidas


# ==========================================================================
# A PONTE EM PEDACOS
#
# A travessia de uma vez so derrubou a corrida de 21/10/2026 no documento 65 de
# 340, depois de passar um arquivo de 24.708.073 bytes por uma mensagem JSON
# unica. O que caiu foi o PROCESSO NODE do Playwright, com
# `SyntaxError: Unexpected end of JSON input` dentro do analisador de mensagens
# dele, seguido de dezenas de `socket.send() raised exception` do lado de ca.
#
# O conserto nao depende de saber que limite foi atingido: nenhuma mensagem
# precisa ser grande.
# ==========================================================================


def test_a_ponte_atravessa_em_varias_fatias():
    from justica_mcp.dcp import ler_o_blob

    conteudo = bytes(i % 251 for i in range(10_000))
    pagina = _PaginaComBlob(conteudo=conteudo)
    lido = ler_o_blob(pagina, "blob:x", pedaco=1000)
    assert lido["bytes"] == conteudo, "byte a byte, em dez fatias"
    assert pagina.fatias == 10


def test_a_ponte_e_fechada_no_fim():
    """O `Uint8Array` fica na memoria da janela ate alguem o soltar, e o
    percurso abre esta ponte uma vez por documento."""
    from justica_mcp.dcp import ler_o_blob

    pagina = _PaginaComBlob(conteudo=b"%PDF-1.7 documento")
    ler_o_blob(pagina, "blob:x")
    assert pagina.fechou


def test_a_ponte_e_fechada_mesmo_quando_a_travessia_falha():
    from justica_mcp.dcp import ler_o_blob

    class _MorreNaFatia(_PaginaComBlob):
        def evaluate(self, js, pedido=None):
            from justica_mcp.dcp import JS_DA_PONTE_PEDACO

            if js is JS_DA_PONTE_PEDACO:
                raise RuntimeError("TargetClosedError")
            return super().evaluate(js, pedido)

    pagina = _MorreNaFatia(conteudo=b"%PDF-1.7 documento")
    lido = ler_o_blob(pagina, "blob:x")
    assert "parou de responder na travessia" in lido["erro"]
    assert pagina.fechou


def test_travessia_pela_metade_nao_se_disfarca_de_inteira():
    """Parcial nunca se disfarca de inteiro: e a regra deste projeto desde o
    primeiro dia, e aqui ela vale byte a byte."""
    from justica_mcp.dcp import ler_o_blob

    class _MenteNoTamanho(_PaginaComBlob):
        def evaluate(self, js, pedido=None):
            from justica_mcp.dcp import JS_DA_PONTE_ABRIR

            saida = super().evaluate(js, pedido)
            if js is JS_DA_PONTE_ABRIR and isinstance(saida, dict):
                saida["tamanho"] = len(self._conteudo) * 2
            return saida

    lido = ler_o_blob(_MenteNoTamanho(conteudo=b"x" * 100), "blob:x")
    # O que importa e nao devolver conteudo e DIZER quanto veio de quanto. Se a
    # janela acaba antes (pedaco fora do conteudo) ou se a conta nao fecha no
    # fim, as duas recusas servem: o que nao pode e voltar bytes.
    assert "bytes" not in lido
    assert "100 de 200" in lido["erro"]


def test_a_travessia_nao_vira_laco_infinito():
    from justica_mcp.dcp import TETO_DE_PEDACOS, ler_o_blob

    pagina = _PaginaComBlob(conteudo=b"y" * 10_000)
    ler_o_blob(pagina, "blob:x", pedaco=1)
    assert pagina.fatias == TETO_DE_PEDACOS


def test_a_fatia_e_pequena_perto_do_que_derrubou_o_driver():
    """33 MB numa mensagem so derrubaram o driver. A fatia tem de ser uma
    fracao disso."""
    from justica_mcp.dcp import PEDACO_DA_PONTE

    assert PEDACO_DA_PONTE <= 8 * 1024 * 1024
    assert PEDACO_DA_PONTE >= 1024 * 1024


# ==========================================================================
# PULAR UM DOCUMENTO QUE DERRUBA O NAVEGADOR INTEIRO
#
# 21/10/2026, duas corridas seguidas, o MESMO documento: a pagina 781. Na
# primeira, depois de baixar 65 documentos; na segunda, depois de so PULAR esses
# 65, sem baixar nada. Entao nao e cansaco acumulado da sessao: e aquele
# documento.
#
# E o que caiu nao foi a aba nem a janela do Visualizador. A recusa trouxe
# "ABAS VIVAS NO NAVEGADOR: nenhuma (o navegador inteiro caiu)", que foi
# exatamente a pergunta que a instrumentacao de 20/10 existia para responder.
#
# Sem um jeito de pular, a corrida nunca passa dali: o que ja esta em disco e
# pulado e ela chega no 781 de novo, toda vez.
# ==========================================================================


def test_a_pagina_pedida_e_pulada_e_nao_entra_na_pasta(tmp_path, monkeypatch,
                                                       capsys):
    from justica_mcp.dcp import baixar_um_a_um

    janela = _JanelaDoPercurso([])
    baixados = []
    _montar_percurso(monkeypatch, janela, baixados, [779, 781, 782])

    resposta = baixar_um_a_um(janela, _GuardaQueLibera(), tmp_path, "proc",
                              lambda: janela, segundos=1, pular=[781])

    assert 781 not in baixados, "o documento que derruba nao e pedido"
    assert resposta["pulados_a_pedido"] == [781]
    saida = capsys.readouterr().out
    assert "PULADO a pedido. Nao esta na pasta." in saida
    assert "[BURACO CONHECIDO] 1 documento(s)" in saida


def test_pulado_a_pedido_nao_se_confunde_com_ja_esta_em_disco(tmp_path,
                                                              monkeypatch):
    """Sao coisas opostas: um ja esta na pasta, o outro NUNCA vai estar. Juntar
    os dois na mesma contagem esconderia um buraco."""
    from justica_mcp.dcp import baixar_um_a_um

    (tmp_path / "proc-pagina779-Doc.pdf").write_bytes(b"%PDF-1.7 antigo")
    janela = _JanelaDoPercurso([])
    _montar_percurso(monkeypatch, janela, [], [779, 781])

    resposta = baixar_um_a_um(janela, _GuardaQueLibera(), tmp_path, "proc",
                              lambda: janela, segundos=1, pular=[781])
    assert resposta["pulados"] == [779]
    assert resposta["pulados_a_pedido"] == [781]


def test_a_recusa_diz_que_repetir_para_no_mesmo_ponto(tmp_path, monkeypatch):
    """Sem isso o operador repete o comando a noite inteira e para sempre no
    mesmo documento."""
    from justica_mcp.dcp import baixar_um_a_um

    janela = _JanelaDoPercurso([781, 782])
    _montar_percurso(monkeypatch, janela, [], [781, 782])

    def reabrir():
        raise RuntimeError("o navegador morreu")

    resposta = baixar_um_a_um(janela, _GuardaQueLibera(), tmp_path, "proc",
                              reabrir, segundos=1)
    falha = resposta["falhas"][0]
    assert "O NAVEGADOR INTEIRO CAIU no documento anterior (pagina 781)" in falha
    assert "Repetir o comando vai parar no mesmo ponto" in falha
    assert "--pular 781" in falha


def test_a_lista_de_pular_aceita_virgula_e_recusa_o_resto():
    from justica_mcp.portal import _paginas_pedidas

    assert _paginas_pedidas("781") == (781,)
    assert _paginas_pedidas("781, 1342;99") == (99, 781, 1342)
    assert _paginas_pedidas("781,781") == (781,)
    assert _paginas_pedidas(None) == ()
    assert _paginas_pedidas("abc,781") == (781,), "o que nao e pagina sai fora"
    assert _paginas_pedidas("0") == (), "pagina zero nao existe no indice"


def test_pular_chega_aos_dois_caminhos_do_percurso():
    """TODO caminho que corre o percurso aceita `--pular`.

    Senao o operador descobre na terceira corrida que a opcao so vale num
    deles, e repete o comando achando que pulou o documento que derruba o
    navegador.

    Ate 04/11/2026 este teste CONTAVA duas ocorrencias de
    `pular=paginas_a_pular`, que era como se dizia "nos dois caminhos" quando
    havia dois. A escada trouxe um terceiro, que tambem respeita a opcao, e a
    contagem acusou algo que estava certo. Contar ocorrencias e guardar o
    numero de caminhos; a regra e que NENHUM fique de fora. Agora o teste
    acha as chamadas na arvore e exige a opcao em cada uma, entao caminho
    novo ja nasce coberto.
    """
    import ast
    import inspect
    import textwrap

    from justica_mcp import portal

    arvore = ast.parse(textwrap.dedent(inspect.getsource(portal._consultar_dcp)))
    chamadas = [n for n in ast.walk(arvore)
                if isinstance(n, ast.Call)
                and ast.unparse(n.func).split(".")[-1].endswith("um_a_um")]
    assert chamadas, "o percurso documento a documento sumiu do caminho do DCP"
    sem_pular = [ast.unparse(c)[:90] for c in chamadas
                 if "pular" not in {p.arg for p in c.keywords}]
    assert not sem_pular, (
        f"{len(sem_pular)} caminho(s) do percurso ignoram --pular: {sem_pular}")


# --------------------------------------------------------------------------
# Mais de uma linha com o mesmo numero: o advogado precisa saber.
#
# No Portal de Servicos do Rio de Janeiro isso e corriqueiro. Havendo
# Apelacao Civel ou Agravo de Instrumento, a busca devolve uma linha por grau
# ou serventia, cada uma com historico proprio. O programa ja sabia disso e
# ja escolhia a linha certa conferindo digito por digito, mas so IMPRIMIA o
# aviso na linha de comando: pela ferramenta do servidor, a informacao se
# perdia e a leitura de uma linha chegava como se fosse a do processo todo.

def test_buscar_aceita_relato_e_o_preenche():
    import inspect

    from justica_mcp.dcp import buscar

    assert "relato" in inspect.signature(buscar).parameters
    fonte = inspect.getsource(buscar)
    assert "relato.update(aberto)" in fonte, (
        "o relato precisa receber o que a lista de resultado disse")


def test_a_consulta_do_servidor_avisa_sobre_as_outras_linhas():
    import inspect

    from justica_mcp.portal import _capturar_dcp

    fonte = inspect.getsource(_capturar_dcp)
    assert "relato=da_lista" in fonte
    assert '"outros_registros"' in fonte
    # O aviso precisa dizer que a leitura e de UMA linha. Sem essa frase, o
    # numero sozinho nao impede a conclusao errada.
    assert "leitura de UMA delas" in fonte


def test_uma_linha_so_nao_gera_aviso():
    """Aviso em todo processo viraria ruido, e ruido se aprende a ignorar."""
    import inspect

    from justica_mcp.portal import _capturar_dcp

    fonte = inspect.getsource(_capturar_dcp)
    assert "if linhas and linhas > 1:" in fonte


# --------------------------------------------------------------------------
# Escolher QUAL linha abrir.
#
# Em 27/10/2026 a consulta autenticada funcionou pela primeira vez e abriu a
# primeira das cinco linhas, que era o primeiro grau. A que interessava era a
# Apelacao Civel de 2026, na quinta. O programa sempre soube escolher linha,
# pela linha de comando; faltava a ferramenta do servidor poder pedir.

def test_a_ferramenta_aceita_escolher_a_linha():
    from justica_mcp.tools import ConsultaAutenticadaInput

    campo = ConsultaAutenticadaInput.model_fields["linha"]
    assert campo.default == 1, "abrir a primeira continua sendo o padrao"
    entrada = ConsultaAutenticadaInput(numero="0000001-86.2013.8.19.0078", linha=5)
    assert entrada.linha == 5


def test_a_linha_atravessa_ate_a_busca():
    """Guarda do caminho inteiro.

    Sao quatro saltos entre a ferramenta e a busca. Quebrando um, a escolha
    do advogado e silenciosamente ignorada e ele recebe a primeira linha
    achando que pediu a quinta, que e pior do que receber um erro.
    """
    import inspect

    from justica_mcp.portal import _capturar_dcp, consultar_processo_estruturado

    assert "linha" in inspect.signature(consultar_processo_estruturado).parameters
    assert "linha" in inspect.signature(_capturar_dcp).parameters
    assert "linha=linha" in inspect.getsource(_capturar_dcp)
    assert "linha=linha" in inspect.getsource(consultar_processo_estruturado)


def test_o_aviso_ensina_a_escolher_outra():
    import inspect

    from justica_mcp.portal import _capturar_dcp

    fonte = inspect.getsource(_capturar_dcp)
    assert "`linha`" in fonte
    # E precisa lembrar do custo: cada repeticao autentica de novo.
    assert "custa uma tentativa" in fonte


# --------------------------------------------------------------------------
# Moldura do portal nao e processo sem movimentacao.
#
# `abrir_o_processo_da_lista` devolve "clicado" logo apos o clique, sem
# comprovar chegada. Nao montando a tela de detalhes, o leitor extrai o que
# ha: menu lateral, cabecalho, janelas de aviso. Em 27/10/2026 isso chegou ao
# advogado como "nenhuma parte, nenhuma movimentacao e nenhum dado de capa".
#
# Processo dado como vazio e da mesma familia de processo dado como
# inexistente: prazo perdido.

def test_tela_nao_confirmada_vira_falha_de_navegacao():
    import inspect

    from justica_mcp.portal import _capturar_dcp

    fonte = inspect.getsource(_capturar_dcp)
    assert 'get("tela_do_processo_confirmada") is False' in fonte
    assert 'guardado["erro"]' in fonte
    # O recado precisa negar a leitura errada, e nao so relatar o fato.
    assert "NAO significa processo sem movimentacao" in fonte
    # E precisa dizer onde esta a prova, senao consertar custa outra
    # autenticacao.
    assert "telas" in fonte


def test_os_dois_campos_de_confirmacao_nao_sao_confundidos():
    """Um diz se a NAVEGACAO chegou; o outro, se a LEITURA foi conferida.

    A ferramenta do servidor olhava so o segundo, e por isso devolvia como
    leitura valida uma tela que nunca foi a do processo.
    """
    import inspect

    from justica_mcp import tools

    fonte = inspect.getsource(tools)
    assert "confirmada_em_tela_real" in fonte
    assert "tela_do_processo_confirmada" in fonte, (
        "o campo da navegacao precisa ser citado aqui, nem que seja no "
        "comentario que separa os dois, para ninguem confundi-los de novo")


# --------------------------------------------------------------------------
# O quadro do conteudo tem mais de um endereco.
#
# Conferido em tela gravada: no registro de primeiro grau o quadro e
# `.../consultaprocessual/...`; no de segundo grau e
# `.../ejud/ConsultaProcesso.aspx`. Com uma marca so, o segundo caso nao
# achava quadro nenhum e a leitura caia na pagina de fora, que e a casca do
# portal. Saia com zero partes e zero movimentacoes, e chegou ao advogado
# como se o processo estivesse vazio, em 27/10/2026.

def test_as_duas_formas_do_quadro_sao_reconhecidas():
    from justica_mcp.dcp import MARCAS_DO_QUADRO

    def reconhece(endereco):
        return any(m in endereco.lower() for m in MARCAS_DO_QUADRO)

    assert reconhece("https://www3.tjrj.jus.br/ejud/ConsultaProcesso.aspx")
    assert reconhece("https://www3.tjrj.jus.br/consultaprocessual/qualquer")
    # A casca do portal NAO pode ser confundida com o conteudo: foi ela que
    # o leitor leu, e dela nao sai processo nenhum.
    assert not reconhece(
        "https://www3.tjrj.jus.br/portalservicos/#/consproc/consultaportal")


def test_o_nome_antigo_continua_valendo():
    """Outro codigo importa `MARCA_DO_QUADRO`; quebrar isso seria gratuito."""
    from justica_mcp.dcp import MARCA_DO_QUADRO, MARCAS_DO_QUADRO

    assert MARCA_DO_QUADRO in MARCAS_DO_QUADRO


def test_o_endereco_do_quadro_confirma_a_chegada():
    import inspect

    from justica_mcp.portal import _ler_a_tela_do_dcp

    fonte = inspect.getsource(_ler_a_tela_do_dcp)
    assert "MARCAS_DO_QUADRO" in fonte, (
        "sem esta prova, o segundo grau da chegada por nao confirmada com o "
        "processo inteiro diante do programa")


# ---------------------------------------------------------------------------
# A tabela de documentos do segundo grau
#
# Lida na tela real em 27/10/2026, em `www3.tjrj.jus.br/ejud/ConsultaProcesso.aspx`,
# gravada com `--gravar-telas`. O que a tela mostrou:
#
#   - dez tabelas, 64 linhas, e a unica com nome e a das partes (`.tab-bord`,
#     dentro de `div#listaPersonagens`);
#   - procurar "movimenta" em id, classe, rotulo ou texto devolveu ZERO
#     elemento: esta tela nao nomeia a tabela de andamentos;
#   - oito ancoras cujo texto comeca em "Integra do(a)", todas dentro de `td`,
#     em x=31, de y=1088 a y=1193, de quinze em quinze pixels: duas de
#     "Despacho Peco dia para julgamento virtual", cinco de "Despacho Mero
#     expediente" e uma de "Acordao".
#
# A ORDEM DAS COLUNAS nao foi observada, e por isso nao esta escrita no
# programa. Os dois moldes abaixo existem para provar justamente isso: a mesma
# tabela, com as colunas em ordens diferentes, tem de sair igual.
# ---------------------------------------------------------------------------

def _tela_do_segundo_grau(ordem):
    """A tabela de documentos, com as colunas na ordem pedida.

    `ordem` e uma sequencia de "documento", "data" e "descricao". Nenhum
    numero de processo entra aqui: a tela de verdade tem um, este molde nao
    precisa dele para nada.
    """
    linhas = [
        ("05/09/2026", "Despacho Mero expediente"),
        ("12/09/2026", "Despacho Peco dia para julgamento virtual"),
        ("19/09/2026", "Acordao"),
    ]
    celulas_por_linha = []
    for data, descricao in linhas:
        celula = {
            "documento": f'<td><a href="/ejud/doc.aspx?x=1">Integra do(a) '
                         f'{descricao}</a></td>',
            "data": f"<td>{data}</td>",
            "descricao": f"<td>{descricao}</td>",
        }
        celulas_por_linha.append("".join(celula[c] for c in ordem))
    corpo = "".join(f"<tr>{c}</tr>" for c in celulas_por_linha)
    return ("<!doctype html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
            "<title>Consulta de processo</title></head><body>"
            "<table><tr><td>Orgao julgador:</td><td>Decima Camara</td></tr></table>"
            f"<table>{corpo}</table>"
            "</body></html>")


@semNavegador
def test_a_tabela_de_documentos_do_segundo_grau_e_lida():
    """O historico do segundo grau vinha pela metade: a tela nao tem o botao
    'Todos Os Movimentos', nao tem `app-movimento`, e nenhuma tabela dela diz
    'movimenta'. O marcador e a palavra do proprio portal, 'Integra do(a)'."""
    dados = _ler_em_navegador(_tela_do_segundo_grau(
        ("documento", "data", "descricao")))
    movimentos = dados["movimentacoes"]
    assert len(movimentos) == 3, movimentos
    assert [m["data"] for m in movimentos] == [
        "05/09/2026", "12/09/2026", "19/09/2026"]
    assert movimentos[2]["descricao"] == "Acordao"
    assert all(m["origem"].startswith("tabela de documentos do segundo grau")
               for m in movimentos)


@semNavegador
def test_a_ordem_das_colunas_nao_muda_a_leitura():
    """A ordem das colunas desta tabela NAO foi observada em campo. Por isso a
    leitura nao pode depender dela: quem decide o papel de cada celula e a
    forma do conteudo, nao a posicao."""
    def sem_posicao(dados):
        return [(m["data"], m["descricao"],
                 [d["rotulo"] for d in m.get("documentos") or []])
                for m in dados["movimentacoes"]]

    primeira = _ler_em_navegador(_tela_do_segundo_grau(
        ("documento", "data", "descricao")))
    segunda = _ler_em_navegador(_tela_do_segundo_grau(
        ("data", "descricao", "documento")))
    terceira = _ler_em_navegador(_tela_do_segundo_grau(
        ("descricao", "documento", "data")))
    assert sem_posicao(primeira) == sem_posicao(segunda) == sem_posicao(terceira)
    assert len(sem_posicao(primeira)) == 3


@semNavegador
def test_o_documento_da_linha_e_listado_com_rotulo_e_endereco():
    """Listado, nunca aberto nem baixado: e o mesmo contrato do e-SAJ."""
    dados = _ler_em_navegador(_tela_do_segundo_grau(
        ("documento", "data", "descricao")))
    documentos = dados["movimentacoes"][0]["documentos"]
    assert len(documentos) == 1
    assert documentos[0]["rotulo"].startswith("Integra do(a)")
    assert documentos[0]["endereco"].endswith("/ejud/doc.aspx?x=1")
    assert dados["totais"]["documentos_listados"] == 3


@semNavegador
def test_a_descricao_nao_vira_o_rotulo_da_ancora_quando_ha_coluna_propria():
    dados = _ler_em_navegador(_tela_do_segundo_grau(
        ("documento", "data", "descricao")))
    for movimento in dados["movimentacoes"]:
        assert not movimento["descricao"].startswith("Integra")


@semNavegador
def test_sem_coluna_de_texto_o_rotulo_da_ancora_vira_a_descricao():
    """Descricao vazia seria pior que o rotulo: o rotulo da ancora e conteudo
    da tela, e e ele que diz 'Despacho' e 'Acordao'."""
    html = ("<!doctype html><html><head><meta charset=\"utf-8\"></head><body>"
            "<table><tr><td><a href=\"/ejud/doc.aspx?x=9\">"
            "Integra do(a) Acordao</a></td><td>19/09/2026</td></tr></table>"
            "</body></html>")
    dados = _ler_em_navegador(html)
    assert dados["movimentacoes"] == [
        {"data": "19/09/2026", "hora": "",
         "descricao": "Integra do(a) Acordao",
         "origem": "tabela de documentos do segundo grau, data celula_irma",
         "documentos": [{"rotulo": "Integra do(a) Acordao",
                         "endereco": "/ejud/doc.aspx?x=9"}]}]


@semNavegador
def test_a_forma_das_colunas_e_relatada_sem_conteudo_de_processo():
    """A ordem que eu nao vi sai no relato, para poder ser conferida contra a
    tela em vez de continuar suposta."""
    dados = _ler_em_navegador(_tela_do_segundo_grau(
        ("documento", "data", "descricao")))
    lidas = dados["estrutura"]["colunas_dos_documentos"]
    assert len(lidas) == 1
    assert lidas[0]["linhas_lidas"] == 3
    assert lidas[0]["forma_por_coluna"]["0"] == {"documento": 3}
    assert lidas[0]["forma_por_coluna"]["1"] == {"data": 3}
    assert lidas[0]["forma_por_coluna"]["2"] == {"texto": 3}


@semNavegador
def test_a_linha_de_cabecalho_nao_vira_movimentacao():
    html = ("<!doctype html><html><head><meta charset=\"utf-8\"></head><body>"
            "<table><tr><th>Documento</th><th>Data</th></tr>"
            "<tr><td><a href=\"/ejud/doc.aspx?x=3\">Integra do(a) Despacho</a>"
            "</td><td>01/10/2026</td></tr></table></body></html>")
    dados = _ler_em_navegador(html)
    assert len(dados["movimentacoes"]) == 1
    assert dados["movimentacoes"][0]["data"] == "01/10/2026"


@semNavegador
def test_duas_linhas_iguais_nao_sao_deduplicadas():
    """A deduplicacao das passadas genericas e por data+descricao. Cinco
    despachos de 'Mero expediente' existem nesta tela de verdade; apagar o
    segundo seria apagar andamento."""
    html = ("<!doctype html><html><head><meta charset=\"utf-8\"></head><body>"
            "<table>"
            "<tr><td><a href=\"/ejud/d.aspx?x=1\">Integra do(a) Despacho</a></td>"
            "<td>01/10/2026</td><td>Mero expediente</td></tr>"
            "<tr><td><a href=\"/ejud/d.aspx?x=2\">Integra do(a) Despacho</a></td>"
            "<td>01/10/2026</td><td>Mero expediente</td></tr>"
            "</table></body></html>")
    dados = _ler_em_navegador(html)
    assert len(dados["movimentacoes"]) == 2


@semNavegador
def test_tela_sem_ancora_de_integra_nao_muda_de_comportamento():
    """A quarta passada so vale onde o marcador existe. Onde nao existe, as
    passadas genericas continuam sendo as unicas, como sempre foram."""
    dados = _ler_em_navegador(TELA_DE_EXEMPLO)
    assert dados["estrutura"]["colunas_dos_documentos"] == []
    assert all(not m["origem"].startswith("tabela de documentos do segundo grau")
               for m in dados["movimentacoes"])


# REMOVIDO EM 28/10/2026: `test_o_botao_ausente_nao_vira_aviso_de_historico_incompleto`.
#
# Ele exigia que a ferramenta dissesse, na tela do segundo grau, que o botao
# "nao existe nesta tela, e nao precisa existir: o historico veio da tabela de
# documentos". Escrevi os dois, o comportamento e o teste, no mesmo dia.
#
# Os dois estavam errados. A tela TEM o comando: e um icone com o titulo
# "Listar Todos os Movimentos", e atras dele ha 52 movimentos. O teste nao
# protegia uma regra, protegia um defeito, e enquanto ele passasse o defeito
# nao podia ser consertado.
#
# O que entra no lugar e o seu avesso, logo abaixo: sem botao E sem icone, a
# ferramenta avisa e proibe a conclusao errada.


def test_sem_tabela_de_documentos_o_aviso_de_incompleto_continua():
    """O aviso nao pode sumir da tela que de fato esconde o historico."""
    from justica_mcp.dcp import mostrar_todos_os_movimentos

    class _Quadro:
        url = "https://www3.tjrj.jus.br/"

        def evaluate(self, _js):
            return {"pares": [], "partes": [], "tabelas": [], "familias": {},
                    "rotulosCandidatos": [], "secoes": [], "botoes": [],
                    "diagnostico": {}, "caixasDeMovimentacao": [],
                    "movimentacoes": [], "movimentosDoComponente": []}

        def query_selector_all(self, _s):
            return []

        def query_selector(self, _s):
            return None

    relato = mostrar_todos_os_movimentos(_Quadro(), _Guarda())
    assert "pode estar incompleto" in relato["situacao"]


@semNavegador
def test_andamento_fora_da_tabela_de_documentos_nao_se_perde():
    """A tabela de documentos nao e, por construcao, o historico inteiro: ela
    e a tabela que tem ancora de documento. Andamento sem documento anexado
    pode morar em outro lugar da tela, e descarta-lo seria entregar o pedaco
    como se fosse o todo."""
    html = ("<!doctype html><html><head><meta charset=\"utf-8\"></head><body>"
            "<table><tr><td><a href=\"/ejud/d.aspx?x=1\">Integra do(a) Acordao"
            "</a></td><td>19/09/2026</td><td>Acordao</td></tr></table>"
            "<table><tr><td>02/08/2026</td><td>Conclusos ao relator</td></tr>"
            "</table></body></html>")
    dados = _ler_em_navegador(html)
    assinaturas = [(m["data"], m["descricao"]) for m in dados["movimentacoes"]]
    assert ("19/09/2026", "Acordao") in assinaturas
    assert ("02/08/2026", "Conclusos ao relator") in assinaturas
    assert dados["estrutura"]["fora_da_tabela_de_documentos"] == 1


@semNavegador
def test_o_mesmo_andamento_nao_entra_duas_vezes_por_duas_origens():
    """A linha da tabela de documentos tambem casa com a segunda passada
    generica, que ve a celula de data. Ela nao pode sair duplicada."""
    dados = _ler_em_navegador(_tela_do_segundo_grau(
        ("documento", "data", "descricao")))
    assinaturas = [(m["data"], m["descricao"]) for m in dados["movimentacoes"]]
    assert len(assinaturas) == len(set(assinaturas)) == 3
    assert dados["estrutura"]["fora_da_tabela_de_documentos"] == 0


# ---------------------------------------------------------------------------
# A FORMA de verdade da tabela de documentos do segundo grau
#
# Lida na tela gravada de 27/10/2026 com o recorte por faixa vertical:
#
#   <table>    y=1042
#     <tbody>  y=1042
#       <tr>   y=1042      UMA linha
#         <td> y=1042      UMA celula
#           <b>  y=1058
#           <a>  y=1088    oito ancoras, de quinze em quinze pixels
#
# Nao sao oito linhas: sao oito linhas de TEXTO numa celula so. A primeira
# versao desta leitura, escrita com a tabela ainda nao observada, lia por linha
# e devolveria um registro com oito documentos pendurados.
# ---------------------------------------------------------------------------

TELA_DOS_DOCUMENTOS_NUMA_CELULA = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"><title>Resultado da consulta processual</title></head>
<body><span><table><tbody><tr><td>
  <b>Documentos</b>
  05/09/2026 <a href="/ejud/d.aspx?x=1">Integra do(a) Despacho Mero expediente</a>
  12/09/2026 <a href="/ejud/d.aspx?x=2">Integra do(a) Despacho Mero expediente</a>
  19/09/2026 <a href="/ejud/d.aspx?x=3">Integra do(a) Acordao</a>
</td></tr></tbody></table></span></body></html>"""


@semNavegador
def test_oito_documentos_numa_celula_viram_oito_registros():
    """A unidade e a ANCORA, e nao a linha: numa celula so, cada documento
    continua sendo um registro."""
    dados = _ler_em_navegador(TELA_DOS_DOCUMENTOS_NUMA_CELULA)
    movimentos = dados["movimentacoes"]
    assert len(movimentos) == 3, movimentos
    assert [m["data"] for m in movimentos] == [
        "05/09/2026", "12/09/2026", "19/09/2026"]
    assert [len(m["documentos"]) for m in movimentos] == [1, 1, 1]
    assert movimentos[2]["documentos"][0]["endereco"].endswith("x=3")


@semNavegador
def test_a_data_solta_ao_lado_do_link_e_encontrada_e_a_origem_dita():
    dados = _ler_em_navegador(TELA_DOS_DOCUMENTOS_NUMA_CELULA)
    for movimento in dados["movimentacoes"]:
        assert movimento["origem"].endswith("data antes"), movimento["origem"]
    lida = dados["estrutura"]["colunas_dos_documentos"][0]
    assert lida["documentos"] == 3
    assert lida["de_onde_veio_a_data"]["antes"] == 3
    assert lida["de_onde_veio_a_data"]["nao_achada"] == 0


@semNavegador
def test_a_data_de_um_documento_nao_vaza_para_o_seguinte():
    """Esta e a falha que a leitura por vizinhanca pode ter: o trecho antes de
    uma ancora inclui o texto que vem depois da anterior. Ele para no link
    anterior, e por isso cada documento fica com a SUA data."""
    dados = _ler_em_navegador(TELA_DOS_DOCUMENTOS_NUMA_CELULA)
    datas = [m["data"] for m in dados["movimentacoes"]]
    assert len(set(datas)) == 3


@semNavegador
def test_documento_sem_data_nenhuma_entra_e_diz_que_nao_tem():
    """Descartar por falta de data apagaria prova que a tela mostrou. O
    documento existe, foi visto, e sai dizendo que a data nao foi achada."""
    html = ("<!doctype html><html><head><meta charset=\"utf-8\"></head><body>"
            "<table><tr><td><b>Documentos</b>"
            "<a href=\"/ejud/d.aspx?x=7\">Integra do(a) Acordao</a>"
            "</td></tr></table></body></html>")
    dados = _ler_em_navegador(html)
    assert len(dados["movimentacoes"]) == 1
    assert dados["movimentacoes"][0]["data"] == ""
    assert dados["movimentacoes"][0]["origem"].endswith("data nao_achada")
    lida = dados["estrutura"]["colunas_dos_documentos"][0]
    assert lida["de_onde_veio_a_data"]["nao_achada"] == 1


@semNavegador
def test_a_data_depois_do_link_tambem_e_achada():
    html = ("<!doctype html><html><head><meta charset=\"utf-8\"></head><body>"
            "<table><tr><td>"
            "<a href=\"/ejud/d.aspx?x=8\">Integra do(a) Acordao</a> 19/09/2026"
            "</td></tr></table></body></html>")
    dados = _ler_em_navegador(html)
    assert dados["movimentacoes"][0]["data"] == "19/09/2026"
    assert dados["movimentacoes"][0]["origem"].endswith("data depois")


@semNavegador
def test_na_tabela_de_verdade_a_data_vem_da_celula_irma():
    """O outro formato continua valendo: uma ancora por linha, data em celula
    propria. Os dois saem iguais."""
    dados = _ler_em_navegador(_tela_do_segundo_grau(
        ("documento", "data", "descricao")))
    movimentos = dados["movimentacoes"]
    assert len(movimentos) == 3
    assert [m["data"] for m in movimentos] == [
        "05/09/2026", "12/09/2026", "19/09/2026"]
    for movimento in movimentos:
        assert movimento["origem"].endswith("data celula_irma")
    lida = dados["estrutura"]["colunas_dos_documentos"][0]
    assert lida["de_onde_veio_a_data"]["celula_irma"] == 3
    assert lida["linhas_sem_documento"] == 0


# ---------------------------------------------------------------------------
# O veredicto da capa olha para o que foi lido
#
# Ate 27/10/2026 ele era uma CONSTANTE. Na consulta ao segundo grau daquele
# dia a frase "nao use `principais` como capa" saiu impressa embaixo de trinta
# rotulos lidos, e entre eles Classe, Assunto, Localizacao, Orgao Julgador e
# Relator, que sao a capa. O aviso desmentia uma leitura que funcionou.
# ---------------------------------------------------------------------------

CAPA_DO_SEGUNDO_GRAU = {
    "Classe": "Apelacao", "Assunto": "Rescisao contratual",
    "Localizacao": "Capital", "Orgao Julgador": "Primeira Camara",
    "Relator": "Fulano de Tal", "Fase Atual": "Concluso",
}

# Os tres rotulos achados em 21/10/2026, que sao de outro bloco da tela.
CAPA_QUE_NAO_E_CAPA = {
    "Destinatario": "Fulano", "Data da remessa": "01/10/2026",
    "Prazo": "15 dias",
}


def test_a_capa_com_os_rotulos_certos_e_reconhecida():
    from justica_mcp.dcp import veredicto_da_capa

    reconhecida, explicacao = veredicto_da_capa(CAPA_DO_SEGUNDO_GRAU)
    assert reconhecida is True
    assert "Nao use" not in explicacao
    assert "classe" in explicacao


def test_a_capa_que_nao_e_capa_continua_recusada():
    from justica_mcp.dcp import veredicto_da_capa

    reconhecida, explicacao = veredicto_da_capa(CAPA_QUE_NAO_E_CAPA)
    assert reconhecida is False
    assert "Nao use `principais` como capa" in explicacao
    # A recusa nomeia os rotulos dos DOIS graus, em vez de citar o episodio de
    # 21/10/2026, cuja licao ("a capa mora na Descricao Detalhada") se provou
    # errada na tela real de 29/10.
    assert "juiz" in explicacao
    assert "classe" in explicacao


def test_reconhecer_rotulo_nao_e_conferir_valor():
    """A distincao precisa estar na propria frase: quem le o arquivo daqui a
    seis meses nao tem outro jeito de saber o que foi conferido."""
    from justica_mcp.dcp import veredicto_da_capa

    _, explicacao = veredicto_da_capa(CAPA_DO_SEGUNDO_GRAU)
    assert "ROTULOS foram reconhecidos" in explicacao
    assert "VALORES continuam vindo da leitura" in explicacao


def test_dois_rotulos_nao_bastam():
    from justica_mcp.dcp import veredicto_da_capa

    reconhecida, _ = veredicto_da_capa({"Classe": "x", "Assunto": "y"})
    assert reconhecida is False


def test_o_acento_e_o_dois_pontos_nao_atrapalham():
    from justica_mcp.dcp import veredicto_da_capa

    reconhecida, _ = veredicto_da_capa(
        {"Órgão Julgador:": "x", "Relator:": "y", "Localização:": "z"})
    assert reconhecida is True


def test_leitura_vazia_nao_reconhece_capa_nenhuma():
    from justica_mcp.dcp import _leitura_vazia

    vazia = _leitura_vazia()
    assert vazia["leitura"]["conferido"]["principais"] is False
    assert "NAO foi reconhecida" in vazia["leitura"]["o_que_nao_foi_conferido"]


@semNavegador
def test_a_contagem_por_origem_nasce_na_extracao(tmp_path):
    """Ela mora no bloco de ESTRUTURA porque e forma, e porque o relatorio e
    proibido de ler `movimentacoes`, onde mora valor de campo."""
    dados = _ler_em_navegador(TELA_DOS_DOCUMENTOS_NUMA_CELULA)
    por_origem = dados["estrutura"]["movimentacoes_por_origem"]
    assert sum(por_origem.values()) == len(dados["movimentacoes"])
    assert any("tabela de documentos do segundo grau" in chave
               for chave in por_origem)


def test_a_contagem_por_origem_nao_carrega_texto_de_movimento():
    from justica_mcp.dcp import _por_origem

    contagem = _por_origem([
        {"data": "19/09/2026", "descricao": "Acordao", "origem": "regra A"},
        {"data": "12/09/2026", "descricao": "Despacho", "origem": "regra A"},
        {"data": "01/08/2026", "descricao": "Outra coisa", "origem": "regra B"},
    ])
    assert contagem == {"regra A": 2, "regra B": 1}
    assert "Acordao" not in "".join(contagem)


def test_movimento_sem_origem_nao_some_da_contagem():
    from justica_mcp.dcp import _por_origem

    assert _por_origem([{"data": "01/01/2026"}]) == {"(sem)": 1}


# ---------------------------------------------------------------------------
# Rotulo de campo nao e movimentacao
#
# Medido na consulta ao segundo grau de 27/10/2026: a tela devolveu DOZE
# movimentacoes, e quatro delas eram linhas da CAPA cuja celula de valor e uma
# data. As descricoes, lidas do arquivo gravado, foram:
#
#   'Data do Movimento:'
#   'Data do Movimento:'
#   'Data da Sessao:'
#   'Data da Publicacao:'
#
# O historico tem oito. A trava existia num sentido so: `guardar` ja recusava
# rotulo de movimento dentro da capa; faltava o inverso.
# ---------------------------------------------------------------------------

TELA_COM_CAPA_DE_DATAS = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"><title>Consulta</title></head><body>
<table>
  <tr><td>Classe:</td><td>Apelacao</td></tr>
  <tr><td>Data do Movimento:</td><td>05/09/2026</td></tr>
  <tr><td>Data da Sessao:</td><td>12/09/2026</td></tr>
  <tr><td>Data da Publicacao:</td><td>19/09/2026</td></tr>
</table>
<table>
  <tr><td>01/10/2026</td><td>Conclusos ao relator</td></tr>
</table>
</body></html>"""


@semNavegador
def test_linha_de_capa_com_data_nao_vira_movimentacao():
    dados = _ler_em_navegador(TELA_COM_CAPA_DE_DATAS)
    descricoes = [m["descricao"] for m in dados["movimentacoes"]]
    assert "Data do Movimento:" not in descricoes
    assert "Data da Sessao:" not in descricoes
    assert "Data da Publicacao:" not in descricoes


@semNavegador
def test_a_movimentacao_de_verdade_continua_entrando():
    """A trava nao pode pegar ato processual: ele nao termina em dois pontos."""
    dados = _ler_em_navegador(TELA_COM_CAPA_DE_DATAS)
    descricoes = [m["descricao"] for m in dados["movimentacoes"]]
    assert "Conclusos ao relator" in descricoes


@semNavegador
def test_a_linha_data_do_movimento_sem_nome_nao_volta():
    """Esta assercao mudou em 28/10/2026, e a mudanca e o conserto.

    Ate aqui o molde tinha 'Data do Movimento:' entre os campos de capa e o
    teste exigia UMA movimentacao: a trava descartava as tres linhas de
    rotulo. Depois se viu que uma delas era a movimentacao MAIS RECENTE do
    processo, e que descarta-la a apagava do historico.

    Agora 'Data do Movimento:' volta pela quinta passada, com a descricao que
    a tela der. 'Data da Sessao:' e 'Data da Publicacao:' continuam fora:
    sao campos de julgamento."""
    dados = _ler_em_navegador(TELA_COM_CAPA_DE_DATAS)
    movimentos = dados["movimentacoes"]
    datas = [m["data"] for m in movimentos]
    # O bloco de 05/09 tem data e nenhum nome: nao e movimento desta lista.
    assert "05/09/2026" not in datas
    # O ato processual de verdade continua entrando.
    assert "01/10/2026" in datas
    # Campo de julgamento continua fora.
    assert "12/09/2026" not in datas
    assert "19/09/2026" not in datas


@semNavegador
def test_a_trava_se_declara_no_diagnostico():
    """Numero alto aqui nao e defeito: e a trava trabalhando. Sem o contador,
    tres linhas sumiriam em silencio e ninguem saberia por que."""
    dados = _ler_em_navegador(TELA_COM_CAPA_DE_DATAS)
    diagnostico = dados["estrutura"]["diagnostico_dos_blocos"]
    assert diagnostico["descartadas_por_ser_rotulo_de_campo"] == 3


@semNavegador
def test_a_capa_continua_sendo_lida_apesar_da_trava():
    """Recusar a linha como MOVIMENTACAO nao a tira da capa: sao dois
    destinos diferentes para a mesma linha."""
    dados = _ler_em_navegador(TELA_COM_CAPA_DE_DATAS)
    assert dados["principais"].get("Classe") == "Apelacao"


@semNavegador
def test_as_movimentacoes_da_tela_de_exemplo_nao_mudaram():
    """A tabela de movimentos de duas colunas, com ato processual na segunda,
    nao pode ser atingida pela trava nova."""
    dados = _ler_em_navegador(TELA_DE_EXEMPLO)
    descricoes = [m["descricao"] for m in dados["movimentacoes"]]
    assert "Juntada de Peticao" in descricoes
    assert "Conclusao ao Juiz" in descricoes


def test_o_resumo_da_consulta_diz_a_capa_nos_dois_casos():
    """Reconhecida ou nao, o veredicto da capa sai no resumo da consulta. Ate
    28/10/2026 so saia na recusa, e sumiu no dia em que passou a ser
    necessario."""
    from justica_mcp.dcp import resumo_seguro, veredicto_da_capa

    def _com(principais):
        reconhecida, explicacao = veredicto_da_capa(principais)
        return "\n".join(resumo_seguro({
            "principais": principais, "partes": [], "mandados": [],
            "movimentacoes": [],
            "estrutura": {"tabelas": [], "familias": {},
                          "rotulos_candidatos": [], "secoes_nao_lidas": []},
            "leitura": {"conferido": {"principais": reconhecida},
                        "o_que_nao_foi_conferido": explicacao},
            "totais": {},
        }))

    boa = _com({"Classe": "x", "Assunto": "y", "Relator": "z"})
    assert "CAPA: " in boa
    assert "ROTULOS foram reconhecidos" in boa

    ruim = _com({"Destinatario": "x"})
    assert "ATENCAO: " in ruim
    assert "Nao use `principais` como capa" in ruim


# ---------------------------------------------------------------------------
# O bloco de fase da capa E uma movimentacao
#
# Achado em 28/10/2026, e achado contra mim. A trava de rotulo de campo,
# escrita horas antes, tirou do historico a movimentacao MAIS RECENTE do
# processo: "Juntada de peticao de embargos de declaracao, em 15/10/2026".
#
# Os dois estados estavam errados. Antes da trava o bloco virava um registro
# com a data certa e a descricao inutil "Data do Movimento:". Depois dela, nao
# virava nada.
# ---------------------------------------------------------------------------

def _capa_com_fase(linhas):
    corpo = "".join(f"<tr><td>{r}</td><td>{v}</td></tr>" for r, v in linhas)
    return ("<!doctype html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
            f"</head><body><table>{corpo}</table></body></html>")


FASE_COMPLETA = [
    ("Classe:", "Apelacao"),
    ("FASE ATUAL:", ""),
    ("Data do Movimento:", "15/10/2026 16:33"),
    ("Tipo:", "Juntada de Peticao"),
    ("Subtipo:", "Embargos de Declaracao"),
    ("Peticao:", "3204/2026"),
    ("Data da Sessao:", "29/09/2026"),
    ("Data da Publicacao:", "07/10/2026"),
]


@semNavegador
def test_o_bloco_de_fase_volta_a_ser_movimentacao():
    dados = _ler_em_navegador(_capa_com_fase(FASE_COMPLETA))
    movimentos = dados["movimentacoes"]
    assert len(movimentos) == 1, movimentos
    assert movimentos[0]["data"] == "15/10/2026"
    assert movimentos[0]["hora"] == "16:33"


@semNavegador
def test_a_descricao_vem_do_tipo_e_do_subtipo():
    """A descricao e a que a propria tela da, e nao o rotulo do campo."""
    dados = _ler_em_navegador(_capa_com_fase(FASE_COMPLETA))
    descricao = dados["movimentacoes"][0]["descricao"]
    assert "Juntada de Peticao" in descricao
    assert "Embargos de Declaracao" in descricao
    assert "Data do Movimento" not in descricao
    assert "3204/2026" in descricao


@semNavegador
def test_sessao_e_publicacao_continuam_fora_do_historico():
    """A trava nao foi desfeita: campo de julgamento nao e andamento."""
    dados = _ler_em_navegador(_capa_com_fase(FASE_COMPLETA))
    datas = [m["data"] for m in dados["movimentacoes"]]
    assert "29/09/2026" not in datas
    assert "07/10/2026" not in datas


@semNavegador
def test_dois_blocos_de_fase_viram_dois_movimentos():
    """A tela do segundo grau tem DOIS rotulos 'Data do Movimento:'. O segundo
    bloco nao pode herdar a descricao do primeiro."""
    dados = _ler_em_navegador(_capa_com_fase([
        ("Data do Movimento:", "15/10/2026"),
        ("Tipo:", "Juntada de Peticao"),
        ("Data do Movimento:", "02/10/2026"),
        ("Tipo:", "Acordao"),
    ]))
    movimentos = dados["movimentacoes"]
    assert len(movimentos) == 2
    assert movimentos[0]["descricao"].startswith("Juntada de Peticao")
    assert movimentos[1]["descricao"].startswith("Acordao")


@semNavegador
def test_bloco_com_data_e_sem_nome_nao_vira_movimentacao():
    """ESTA ASSERCAO ERA O CONTRARIO ate 29/10/2026, e a mudanca veio da
    conferencia do advogado contra a tela.

    O bloco sem nome, na tela do segundo grau, e o SESSAO DE JULGAMENTO: tem
    `Data do Movimento: 29/09/2026 13:00` e nenhum nome, porque os rotulos
    dele sao Resultado, Motivo, COMPL.3 e Votacao. O julgamento em si JA ESTA
    na lista, com a mesma data e hora.

    Emiti-lo criava um registro a mais, sem dizer o que e, e ainda fora de
    ordem. Agora e descartado, mas NAO em silencio: a contagem sai no relato,
    porque descartar calado foi o que apagou a juntada dos embargos."""
    dados = _ler_em_navegador(_capa_com_fase([
        ("Classe:", "Apelacao"),
        ("Data do Movimento:", "15/10/2026"),
    ]))
    assert dados["movimentacoes"] == []
    assert dados["estrutura"]["fases_da_capa"]["sem_nome_descartados"] == 1


@semNavegador
def test_o_tipo_do_bloco_anterior_nao_vira_descricao_deste():
    """ESTE TESTE SUBSTITUI O CONTRARIO DELE, e a troca custou um movimento
    inventado no arquivo de um cliente.

    Ate 28/10/2026 havia aqui um teste exigindo que `Tipo:` fosse procurado
    tambem ANTES da data, "porque a ordem nao foi observada". Era hipotese, e
    eu a preservei sabendo que era hipotese.

    Na tela real, o que vem antes da data de um bloco sao os campos do bloco
    ANTERIOR. O SESSAO DE JULGAMENTO, que nao tem nome proprio, pegava o
    `Tipo:` e o `Subtipo:` do FASE ATUAL de cima e saia como um movimento que
    nao existe, com a data de um e a descricao de outro."""
    dados = _ler_em_navegador(_capa_com_fase([
        ("FASE ATUAL:", "Juntada de Peticao - Embargos"),
        ("Data do Movimento:", "15/10/2026 16:33"),
        ("Tipo:", "Peticao"),
        ("Subtipo:", "Embargos de declaracao"),
        ("Data do Movimento:", "29/09/2026 13:00"),
        ("Resultado:", "Nao Provimento"),
    ]))
    movimentos = dados["movimentacoes"]
    assert len(movimentos) == 1, [m["descricao"] for m in movimentos]
    assert movimentos[0]["data"] == "15/10/2026"
    assert all(m["data"] != "29/09/2026" for m in movimentos)
    assert dados["estrutura"]["fases_da_capa"]["sem_nome_descartados"] == 1


@semNavegador
def test_o_relato_das_fases_conta_o_que_aconteceu():
    dados = _ler_em_navegador(_capa_com_fase(FASE_COMPLETA))
    relato = dados["estrutura"]["fases_da_capa"]
    assert relato["blocos"] == 1
    assert relato["descricao_depois"] == 1
    assert relato["sem_nome_descartados"] == 0


@semNavegador
def test_o_documento_sai_das_movimentacoes_quando_ha_historico():
    """Documento nao e movimentacao. Eles entraram na lista em 27/10/2026,
    quando eu acreditava que a tela do segundo grau nao tinha historico
    nenhum. Tinha 52, atras de um icone."""
    html = ("<!doctype html><html><head><meta charset=\"utf-8\"></head><body>"
            "<table><tr><td>Data do Movimento:</td><td>15/10/2026</td></tr>"
            "<tr><td>Tipo:</td><td>Juntada de Peticao</td></tr></table>"
            "<table><tr><td><a href=\"/ejud/d.aspx?x=1\">Integra do(a) Acordao"
            "</a> 02/10/2026</td></tr></table></body></html>")
    dados = _ler_em_navegador(html)
    assert len(dados["movimentacoes"]) == 1
    assert dados["movimentacoes"][0]["data"] == "15/10/2026"
    assert len(dados["documentos"]) == 1
    assert dados["documentos"][0]["rotulo"].startswith("Integra do(a)")
    assert dados["totais"]["documentos_listados"] == 1


# ---------------------------------------------------------------------------
# O comando "todos os movimentos" tem DUAS caras
#
# Primeiro grau: botao com o TEXTO "Todos Os Movimentos".
# Segundo grau: icone com o TITULO "Listar Todos os Movimentos", numa
# `<img class=margin-icos>` dentro de um link SEM href, lido na barra de
# ferramentas real em 28/10/2026.
#
# Ate aqui so o primeiro era procurado. No segundo grau a busca falhava, e eu
# li a falha como "esta tela nao tem historico". Tem 52.
# ---------------------------------------------------------------------------

class _BotaoFalso:
    def __init__(self):
        self.cliques = 0

    def click(self, **_k):
        self.cliques += 1

    def is_visible(self):
        return True

    def is_enabled(self):
        return True

    def bounding_box(self):
        return {"x": 10, "y": 10, "width": 20, "height": 20}

    def scroll_into_view_if_needed(self):
        pass

    def get_attribute(self, _n):
        return None


class _QuadroComIcone:
    """A tela do segundo grau: sem botao de texto, com o icone."""

    url = "https://www3.tjrj.jus.br/ejud/ConsultaProcesso.aspx"

    def __init__(self, declarado="Relacao de 1 ate 50 de 52 movimentos",
                 com_icone=True):
        self.botao = _BotaoFalso()
        self.declarado = declarado
        self.com_icone = com_icone
        self.pedidos = []
        self.movimentos = 1

    def evaluate(self, _js):
        return {
            "pares": [], "partes": [], "tabelas": [], "familias": {},
            "rotulosCandidatos": [], "secoes": [], "botoes": [],
            "diagnostico": {}, "caixasDeMovimentacao": [],
            "movimentacoes": [[f"0{i}/10/2026", "", f"ato {i}", "teste"]
                              for i in range(self.movimentos)],
            "movimentosDoComponente": [],
        }

    def query_selector(self, seletor):
        from justica_mcp.dcp import (IMAGEM_DE_TODOS_OS_MOVIMENTOS,
                                     SELETOR_DO_PROXIMO_LOTE)

        self.pedidos.append(seletor)
        if seletor == IMAGEM_DE_TODOS_OS_MOVIMENTOS and self.com_icone:
            return self.botao
        # A tela real tem o icone do proximo lote junto com a lista: e por ele
        # que o programa sabe que o que falta esta nos lotes seguintes.
        if seletor == SELETOR_DO_PROXIMO_LOTE and self.com_icone:
            return self.botao
        return None

    def query_selector_all(self, seletor):
        um = self.query_selector(seletor)
        return [um] if um is not None else []

    def inner_text(self, _seletor):
        return self.declarado

    def wait_for_timeout(self, _ms):
        # A cada espera a tela escreve mais um movimento, ate cinquenta.
        self.movimentos = min(self.movimentos + 20, 50)

    def get_by_text(self, *_a, **_k):
        raise RuntimeError("sem botao de texto nesta tela")


def test_o_icone_e_usado_quando_nao_ha_botao_de_texto(monkeypatch):
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "gravar_a_tela", lambda *_a, **_k: None,
                        raising=False)
    quadro = _QuadroComIcone()
    relato = dcp.mostrar_todos_os_movimentos(quadro, _Guarda(), segundos=4)
    assert quadro.botao.cliques == 1
    assert relato["como"] == "icone da barra de ferramentas"


def test_o_total_declarado_pela_tela_e_lido_e_comparado(monkeypatch):
    """Sem perguntar quantos existem, 'li 50' e 'havia 50' sao a mesma frase,
    e truncamento nao tem como se denunciar."""
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "gravar_a_tela", lambda *_a, **_k: None,
                        raising=False)
    relato = dcp.mostrar_todos_os_movimentos(_QuadroComIcone(), _Guarda(),
                                             segundos=4)
    assert relato["declarado"] == 52
    # A redacao mudou em 29/10/2026: com o icone do proximo lote na tela, o
    # que falta nesta pagina NAO e falta, e o programa sabe disso. O que este
    # teste guarda continua sendo o mesmo: o total declarado e lido e
    # comparado com o que foi lido.
    assert "a tela declara 52" in relato["situacao"]
    assert "Os outros 2 estao nos lotes seguintes" in relato["situacao"]


def test_sem_botao_e_sem_icone_o_recado_proibe_a_conclusao_errada(monkeypatch):
    """Era essa conclusao, em 27/10/2026, que escondeu 52 movimentos."""
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "gravar_a_tela", lambda *_a, **_k: None,
                        raising=False)
    relato = dcp.mostrar_todos_os_movimentos(
        _QuadroComIcone(com_icone=False), _Guarda(), segundos=2)
    assert "pode estar incompleto" in relato["situacao"]
    assert "nao conclua que a tela nao tem historico" in relato["situacao"]
    assert "--gravar-telas" in relato["situacao"]


def test_o_recado_antigo_de_historico_completo_nao_existe_mais():
    """`nao precisa existir` dizia ao advogado que o historico estava
    completo quando 52 movimentos estavam escondidos. Nao pode voltar."""
    import inspect

    from justica_mcp import dcp

    fonte = inspect.getsource(dcp.mostrar_todos_os_movimentos)
    assert "nao precisa existir" not in fonte


def test_o_total_declarado_sai_de_varias_redacoes():
    from justica_mcp.dcp import TOTAL_DECLARADO

    for texto, esperado in [
        ("Relação de 1 até 50 de 52 movimentos", "52"),
        ("relacao de 51 ate 52 de 52 movimentos", "52"),
        ("de 7 movimentos", "7"),
    ]:
        assert TOTAL_DECLARADO.search(texto).group(1) == esperado
    assert TOTAL_DECLARADO.search("nenhum movimento") is None


# ---------------------------------------------------------------------------
# O quadro da consulta precisa ser ESPERADO, nao olhado uma vez
#
# Em 28/10/2026 uma consulta ja paga parou dizendo "a tela da consulta nao tem
# input[name=numeroProcesso]". A tela gravada mostrava o quadro
# `/consultaprocessual/#/consultaportal` presente, com 43 botoes dentro, e
# nenhum deles do portal: so o widget de acessibilidade, que carrega antes.
#
# O quadro existia; o aplicativo dentro dele ainda nao tinha montado. Sem
# espera, `quadro_da_consulta` devolvia a PAGINA DE FORA, e os vinte segundos
# de espera pelo campo corriam numa pagina que nunca teria o campo.
# ---------------------------------------------------------------------------

class _QuadroQueAparece:
    """Um quadro cujo endereco so fica pronto depois de N olhadas."""

    def __init__(self, url, depois_de):
        self._url = url
        self.depois_de = depois_de
        self.olhadas = 0

    @property
    def url(self):
        self.olhadas += 1
        return self._url if self.olhadas > self.depois_de else "about:blank"


class _PaginaComQuadroTardio:
    url = "https://www3.tjrj.jus.br/portalservicos/#/consproc/consultaportal"

    def __init__(self, depois_de=3, url_do_quadro=None):
        self.principal = _QuadroQueAparece("about:blank", 0)
        self.embutido = _QuadroQueAparece(
            url_do_quadro or "https://www3.tjrj.jus.br/consultaprocessual/#/consultaportal",
            depois_de)
        self.esperas = 0

    @property
    def frames(self):
        return [self.principal, self.embutido]

    def wait_for_timeout(self, _ms):
        self.esperas += 1


def test_o_quadro_que_demora_a_aparecer_e_esperado():
    from justica_mcp.dcp import quadro_da_consulta

    pagina = _PaginaComQuadroTardio(depois_de=3)
    achado = quadro_da_consulta(pagina, segundos=10)
    assert achado is pagina.embutido
    assert pagina.esperas >= 1


def test_o_quadro_que_ja_esta_la_nao_custa_espera():
    """No caminho que da certo isto nao pode custar nada."""
    from justica_mcp.dcp import quadro_da_consulta

    pagina = _PaginaComQuadroTardio(depois_de=0)
    assert quadro_da_consulta(pagina, segundos=10) is pagina.embutido
    assert pagina.esperas == 0


def test_sem_quadro_nenhum_devolve_a_pagina_depois_de_esperar():
    from justica_mcp.dcp import quadro_da_consulta

    pagina = _PaginaComQuadroTardio(
        depois_de=0, url_do_quadro="https://outro.exemplo/nada")
    assert quadro_da_consulta(pagina, segundos=0) is pagina


def test_a_recusa_diz_ONDE_a_procura_correu():
    """Sem isso a mensagem acusa o portal de ter mudado quando o problema foi
    procurar no lugar errado, e manda a investigacao para o lado errado
    durante uma consulta ja paga."""
    from justica_mcp.dcp import ConsultaIndisponivel, conferir_forma_do_formulario

    class _Vazio:
        def query_selector(self, _s):
            return None

        def query_selector_all(self, _s):
            return []

        def wait_for_timeout(self, _m):
            pass

    try:
        conferir_forma_do_formulario(_Vazio(), 1, "no quadro embutido https://x/y")
    except ConsultaIndisponivel as erro:
        recado = str(erro)
    assert "no quadro embutido https://x/y" in recado
    assert "ainda estava montando" in recado
    assert "documento errado" in recado
    assert "mudou desde 06/10/2026" in recado


def test_a_descricao_do_quadro_nomeia_os_quadros_que_havia():
    """Quando cai na pagina de fora, o recado precisa dizer QUAIS quadros
    estavam la: e por eles que se descobre se o endereco mudou."""
    from justica_mcp.dcp import descrever_o_quadro

    pagina = _PaginaComQuadroTardio(
        depois_de=0, url_do_quadro="https://outro.exemplo/nada")
    texto = descrever_o_quadro(pagina, pagina)
    assert "PAGINA DE FORA" in texto
    assert "outro.exemplo/nada" in texto


def test_a_descricao_do_quadro_nomeia_o_quadro_escolhido():
    from justica_mcp.dcp import descrever_o_quadro, quadro_da_consulta

    pagina = _PaginaComQuadroTardio(depois_de=0)
    quadro = quadro_da_consulta(pagina, segundos=0)
    assert "consultaprocessual" in descrever_o_quadro(pagina, quadro)


# ---------------------------------------------------------------------------
# Tabela dentro de tabela nao conta duas vezes
#
# Medido em 28/10/2026, na primeira consulta que chegou a listar os
# movimentos: a tela declarava 52 e a leitura devolveu 110, quase o dobro.
# `tabela.querySelectorAll('tr')` numa tabela externa devolve tambem as linhas
# das tabelas aninhadas, e esta pagina e ASP.NET antigo, onde isso e a norma.
#
# Quem denunciou foi a conferencia contra o total declarado, escrita horas
# antes. Sem ela, 110 passaria por historico completo.
# ---------------------------------------------------------------------------

TELA_COM_TABELA_ANINHADA = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"></head><body>
<table><tr><td>
  <table>
    <tr><td>Data do Movimento:</td><td>15/10/2026</td></tr>
    <tr><td>Tipo:</td><td>Juntada de Peticao</td></tr>
    <tr><td>Data do Movimento:</td><td>02/10/2026</td></tr>
    <tr><td>Tipo:</td><td>Acordao</td></tr>
  </table>
</td></tr></table>
</body></html>"""


@semNavegador
def test_movimento_em_tabela_aninhada_conta_uma_vez_so():
    dados = _ler_em_navegador(TELA_COM_TABELA_ANINHADA)
    movimentos = dados["movimentacoes"]
    assert len(movimentos) == 2, [m["data"] for m in movimentos]
    assert [m["data"] for m in movimentos] == ["15/10/2026", "02/10/2026"]
    assert dados["estrutura"]["fases_da_capa"]["blocos"] == 2


TELA_COM_DOCUMENTO_ANINHADO = """<!doctype html><html lang="pt-BR">
<head><meta charset="utf-8"></head><body>
<table><tr><td>
  <table><tr><td>
    <a href="/ejud/d.aspx?x=1">Integra do(a) Acordao</a> 02/10/2026
  </td></tr></table>
</td></tr></table>
</body></html>"""


@semNavegador
def test_documento_em_tabela_aninhada_conta_uma_vez_so():
    dados = _ler_em_navegador(TELA_COM_DOCUMENTO_ANINHADO)
    assert len(dados["movimentacoes"]) == 1
    assert dados["totais"]["documentos_listados"] == 1
    lidas = dados["estrutura"]["colunas_dos_documentos"]
    assert sum(tab["documentos"] for tab in lidas) == 1


# ---------------------------------------------------------------------------
# A paginacao do segundo grau: "proximos 50 movimentos"
#
# Lida na tela real em 28/10/2026, na gravacao feita logo depois do clique que
# lista os movimentos:
#
#   669  621  |  proximos 50 movimentos  |  margin-icos
#
# Nada a ver com os botoes numerados do primeiro grau. E NAO SE SABE se o
# portal acrescenta ou troca a lista, entao o programa mede, a cada lote.
# ---------------------------------------------------------------------------

class _QuadroComLotes:
    """Um quadro que entrega 50 e depois mais 2, de um jeito ou de outro."""

    url = "https://www3.tjrj.jus.br/ejud/ConsultaProcesso.aspx"

    def __init__(self, acrescenta: bool, total=52, por_lote=50):
        self.acrescenta = acrescenta
        self.total = total
        self.por_lote = por_lote
        self.lotes_pedidos = 1
        self.botao = _BotaoFalso()
        self.cliques_vistos = 0

    def _ate(self):
        return min(self.total, self.por_lote * self.lotes_pedidos)

    # O QUE NAO MUDA DE LOTE PARA LOTE. Na tela real sao a fase atual, a
    # sessao de julgamento e os oito documentos: dez registros que a leitura
    # devolve em TODA leitura, e que somar de novo a cada lote inflou o
    # historico de 52 para 72 em 28/10/2026.
    PERMANENTES = [["15/10/2026", "", "fase atual", "capa"],
                   ["29/09/2026", "", "sessao de julgamento", "capa"],
                   ["02/10/2026", "", "Integra do(a) Acordao", "documentos"]]

    def _desta_vez(self):
        # Acrescentando, a tela mostra do primeiro ao ultimo carregado.
        # Trocando, mostra so o lote da vez: o lote 2 de 52, com 50 por lote,
        # tem DOIS itens, e nao cinquenta.
        fim = self._ate()
        inicio = 0 if self.acrescenta else (self.lotes_pedidos - 1) * self.por_lote
        do_lote = [[f"{(i % 28) + 1:02d}/10/2026", "", f"ato numero {i}", "teste"]
                   for i in range(inicio, fim)]
        return [list(p) for p in self.PERMANENTES] + do_lote

    def evaluate(self, _js):
        return {"pares": [], "partes": [], "tabelas": [], "familias": {},
                "rotulosCandidatos": [], "secoes": [], "botoes": [],
                "diagnostico": {}, "caixasDeMovimentacao": [],
                "movimentacoes": self._desta_vez(),
                "movimentosDoComponente": []}

    def query_selector(self, seletor):
        from justica_mcp.dcp import SELETOR_DO_PROXIMO_LOTE

        if seletor != SELETOR_DO_PROXIMO_LOTE:
            return None
        return self.botao if self._ate() < self.total else None

    def query_selector_all(self, seletor):
        um = self.query_selector(seletor)
        return [um] if um is not None else []

    def inner_text(self, _s):
        return f"Relacao de 1 ate {self._ate()} de {self.total} movimentos"

    def wait_for_timeout(self, _ms):
        # O clique so vira lote novo na espera seguinte, como numa tela real.
        if self.botao.cliques > self.cliques_vistos:
            self.cliques_vistos = self.botao.cliques
            self.lotes_pedidos += 1


def _percorrer(quadro, monkeypatch):
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "gravar_a_tela", lambda *_a, **_k: None,
                        raising=False)
    return dcp.percorrer_os_lotes_de_50(quadro, _Guarda(), segundos=10)


def test_a_tela_que_acrescenta_nao_duplica(monkeypatch):
    relato = _percorrer(_QuadroComLotes(acrescenta=True), monkeypatch)
    # 52 do historico mais os tres permanentes, uma vez so.
    assert len(relato["movimentacoes"]) == 55
    assert "acrescenta ao que ja estava" in relato["situacao"]


def test_a_tela_que_troca_nao_perde(monkeypatch):
    relato = _percorrer(_QuadroComLotes(acrescenta=False), monkeypatch)
    assert len(relato["movimentacoes"]) == 55
    assert "troca a lista a cada lote" in relato["situacao"]


def test_o_que_nao_muda_de_lote_nao_entra_duas_vezes(monkeypatch):
    """Em 28/10/2026 a leitura de cada lote trouxe, junto com os movimentos
    daquele lote, a capa, a fase atual, a sessao e os oito documentos. Somar a
    leitura nova inteira inflou o historico de 52 para 72."""
    relato = _percorrer(_QuadroComLotes(acrescenta=False), monkeypatch)
    descricoes = [m["descricao"] for m in relato["movimentacoes"]]
    for permanente in ("fase atual", "sessao de julgamento",
                       "Integra do(a) Acordao"):
        assert descricoes.count(permanente) == 1, permanente


def test_os_dois_jeitos_dao_o_mesmo_total(monkeypatch):
    """E o ponto: nao supor qual dos dois o portal faz."""
    acrescenta = _percorrer(_QuadroComLotes(acrescenta=True), monkeypatch)
    troca = _percorrer(_QuadroComLotes(acrescenta=False), monkeypatch)
    assert (len(acrescenta["movimentacoes"])
            == len(troca["movimentacoes"]) == 55)


def test_o_total_declarado_e_conferido_no_fim(monkeypatch):
    relato = _percorrer(_QuadroComLotes(acrescenta=True), monkeypatch)
    assert relato["declarado"] == 52
    # 55 juntados contra 52 declarados: o aviso DEVE sair. Os tres a mais sao
    # a capa e os documentos, que nao sao movimento do historico, e e por isso
    # que a conferencia pede olho humano em vez de decidir sozinha.
    assert "CONFIRA" in relato["situacao"]


def test_sem_icone_de_proximo_lote_nao_ha_o_que_percorrer(monkeypatch):
    quadro = _QuadroComLotes(acrescenta=True, total=10, por_lote=50)
    relato = _percorrer(quadro, monkeypatch)
    assert relato["paginas"] == 1
    assert len(relato["movimentacoes"]) == 13


def test_a_entrada_escolhe_a_paginacao_pelo_que_a_tela_tem(monkeypatch):
    """Duas paginacoes no mesmo portal: botoes numerados no primeiro grau,
    icone de lote no segundo. Quem escolhe e a tela, nao o grau."""
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "gravar_a_tela", lambda *_a, **_k: None,
                        raising=False)
    relato = dcp.percorrer_as_paginas_de_movimentos(
        _QuadroComLotes(acrescenta=True), _Guarda(), segundos=10)
    assert "lote(s) de ate 50" in relato["situacao"]
    assert len(relato["movimentacoes"]) == 55


def test_o_seletor_do_lote_nao_casa_com_os_anteriores():
    """`anteriores 50 movimentos` e justamente o botao que nao se quer."""
    from justica_mcp.dcp import SELETOR_DO_PROXIMO_LOTE

    assert "ximos 50 movimentos" in SELETOR_DO_PROXIMO_LOTE
    assert "anteriores" not in SELETOR_DO_PROXIMO_LOTE
    # Sem acento, para nao depender de como ele chega.
    assert "ó" not in SELETOR_DO_PROXIMO_LOTE


# ---------------------------------------------------------------------------
# O rotulo que nomeia o movimento e `FASE:`, e nao `Tipo:`
#
# Lido na tela real em 28/10/2026, depois que a lista dos 52 foi aberta. O
# vocabulario da tela cresceu de 27 para 30 rotulos, e os tres novos sao os da
# lista: `FASE:`, `Destino:` e `Destinatario:`.
#
# O bloco FASE ATUAL usa `Tipo:` e `Subtipo:`, e era o unico que o leitor
# conhecia. Por isso dois dos quatro blocos daquela leitura sairam com
# "movimento cujo tipo a tela nao nomeou".
# ---------------------------------------------------------------------------

LISTA_DE_FASES = [
    ("FASE ATUAL:", "Juntada de Peticao - Embargos de declaracao"),
    ("Data do Movimento:", "15/10/2026 16:33"),
    ("Tipo:", "Peticao"),
    ("Subtipo:", "Embargos de declaracao"),
    ("Peticao:", "3204/2026"),
    ("FASE:", "Publicacao Acordao ID DJEN"),
    ("Data do Movimento:", "07/10/2026 00:05"),
    ("Complemento 1:", "Acordao"),
    ("Data da Publicacao:", "07/10/2026"),
    ("Nro do Expediente:", "ACO/2026.000152"),
    ("FASE:", "Acordao"),
    ("Data do Movimento:", "02/10/2026 21:35"),
    ("Destino:", "Secretaria da Camara"),
    ("Data da Publicacao:", "07/10/2026"),
]


@semNavegador
def test_a_fase_da_o_nome_do_movimento():
    dados = _ler_em_navegador(_capa_com_fase(LISTA_DE_FASES))
    movimentos = dados["movimentacoes"]
    assert len(movimentos) == 3, [m["descricao"] for m in movimentos]
    assert movimentos[1]["descricao"].startswith("Publicacao Acordao ID DJEN")
    assert movimentos[2]["descricao"].startswith("Acordao")
    for movimento in movimentos:
        assert "tipo a tela nao nomeou" not in movimento["descricao"]


@semNavegador
def test_o_nome_de_um_movimento_nao_vaza_para_o_anterior():
    """Na tela, `FASE:` vem ANTES da data do seu proprio movimento. Varrendo
    para a frente a partir da data de um, o proximo `FASE:` ja e do
    seguinte."""
    dados = _ler_em_navegador(_capa_com_fase(LISTA_DE_FASES))
    descricoes = [m["descricao"] for m in dados["movimentacoes"]]
    assert "Acordao" not in descricoes[0]
    assert descricoes[0].startswith("Juntada de Peticao - Embargos")


@semNavegador
def test_a_data_de_publicacao_entra_na_descricao():
    """E a que conta para prazo, e ate aqui era descartada pela trava de
    rotulo de campo."""
    dados = _ler_em_navegador(_capa_com_fase(LISTA_DE_FASES))
    com_publicacao = [m for m in dados["movimentacoes"]
                      if "publicado em 07/10/2026" in m["descricao"]]
    assert len(com_publicacao) == 2
    assert dados["estrutura"]["fases_da_capa"]["com_data_de_publicacao"] == 2


@semNavegador
def test_a_data_de_publicacao_de_um_nao_vaza_para_o_outro():
    dados = _ler_em_navegador(_capa_com_fase([
        ("FASE:", "Primeiro"),
        ("Data do Movimento:", "01/10/2026"),
        ("FASE:", "Segundo"),
        ("Data do Movimento:", "02/10/2026"),
        ("Data da Publicacao:", "09/10/2026"),
    ]))
    movimentos = dados["movimentacoes"]
    assert "publicado em" not in movimentos[0]["descricao"]
    assert "publicado em 09/10/2026" in movimentos[1]["descricao"]


@semNavegador
def test_o_tipo_e_o_subtipo_viram_complemento_do_nome():
    """O nome da fase manda; Tipo e Subtipo sao as partes dele."""
    dados = _ler_em_navegador(_capa_com_fase(LISTA_DE_FASES))
    primeiro = dados["movimentacoes"][0]["descricao"]
    assert primeiro.startswith("Juntada de Peticao - Embargos de declaracao")
    assert "Peticao, Embargos de declaracao" in primeiro
    assert "peticao 3204/2026" in primeiro


@semNavegador
def test_o_relato_conta_quantos_vieram_pelo_nome_da_fase():
    dados = _ler_em_navegador(_capa_com_fase(LISTA_DE_FASES))
    relato = dados["estrutura"]["fases_da_capa"]
    assert relato["blocos"] == 3
    assert relato["nome_da_fase"] == 3
    assert relato["sem_nome_descartados"] == 0


# ---------------------------------------------------------------------------
# Segunda chance: a autenticacao ja foi paga
#
# Em 28 e 29/10/2026 duas consultas pararam no mesmo ponto: o quadro embutido
# da consulta estava na tela, com o endereco certo, e o aplicativo dentro dele
# nao montou em 45 segundos. Dentro havia 43 botoes, todos do widget de
# acessibilidade `ryb-`, que carrega antes, e nenhum do portal.
#
# Desistir ali joga fora o recurso caro do programa.
# ---------------------------------------------------------------------------

class _Controle:
    def __init__(self, identificador):
        self.identificador = identificador

    def get_attribute(self, _nome):
        return self.identificador


def test_o_quadro_so_com_acessibilidade_e_diagnosticado():
    """Portal que nao montou e tela que mudou sao conclusoes opostas, e a
    tela sabia a resposta."""
    from justica_mcp.dcp import diagnostico_do_quadro

    class _Quadro:
        def query_selector_all(self, _s):
            return [_Controle(f"ryb-item-{n}") for n in range(43)]

    recado = diagnostico_do_quadro(_Quadro())
    assert "widget de acessibilidade" in recado
    assert "43" in recado
    assert "NAO montou" in recado
    assert "nao e tela mudada" in recado


def test_o_quadro_com_controle_do_portal_nao_e_diagnosticado_assim():
    from justica_mcp.dcp import diagnostico_do_quadro

    class _Quadro:
        def query_selector_all(self, _s):
            return [_Controle("ryb-item-1"), _Controle("numeroProcesso")]

    assert diagnostico_do_quadro(_Quadro()) == ""


def test_o_quadro_vazio_e_dito_como_vazio():
    from justica_mcp.dcp import diagnostico_do_quadro

    class _Quadro:
        def query_selector_all(self, _s):
            return []

    assert "VAZIO" in diagnostico_do_quadro(_Quadro())


def test_a_consulta_reabre_uma_vez_antes_de_desistir(monkeypatch, capsys):
    """A segunda chance nao gasta tentativa de login: so reabre a consulta
    pelo menu, que e o que uma pessoa faria."""
    from justica_mcp import dcp

    aberturas = []
    tentativas = []

    def _conferir(quadro, segundos, onde=""):
        tentativas.append(onde)
        if len(tentativas) == 1:
            raise dcp.ConsultaIndisponivel("nao montou")
        return ("inicio", "origem", "pesquisar", "unica")

    monkeypatch.setattr(dcp, "abrir_consulta_pelo_menu",
                        lambda *_a, **_k: aberturas.append(1))
    monkeypatch.setattr(dcp, "conferir_forma_do_formulario", _conferir)
    monkeypatch.setattr(dcp, "quadro_da_consulta", lambda p, **_k: p)
    monkeypatch.setattr(dcp, "descrever_o_quadro", lambda *_a: "no quadro")
    monkeypatch.setattr(dcp, "gravar_a_tela", lambda *_a, **_k: None,
                        raising=False)

    achado = dcp.achar_o_formulario(object(), object(), 1,
                                    lambda *_a, **_k: None)
    assert achado[0] == "inicio"
    assert len(tentativas) == 2, tentativas
    assert aberturas == [1]
    assert "SEGUNDA tentativa" in tentativas[1]
    saida = capsys.readouterr().out
    assert "[NAO MONTOU]" in saida
    assert "nao gasta tentativa de login" in saida
    assert "[MONTOU]" in saida


def test_a_primeira_tentativa_que_da_certo_nao_reabre_nada(monkeypatch):
    """No caminho normal a segunda chance nao pode custar nada."""
    from justica_mcp import dcp

    aberturas = []
    monkeypatch.setattr(dcp, "abrir_consulta_pelo_menu",
                        lambda *_a, **_k: aberturas.append(1))
    monkeypatch.setattr(dcp, "conferir_forma_do_formulario",
                        lambda *_a, **_k: ("i", "o", "p", "u"))
    monkeypatch.setattr(dcp, "quadro_da_consulta", lambda p, **_k: p)
    monkeypatch.setattr(dcp, "descrever_o_quadro", lambda *_a: "no quadro")

    assert dcp.achar_o_formulario(object(), object(), 1,
                                  lambda *_a, **_k: None)[0] == "i"
    assert aberturas == []


def test_a_segunda_falha_sobe_o_erro(monkeypatch, capsys):
    """Repetir sem limite esconderia portal fora do ar atras de uma espera."""
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "abrir_consulta_pelo_menu", lambda *_a, **_k: None)
    monkeypatch.setattr(dcp, "quadro_da_consulta", lambda p, **_k: p)
    monkeypatch.setattr(dcp, "descrever_o_quadro", lambda *_a: "no quadro")
    monkeypatch.setattr(dcp, "gravar_a_tela", lambda *_a, **_k: None,
                        raising=False)

    def _sempre_falha(*_a, **_k):
        raise dcp.ConsultaIndisponivel("nao montou")

    monkeypatch.setattr(dcp, "conferir_forma_do_formulario", _sempre_falha)
    with pytest.raises(dcp.ConsultaIndisponivel):
        dcp.achar_o_formulario(object(), object(), 1, lambda *_a, **_k: None)


# ---------------------------------------------------------------------------
# O bloco FASE ATUAL fica FORA da lista, e por isso entra na conta
#
# Medido em 29/10/2026: a tela declarou 52, a leitura juntou 53, e a diferenca
# era exatamente o bloco `FASE ATUAL:`, que o portal mostra no alto,
# separado. Na conferencia do advogado contra a tela, a lista comecava em
# 07/10 e a fase atual era de 15/10: ela NAO esta entre os 52.
# ---------------------------------------------------------------------------

@semNavegador
def test_a_fase_atual_se_declara_como_fora_da_lista():
    dados = _ler_em_navegador(_capa_com_fase([
        ("FASE ATUAL:", "Juntada de Peticao - Embargos"),
        ("Data do Movimento:", "15/10/2026 16:33"),
        ("FASE:", "Publicacao Acordao"),
        ("Data do Movimento:", "07/10/2026 00:05"),
    ]))
    origens = [m["origem"] for m in dados["movimentacoes"]]
    assert "FASE ATUAL" in origens[0]
    assert "fora da lista" in origens[0]
    assert "FASE ATUAL" not in origens[1]


class _QuadroComFaseAtual(_QuadroComLotes):
    """A tela real: 52 na lista, mais o bloco FASE ATUAL fora dela."""

    PERMANENTES = [["15/10/2026", "", "Juntada de Peticao - Embargos",
                    "bloco de FASE ATUAL da capa, fora da lista"]]


def test_a_conta_fecha_com_a_fase_atual_somada(monkeypatch):
    """Alarme falso repetido se aprende a ignorar, inclusive quando estiver
    certo."""
    relato = _percorrer(_QuadroComFaseAtual(acrescenta=False), monkeypatch)
    assert len(relato["movimentacoes"]) == 53
    assert "a conta fecha" in relato["situacao"]
    assert "CONFIRA" not in relato["situacao"]


def test_sem_fase_atual_a_diferenca_continua_sendo_acusada(monkeypatch):
    """A conta so fecha quando a diferenca E a fase atual. Qualquer outra
    diferenca continua pedindo olho."""
    class _ComSobra(_QuadroComLotes):
        PERMANENTES = [["02/10/2026", "", "Integra do(a) Acordao",
                        "tabela de documentos do segundo grau"]]

    relato = _percorrer(_ComSobra(acrescenta=False), monkeypatch)
    assert "CONFIRA" in relato["situacao"]


# ---------------------------------------------------------------------------
# Dois defeitos da capa, achados na conferencia contra a tela
#
# 1. O arquivo marcava `grau: 1` numa tela cujo titulo e "Consulta Processual
#    por Numero - Segunda Instancia". O grau vinha deduzido do NUMERO, e no
#    Portal de Servicos o numero unico e o mesmo em todas as instancias.
#
# 2. Os campos `FASE` e `Destino` da capa traziam os valores do ULTIMO
#    movimento, a remessa a Divisao de Distribuicao, e nao a fase atual.
# ---------------------------------------------------------------------------

def test_o_grau_vem_do_titulo_que_a_tela_declara():
    from justica_mcp.dcp import grau_declarado_pela_tela

    dados = {"estrutura": {"secoes": [
        {"nivel": "h3",
         "titulo": "Consulta Processual por Número - Segunda Instância"}]}}
    assert grau_declarado_pela_tela(dados) == 2


def test_o_primeiro_grau_tambem_e_reconhecido():
    from justica_mcp.dcp import grau_declarado_pela_tela

    dados = {"estrutura": {"secoes": [
        {"titulo": "Consulta Processual por Número - Primeira Instância"}]}}
    assert grau_declarado_pela_tela(dados) == 1


def test_tela_que_nao_declara_o_grau_devolve_nada():
    """Nao inventar e melhor que escolher: sem declaracao, quem decide
    continua sendo a deducao pelo numero."""
    from justica_mcp.dcp import grau_declarado_pela_tela

    assert grau_declarado_pela_tela({"estrutura": {"secoes": []}}) is None
    assert grau_declarado_pela_tela({}) is None


@semNavegador
def test_os_rotulos_da_lista_nao_entram_na_capa():
    """`FASE` e `Destino` aparecem uma vez por movimento. Deixa-los entrar na
    capa fazia o ultimo movimento ocupar o lugar do processo."""
    dados = _ler_em_navegador(_capa_com_fase([
        ("Classe:", "Apelacao"),
        ("FASE ATUAL:", "Juntada de Peticao - Embargos"),
        ("Data do Movimento:", "15/10/2026"),
        ("FASE:", "Remessa a Divisao de Distribuicao"),
        ("Data do Movimento:", "02/10/2026"),
        ("Destino:", "Divisao de Distribuicao"),
        ("Data de Publicacao:", "07/10/2026"),
        ("Nro do Expediente:", "ACO/2026.000152"),
    ]))
    principais = dados["principais"]
    assert principais.get("Classe") == "Apelacao"
    for proibido in ("FASE", "Destino", "Data de Publicacao",
                     "Nro do Expediente"):
        assert proibido not in principais, (proibido, principais.get(proibido))


@semNavegador
def test_fase_atual_continua_sendo_campo_da_capa():
    """`FASE ATUAL:` e capa de verdade, e um dos seis que o veredicto
    procura. So `FASE:` e rotulo de lista."""
    dados = _ler_em_navegador(_capa_com_fase([
        ("Classe:", "Apelacao"),
        ("Assunto:", "Rescisao"),
        ("Relator:", "Fulano"),
        ("FASE ATUAL:", "Juntada de Peticao - Embargos"),
        ("Data do Movimento:", "15/10/2026"),
    ]))
    assert "FASE ATUAL" in dados["principais"]
    assert dados["leitura"]["conferido"]["principais"] is True


# ---------------------------------------------------------------------------
# Dois achados da segunda conferencia contra a tela, em 29/10/2026
#
# Os 53 registros bateram, a ordem ficou integra e as 13 datas de publicacao
# cairam nos movimentos certos. Sobraram uma perda de texto e um alarme falso.
# ---------------------------------------------------------------------------

TEXTO_LONGO = ("Certidao de Inclusao de Advogados. Certifico que procedi a "
               "inclusao do advogado conforme procuracao de folhas, e que a "
               "parte restante deste texto existe apenas para passar do teto "
               "de trezentos caracteres que cortava a descricao em silencio, "
               "o que foi achado na conferencia contra a tela em 29/10/2026, "
               "num registro que parava em 'conforme procu'.")


@semNavegador
def test_a_descricao_longa_nao_e_mais_cortada_em_300():
    dados = _ler_em_navegador(_capa_com_fase([
        ("FASE:", TEXTO_LONGO),
        ("Data do Movimento:", "19/06/2026 13:04"),
    ]))
    descricao = dados["movimentacoes"][0]["descricao"]
    assert len(descricao) > 300
    assert "conforme procuracao de folhas" in descricao
    assert "texto cortado" not in descricao


@semNavegador
def test_o_corte_que_acontece_se_anuncia():
    """Um teto qualquer um dia e atingido de novo, e ai quem le precisa
    saber. Corte em silencio e entregar o pedaco como se fosse o todo."""
    dados = _ler_em_navegador(_capa_com_fase([
        ("FASE:", "a" * 2000),
        ("Data do Movimento:", "19/06/2026"),
    ]))
    descricao = dados["movimentacoes"][0]["descricao"]
    assert descricao.endswith("[...texto cortado pela leitura]")


def test_pagina_incompleta_com_proximo_lote_nao_e_falta(monkeypatch):
    """"FALTAM 1" num arquivo completo: o aviso era emitido ANTES de a
    paginacao rodar, comparando a primeira pagina com o total."""
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "gravar_a_tela", lambda *_a, **_k: None,
                        raising=False)
    relato = dcp.mostrar_todos_os_movimentos(_QuadroComIcone(), _Guarda(),
                                             segundos=4)
    assert "isto nao e falta" in relato["situacao"]
    assert "FALTAM" not in relato["situacao"]


def test_sem_proximo_lote_a_falta_continua_sendo_dita(monkeypatch):
    """Sem botao para buscar o resto, falta e falta."""
    from justica_mcp import dcp

    class _SemProximoLote(_QuadroComIcone):
        def query_selector(self, seletor):
            from justica_mcp.dcp import (IMAGEM_DE_TODOS_OS_MOVIMENTOS,
                                         SELETOR_DO_PROXIMO_LOTE)

            if seletor == SELETOR_DO_PROXIMO_LOTE:
                return None
            if seletor == IMAGEM_DE_TODOS_OS_MOVIMENTOS:
                return self.botao
            return None

    monkeypatch.setattr(dcp, "gravar_a_tela", lambda *_a, **_k: None,
                        raising=False)
    relato = dcp.mostrar_todos_os_movimentos(_SemProximoLote(), _Guarda(),
                                             segundos=4)
    assert "FALTAM 2" in relato["situacao"]
    assert "NAO ha botao de proximo lote" in relato["situacao"]


# ---------------------------------------------------------------------------
# Os dois graus tem capas com rotulos diferentes
#
# Lido na tela real do primeiro grau em 29/10/2026: dos onze rotulos que a
# tela oferece, os da capa sao `Juiz:`, `Serventia:` e `Data da Distribuicao:`.
# Os do segundo grau sao outros. Julgar um com a lista do outro fazia o
# programa recusar capa que estava la.
# ---------------------------------------------------------------------------

def test_a_capa_do_primeiro_grau_e_reconhecida():
    from justica_mcp.dcp import veredicto_da_capa

    reconhecida, explicacao = veredicto_da_capa(
        {"Juiz": "Fulano", "Serventia": "1a Vara", "Data da Distribuição": "x"})
    assert reconhecida is True
    assert "juiz" in explicacao


def test_a_capa_do_segundo_grau_continua_reconhecida():
    from justica_mcp.dcp import veredicto_da_capa

    assert veredicto_da_capa(
        {"Classe": "x", "Assunto": "y", "Relator": "z"})[0] is True


def test_tres_rotulos_de_graus_misturados_nao_bastam():
    """Misturar os dois conjuntos deixaria passar uma tela com um rotulo de
    cada lado, que nao e capa de nenhum dos dois."""
    from justica_mcp.dcp import veredicto_da_capa

    assert veredicto_da_capa(
        {"Juiz": "x", "Classe": "y", "Relator": "z"})[0] is False


def test_a_recusa_nomeia_os_rotulos_dos_dois_graus():
    from justica_mcp.dcp import veredicto_da_capa

    _, explicacao = veredicto_da_capa({"Destinatario": "x"})
    assert "capa do segundo grau tem" in explicacao
    assert "a do primeiro tem" in explicacao
    assert "juiz" in explicacao
    assert "classe" in explicacao
    # A nota antiga mandava procurar na secao errada: aquele titulo aparece
    # dez vezes na tela, como cabecalho de uma janela por movimento.
    assert "Descricao Detalhada" not in explicacao


# ==========================================================================
# Tela da consulta presa nos detalhes do processo anterior
#
# Auditoria de 29/10 a 01/11/2026, secao 7.4. Do terceiro processo de cada
# lote em diante:
#
#   A tela da consulta nao tem input[name=numeroProcesso] ...
#   A procura correu no quadro embutido .../consultar/detalhes-processo?...
#
# O quadro embutido continuava nos detalhes do processo ANTERIOR.
#
# Por que a segunda chance que ja existia nao resolvia: `ja_esta_na_consulta`
# olha o endereco DE FORA, e ele continua sendo `#/consproc/` o tempo todo,
# porque a rota nunca muda. `abrir_consulta_pelo_menu` voltava na primeira
# linha sem clicar em nada, e a segunda chance de `achar_o_formulario` virava
# um nada. A propria auditoria registrou: "reabrir pelo menu nao muda a rota
# externa".
# ==========================================================================


class _AbaPresaNoProcessoAnterior:
    """A aba na rota da consulta, com o quadro preso no processo anterior.

    Recarregar troca o quadro, que e o que a correcao faz.
    """

    def __init__(self, *, recarregar_resolve=True, pede_perfil_depois=False):
        self.url = ("https://portal.exemplo.jus.br/portalservicos/"
                    "#/consproc/consultaportal")
        self.recarregou = 0
        self.recarregar_resolve = recarregar_resolve
        self.pede_perfil_depois = pede_perfil_depois
        self.navegou = []
        self.cliques = []

    def reload(self, **_k):
        self.recarregou += 1

    def goto(self, endereco, **_k):
        self.navegou.append(endereco)

    def wait_for_load_state(self, *_a, **_k):
        return None

    def wait_for_selector(self, *_a, **_k):
        return None

    def wait_for_timeout(self, *_a, **_k):
        return None

    def query_selector(self, *_a, **_k):
        return None

    @property
    def frames(self):
        return []


class _GuardaDaRecarga:
    def __init__(self):
        self.permissoes = []

    def pode_executar(self, *_a, **_k):
        return True


def test_a_aba_presa_no_processo_anterior_e_recarregada(monkeypatch):
    """O NUCLEO da secao 7.4."""
    from justica_mcp import dcp

    aba = _AbaPresaNoProcessoAnterior()
    monkeypatch.setattr(dcp, "na_tela_de_perfil", lambda *_a, **_k: False)
    dcp.recarregar_a_consulta(aba, _GuardaDaRecarga(), 5)

    assert aba.recarregou == 1
    assert aba.navegou == [], (
        "rota `#/` nao se alcanca por endereco: foi isso que derrubou a "
        "sessao em 06/10/2026")


def test_a_recarga_nao_digita_credencial_nenhuma(monkeypatch):
    """A sessao mora no perfil do navegador, nao na pagina.

    A prova e o que a funcao FAZ na aba, nao a frase que ela imprime: um teste
    que procurasse a frase quebraria na primeira quebra de linha e nao diria
    nada sobre credencial.
    """
    import inspect

    from justica_mcp import dcp

    aba = _AbaPresaNoProcessoAnterior()
    monkeypatch.setattr(dcp, "na_tela_de_perfil", lambda *_a, **_k: False)
    dcp.recarregar_a_consulta(aba, _GuardaDaRecarga(), 5)
    assert aba.navegou == [], "recarregar nao navega para endereco nenhum"

    fonte = inspect.getsource(dcp.recarregar_a_consulta)
    for proibido in ("fill(", ".type(", "pwdSenha", "txtUsuario",
                     "sbmEntrar", "autenticar("):
        assert proibido not in fonte, (
            f"a recarga nao pode encostar em credencial, e usa {proibido!r}")


def test_a_recarga_que_cai_no_tipo_de_usuario_diz_isso(monkeypatch):
    """Acusar "a tela da consulta nao tem o campo" seria acusar a tela errada,
    e o operador perderia a corrida procurando defeito no lugar errado."""
    from justica_mcp import dcp

    aba = _AbaPresaNoProcessoAnterior()
    monkeypatch.setattr(dcp, "na_tela_de_perfil", lambda *_a, **_k: True)
    with pytest.raises(dcp.ConsultaIndisponivel) as erro:
        dcp.recarregar_a_consulta(aba, _GuardaDaRecarga(), 5)
    recado = str(erro.value)
    assert "TIPO DE USUARIO" in recado
    assert "sem autenticar outra vez" in recado


def test_a_segunda_chance_recarrega_quando_a_rota_ja_e_a_da_consulta(monkeypatch):
    """O defeito inteiro: a segunda chance chamava o menu, que voltava na
    primeira linha, e nada acontecia."""
    from justica_mcp import dcp

    chamadas = []
    monkeypatch.setattr(dcp, "quadro_da_consulta", lambda *_a, **_k: object())
    monkeypatch.setattr(dcp, "descrever_o_quadro", lambda *_a, **_k: "em lugar nenhum")
    monkeypatch.setattr(dcp, "abrir_consulta_pelo_menu",
                        lambda *_a, **_k: chamadas.append("menu"))
    monkeypatch.setattr(dcp, "recarregar_a_consulta",
                        lambda *_a, **_k: chamadas.append("recarga"))

    tentativas = {"n": 0}

    def _conferir(_quadro, _segundos, _onde):
        tentativas["n"] += 1
        if tentativas["n"] == 1:
            raise dcp.ConsultaIndisponivel(
                "a tela da consulta nao tem input[name=numeroProcesso]")
        return ("inicio", "origem", "pesquisar", None)

    monkeypatch.setattr(dcp, "conferir_forma_do_formulario", _conferir)

    aba = _AbaPresaNoProcessoAnterior()
    achado = dcp.achar_o_formulario(aba, _GuardaDaRecarga(), 5,
                                    lambda *_a, **_k: None)
    assert achado[0] == "inicio"
    assert chamadas == ["recarga"], (
        "na rota da consulta o menu e um nada; quem troca o quadro e a recarga")


def test_fora_da_rota_da_consulta_a_segunda_chance_continua_sendo_o_menu(monkeypatch):
    """A correcao do 7.4 nao pode trocar o caminho que ja funcionava."""
    from justica_mcp import dcp

    chamadas = []
    monkeypatch.setattr(dcp, "quadro_da_consulta", lambda *_a, **_k: object())
    monkeypatch.setattr(dcp, "descrever_o_quadro", lambda *_a, **_k: "no painel")
    monkeypatch.setattr(dcp, "abrir_consulta_pelo_menu",
                        lambda *_a, **_k: chamadas.append("menu"))
    monkeypatch.setattr(dcp, "recarregar_a_consulta",
                        lambda *_a, **_k: chamadas.append("recarga"))

    tentativas = {"n": 0}

    def _conferir(_quadro, _segundos, _onde):
        tentativas["n"] += 1
        if tentativas["n"] == 1:
            raise dcp.ConsultaIndisponivel("a tela nao montou")
        return ("inicio", "origem", "pesquisar", None)

    monkeypatch.setattr(dcp, "conferir_forma_do_formulario", _conferir)

    aba = _AbaPresaNoProcessoAnterior()
    aba.url = "https://portal.exemplo.jus.br/portalservicos/#/tela-menu"
    dcp.achar_o_formulario(aba, _GuardaDaRecarga(), 5, lambda *_a, **_k: None)
    assert chamadas == ["menu"]


def test_a_recusa_que_vale_e_a_primeira_quando_reabrir_tambem_falha(monkeypatch):
    """A primeira recusa diz o que faltava na tela; a segunda so conta que a
    recuperacao nao foi adiante.

    Apanhado pela suite em 03/11/2026, quando a recarga do 7.4 entrou: um
    quadro sem `#inputSufixoUnica3` passou a devolver "a aba nao recarregou",
    e o operador perdia o nome do campo e as tres causas possiveis. Trocar o
    diagnostico certo por um generico e pior do que nao ter a correcao, e
    acontece no PRIMEIRO processo, nao so no terceiro.
    """
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "quadro_da_consulta", lambda *_a, **_k: object())
    monkeypatch.setattr(dcp, "descrever_o_quadro", lambda *_a, **_k: "no quadro")
    monkeypatch.setattr(dcp, "conferir_forma_do_formulario",
                        lambda *_a, **_k: (_ for _ in ()).throw(
                            dcp.ConsultaIndisponivel(
                                "A tela da consulta nao tem "
                                "#inputSufixoUnica3. Nada foi digitado.")))
    monkeypatch.setattr(dcp, "recarregar_a_consulta",
                        lambda *_a, **_k: (_ for _ in ()).throw(
                            dcp.ConsultaIndisponivel(
                                "A aba da consulta nao recarregou.")))

    aba = _AbaPresaNoProcessoAnterior()
    with pytest.raises(dcp.ConsultaIndisponivel) as erro:
        dcp.achar_o_formulario(aba, _GuardaDaRecarga(), 1,
                               lambda *_a, **_k: None)
    recado = str(erro.value)
    assert "#inputSufixoUnica3" in recado, (
        "a recusa que nomeia o campo nao pode ser engolida pela tentativa de "
        "recuperacao")
    assert "nao recarregou" in recado, (
        "e a tentativa de recuperacao tambem precisa aparecer")


# ==========================================================================
# sem-contidos: pular so quando a FAIXA INTEIRA ja esta em disco
#
# Auditoria de 29/10 a 01/11/2026, secao 7.5. Visto em campo:
#
#   30/184 pagina 30: cai dentro do que ja veio (coberto ate 40). PULADO
#
# e o documento ia ate a pagina 218, porque o proximo inicio no indice era
# 219. Pulou-se uma peca de 189 folhas por causa das 11 primeiras. A
# "pagina 2" que reaparece no fim do indice foi pulada pela mesma razao,
# sendo que a pagina 2 nunca tinha vindo.
#
# Estar coberto NO COMECO nao e estar coberto.
# ==========================================================================


def test_faixa_coberta_so_quando_toda_ela_esta_em_disco():
    from justica_mcp.dcp import faixa_toda_coberta

    assert faixa_toda_coberta([(30, 218)], 30, 218) is True
    # O CASO DE 30/10: coberto ate 40, faixa vai ate 218.
    assert faixa_toda_coberta([(1, 40)], 30, 218) is False
    # Duas pecas emendadas cobrem juntas o que nenhuma cobre sozinha.
    assert faixa_toda_coberta([(30, 120), (121, 218)], 30, 218) is True
    # Um buraco no meio nao e cobertura.
    assert faixa_toda_coberta([(30, 120), (122, 218)], 30, 218) is False
    # Nada em disco.
    assert faixa_toda_coberta([], 30, 218) is False


def test_sem_faixa_nao_se_pula():
    """A duvida pesa a favor de baixar: falta invisivel na pasta e o pior
    resultado possivel deste programa."""
    from justica_mcp.dcp import faixa_toda_coberta, proximo_inicio_do_indice

    # Ultimo documento do indice: nao ha proximo inicio.
    assert proximo_inicio_do_indice([1, 30, 219], 3) is None
    # Faixa invertida nao e faixa.
    assert faixa_toda_coberta([(1, 999)], 219, 2) is False


def test_o_proximo_inicio_segue_a_ORDEM_do_indice(capsys):
    """Indice fora de ordem e onde o defeito aparecia.

    SUGESTAO Nº. 12 DA AUDITORIA DE 30/10/2026, nas palavras dela: "teste de
    regressao para o sem-contidos com indice fora de ordem (1..30, 219, 2,
    220...), conferindo que a faixa 30 a 218 e baixada".
    """
    from justica_mcp.dcp import proximo_inicio_do_indice

    indice = [1, 30, 219, 2, 220]
    # O documento da pagina 30 e o segundo: o seguinte comeca em 219.
    assert proximo_inicio_do_indice(indice, 2) == 219
    # O da pagina 219 e o terceiro, e o seguinte comeca ANTES dele: sem faixa.
    assert proximo_inicio_do_indice(indice, 3) is None
    # O da pagina 2 e o quarto, e o seguinte comeca em 220.
    assert proximo_inicio_do_indice(indice, 4) == 220


def test_a_peca_de_189_folhas_nao_e_mais_pulada_por_causa_das_11_primeiras():
    """O caso exato de 30/10/2026, montado com os numeros do relato."""
    from justica_mcp.dcp import faixa_toda_coberta, proximo_inicio_do_indice

    indice = [1, 30, 219]
    em_disco = [(1, 40)]          # o que tinha vindo: coberto ate 40
    seguinte = proximo_inicio_do_indice(indice, 2)
    assert seguinte == 219
    ate_onde = seguinte - 1
    assert ate_onde == 218
    assert faixa_toda_coberta(em_disco, 30, ate_onde) is False, (
        "a peca das paginas 30 a 218 nao pode ser pulada porque as 11 "
        "primeiras ja vieram")


def test_a_pagina_2_que_reaparece_no_fim_do_indice_e_baixada():
    """Ela foi pulada em 30/10 porque 2 < 219, e nunca tinha vindo."""
    from justica_mcp.dcp import faixa_toda_coberta, proximo_inicio_do_indice

    indice = [1, 30, 219, 2, 220]
    em_disco = [(1, 1), (30, 218), (219, 219)]
    seguinte = proximo_inicio_do_indice(indice, 4)
    assert seguinte == 220
    assert faixa_toda_coberta(em_disco, 2, seguinte - 1) is False, (
        "a pagina 2 nunca veio; a faixa 2 a 219 nao esta toda em disco")


def test_sem_contidos_e_opcao_e_nunca_o_padrao():
    """Sem a opcao, peca contida e baixada assim mesmo. Falta invisivel na
    pasta e o pior resultado possivel deste programa."""
    import inspect

    from justica_mcp import dcp

    assinatura = inspect.signature(dcp.baixar_um_a_um)
    assert assinatura.parameters["pular_contidos"].default is False


def test_a_opcao_chega_pela_linha_de_comando():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._consultar_dcp)
    assert "um-a-um-sem-contidos" in fonte
    assert "pular_contidos=sem_contidos" in fonte


# ==========================================================================
# Cascata de download do Portal de Servicos
#
# Pedida pelo advogado em 04/11/2026: integral, depois lote de 300, depois
# lote de 100, depois documento a documento.
#
# A ordem e dele. O degrau de ENTRADA e escolhido pelo tamanho por causa de
# duas medicoes: em 20/10/2026 o portal ofereceu a integral e o lote de 300 e
# nao entregou nenhum dos dois em processo grande; e a secao 7.2 da auditoria
# registrou o NAVEGADOR INTEIRO caindo ao gerar PDF grande. Numa cascata cega,
# o processo grande comeca pelo degrau com mais chance de matar o navegador, e
# depois da queda nenhum degrau seguinte roda.
# ==========================================================================


def test_o_porte_sai_do_indice_antes_de_baixar_qualquer_coisa():
    from justica_mcp.dcp import porte_do_processo

    assert porte_do_processo([1, 50, 120]) == "pequeno"
    assert porte_do_processo([1, 120, 199]) == "pequeno"
    assert porte_do_processo([1, 200]) == "medio"
    assert porte_do_processo([1, 300, 640]) == "medio"
    assert porte_do_processo([1, 400, 800]) == "grande"
    assert porte_do_processo([1, 400, 980]) == "grande"
    # Indice vazio nao e razao para comecar pelo caminho caro.
    assert porte_do_processo([]) == "pequeno"


def test_os_cortes_erram_para_menos_de_proposito():
    """O operador definiu 1000 e 250 FOLHAS, e o indice so da a maior pagina
    inicial, que e um piso do total. Os cortes ficam 20% abaixo para que, na
    duvida, o processo seja tratado como MAIOR e comece num degrau seguro."""
    from justica_mcp.dcp import (PAGINA_INICIAL_DE_PROCESSO_GRANDE,
                                 PAGINA_INICIAL_DE_PROCESSO_MEDIO)

    assert PAGINA_INICIAL_DE_PROCESSO_GRANDE < 1000
    assert PAGINA_INICIAL_DE_PROCESSO_MEDIO < 250


def test_a_cascata_sempre_termina_no_documento_a_documento():
    """E o unico degrau medido entregando. A cascata nao pode terminar sem ter
    tentado o caminho que funciona."""
    from justica_mcp.dcp import DEGRAU_UM_A_UM, degraus_da_cascata

    for porte in ("pequeno", "medio", "grande"):
        degraus = degraus_da_cascata(porte)
        assert degraus[-1] == DEGRAU_UM_A_UM, porte
        assert len(degraus) == len(set(degraus)), "degrau repetido"


def test_processo_grande_nao_tenta_a_integra():
    """O degrau da integral e o que gera o PDF maior, e e ele que derrubou o
    navegador inteiro em 30/10/2026, tres vezes."""
    from justica_mcp.dcp import DEGRAU_INTEGRA, degraus_da_cascata

    assert DEGRAU_INTEGRA not in degraus_da_cascata("grande")
    assert DEGRAU_INTEGRA not in degraus_da_cascata("medio")
    assert DEGRAU_INTEGRA in degraus_da_cascata("pequeno")


def test_processo_grande_vai_direto_ao_que_funciona():
    from justica_mcp.dcp import DEGRAU_UM_A_UM, degraus_da_cascata

    assert degraus_da_cascata("grande") == (DEGRAU_UM_A_UM,)


def test_so_os_dois_primeiros_degraus_tem_teto_de_tempo():
    """O orcamento e o UNICO sinal de falha que existe na integral e no lote:
    medido em 20/10/2026, o portal nao entrega e tambem NAO RECUSA, e o
    indicador de geracao nunca aparece.

    O documento a documento nao tem teto: cada documento ja tem prazo seu, o
    progresso e visivel arquivo a arquivo, e e o degrau que entregou. Por-lhe
    um teto seria desistir do unico caminho que funciona.
    """
    from justica_mcp.dcp import (DEGRAU_INTEGRA, DEGRAU_LOTE_100,
                                 DEGRAU_LOTE_300, DEGRAU_UM_A_UM,
                                 minutos_do_degrau)

    assert minutos_do_degrau(DEGRAU_INTEGRA) == 5
    assert minutos_do_degrau(DEGRAU_LOTE_300) == 3
    assert minutos_do_degrau(DEGRAU_LOTE_100) == 3
    assert minutos_do_degrau(DEGRAU_UM_A_UM) is None


def test_a_escada_recusa_antes_de_comecar_quando_o_teto_nao_cabe():
    """Defeito achado em 04/11/2026, antes de chegar ao operador.

    Num processo grande a escada manda para o documento a documento, e ela
    chamava com o teto padrao de 200. O acervo do advogado tem 338 documentos
    nesse processo: o degrau recusaria por TETO, a escada contaria como degrau
    falhado e, nao havendo degrau seguinte, diria "nenhum degrau entregou".

    A recusa seria NOSSA e pareceria do portal, que e a pior forma de errar:
    manda procurar defeito onde nao ha. E seria descoberta DEPOIS de os
    degraus terem sido gastos.
    """
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._consultar_dcp)
    trecho = fonte.split('escolha in ("cascata", "escada")')[1].split(
        'elif escolha.startswith("lotes")')[0]

    # O teto e configuravel, e nao mais fixo no padrao.
    assert "teto=teto_da_escada" in trecho, (
        "a escada precisa levar o teto que o operador pediu ao ultimo degrau")
    assert "cascata:400" in trecho, "e precisa dizer como subi-lo"
    # E a recusa vem ANTES de gastar degrau.
    # Pelo CHAMADO, e nao pelo nome: ele aparece antes, dentro de um
    # comentario, e cortar ali esconderia justamente o trecho conferido.
    antes = trecho.split("fim = subir_a_escada(")[0]
    assert "acima do teto" in antes, (
        "saber no fim que o ultimo degrau nunca teve como rodar seria "
        "descobrir tarde o que ja se sabia no inicio")


def test_a_escada_aceita_o_teto_na_propria_opcao():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._consultar_dcp)
    assert 'escolha.startswith("cascata:")' in fonte


# ==========================================================================
# O portal pede o TIPO DE USUARIO depois de abrir o painel
#
# Visto em campo em 04/11/2026, no acervo do operador, com a autenticacao ja
# paga:
#
#   Tela do portal: https://www3.tjrj.jus.br/portalservicos/#/dashboard
#   [PAROU] O menu #CONSULTAS nao esta na tela
#           (https://www3.tjrj.jus.br/portalservicos/#/usuarios/alterar-perfil)
#
# A tela estava em `#/dashboard` quando o programa perguntou "e a tela de
# perfil?". Nao era. Ele seguiu para a busca e, nesse meio-tempo, o portal
# navegou para `alterar-perfil`. A verificacao era feita UMA VEZ, e foi feita
# cedo demais.
#
# O proprio programa descreveu o defeito e parou: a recusa de
# `abrir_consulta_pelo_menu` ja diz "se o endereco ainda for
# /usuarios/alterar-perfil, a escolha do perfil e que nao chegou ao fim".
# ==========================================================================


def test_o_perfil_pedido_tarde_e_escolhido_em_vez_de_derrubar_a_consulta():
    import inspect

    from justica_mcp import portal

    import ast
    import textwrap

    # Pela ARVORE: o que importa e que o tratamento da recusa da busca
    # confira o perfil, escolha-o e BUSQUE DE NOVO. Procurar texto antes e
    # depois de uma grafia erraria assim que a chamada mudasse de forma.
    arvore = ast.parse(textwrap.dedent(inspect.getsource(portal._consultar_dcp)))
    tratamentos = []
    for no in ast.walk(arvore):
        if not isinstance(no, ast.Try):
            continue
        if not any("buscar_dcp" in ast.unparse(x) for x in no.body):
            continue
        tratamentos.extend(no.handlers)
    assert tratamentos, "a busca do DCP deixou de ser protegida"

    cuida_do_perfil = [h for h in tratamentos
                       if "na_tela_de_perfil" in ast.unparse(h)]
    assert cuida_do_perfil, (
        "a recusa da busca nao pode ser o fim quando a tela virou a do perfil")
    corpo = ast.unparse(cuida_do_perfil[0])
    assert "escolher_perfil(" in corpo
    assert "buscar_dcp(" in corpo, "o perfil foi escolhido e ninguem buscou"


def test_escolher_o_perfil_tarde_nao_gasta_credencial():
    """A sessao continua aberta: o que falta e uma escolha na tela, nao uma
    autenticacao."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._consultar_dcp)
    trecho = fonte.split("pediu o TIPO DE USUARIO DEPOIS")[1][:900]
    assert "Sem novo login" in trecho
    for proibido in ("autenticar(", "pwdSenha", "txtUsuario", "#senha"):
        assert proibido not in trecho, (
            f"a segunda chance do perfil nao pode encostar em {proibido!r}")


def test_a_recusa_da_busca_sobrevive_quando_o_perfil_tardio_tambem_falha():
    """A primeira recusa descreve a tela onde a consulta realmente travou.
    Deixar a segunda tomar o lugar dela trocaria o diagnostico certo por um
    generico, que foi o defeito que a suite pegou hoje no 7.4."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._consultar_dcp)
    assert "O QUE A TELA DIZIA ANTES DE O PERFIL SER ESCOLHIDO" in fonte


# ==========================================================================
# Item com caixa e SEM numero legivel tambem fica de fora
#
# Medido na corrida do operador em 04/11/2026:
#
#   Indice lido pela caixa de marcacao: 343 de 350 caixa(s) com pagina na
#   linha (7 sem numero, 0 sem linha).
#   Indice: 343 item(ns), todos com caixa de marcacao.
#
# Sete documentos ficaram de fora, e a palavra "todos" se lia como "nada
# ficou de fora". O `reindexar` da mesma pasta apontava 108 paginas faltando
# dentro do intervalo coberto.
#
# `indice_com_paginas` promete na propria docstring que "quem chama diz
# quantos ficaram". A promessa era cumprida pela metade: dizia-se quem nao
# tinha caixa, nao quem nao tinha numero.
# ==========================================================================


class _IndiceComItemSemNumero:
    """Tela cujo leitor acha 350 caixas e so 343 com numero."""

    def __init__(self, sem_numero=7):
        self.sem_numero = sem_numero


def _preparar_indice(monkeypatch, sem_numero):
    from justica_mcp import dcp

    monkeypatch.setattr(dcp, "esperar_o_indice",
                        lambda *_a, **_k: [(n, object(), object())
                                           for n in range(1, 344)])
    monkeypatch.setattr(dcp, "contagem_do_leitor", lambda *_a, **_k: {
        "marcadas": 343, "caixas": 343 + sem_numero,
        "semNumero": sem_numero, "semLinha": 0})


def test_item_sem_numero_legivel_e_dito_em_voz_alta(monkeypatch, capsys):
    """O NUCLEO: documento que some em silencio e o defeito que
    `indice_com_paginas` existe para nao ter."""
    from justica_mcp import dcp

    _preparar_indice(monkeypatch, sem_numero=7)
    dcp._paginas_do_indice(object(), 5)
    saida = capsys.readouterr().out

    assert "[ATENCAO]" in saida
    assert "7 item(ns)" in saida
    # Sem caixa alta na comparacao: o que vale e o aviso existir, nao como
    # a enfase foi escrita.
    assert "numero de pagina legivel" in saida.lower()
    assert "primeiros suspeitos" in saida, (
        "o aviso precisa ligar os itens sem numero as paginas que o "
        "reindexar aponta faltando")


def test_a_palavra_todos_so_sai_quando_for_todos(monkeypatch, capsys):
    from justica_mcp import dcp

    _preparar_indice(monkeypatch, sem_numero=7)
    dcp._paginas_do_indice(object(), 5)
    com_sobra = capsys.readouterr().out
    assert "todos com caixa de marcacao e numero" not in com_sobra, (
        "dizer 'todos' com sete de fora e o que escondeu os documentos"
    )
    assert "NAO serao baixados" in com_sobra

    _preparar_indice(monkeypatch, sem_numero=0)
    dcp._paginas_do_indice(object(), 5)
    sem_sobra = capsys.readouterr().out
    assert "todos com caixa de marcacao e numero" in sem_sobra
    assert "[ATENCAO]" not in sem_sobra
