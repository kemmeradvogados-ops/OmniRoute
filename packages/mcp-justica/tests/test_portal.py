"""Reconhecimento de portal.

O comando so LE a estrutura da pagina. O que se testa aqui e a autorizacao:
o endereco que o operador digita vira permissao efemera, e nada alem dele
passa, nem mesmo uma pagina vizinha do mesmo portal.
"""

import pathlib

import pytest

from justica_mcp.core.guarda_navegacao import Acao, GuardaNavegacao, Modo
from justica_mcp.portal import PortalIndisponivel, permissao_efemera
from conftest import fonte_da_consulta

ENDERECO = "https://eproc1g.tjrj.jus.br/eproc/externo_controlador.php?acao=principal"


def _guarda(url=ENDERECO):
    return GuardaNavegacao(modo=Modo.ENSAIO, permissoes=[permissao_efemera(url)])


def test_autoriza_o_endereco_digitado_pelo_operador():
    assert _guarda().avaliar(Acao.NAVEGAR, ENDERECO).permitido is True


def test_nao_autoriza_pagina_vizinha_do_mesmo_portal():
    """Autorizar um endereco nao pode liberar o portal inteiro: a pagina ao
    lado pode ser justamente a de expedientes."""
    vizinha = "https://eproc1g.tjrj.jus.br/eproc/outra_pagina.php"
    assert _guarda().avaliar(Acao.NAVEGAR, vizinha).permitido is False


def test_nao_autoriza_outro_dominio():
    assert _guarda().avaliar(Acao.NAVEGAR, "https://outro.jus.br/eproc").permitido is False


def test_query_string_diferente_no_mesmo_caminho_continua_autorizada():
    """A ancora e esquema, dominio e caminho. Parametro de consulta varia a
    cada sessao e travar nele tornaria o comando inutilizavel."""
    outra = ENDERECO.replace("acao=principal", "acao=principal&x=1")
    assert _guarda().avaliar(Acao.NAVEGAR, outra).permitido is True


def test_termo_de_risco_bloqueia_mesmo_o_endereco_digitado():
    """Se o operador colar sem querer o endereco de abertura de expediente, a
    trava barra. A autorizacao dele nao vence a segunda camada."""
    perigoso = "https://eproc1g.tjrj.jus.br/eproc/dar-ciencia.php?id=9"
    assert _guarda(perigoso).avaliar(Acao.NAVEGAR, perigoso).permitido is False


def test_endereco_sem_esquema_e_recusado_com_orientacao():
    with pytest.raises(PortalIndisponivel, match="barra do navegador"):
        permissao_efemera("eproc1g.tjrj.jus.br/eproc")


def test_esquema_de_arquivo_e_recusado():
    with pytest.raises(PortalIndisponivel):
        permissao_efemera("file:///C:/algum/arquivo.html")


def test_clique_continua_bloqueado_mesmo_na_tela_autorizada():
    """Reconhecimento e somente leitura: autorizar o endereco nao autoriza
    interagir com ele."""
    g = _guarda()
    assert g.avaliar(Acao.CLICAR, "#btnEntrar", url=ENDERECO).permitido is False
    assert g.avaliar(Acao.PREENCHER, "#txtSenha", url=ENDERECO).permitido is False


def test_leitura_de_estrutura_e_permitida():
    assert _guarda().avaliar(Acao.LER, "formulario").permitido is True


# ---------------- campo real contra campo espelho ----------------

class _Elemento:
    """Dublê do elemento do Playwright, com apenas a caixa delimitadora."""

    def __init__(self, caixa):
        self._caixa = caixa

    def bounding_box(self):
        return self._caixa


def _caixa(x, y, largura=120, altura=24):
    return {"x": x, "y": y, "width": largura, "height": altura}


def test_campo_dentro_da_tela():
    from justica_mcp.portal import _na_tela

    assert _na_tela(_Elemento(_caixa(10, 200)), 1280, 720) is True


def test_campo_empurrado_para_fora_da_tela():
    """Padrao classico de campo espelho: `position:absolute; left:-9999px`.
    O `is_visible` do Playwright devolve verdadeiro nesse caso, porque so exige
    caixa nao vazia, entao confiar nele confundiria o espelho com o campo real
    e o preenchimento falharia sem mensagem. Defeito encontrado ao testar o
    reconhecimento contra uma pagina que reproduz a estrutura do eproc."""
    from justica_mcp.portal import _na_tela

    assert _na_tela(_Elemento(_caixa(-9999, 200)), 1280, 720) is False


def test_campo_acima_ou_abaixo_da_area_visivel():
    from justica_mcp.portal import _na_tela

    assert _na_tela(_Elemento(_caixa(10, -500)), 1280, 720) is False
    assert _na_tela(_Elemento(_caixa(10, 5000)), 1280, 720) is False
    assert _na_tela(_Elemento(_caixa(5000, 200)), 1280, 720) is False


def test_elemento_sem_caixa_nao_esta_na_tela():
    """`display:none` nao produz caixa."""
    from justica_mcp.portal import _na_tela

    assert _na_tela(_Elemento(None), 1280, 720) is False


def test_campo_na_borda_ainda_conta_como_na_tela():
    from justica_mcp.portal import _na_tela

    assert _na_tela(_Elemento(_caixa(-10, 200)), 1280, 720) is True, "parcialmente visivel"


# ---------------- ensaio de login: preenche, nao envia ----------------

def _permissao_do_ensaio(url=ENDERECO, usuario="#txtUsuario", senha="#pwdSenha"):
    """Reproduz a permissao que `ensaiar_login` monta: preenchimento liberado
    nos dois campos, NENHUM clique liberado."""
    from justica_mcp.core.guarda_navegacao import Permissao

    base = permissao_efemera(url)
    return Permissao(
        padrao_url=base.padrao_url,
        descricao="tela de login, ensaio de preenchimento sem envio",
        conferido_em="execucao atual",
        seletores_clicaveis=(),
        seletores_preenchiveis=(usuario, senha),
    )


def _guarda_ensaio():
    return GuardaNavegacao(modo=Modo.LEITURA, permissoes=[_permissao_do_ensaio()])


def test_ensaio_permite_preencher_os_dois_campos():
    g = _guarda_ensaio()
    assert g.avaliar(Acao.PREENCHER, "#txtUsuario", url=ENDERECO).permitido is True
    assert g.avaliar(Acao.PREENCHER, "#pwdSenha", url=ENDERECO).permitido is True


def test_ensaio_nunca_deixa_clicar_em_entrar():
    """A garantia central do ensaio. Se o preenchimento nao funcionar e o
    codigo clicar assim mesmo, isso conta como tentativa de login falha, e
    tentativas repetidas bloqueiam a conta do advogado. A impossibilidade nao
    pode depender de eu lembrar de nao chamar o clique: a trava barra."""
    g = _guarda_ensaio()
    for seletor in ("#sbmEntrar", "button[name=sbmEntrar]", "input[value='Certificado Digital']"):
        assert g.avaliar(Acao.CLICAR, seletor, url=ENDERECO).permitido is False


def test_ensaio_nao_preenche_campo_fora_da_lista():
    """A caixa de busca do menu nao faz parte do login e nao deve ser tocada."""
    g = _guarda_ensaio()
    assert g.avaliar(Acao.PREENCHER, "#sidebar-searchbox", url=ENDERECO).permitido is False


def test_ensaio_nao_baixa_nada():
    """O ensaio de login nao autoriza download; so o comando de consulta o faz,
    e apenas enquanto copia os documentos."""
    g = _guarda_ensaio()
    assert g.permitir_download is False
    assert g.avaliar(Acao.BAIXAR, "autos.pdf", url=ENDERECO).permitido is False


# ---------------- envio unico de login ----------------

def _campo(**kw):
    from justica_mcp.portal import Campo

    base = dict(marcador="input", tipo="text", nome=None, identificador=None,
                rotulo=None, texto_visivel=None, e_senha=False, extras={})
    base.update(kw)
    return Campo(**base)


def test_reconhece_campo_de_segundo_fator_por_autocomplete():
    from justica_mcp.portal import _parece_segundo_fator

    assert _parece_segundo_fator(_campo(extras={"autocomplete": "one-time-code"})) is True


def test_reconhece_campo_de_segundo_fator_por_rotulo_e_nome():
    from justica_mcp.portal import _parece_segundo_fator

    assert _parece_segundo_fator(_campo(rotulo="Código de verificação")) is True
    assert _parece_segundo_fator(_campo(nome="txtToken")) is True
    assert _parece_segundo_fator(_campo(identificador="campo2fa")) is True


def test_reconhece_campo_de_segundo_fator_por_tamanho_curto():
    from justica_mcp.portal import _parece_segundo_fator

    assert _parece_segundo_fator(_campo(extras={"maxlength": "6"})) is True


def test_campo_comum_nao_e_confundido_com_segundo_fator():
    from justica_mcp.portal import _parece_segundo_fator

    assert _parece_segundo_fator(_campo(nome="txtUsuario", extras={"maxlength": "30"})) is False
    assert _parece_segundo_fator(_campo(rotulo="Senha", extras={"maxlength": "40"})) is False


def _permissao_do_envio(url=ENDERECO):
    from justica_mcp.core.guarda_navegacao import Permissao

    base = permissao_efemera(url)
    return Permissao(
        padrao_url=base.padrao_url,
        descricao="tela de login, envio unico autorizado pelo operador",
        conferido_em="execucao atual",
        seletores_clicaveis=("#sbmEntrar",),
        seletores_preenchiveis=("#txtUsuario", "#pwdSenha"),
    )


def test_envio_libera_apenas_o_botao_entrar():
    """Autorizar o envio nao autoriza o resto da tela. O botao de certificado
    digital, por exemplo, segue barrado."""
    g = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[_permissao_do_envio()])
    assert g.avaliar(Acao.CLICAR, "#sbmEntrar", url=ENDERECO).permitido is True
    assert g.avaliar(Acao.CLICAR, "#btnCertificado", url=ENDERECO).permitido is False
    assert g.avaliar(Acao.BAIXAR, "autos.pdf", url=ENDERECO).permitido is False


def test_envio_recusa_sem_confirmacao_do_operador():
    """A confirmacao fica na linha de comando porque tentativa falha repetida
    bloqueia a conta do advogado."""
    from justica_mcp.portal import entrar

    assert entrar(ENDERECO, "TRF2", "eproc", confirmado=False) == 1


# ---------------- autenticacao completa ----------------

def _permissao_autenticacao(url=ENDERECO):
    from justica_mcp.core.guarda_navegacao import Permissao

    base = permissao_efemera(url)
    return Permissao(
        padrao_url=base.padrao_url,
        descricao="autenticacao completa autorizada pelo operador",
        conferido_em="execucao atual",
        seletores_clicaveis=("#sbmEntrar", "#btnValidar"),
        seletores_preenchiveis=("#txtUsuario", "#pwdSenha", "#txtAcessoCodigo"),
    )


def _guarda_autenticacao():
    return GuardaNavegacao(modo=Modo.LEITURA, permissoes=[_permissao_autenticacao()])


def test_autenticacao_libera_so_o_necessario():
    g = _guarda_autenticacao()
    for seletor in ("#txtUsuario", "#pwdSenha", "#txtAcessoCodigo"):
        assert g.avaliar(Acao.PREENCHER, seletor, url=ENDERECO).permitido is True
    for seletor in ("#sbmEntrar", "#btnValidar"):
        assert g.avaliar(Acao.CLICAR, seletor, url=ENDERECO).permitido is True


def test_caixa_de_dispositivo_confiavel_nunca_e_marcada():
    """Marca-la facilitaria as proximas execucoes, e e por isso que nao se
    marca: o cofre ja gera o codigo, entao nao ha ganho, so perda de protecao.
    Bloqueada duas vezes: nao esta na lista, e o nome casa com termo de risco."""
    g = _guarda_autenticacao()
    d = g.avaliar(Acao.CLICAR, "#chkLiberarDispositivo", url=ENDERECO)
    assert d.permitido is False


def test_botoes_destrutivos_da_tela_de_segundo_fator_sao_barrados():
    """A tela de segundo fator do eproc traz "Desativar 2FA" e "Cancelar
    Dispositivos Liberados" ao lado do campo do codigo. Um clique errado ali
    enfraquece a conta de forma duradoura."""
    g = _guarda_autenticacao()
    for seletor in ("#btnDesativar2FA", "#btnCancelarDispositivos", "a[href*=desativar]"):
        assert g.avaliar(Acao.CLICAR, seletor, url=ENDERECO).permitido is False


def test_autenticacao_recusa_sem_confirmacao():
    from justica_mcp.portal import autenticar

    assert autenticar(ENDERECO, "TRF2", "eproc", confirmado=False) == 1


def test_caixa_de_selecao_nao_e_campo_de_codigo():
    """Falso positivo encontrado em campo: a caixa "Nao usar o 2FA neste
    dispositivo" era apontada como campo do autenticador, que e o oposto do
    que ela faz."""
    from justica_mcp.portal import _parece_segundo_fator

    caixa = _campo(tipo="checkbox", nome="chkLiberarDispositivo",
                   rotulo="Não usar o 2FA neste dispositivo e navegador")
    assert _parece_segundo_fator(caixa) is False


# ---------------- selecao de perfil ----------------

def _botao(identificador, texto, formulario="frmEscolherUsuario", na_tela=True):
    from justica_mcp.portal import Campo

    return Campo(marcador="button", tipo="button", nome=None,
                 identificador=identificador, rotulo=None, texto_visivel=texto,
                 e_senha=False, na_tela=na_tela, formulario=formulario, extras={})


PERFIS_REAIS = [
    _botao("tr0", "RJ000111\nADVOGADO"),
    _botao("tr1", "SP000222\nADVOGADO"),
]


def test_encontra_os_perfis_do_formulario_de_escolha():
    """Estrutura confirmada em campo em 21 de setembro de 2026: os botoes de
    inscricao vivem no formulario `frmEscolherUsuario`."""
    from justica_mcp.portal import _perfis_disponiveis

    perfis = _perfis_disponiveis(PERFIS_REAIS)
    assert [p[0] for p in perfis] == ["tr0", "tr1"]


def test_ignora_botoes_fora_do_formulario_de_escolha():
    """A mesma tela traz botoes de menu e de rolagem, que nao sao perfis."""
    from justica_mcp.portal import _perfis_disponiveis

    ruido = [
        _botao("btnProfile", "account_circle", formulario=None),
        _botao("backTop", "keyboard_arrow_up", formulario=None, na_tela=False),
    ]
    assert _perfis_disponiveis(ruido + PERFIS_REAIS) == [
        ("tr0", "RJ000111\nADVOGADO"), ("tr1", "SP000222\nADVOGADO"),
    ]


def test_casa_perfil_por_trecho_do_rotulo():
    from justica_mcp.portal import _casar_perfil, _perfis_disponiveis

    # `_casar_perfil` recebe os pares ja extraidos, nao os campos crus.
    pares = _perfis_disponiveis(PERFIS_REAIS)
    assert _casar_perfil(pares, "RJ000111")[0] == "tr0"
    assert _casar_perfil(pares, "sp000222")[0] == "tr1", "caixa nao importa"
    assert _casar_perfil(pares, "000111")[0] == "tr0", "trecho basta"


def test_perfil_inexistente_nao_casa_com_nada():
    """Casar por aproximacao aqui seria pior que falhar: o perfil determina
    quais processos aparecem, e entrar no errado da visao incompleta sem aviso."""
    from justica_mcp.portal import _casar_perfil, _perfis_disponiveis

    assert _casar_perfil(_perfis_disponiveis(PERFIS_REAIS), "MG999999") is None


def test_tela_sem_perfis_nao_inventa_nenhum():
    from justica_mcp.portal import _perfis_disponiveis

    assert _perfis_disponiveis([_botao("btnConsultar", "Consultar", formulario=None)]) == []


# ---------------- duplicatas na barra superior ----------------

class _PaginaFalsa:
    """Dublê de pagina com varias ocorrencias do mesmo seletor."""

    def __init__(self, elementos):
        self._elementos = elementos
        self.viewport_size = {"width": 1280, "height": 720}

    def query_selector_all(self, seletor):
        return self._elementos


class _El:
    def __init__(self, visivel, caixa, marca):
        self._v, self._c, self.marca = visivel, caixa, marca

    def is_visible(self):
        return self._v

    def bounding_box(self):
        return self._c


def test_escolhe_a_ocorrencia_que_esta_na_tela():
    """O eproc monta duas barras superiores, uma para tela grande e outra para
    telefone, com os MESMOS identificadores. Preencher a oculta falha em
    silencio: nao levanta erro, simplesmente nao acontece nada."""
    from justica_mcp.portal import elemento_visivel

    oculta = _El(False, None, "barra-telefone")
    visivel = _El(True, {"x": 300, "y": 20, "width": 200, "height": 30}, "barra-grande")
    pagina = _PaginaFalsa([oculta, visivel])
    assert elemento_visivel(pagina, "#txtNumProcessoPesquisaRapida").marca == "barra-grande"


def test_ignora_ocorrencia_fora_da_tela():
    from justica_mcp.portal import elemento_visivel

    fora = _El(True, {"x": -9999, "y": 20, "width": 200, "height": 30}, "fora")
    dentro = _El(True, {"x": 10, "y": 20, "width": 200, "height": 30}, "dentro")
    assert elemento_visivel(_PaginaFalsa([fora, dentro]), "#x").marca == "dentro"


def test_sem_ocorrencia_visivel_devolve_nada():
    from justica_mcp.portal import elemento_visivel

    assert elemento_visivel(_PaginaFalsa([_El(False, None, "a")]), "#x") is None


def test_botao_de_salvar_cadastro_e_termo_de_risco():
    """A autenticacao desemboca na tela "Alterar Cadastro" quando o portal
    exige atualizacao. Um clique em Salvar alteraria o cadastro do advogado
    no tribunal."""
    g = _guarda_autenticacao()
    for seletor in ("button[name=btnSalvar]", "#btnExcluir", "#btnGravarDados"):
        assert g.avaliar(Acao.CLICAR, seletor, url=ENDERECO).permitido is False


# ---------------- consulta autenticada de processo ----------------

def _permissao_busca(url=ENDERECO):
    from justica_mcp.core.guarda_navegacao import Permissao
    from justica_mcp.portal import BOTAO_BUSCA, BUSCA_RAPIDA

    return Permissao(
        padrao_url=permissao_efemera(url).padrao_url,
        descricao="busca rapida de processo, somente leitura",
        conferido_em="execucao atual",
        seletores_clicaveis=(BOTAO_BUSCA,),
        seletores_preenchiveis=(BUSCA_RAPIDA,),
    )


def test_busca_libera_somente_o_campo_e_o_botao_de_pesquisa():
    from justica_mcp.portal import BOTAO_BUSCA, BUSCA_RAPIDA

    g = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[_permissao_busca()])
    assert g.avaliar(Acao.PREENCHER, BUSCA_RAPIDA, url=ENDERECO).permitido is True
    assert g.avaliar(Acao.CLICAR, BOTAO_BUSCA, url=ENDERECO).permitido is True


def test_busca_nao_encosta_no_formulario_de_cadastro():
    """A consulta acontece na mesma pagina em que o portal exibe "Alterar
    Cadastro", porque a barra de busca vive em formulario separado. O cadastro
    tem de continuar inteiramente barrado."""
    g = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[_permissao_busca()])
    for seletor in ("#txtRgNum", "#txtIdentPrinc", "#txtDataEmissao"):
        assert g.avaliar(Acao.PREENCHER, seletor, url=ENDERECO).permitido is False
    for seletor in ("button[name=btnSalvar]", "#btnIncDoc", "#btnVoltar"):
        assert g.avaliar(Acao.CLICAR, seletor, url=ENDERECO).permitido is False


def test_consulta_recusa_numero_invalido():
    """Numero com digito errado nao vai a rede: consultar assim devolveria
    "nao encontrado" e o agente concluiria que o processo nao existe."""
    from justica_mcp.portal import consultar_processo

    assert consultar_processo(ENDERECO, "TRF2", "eproc", "0000001-99.2026.4.02.5101",
                              confirmado=True) == 1


def test_consulta_recusa_sem_confirmacao():
    from justica_mcp.portal import consultar_processo

    numero = "5001234-54.2023.4.02.5101"
    assert consultar_processo(ENDERECO, "TRF2", "eproc", numero, confirmado=False) == 1


# ---------------- permissao de origem, para documentos ----------------

def test_permissao_de_origem_cobre_outros_caminhos_do_portal():
    """Os arquivos de um processo ficam em caminhos proprios do portal, fora do
    endereco da tela. A permissao ancorada no caminho exato os barrava, e a
    trava estava certa: a suposicao e que era estreita demais."""
    from justica_mcp.core.guarda_navegacao import Acao, GuardaNavegacao, Modo
    from justica_mcp.portal import permissao_de_origem

    g = GuardaNavegacao(
        modo=Modo.LEITURA,
        permissoes=[permissao_de_origem(ENDERECO, "documentos")],
        permitir_download=True,
    )
    assert g.avaliar(Acao.BAIXAR, "https://eproc1g.tjrj.jus.br/doc/123.pdf").permitido is True
    assert g.avaliar(Acao.BAIXAR, "https://eproc1g.tjrj.jus.br/outro/x.pdf").permitido is True


def test_permissao_de_origem_nao_cobre_outro_dominio():
    """O alargamento e o minimo: mesma origem, e nada alem."""
    from justica_mcp.core.guarda_navegacao import Acao, GuardaNavegacao, Modo
    from justica_mcp.portal import permissao_de_origem

    g = GuardaNavegacao(
        modo=Modo.LEITURA,
        permissoes=[permissao_de_origem(ENDERECO, "documentos")],
        permitir_download=True,
    )
    assert g.avaliar(Acao.BAIXAR, "https://outro.jus.br/doc/1.pdf").permitido is False
    assert g.avaliar(Acao.BAIXAR, "https://eproc1g.tjrj.jus.br.mau.site/x").permitido is False


def test_permissao_de_origem_nao_libera_clique_nem_preenchimento():
    """Autorizar download na origem nao autoriza agir nas telas dela."""
    from justica_mcp.core.guarda_navegacao import Acao, GuardaNavegacao, Modo
    from justica_mcp.portal import permissao_de_origem

    g = GuardaNavegacao(
        modo=Modo.LEITURA,
        permissoes=[permissao_de_origem(ENDERECO, "documentos")],
        permitir_download=True,
    )
    assert g.avaliar(Acao.CLICAR, "#btnQualquer", url=ENDERECO).permitido is False
    assert g.avaliar(Acao.PREENCHER, "#campo", url=ENDERECO).permitido is False


def test_auditoria_atribui_o_download_a_permissao_de_documentos():
    """A auditoria e a prova do que aconteceu. Com a permissao de documentos ao
    final da lista, a da busca casava primeiro e o registro saia com o motivo
    errado, o que enfraquece essa prova."""
    from justica_mcp.core.guarda_navegacao import Acao, GuardaNavegacao, Modo
    from justica_mcp.portal import permissao_de_origem

    g = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[_permissao_busca()],
                        permitir_download=True)
    g.permissoes.insert(0, permissao_de_origem(ENDERECO, "documentos do processo"))
    d = g.avaliar(Acao.BAIXAR, "https://eproc1g.tjrj.jus.br/eproc/doc.pdf")
    assert d.permitido is True
    assert "documentos do processo" in d.motivo


# --------------------------------------------------------------------------
# Endereco e perfil vindos do .env
#
# A linha de comando exigia `--url` a cada execucao, embora o endereco ja
# morasse no ambiente para o servidor. Repetir o endereco a mao convida a
# errar o destino da autenticacao, que e precisamente o que este projeto
# existe para evitar.
# --------------------------------------------------------------------------

from argparse import Namespace

from justica_mcp.core.acesso import PortalNaoConfigurado
from justica_mcp.portal import _do_ambiente


def _args(**extra):
    base = {"tribunal": "TRF2", "sistema": "eproc", "url": None}
    base.update(extra)
    return Namespace(**base)


def test_endereco_vem_do_ambiente_quando_nao_veio_no_comando(monkeypatch, capsys):
    monkeypatch.setenv("JUSTICA_PORTAL_TRF2_EPROC_URL", "https://eproc.exemplo/eproc/")
    args = _args()
    _do_ambiente(args)
    assert args.url == "https://eproc.exemplo/eproc/"
    # O usuario precisa saber de onde veio o endereco que vai receber a senha.
    assert "vindo do .env" in capsys.readouterr().out


def test_endereco_do_comando_tem_precedencia_sobre_o_ambiente(monkeypatch):
    monkeypatch.setenv("JUSTICA_PORTAL_TRF2_EPROC_URL", "https://do-ambiente/")
    args = _args(url="https://do-comando/")
    _do_ambiente(args)
    assert args.url == "https://do-comando/"


def test_perfil_vem_do_ambiente_quando_nao_veio_no_comando(monkeypatch):
    monkeypatch.setenv("JUSTICA_PORTAL_TRF2_EPROC_URL", "https://eproc.exemplo/")
    monkeypatch.setenv("JUSTICA_PORTAL_TRF2_EPROC_PERFIL", "RJ000111")
    args = _args(perfil=None)
    _do_ambiente(args)
    assert args.perfil == "RJ000111"


def test_perfil_do_comando_tem_precedencia(monkeypatch):
    monkeypatch.setenv("JUSTICA_PORTAL_TRF2_EPROC_URL", "https://eproc.exemplo/")
    monkeypatch.setenv("JUSTICA_PORTAL_TRF2_EPROC_PERFIL", "RJ000111")
    args = _args(url="https://x/", perfil="RJ999999")
    _do_ambiente(args)
    assert args.perfil == "RJ999999"


def test_sem_endereco_no_comando_e_no_ambiente_orienta_o_que_configurar(monkeypatch):
    monkeypatch.delenv("JUSTICA_PORTAL_TRF2_EPROC_URL", raising=False)
    with pytest.raises(PortalNaoConfigurado) as erro:
        _do_ambiente(_args())
    assert "JUSTICA_PORTAL_TRF2_EPROC_URL" in str(erro.value)


def test_ambiente_incompleto_nao_atrapalha_quem_passou_o_endereco(monkeypatch):
    """Quem informa `--url` nao pode ser barrado por falta de configuracao:
    o comando explicito e autossuficiente."""
    monkeypatch.delenv("JUSTICA_PORTAL_TRF2_EPROC_URL", raising=False)
    args = _args(url="https://do-comando/", perfil=None)
    _do_ambiente(args)
    assert args.url == "https://do-comando/"
    assert args.perfil is None


def test_comando_sem_perfil_no_namespace_nao_quebra(monkeypatch):
    """`entrar` e `ensaiar-login` nao tem `--perfil`. O completamento nao pode
    supor que o campo exista."""
    monkeypatch.setenv("JUSTICA_PORTAL_TRF2_EPROC_URL", "https://eproc.exemplo/")
    args = _args()
    _do_ambiente(args)
    assert args.url == "https://eproc.exemplo/"
    assert not hasattr(args, "perfil")


# --------------------------------------------------------------------------
# Relato da tela intermediaria da copia integral
#
# Em campo, 21/09/2026: o clique em #btnDownloadCompletoRS NAO devolve arquivo.
# O eproc abre uma tela pedindo que a copia seja gerada. O comando nao pode
# adivinhar o segundo clique: precisa relatar o que achou e parar.
# --------------------------------------------------------------------------

from justica_mcp.portal import Campo, _relatar_tela


class _TelaDeGeracao:
    """O minimo que `_relatar_tela` consome. Nao simula o Playwright inteiro:
    simula o contrato usado, que e o que o teste precisa fixar."""

    def __init__(self, botoes, ligacoes=(), url="https://eproc.exemplo/gerar"):
        self.url = url
        self._botoes = botoes
        self._ligacoes = list(ligacoes)

    def title(self):
        return ":: eproc - Gerar copia ::"

    def query_selector_all(self, seletor):
        return self._ligacoes if seletor == "a[href]" else []


class _Ligacao:
    def __init__(self, texto, href):
        self._texto, self._href = texto, href

    def inner_text(self):
        return self._texto

    def get_attribute(self, nome):
        return self._href if nome == "href" else None


def _botao_simples(identificador, texto, na_tela=True):
    return Campo(
        marcador="button", tipo="button", nome=None, identificador=identificador,
        rotulo=None, texto_visivel=texto, e_senha=False, na_tela=na_tela, extras={},
    )


def test_relato_lista_os_botoes_na_tela(monkeypatch, capsys):
    pagina = _TelaDeGeracao([_botao_simples("btnGerar", "Gerar arquivo completo")])
    monkeypatch.setattr(
        "justica_mcp.portal._coletar", lambda p: ([], p._botoes)
    )
    _relatar_tela(pagina, "TELA APOS O CLIQUE")
    saida = capsys.readouterr().out
    assert "TELA APOS O CLIQUE" in saida
    assert "#btnGerar" in saida
    assert "Gerar arquivo completo" in saida
    assert "https://eproc.exemplo/gerar" in saida


def test_relato_mostra_botao_fora_da_tela_quando_nao_ha_nenhum_visivel(monkeypatch, capsys):
    """Se nada esta na tela, esconder a lista deixaria o relato inutil: melhor
    mostrar marcado como fora da tela do que nao mostrar nada."""
    pagina = _TelaDeGeracao([_botao_simples("btnEscondido", "Gerar", na_tela=False)])
    monkeypatch.setattr("justica_mcp.portal._coletar", lambda p: ([], p._botoes))
    _relatar_tela(pagina, "X")
    saida = capsys.readouterr().out
    assert "fora da tela" in saida
    assert "#btnEscondido" in saida


def test_relato_destaca_ligacoes_com_termo_de_copia(monkeypatch, capsys):
    pagina = _TelaDeGeracao(
        [],
        ligacoes=[
            _Ligacao("Gerar arquivo completo", "controlador.php?acao=gerar"),
            _Ligacao("Voltar", "controlador.php?acao=voltar"),
        ],
    )
    monkeypatch.setattr("justica_mcp.portal._coletar", lambda p: ([], []))
    _relatar_tela(pagina, "X")
    saida = capsys.readouterr().out
    assert "acao=gerar" in saida
    assert "acao=voltar" not in saida


def test_relato_nao_quebra_quando_a_estrutura_nao_pode_ser_lida(monkeypatch, capsys):
    """O relato e diagnostico: falhar nele nao pode derrubar a consulta, que ja
    entregou eventos e partes."""
    def explode(_):
        raise RuntimeError("pagina fechada")

    monkeypatch.setattr("justica_mcp.portal._coletar", explode)
    _relatar_tela(_TelaDeGeracao([]), "X")
    assert "Nao foi possivel ler a estrutura" in capsys.readouterr().out


# --------------------------------------------------------------------------
# Segundo fator que nao e pedido
#
# Em campo, 21/09/2026: apos enviar a credencial, a tela do codigo nao
# apareceu. Credencial recusada e sessao ainda valida chegavam ao mesmo
# ponto com a mesma mensagem de uma linha, e as duas pedem providencias
# opostas: uma manda parar, a outra manda seguir.
# --------------------------------------------------------------------------

from justica_mcp.portal import _ja_autenticado


def test_tela_de_perfil_prova_que_a_sessao_esta_aberta(monkeypatch):
    """A selecao de perfil nao existe antes da autenticacao, entao serve de
    prova positiva."""
    perfis = [
        _botao("tr0", "RJ000111\nADVOGADO"),
        _botao("tr1", "SP000222\nADVOGADO"),
    ]
    monkeypatch.setattr("justica_mcp.portal._coletar", lambda p: ([], perfis))
    assert _ja_autenticado(object()) is True


def test_tela_sem_perfil_nao_conta_como_autenticada(monkeypatch):
    """Deduzir autenticacao da AUSENCIA da tela de codigo seria concluir a
    partir de ausencia. O preco de errar e seguir como autenticado quando a
    credencial foi recusada."""
    monkeypatch.setattr(
        "justica_mcp.portal._coletar",
        lambda p: ([], [_botao("btnEntrar", "Entrar", formulario=None)]),
    )
    assert _ja_autenticado(object()) is False


def test_tela_ilegivel_nao_conta_como_autenticada(monkeypatch):
    """Falha ao ler a estrutura nao pode virar 'esta dentro'."""
    def explode(_):
        raise RuntimeError("pagina fechada")

    monkeypatch.setattr("justica_mcp.portal._coletar", explode)
    assert _ja_autenticado(object()) is False


# --------------------------------------------------------------------------
# Desafio "Confirme que e humano" do Cloudflare
#
# Visto no eproc do Tribunal Regional Federal da 2a Regiao em 21/09/2026.
# Este projeto NAO resolve nem contorna o desafio: e protecao do tribunal, e
# automatiza-la seria contorna-la em nome do advogado, com o risco sendo dele.
# O programa so espera a pessoa marcar a caixa na janela aberta.
# --------------------------------------------------------------------------

from justica_mcp.portal import _aguardar_desafio_humano, _ha_desafio_humano


class _TelaComDesafio:
    """Pagina falsa que comeca com o desafio e libera o login apos N consultas,
    simulando o operador marcando a caixa."""

    def __init__(self, libera_apos=2, marca='iframe[src*="challenges.cloudflare.com"]'):
        self.consultas = 0
        self.libera_apos = libera_apos
        self.marca = marca
        self.esperas = 0

    def query_selector(self, seletor):
        if seletor == self.marca:
            return object() if self.consultas < self.libera_apos else None
        if seletor == "#txtUsuario":
            self.consultas += 1
            return _CampoVisivel() if self.consultas > self.libera_apos else None
        return None

    def wait_for_timeout(self, ms):
        self.esperas += 1


class _CampoVisivel:
    def is_visible(self):
        return True


def test_reconhece_o_desafio_do_cloudflare():
    class Tela:
        def query_selector(self, seletor):
            return object() if "challenges.cloudflare.com" in seletor else None

    assert _ha_desafio_humano(Tela()) is True


def test_reconhece_o_campo_de_resposta_do_desafio():
    class Tela:
        def query_selector(self, seletor):
            return object() if seletor == 'input[name="cf-turnstile-response"]' else None

    assert _ha_desafio_humano(Tela()) is True


def test_tela_sem_desafio_nao_e_confundida():
    class Tela:
        def query_selector(self, seletor):
            return None

    assert _ha_desafio_humano(Tela()) is False


def test_sem_desafio_a_espera_nao_atrapalha():
    class Tela:
        def query_selector(self, seletor):
            return None

    assert _aguardar_desafio_humano(Tela(), "#txtUsuario", 5, oculto=False) is True


def test_espera_ate_o_operador_resolver(capsys):
    tela = _TelaComDesafio(libera_apos=2)
    assert _aguardar_desafio_humano(tela, "#txtUsuario", 30, oculto=False) is True
    saida = capsys.readouterr().out
    assert "DESAFIO DO CLOUDFLARE" in saida
    assert "nao resolve o desafio" in saida
    assert tela.esperas >= 1


def test_navegador_oculto_recusa_em_vez_de_fingir(capsys):
    """Sem janela visivel ninguem pode responder. Ficar esperando em silencio
    ate o tempo acabar esconderia do operador o que precisa ser feito."""
    tela = _TelaComDesafio(libera_apos=99)
    assert _aguardar_desafio_humano(tela, "#txtUsuario", 30, oculto=True) is False
    saida = capsys.readouterr().out
    assert "SEM --oculto" in saida
    assert tela.esperas == 0


def test_tempo_esgotado_devolve_falso_sem_enviar_nada(capsys):
    tela = _TelaComDesafio(libera_apos=9999)
    assert _aguardar_desafio_humano(tela, "#txtUsuario", 0, oculto=False) is False
    saida = capsys.readouterr().out
    assert "Tempo esgotado" in saida
    # A mensagem precisa dizer se o desafio continua na tela: sem isso o
    # operador nao sabe se a caixa nao foi marcada ou se o portal mudou de tela.
    assert "Desafio ainda na tela: sim" in saida


def test_espera_aceita_criterio_proprio_de_conclusao():
    """Resolvido no meio do login, o portal pode ir direto ao segundo fator ou
    a selecao de perfil. Esperar por uma tela so faria o comando desistir de um
    login que deu certo."""
    estado = {"consultas": 0}

    class Tela:
        def query_selector(self, seletor):
            if "challenges.cloudflare.com" in seletor:
                return object() if estado["consultas"] < 2 else None
            return None

        def wait_for_timeout(self, ms):
            estado["consultas"] += 1

    def pronto(_):
        return estado["consultas"] >= 2

    assert _aguardar_desafio_humano(Tela(), "#txtAcessoCodigo", 30, False, pronto) is True


def test_criterio_proprio_que_nunca_conclui_respeita_o_tempo(capsys):
    class Tela:
        def query_selector(self, seletor):
            return object() if "challenges.cloudflare.com" in seletor else None

        def wait_for_timeout(self, ms):
            pass

    assert _aguardar_desafio_humano(
        Tela(), "#txtAcessoCodigo", 0, False, lambda _: False
    ) is False
    assert "Tempo esgotado" in capsys.readouterr().out


# --------------------------------------------------------------------------
# Perfil do navegador
#
# Cada execucao abria um navegador vazio (`launch` + `new_page`), entao para o
# Cloudflare o advogado era um visitante inedito TODA vez, e o desafio
# reaparecia sempre. Cada reaparicao custava uma tentativa do teto e a presenca
# dele diante da tela.
# --------------------------------------------------------------------------

from justica_mcp.portal import VARIAVEL_PERFIL_EFEMERO, abrir_navegador, pasta_do_navegador


class _Chromium:
    def __init__(self):
        self.persistente = None
        self.efemero = False
        self.opcoes = {}

    def launch_persistent_context(self, pasta, **kw):
        self.persistente = pasta
        self.opcoes = kw
        return _Contexto()

    def launch(self, **kw):
        self.efemero = True
        return _Navegador()


class _Contexto:
    pages: list = []

    def new_page(self, **_opcoes):
        return "pagina-do-contexto"


class _Navegador:
    def __init__(self):
        self.opcoes_da_pagina = {}

    # `no_viewport` chega aqui: sem ele a pagina valeria 1280x720 fixos, por
    # mais larga que a janela esteja.
    def new_page(self, **opcoes):
        self.opcoes_da_pagina = opcoes
        return "pagina-efemera"


class _Playwright:
    def __init__(self):
        self.chromium = _Chromium()


def test_por_padrao_o_perfil_e_persistente(tmp_path, monkeypatch):
    monkeypatch.setenv("JUSTICA_MCP_HOME", str(tmp_path))
    monkeypatch.delenv(VARIAVEL_PERFIL_EFEMERO, raising=False)
    p = _Playwright()
    abrir_navegador(p, True, None)
    assert p.chromium.persistente == str(tmp_path / "navegador")
    assert p.chromium.efemero is False


def test_o_perfil_fica_na_pasta_de_estado_nao_em_temporaria(tmp_path, monkeypatch):
    """Guarda cookie de sessao do portal: pertence a pasta de estado, junto da
    auditoria, e nao a um lugar que qualquer limpeza apaga."""
    monkeypatch.setenv("JUSTICA_MCP_HOME", str(tmp_path))
    assert pasta_do_navegador() == tmp_path / "navegador"
    assert pasta_do_navegador().is_dir()


def test_variavel_de_ambiente_devolve_o_descarte_a_cada_execucao(tmp_path, monkeypatch):
    """Quem preferir pagar o desafio toda vez tem como."""
    monkeypatch.setenv("JUSTICA_MCP_HOME", str(tmp_path))
    monkeypatch.setenv(VARIAVEL_PERFIL_EFEMERO, "1")
    p = _Playwright()
    _, pagina = abrir_navegador(p, True, None)
    assert p.chromium.efemero is True
    assert p.chromium.persistente is None
    assert pagina == "pagina-efemera"


def test_valor_invalido_na_variavel_mantem_o_perfil_persistente(tmp_path, monkeypatch):
    """Erro de digitacao no .env nao pode desligar em silencio a persistencia e
    devolver o desafio a cada execucao, sem ninguem entender por que."""
    monkeypatch.setenv("JUSTICA_MCP_HOME", str(tmp_path))
    monkeypatch.setenv(VARIAVEL_PERFIL_EFEMERO, "talvez")
    p = _Playwright()
    abrir_navegador(p, True, None)
    assert p.chromium.efemero is False


def test_tempo_esgotado_distingue_desafio_que_saiu_da_tela(capsys):
    """Se o desafio sumiu mas a tela seguinte nao foi reconhecida, a causa e
    outra: provavelmente o portal voltou ao login. Dizer apenas 'tempo
    esgotado' mandava o operador procurar no lugar errado."""
    class Tela:
        """Desafio presente na entrada, ausente quando o tempo acaba: e o que
        acontece quando a pessoa marca a caixa e o portal muda de tela."""

        def __init__(self):
            self.consultas = 0

        def query_selector(self, seletor):
            self.consultas += 1
            if "challenges.cloudflare.com" in seletor and self.consultas == 1:
                return object()
            return None

        def wait_for_timeout(self, ms):
            pass

    assert _aguardar_desafio_humano(Tela(), "#x", 0, False, lambda _: False) is False
    saida = capsys.readouterr().out
    assert "Desafio ainda na tela: nao" in saida
    assert "voltado ao login" in saida


# --------------------------------------------------------------------------
# Reenvio da credencial apos o desafio
#
# Confirmado pelo operador em 21/09/2026: ele marcou a caixa, e o eproc voltou
# ao FORMULARIO DE LOGIN, nao ao segundo fator. A primeira credencial nunca
# chegou a ser avaliada, foi desviada para o desafio.
# --------------------------------------------------------------------------

from justica_mcp.portal import _reenviar_credencial


class _CampoDoFormulario:
    def __init__(self, valor=""):
        self.valor = valor
        self.cliques = 0

    def click(self):
        self.cliques += 1

    def fill(self, valor):
        self.valor = valor

    def evaluate(self, _):
        return len(self.valor)


class _Formulario:
    def __init__(self, faltando=None, senha_espelho=True):
        self.url = "https://eproc.exemplo/login"
        self.faltando = faltando or set()
        self.senha_espelho = senha_espelho
        self.campos = {}
        self.carregou = 0

    def query_selector(self, seletor):
        if seletor in self.faltando:
            return None
        if seletor == "input[name=pwdSenha]":
            if not self.senha_espelho:
                return _CampoDoFormulario("")
            return self.campos.get("#pwdSenha", _CampoDoFormulario(""))
        self.campos.setdefault(seletor, _CampoDoFormulario())
        return self.campos[seletor]

    def wait_for_load_state(self, *a, **kw):
        self.carregou += 1


class _GuardaPermissiva:
    def pode_executar(self, *a, **kw):
        return True


def _reenviar(pagina):
    return _reenviar_credencial(
        pagina, _GuardaPermissiva(), "https://eproc.exemplo/login",
        "usuario", "senha-secreta", "#txtUsuario", "#pwdSenha",
        "input[name=pwdSenha]", "#sbmEntrar", 5,
    )


def test_reenvio_preenche_e_clica_uma_vez(capsys):
    pagina = _Formulario()
    assert _reenviar(pagina) is True
    assert pagina.campos["#txtUsuario"].valor == "usuario"
    assert pagina.campos["#pwdSenha"].valor == "senha-secreta"
    assert pagina.campos["#sbmEntrar"].cliques == 1
    assert "reenviada (uma vez)" in capsys.readouterr().out


def test_reenvio_aborta_se_a_senha_nao_chegou_ao_campo_enviado(capsys):
    """A mesma trava do primeiro envio: sem conferir o campo espelho, a senha
    podia nao chegar e o clique contaria como tentativa falha."""
    pagina = _Formulario(senha_espelho=False)
    assert _reenviar(pagina) is False
    assert "#sbmEntrar" not in pagina.campos
    assert "Nada reenviado" in capsys.readouterr().out


def test_reenvio_aborta_se_o_campo_sumiu(capsys):
    pagina = _Formulario(faltando={"#txtUsuario"})
    assert _reenviar(pagina) is False
    assert "Nada reenviado" in capsys.readouterr().out


def test_reenvio_aborta_se_o_botao_sumiu(capsys):
    pagina = _Formulario(faltando={"#sbmEntrar"})
    assert _reenviar(pagina) is False
    assert "Nada reenviado" in capsys.readouterr().out


# --------------------------------------------------------------------------
# Desafio REPROVADO
#
# Em campo, 21/09/2026: o operador marcou a caixa varias vezes e o Cloudflare
# respondeu "Falha na verificacao". O recusado e o navegador automatizado, nao
# a pessoa. Sem distinguir aguardando de reprovado, ele ficaria clicando numa
# caixa que jamais vai passar.
# --------------------------------------------------------------------------

from justica_mcp.portal import _desafio_reprovado


class _Quadro:
    def __init__(self, texto):
        self._texto = texto

    def inner_text(self, _):
        return self._texto


class _PaginaComQuadros:
    def __init__(self, principal="", quadros=()):
        self._principal = principal
        self.frames = [_Quadro(t) for t in quadros]

    def inner_text(self, _):
        return self._principal


def test_reconhece_a_falha_dentro_do_quadro_do_cloudflare():
    """O texto vive no quadro do proprio Cloudflare, nao no documento
    principal: procurar so na pagina nao acharia nada."""
    p = _PaginaComQuadros(principal="eproc", quadros=["Falha na verificação\nSolução de problemas"])
    assert _desafio_reprovado(p) is True


def test_reconhece_a_falha_sem_acento():
    p = _PaginaComQuadros(quadros=["FALHA NA VERIFICACAO"])
    assert _desafio_reprovado(p) is True


def test_reconhece_a_falha_em_ingles():
    p = _PaginaComQuadros(quadros=["Verification failed"])
    assert _desafio_reprovado(p) is True


def test_desafio_aguardando_nao_e_confundido_com_reprovado():
    """Aguardando, marcar a caixa resolve. Confundir os dois mandaria o
    operador desistir de um desafio que ele ainda pode passar."""
    p = _PaginaComQuadros(quadros=["Confirme que é humano"])
    assert _desafio_reprovado(p) is False


def test_quadro_ilegivel_nao_vira_reprovacao():
    class QuadroQueExplode:
        def inner_text(self, _):
            raise RuntimeError("quadro de outra origem")

    p = _PaginaComQuadros(quadros=[])
    p.frames = [QuadroQueExplode()]
    assert _desafio_reprovado(p) is False


def test_pagina_sem_quadros_nao_quebra():
    class Simples:
        def inner_text(self, _):
            return "nada aqui"

    assert _desafio_reprovado(Simples()) is False


def test_processo_vem_do_ambiente_quando_nao_veio_no_comando(monkeypatch, capsys):
    """Numero de processo e dado de cliente: mora no .env, que o git ignora,
    e nao no comando digitado nem no codigo versionado."""
    monkeypatch.setenv("JUSTICA_PORTAL_TJRJ_PJE_URL", "https://pje.exemplo/")
    monkeypatch.setenv("JUSTICA_PORTAL_TJRJ_PJE_PROCESSO_TESTE", "0000001-02.2020.8.19.0001")
    args = Namespace(tribunal="TJRJ", sistema="pje", url=None, perfil=None, processo=None)
    _do_ambiente(args)
    # Lista, e nao texto: `--processo` e repetivel desde 24/10/2026, e o
    # padrao do .env entra na mesma forma. Texto solto faria o primeiro
    # caractere virar o processo inteiro.
    assert args.processo == ["0000001-02.2020.8.19.0001"]
    assert "Processo vindo do .env" in capsys.readouterr().out


def test_processo_do_comando_tem_precedencia(monkeypatch):
    monkeypatch.setenv("JUSTICA_PORTAL_TJRJ_PJE_URL", "https://pje.exemplo/")
    monkeypatch.setenv("JUSTICA_PORTAL_TJRJ_PJE_PROCESSO_TESTE", "0000001-02.2020.8.19.0001")
    args = Namespace(tribunal="TJRJ", sistema="pje", url="https://x/", perfil="P",
                     processo="9999999-99.2099.8.19.0001")
    _do_ambiente(args)
    assert args.processo == "9999999-99.2099.8.19.0001"


def test_endereco_completo_mas_processo_ausente_ainda_consulta_o_ambiente(monkeypatch):
    """A saida cedo do completamento nao pode pular o processo so porque o
    endereco e o perfil ja vieram."""
    monkeypatch.setenv("JUSTICA_PORTAL_TJRJ_PJE_URL", "https://pje.exemplo/")
    monkeypatch.setenv("JUSTICA_PORTAL_TJRJ_PJE_PROCESSO_TESTE", "0000001-02.2020.8.19.0001")
    args = Namespace(tribunal="TJRJ", sistema="pje", url="https://x/", perfil="P", processo=None)
    _do_ambiente(args)
    # Lista, e nao texto: `--processo` e repetivel desde 24/10/2026, e o
    # padrao do .env entra na mesma forma. Texto solto faria o primeiro
    # caractere virar o processo inteiro.
    assert args.processo == ["0000001-02.2020.8.19.0001"]


# --------------------------------------------------------------------------
# Assentamento da pagina antes de ler a estrutura
#
# No e-SAJ de Sao Paulo, 21/09/2026: o reconhecimento devolveu zero campos e
# zero botoes numa pagina com titulo 'Portal de Servicos | E-SAJ'. A pagina nao
# estava vazia; o comando e que leu antes de o script montar a tela.
# --------------------------------------------------------------------------

from justica_mcp.portal import _assentar


class _PaginaQueAssenta:
    def __init__(self, falha_rede=False, falha_seletor=False):
        self.esperou_rede = False
        self.esperou_seletor = None
        self.falha_rede = falha_rede
        self.falha_seletor = falha_seletor

    def wait_for_load_state(self, estado, timeout=None):
        if self.falha_rede:
            raise RuntimeError("rede nunca ficou ociosa")
        self.esperou_rede = (estado == "networkidle")

    def wait_for_selector(self, seletor, timeout=None):
        if self.falha_seletor:
            raise RuntimeError("nada apareceu")
        self.esperou_seletor = seletor


def test_espera_a_rede_e_depois_um_elemento():
    p = _PaginaQueAssenta()
    _assentar(p, 45)
    assert p.esperou_rede is True
    assert "input" in p.esperou_seletor and "button" in p.esperou_seletor


def test_rede_que_nunca_assenta_nao_derruba_o_reconhecimento():
    """Portal com conexao aberta permanente nunca fica ocioso. Deixar a
    excecao subir perderia o relato inteiro por causa de um retoque."""
    p = _PaginaQueAssenta(falha_rede=True)
    _assentar(p, 45)
    assert p.esperou_seletor is not None


def test_pagina_sem_elemento_algum_nao_derruba_o_reconhecimento():
    p = _PaginaQueAssenta(falha_seletor=True)
    _assentar(p, 45)
    assert p.esperou_rede is True


def test_espera_de_rede_e_limitada_mesmo_com_segundos_alto():
    """Assentar e retoque: nao pode consumir o tempo todo que o operador deu
    para o carregamento principal."""
    registrado = {}

    class Tela(_PaginaQueAssenta):
        def wait_for_load_state(self, estado, timeout=None):
            registrado["timeout"] = timeout
            super().wait_for_load_state(estado, timeout)

    _assentar(Tela(), 600)
    assert registrado["timeout"] == 20_000


# --------------------------------------------------------------------------
# Botao de envio desabilitado
#
# No e-SAJ de Sao Paulo, 21/09/2026: `#pbEntrar` vem DESABILITADO e so habilita
# quando o formulario considera os campos preenchidos. Sem conferir, um clique
# gastaria tentativa sem surtir efeito, ou esperaria ate o tempo esgotar.
# --------------------------------------------------------------------------

def test_ensaio_nunca_clica_no_botao_de_envio():
    """A garantia central do ensaio: ele confere o botao, jamais o aciona.
    Se isto quebrar, o ensaio deixa de ser seguro e vira uma tentativa."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.ensaiar_login)
    assert "is_enabled()" in fonte
    assert ".click()" in fonte  # o foco nos campos, que e permitido
    # nenhum clique no botao de envio: o seletor dele nunca aparece num clique
    for linha in fonte.splitlines():
        if ".click()" in linha:
            assert "botao_entrar" not in linha, linha
    assert "Acao.CLICAR" not in fonte


# --------------------------------------------------------------------------
# Segundo fator enviado pelo portal
#
# No e-SAJ de Sao Paulo, 21/09/2026: apos o login, `#btnReceberToken` aparece
# na tela JA DESABILITADO, o que indica codigo recem-enviado. Nao ha semente no
# cofre para essa credencial. Presumir semente para todo portal era viavel
# enquanto so existia o eproc.
# --------------------------------------------------------------------------

from justica_mcp.portal import _codigo_do_operador


def test_navegador_oculto_recusa_em_vez_de_esperar_resposta(capsys):
    """Sem janela nao ha a quem perguntar. Esperar em silencio por uma resposta
    que nunca vem e pior que recusar: prende a execucao e nao ensina nada."""
    assert _codigo_do_operador("TJSP / esaj", 6, oculto=True) is None
    assert "sem --oculto" in capsys.readouterr().out


def test_sem_terminal_recusa(monkeypatch, capsys):
    class SemTerminal:
        def isatty(self):
            return False

    monkeypatch.setattr("sys.stdin", SemTerminal())
    assert _codigo_do_operador("TJSP / esaj", 6, oculto=False) is None
    assert "nao tem terminal" in capsys.readouterr().out


def _com_terminal(monkeypatch, respostas):
    class ComTerminal:
        def isatty(self):
            return True

    monkeypatch.setattr("sys.stdin", ComTerminal())
    fila = list(respostas)
    monkeypatch.setattr("builtins.input", lambda _: fila.pop(0))


def test_aceita_o_codigo_do_tamanho_do_campo(monkeypatch):
    _com_terminal(monkeypatch, ["123456"])
    assert _codigo_do_operador("TJSP / esaj", 6, oculto=False) == "123456"


def test_recusa_tamanho_errado_e_pede_de_novo(monkeypatch, capsys):
    """Enviar codigo de tamanho errado gasta a validade curta do codigo e pode
    contar como tentativa no portal."""
    _com_terminal(monkeypatch, ["123", "123456"])
    assert _codigo_do_operador("TJSP / esaj", 6, oculto=False) == "123456"
    assert "aceita 6 digitos" in capsys.readouterr().out


def test_recusa_texto_que_nao_e_digito(monkeypatch, capsys):
    _com_terminal(monkeypatch, ["abc123", "654321"])
    assert _codigo_do_operador("TJSP / esaj", 6, oculto=False) == "654321"
    assert "So digitos" in capsys.readouterr().out


def test_vazio_cancela_sem_enviar_nada(monkeypatch, capsys):
    _com_terminal(monkeypatch, [""])
    assert _codigo_do_operador("TJSP / esaj", 6, oculto=False) is None
    assert "Cancelado" in capsys.readouterr().out


def test_desiste_apos_tres_erros_em_vez_de_insistir(monkeypatch, capsys):
    """Laco infinito de digitacao seria pior: o codigo expira enquanto o
    operador tenta, e ele nem saberia por que o login falhou depois."""
    _com_terminal(monkeypatch, ["1", "22", "333"])
    assert _codigo_do_operador("TJSP / esaj", 6, oculto=False) is None
    assert "Tres tentativas" in capsys.readouterr().out


def test_campo_sem_tamanho_declarado_aceita_qualquer_quantidade(monkeypatch):
    _com_terminal(monkeypatch, ["12345678"])
    assert _codigo_do_operador("TJSP / esaj", None, oculto=False) == "12345678"


# --------------------------------------------------------------------------
# Seletores na linha de comando
#
# `autenticar` e `consultar` nasceram com os seletores do eproc fixos, o que
# bastou enquanto so havia um portal. No e-SAJ de Sao Paulo, cujos campos sao
# outros, os dois comandos ficaram inalcancaveis.
# --------------------------------------------------------------------------

def test_autenticar_e_consultar_aceitam_os_seletores_de_qualquer_portal():
    import argparse
    import contextlib
    import io

    from justica_mcp.portal import main

    esperados = ["--campo-usuario", "--campo-senha", "--campo-senha-oculto",
                 "--botao-entrar", "--campo-codigo", "--botao-validar"]
    for comando in ("autenticar", "consultar"):
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            with pytest.raises(SystemExit):
                main([comando, "--help"])
        texto = saida.getvalue()
        for opcao in esperados:
            assert opcao in texto, f"{comando} sem {opcao}"


def test_consultar_repassa_os_seletores_para_a_autenticacao():
    """Aceitar na linha de comando e nao repassar seria pior que nao aceitar:
    o operador veria a opcao, passaria o seletor certo, e o comando usaria o
    do eproc assim mesmo."""
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    for nome in ("campo_usuario=campo_usuario", "campo_senha=campo_senha",
                 "campo_senha_oculto=campo_senha_oculto", "botao_entrar=botao_entrar",
                 "campo_codigo=campo_codigo", "botao_validar=botao_validar"):
        assert nome in fonte, nome


# --------------------------------------------------------------------------
# Falta de semente nao impede autenticar
#
# A conferencia previa exigia semente e nasceu quando o eproc era o unico
# portal. No e-SAJ de Sao Paulo o codigo e ENVIADO pelo portal: exigir semente
# ali barrava o comando antes de abrir o navegador, por uma falta que nao
# existe.
# --------------------------------------------------------------------------

class _CofreSemSemente:
    def _login(self, identidade):
        return "usuario"

    def _senha(self, identidade):
        return "senha-secreta"

    def tem_semente(self, identidade):
        return False


class _EstadoMudo:
    # `pede_segundo_fator` imita a auditoria vazia do estado de verdade:
    # None e "ninguem observou ainda". Um duble que respondesse False seria
    # mais permissivo que a realidade e esconderia justamente a recusa que
    # estes testes conferem.
    pede_segundo_fator = None

    def registrar(self, **kw):
        pass

    def auditoria_recente(self, limite=200):
        return []

    def gravar_snapshot(self, *a, **kw):
        pass

    def portal_pede_segundo_fator(self, tribunal, sistema):
        return self.pede_segundo_fator


def test_sem_semente_e_sem_janela_recusa_quando_nunca_se_observou(capsys):
    """Sem semente o codigo e digitado por uma pessoa. Sem janela nao ha
    pessoa, e sem observacao nao se sabe se o portal pede: recusar antes de
    abrir o navegador poupa uma tentativa que nao poderia terminar."""
    from justica_mcp.portal import autenticar

    codigo = autenticar(
        "https://portal.exemplo/login", "TJSP", "esaj", confirmado=True,
        oculto=True, cofre=_CofreSemSemente(), estado=_EstadoMudo(),
    )
    assert codigo == 1
    saida = capsys.readouterr()
    assert "nunca se observou" in saida.err
    assert "nenhuma tentativa foi gasta" in saida.err


def test_sem_semente_e_sem_janela_recusa_quando_o_portal_ja_pediu(capsys):
    from justica_mcp.portal import autenticar

    estado = _EstadoMudo()
    estado.pede_segundo_fator = True
    codigo = autenticar(
        "https://portal.exemplo/login", "TJSP", "esaj", confirmado=True,
        oculto=True, cofre=_CofreSemSemente(), estado=estado,
    )
    assert codigo == 1
    assert "ja pediu codigo antes" in capsys.readouterr().err


def test_portal_observado_sem_segundo_fator_segue_mesmo_oculto(capsys):
    """O caso que motivou a mudanca: o Portal de Servicos do Rio de Janeiro
    nao pede codigo, e a recusa incondicional barrava uma consulta que teria
    funcionado, por falta de uma coisa que aquele portal nao usa."""
    from justica_mcp.portal import autenticar

    estado = _EstadoMudo()
    estado.pede_segundo_fator = False
    # Endereco invalido para parar logo depois da decisao: o que se mede aqui
    # e que a recusa NAO aconteceu, nao o que vem depois dela. O endereco
    # invalido e recusado adiante, e essa recusa e justamente a prova de que
    # a execucao passou do ponto em questao.
    from justica_mcp.portal import PortalIndisponivel

    with pytest.raises(PortalIndisponivel):
        autenticar(
            "endereco-invalido-para-parar-cedo", "TJRJ", "dcp", confirmado=True,
            oculto=True, cofre=_CofreSemSemente(), estado=estado,
        )
    saida = capsys.readouterr()
    assert "nao pediu segundo fator nas vezes observadas" in saida.out
    assert "nao ha a quem perguntar" not in saida.err


def test_sem_semente_avisa_para_ter_o_codigo_em_maos(capsys):
    """O aviso vem ANTES de comecar: saber disso depois do login ja gastou a
    tentativa, e o codigo expira enquanto o operador procura o celular."""
    from justica_mcp.portal import autenticar

    autenticar(
        "endereco-invalido-para-parar-cedo", "TJSP", "esaj", confirmado=True,
        oculto=True, cofre=_CofreSemSemente(), estado=_EstadoMudo(),
    )
    assert "sera pedido a voce" in capsys.readouterr().out


# --------------------------------------------------------------------------
# Reconhecimento dentro da sessao autenticada
#
# `reconhecer` abre sessao nova e por isso nunca enxerga o que so existe depois
# do login. Sem isto, escrever o adaptador de cada portal novo exigiria
# adivinhar seletores.
# --------------------------------------------------------------------------

from justica_mcp.portal import _reconhecer_dentro_da_sessao, permissao_de_origem


class _PaginaInterna:
    def __init__(self, url="https://portal.exemplo/painel"):
        self.url = url
        self.navegou_para = None
        self.frames = []

    def goto(self, destino, **kw):
        self.navegou_para = destino
        self.url = destino

    def title(self):
        return "Tela interna"

    def inner_text(self, _):
        return ""

    def query_selector_all(self, seletor):
        return []

    def wait_for_load_state(self, *a, **kw):
        pass

    def wait_for_selector(self, *a, **kw):
        pass


def test_le_tela_do_mesmo_portal(monkeypatch, capsys):
    monkeypatch.setattr("justica_mcp.portal._coletar", lambda p: ([], []))
    pagina = _PaginaInterna()
    guarda = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[])
    _reconhecer_dentro_da_sessao(
        pagina, guarda, "https://portal.exemplo/consulta", 10
    )
    assert pagina.navegou_para == "https://portal.exemplo/consulta"
    assert "TELA INTERNA" in capsys.readouterr().out


def test_recusa_destino_de_outro_portal(monkeypatch, capsys):
    """A sessao autenticada e do portal; leva-la para outro dominio seria
    entregar a sessao a quem escolheu o endereco."""
    monkeypatch.setattr("justica_mcp.portal._coletar", lambda p: ([], []))
    pagina = _PaginaInterna()
    guarda = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[])
    _reconhecer_dentro_da_sessao(pagina, guarda, "https://outro.exemplo/x", 10)
    assert pagina.navegou_para is None
    assert "TRAVA" in capsys.readouterr().out


def test_recusa_destino_com_termo_de_risco(monkeypatch, capsys):
    """Mesma origem nao basta: `dar-ciencia` no proprio portal e justamente o
    que nao pode ser tocado."""
    monkeypatch.setattr("justica_mcp.portal._coletar", lambda p: ([], []))
    pagina = _PaginaInterna()
    guarda = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[])
    _reconhecer_dentro_da_sessao(
        pagina, guarda, "https://portal.exemplo/intimacao/abrir", 10
    )
    assert pagina.navegou_para is None
    assert "TRAVA" in capsys.readouterr().out


def test_nao_libera_clique_nem_preenchimento_na_tela_interna(monkeypatch):
    """A permissao acrescentada e de leitura: se liberasse clique, uma tela
    interna viraria superficie de acao sem conferencia em campo."""
    monkeypatch.setattr("justica_mcp.portal._coletar", lambda p: ([], []))
    pagina = _PaginaInterna()
    guarda = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[])
    _reconhecer_dentro_da_sessao(pagina, guarda, "https://portal.exemplo/consulta", 10)
    for p in guarda.permissoes:
        assert not p.seletores_clicaveis
        assert not p.seletores_preenchiveis


# --------------------------------------------------------------------------
# Ligacoes da tela interna
#
# Portais montam o menu como paineis sanfonados: os links existem no documento
# mesmo com o painel fechado. Sem lista-los, o endereco da tela de consulta
# teria de ser adivinhado, que e o erro que o reconhecimento existe para
# evitar. Visto no e-SAJ de Sao Paulo, 21/09/2026.
# --------------------------------------------------------------------------

from justica_mcp.portal import _listar_ligacoes


class _Ancora:
    def __init__(self, texto, href):
        self._texto, self._href = texto, href

    def inner_text(self):
        return self._texto

    def get_attribute(self, nome):
        return self._href if nome == "href" else None


class _PaginaComLigacoes:
    def __init__(self, ancoras):
        self._ancoras = ancoras

    def query_selector_all(self, seletor):
        return self._ancoras if seletor == "a[href]" else []


def test_lista_link_de_painel_fechado(capsys):
    """O painel fechado esconde o link da tela, nao o remove do documento."""
    p = _PaginaComLigacoes([_Ancora("Consulta de Processos do 1º Grau", "/cpopg/open.do")])
    _listar_ligacoes(p)
    saida = capsys.readouterr().out
    assert "/cpopg/open.do" in saida
    assert "1º Grau" in saida


def test_descarta_ancora_sem_destino_util(capsys):
    """`#` e `javascript:` sao gatilhos de interface, nao enderecos de tela:
    listados, afogariam o que interessa."""
    p = _PaginaComLigacoes([
        _Ancora("abrir painel", "#"),
        _Ancora("acao", "javascript:void(0)"),
        _Ancora("Consulta", "/cposg/open.do"),
    ])
    _listar_ligacoes(p)
    saida = capsys.readouterr().out
    assert "/cposg/open.do" in saida
    assert "javascript:" not in saida
    assert "LIGACOES (1)" in saida


def test_nao_repete_o_mesmo_destino(capsys):
    p = _PaginaComLigacoes([
        _Ancora("Consulta", "/cpopg/open.do"),
        _Ancora("Consulta Processual", "/cpopg/open.do"),
    ])
    _listar_ligacoes(p)
    assert "LIGACOES (1)" in capsys.readouterr().out


def test_limita_a_listagem_e_avisa(capsys):
    p = _PaginaComLigacoes([_Ancora(f"item {i}", f"/x{i}") for i in range(80)])
    _listar_ligacoes(p, teto=10)
    saida = capsys.readouterr().out
    assert "mostrando 10" in saida
    assert "/x10" not in saida


def test_ligacoes_ilegiveis_nao_derrubam_o_relato(capsys):
    class Explode:
        def query_selector_all(self, _):
            raise RuntimeError("pagina fechada")

    _listar_ligacoes(Explode())
    assert "ilegiveis" in capsys.readouterr().out


# --------------------------------------------------------------------------
# A inscricao na Ordem no endereco da ligacao
#
# Medido em 01/12/2026 no painel do advogado do eproc da 2a Regiao: as filas
# das secoes levam `loginUsuario=<inscricao>` no endereco. O relato de ligacoes
# e feito para ser colado em conversa, e inscricao na Ordem e dado pessoal.
# --------------------------------------------------------------------------

def test_o_valor_da_identidade_sai_do_endereco_e_o_nome_fica():
    """Quem le precisa saber que a tela pede identidade, e nao de quem."""
    from justica_mcp.portal import endereco_sem_inscricao

    endereco = ("controlador.php?acao=controlador_links&secao=TRF2"
                "&loginUsuario=RJ000111&go=citacao_intimacao")
    saiu = endereco_sem_inscricao(endereco)
    assert "RJ000111" not in saiu
    assert "loginUsuario=<omitido>" in saiu
    assert "acao=controlador_links" in saiu
    assert "go=citacao_intimacao" in saiu


def test_endereco_sem_identidade_passa_intacto():
    from justica_mcp.portal import endereco_sem_inscricao

    endereco = "controlador.php?acao=citacao_intimacao_prazo_aberto_listar"
    assert endereco_sem_inscricao(endereco) == endereco


def test_o_relato_de_ligacoes_nao_publica_a_inscricao(capsys):
    """A prova de comportamento: a omissao tem de chegar ao que e impresso."""
    p = _PaginaComLigacoes([_Ancora(
        "5", "controlador.php?link=login_advogado&loginUsuario=RJ000111")])
    _listar_ligacoes(p)
    saida = capsys.readouterr().out
    assert "RJ000111" not in saida
    assert "loginUsuario=<omitido>" in saida


def test_reconhecimento_interno_aceita_varias_telas():
    """Cada login custa uma tentativa do teto e um codigo lido no celular.
    Reconhecer tela a tela multiplicava esse custo por motivo de
    implementacao, nao do portal."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    assert "isinstance(reconhecer_apos, str)" in fonte
    assert "for i, destino in enumerate(destinos" in fonte


# --------------------------------------------------------------------------
# Estrutura de dados sem os dados
#
# Partes, movimentacoes e documentos vivem em tabelas, nao em campos de
# formulario, entao o relato de campos nao os enxerga. Mas o relato e colado em
# conversa: nome de parte e teor de movimentacao nao podem sair dali.
# --------------------------------------------------------------------------

from justica_mcp.portal import _relatar_estrutura_de_dados


class _Celula:
    pass


class _Tabela:
    def __init__(self, ident="", classe="", linhas=0, colunas=0):
        self._ident, self._classe = ident, classe
        self._linhas, self._colunas = linhas, colunas

    def get_attribute(self, nome):
        return {"id": self._ident, "class": self._classe}.get(nome)

    def query_selector_all(self, seletor):
        if seletor == "tr":
            return [_Celula()] * self._linhas
        return [_Celula()] * self._colunas


class _Marcado:
    def __init__(self, marcador, ident):
        self._marcador, self._ident = marcador, ident

    def get_attribute(self, nome):
        return self._ident if nome == "id" else None

    def evaluate(self, _):
        return self._marcador


class _PaginaComTabelas:
    def __init__(self, tabelas=(), marcados=()):
        self._tabelas = list(tabelas)
        self._marcados = list(marcados)

    def query_selector_all(self, seletor):
        if seletor == "table":
            return self._tabelas
        if seletor == "[id]":
            return self._marcados
        return []


def test_relata_identificador_e_tamanho_da_tabela(capsys):
    p = _PaginaComTabelas([_Tabela(ident="tabelaTodasMovimentacoes", linhas=68, colunas=3)])
    _relatar_estrutura_de_dados(p)
    saida = capsys.readouterr().out
    assert "#tabelaTodasMovimentacoes" in saida
    assert "68 linha(s) x 3 coluna(s)" in saida


def test_nao_reporta_texto_de_celula(capsys):
    """A promessa do reconhecimento e que nenhum dado de processo apareca no
    relato, porque ele e colado em conversa."""
    class TabelaComTexto(_Tabela):
        def inner_text(self):
            return "FULANO DE TAL x BANCO"

    p = _PaginaComTabelas([TabelaComTexto(ident="tablePartes", linhas=2, colunas=2)])
    _relatar_estrutura_de_dados(p)
    assert "FULANO" not in capsys.readouterr().out


def test_tabela_sem_identificador_aparece_pela_classe(capsys):
    p = _PaginaComTabelas([_Tabela(classe="secaoFormBody", linhas=4, colunas=2)])
    _relatar_estrutura_de_dados(p)
    assert ".secaoFormBody" in capsys.readouterr().out


def test_lista_elementos_com_identificador_sem_script_nem_estilo(capsys):
    p = _PaginaComTabelas(marcados=[
        _Marcado("span", "numeroProcesso"),
        _Marcado("script", "analytics"),
        _Marcado("style", "tema"),
    ])
    _relatar_estrutura_de_dados(p)
    saida = capsys.readouterr().out
    assert "span#numeroProcesso" in saida
    assert "analytics" not in saida
    assert "tema" not in saida


def test_pagina_ilegivel_nao_derruba_o_relato(capsys):
    class Explode:
        def query_selector_all(self, _):
            raise RuntimeError("pagina fechada")

    _relatar_estrutura_de_dados(Explode())
    assert "ilegiveis" in capsys.readouterr().out


def test_identificadores_nao_sao_cortados_em_quarenta(capsys):
    """Identificador e estrutura pura, nao dado de processo. Cortar em 40
    escondeu o `tbody` das movimentacoes do e-SAJ e custou uma execucao
    autenticada inteira: uma tentativa e um codigo lido no celular.

    Nomes distintos, como eram os do e-SAJ: cada um e uma familia de um so, e
    nenhum pode cair fora."""
    distintos = [_Marcado("tbody", f"bloco{i}_movimentacoes") for i in range(120)]
    p = _PaginaComTabelas(marcados=distintos)
    _relatar_estrutura_de_dados(p, teto=40)
    saida = capsys.readouterr().out
    assert "tbody#bloco100_movimentacoes" in saida
    assert "ELEMENTOS COM IDENTIFICADOR (120" in saida


def test_familia_numerosa_nao_empurra_o_resto_para_fora_do_corte(capsys):
    """O caso oposto, e o que motivou o agrupamento: oitocentos nos de arvore
    ocupavam as linhas todas e escondiam a barra de ferramentas."""
    marcados = [_Marcado("div", f"node-{i}") for i in range(809)]
    marcados.append(_Marcado("div", "toolbar-idx"))
    _relatar_estrutura_de_dados(_PaginaComTabelas(marcados=marcados), teto=40)
    saida = capsys.readouterr().out
    assert "div#node-<n> x809" in saida
    assert "div#toolbar-idx" in saida
    assert "node-500" not in saida


def test_o_navegador_escreve_os_downloads_em_pasta_conhecida(tmp_path, monkeypatch):
    """Sem pasta conhecida, o Playwright usa um temporario que so ele enxerga:
    quando o canal morre no meio da gravacao, o arquivo ja baixado fica
    irrecuperavel. Aconteceu em campo em 22/09/2026."""
    from justica_mcp.portal import pasta_de_descargas

    monkeypatch.setenv("JUSTICA_MCP_HOME", str(tmp_path))
    monkeypatch.delenv(VARIAVEL_PERFIL_EFEMERO, raising=False)
    p = _Playwright()
    abrir_navegador(p, True, None)
    assert p.chromium.opcoes["downloads_path"] == str(tmp_path / "descargas")
    assert p.chromium.opcoes["accept_downloads"] is True
    assert pasta_de_descargas() == tmp_path / "descargas"
    assert pasta_de_descargas().is_dir()


# --------------------------------------------------------------------------
# Conferencia de sessao: saber sem gastar
#
# Em 22/09/2026 foram seis execucoes num dia so para vencer degraus de UMA
# tela, e cada uma custou uma tentativa do teto da conta e um codigo lido no
# celular. Abrir o portal com o perfil que ja esta no disco e ler a tela nao
# custa nem uma coisa nem outra.
# --------------------------------------------------------------------------

def test_prova_positiva_diz_que_a_sessao_esta_aberta():
    from justica_mcp.portal import SESSAO_ABERTA, veredicto_da_sessao

    codigo, linhas = veredicto_da_sessao(True, False)
    assert codigo == SESSAO_ABERTA
    assert "SESSAO ABERTA" in linhas[0]


def test_formulario_de_login_diz_que_a_sessao_caiu():
    from justica_mcp.portal import SESSAO_FECHADA, veredicto_da_sessao

    codigo, linhas = veredicto_da_sessao(False, True)
    assert codigo == SESSAO_FECHADA
    assert "SESSAO FECHADA" in linhas[0]


def test_ausencia_de_formulario_nao_e_prova_de_sessao_aberta():
    """Concluir por ausencia levaria a consulta a seguir como autenticada
    quando nao esta, e isso custa uma tentativa do teto da conta."""
    from justica_mcp.portal import SESSAO_INDEFINIDA, veredicto_da_sessao

    codigo, linhas = veredicto_da_sessao(False, False)
    assert codigo == SESSAO_INDEFINIDA
    assert "INDEFINIDO" in linhas[0]
    assert any("NAO e prova" in linha for linha in linhas)


def test_prova_positiva_vence_o_formulario_na_tela():
    """Portal que mostra login e area logada ao mesmo tempo existe: a prova
    positiva e mais forte que a presenca do formulario."""
    from justica_mcp.portal import SESSAO_ABERTA, veredicto_da_sessao

    codigo, _ = veredicto_da_sessao(True, True)
    assert codigo == SESSAO_ABERTA


def test_campo_de_senha_visivel_marca_o_formulario_de_login(monkeypatch):
    from justica_mcp import portal as portal_mod
    from justica_mcp.portal import Campo, _tem_formulario_de_login

    senha = Campo(marcador="input", tipo="password", nome="pwd", identificador="pwd",
                  rotulo=None, texto_visivel=None, e_senha=True, visivel=True)
    monkeypatch.setattr(portal_mod, "_coletar", lambda p: ([senha], []))
    assert _tem_formulario_de_login(object()) is True


def test_campo_de_senha_fora_da_tela_nao_conta():
    """Campo espelho empurrado para fora da tela e o padrao que ja enganou o
    preenchimento; nao pode enganar tambem a leitura da sessao."""
    from justica_mcp import portal as portal_mod
    from justica_mcp.portal import Campo, _tem_formulario_de_login

    espelho = Campo(marcador="input", tipo="password", nome="pwd", identificador="pwd",
                    rotulo=None, texto_visivel=None, e_senha=True, visivel=True,
                    na_tela=False)
    portal_mod._coletar_original = portal_mod._coletar
    try:
        portal_mod._coletar = lambda p: ([espelho], [])
        assert _tem_formulario_de_login(object()) is False
    finally:
        portal_mod._coletar = portal_mod._coletar_original


def test_leitura_que_falha_nao_inventa_formulario(monkeypatch):
    from justica_mcp import portal as portal_mod
    from justica_mcp.portal import _tem_formulario_de_login

    def explode(_):
        raise RuntimeError("tela ilegivel")

    monkeypatch.setattr(portal_mod, "_coletar", explode)
    assert _tem_formulario_de_login(object()) is False


# --------------------------------------------------------------------------
# Mapa dos portais: conhecer a tela sem gastar tentativa
#
# Escrever adaptador exige conhecer a tela; conhecer a tela nao exige
# autenticar, porque a pagina de entrada e publica. Separar as duas coisas e
# o que evita gastar codigo do celular para descobrir o nome de um campo.
# --------------------------------------------------------------------------

def _config(tribunal, sistema, url="https://portal.exemplo/login"):
    from justica_mcp.core.acesso import ConfigPortal

    return ConfigPortal(tribunal=tribunal, sistema=sistema, url=url, perfil=None)


def test_sem_alvos_mapeia_todos_os_portais_do_env():
    from justica_mcp.portal import alvos_escolhidos

    todos = [_config("TJSP", "esaj"), _config("TJRJ", "pje")]
    assert alvos_escolhidos(todos, None) == todos


def test_alvo_escolhe_um_portal():
    from justica_mcp.portal import alvos_escolhidos

    todos = [_config("TJSP", "esaj"), _config("TJRJ", "pje")]
    escolhidos = alvos_escolhidos(todos, ["TJRJ/pje"])
    assert [c.rotulo for c in escolhidos] == [todos[1].rotulo]


def test_tribunal_sem_sistema_leva_todos_os_sistemas_dele():
    from justica_mcp.portal import alvos_escolhidos

    todos = [_config("TJRJ", "pje"), _config("TJRJ", "eproc"), _config("TJSP", "esaj")]
    escolhidos = alvos_escolhidos(todos, ["TJRJ"])
    assert len(escolhidos) == 2


def test_alvo_que_nao_existe_nao_passa_em_silencio():
    """Ignorar o erro de digitacao faria o operador acreditar que o portal foi
    lido quando nao foi."""
    import pytest

    from justica_mcp.core.acesso import PortalNaoConfigurado
    from justica_mcp.portal import alvos_escolhidos

    with pytest.raises(PortalNaoConfigurado):
        alvos_escolhidos([_config("TJSP", "esaj")], ["TJRJ/pje"])


def test_alvo_repetido_nao_duplica_a_leitura():
    from justica_mcp.portal import alvos_escolhidos

    todos = [_config("TJSP", "esaj")]
    assert len(alvos_escolhidos(todos, ["TJSP/esaj", "TJSP"])) == 1


def test_resumo_mostra_o_que_decide_se_vale_escrever_adaptador():
    """Verificacao humana que ja reprovou o navegador e o que inviabiliza o
    adaptador, como aconteceu no eproc. Tem que aparecer na primeira linha."""
    from justica_mcp.portal import linha_de_resumo

    linha = linha_de_resumo({
        "rotulo": "TRF2/eproc", "desafio": True, "desafio_reprovado": True,
        "formulario": True, "campos": 3, "botoes": 2,
    })
    assert "JA REPROVOU" in linha


def test_resumo_de_portal_que_nao_abriu_diz_isso_e_nao_finge_leitura():
    from justica_mcp.portal import linha_de_resumo

    linha = linha_de_resumo({"rotulo": "TJRJ/eproc", "erro": "TimeoutError: 30000ms"})
    assert "NAO ABRIU" in linha
    assert "TimeoutError" in linha


def test_os_mapas_ficam_na_pasta_de_estado(tmp_path, monkeypatch):
    from justica_mcp.portal import pasta_dos_mapas

    monkeypatch.setenv("JUSTICA_MCP_HOME", str(tmp_path))
    assert pasta_dos_mapas() == tmp_path / "mapas"
    assert pasta_dos_mapas().is_dir()


# --------------------------------------------------------------------------
# Seletores de entrada por sistema
#
# Todos LIDOS de tela real: e-SAJ da autenticacao que funcionou em 22/09/2026,
# eproc e PJe dos mapas do mesmo dia. Seletor adivinhado falha em silencio, e
# em portal que limita tentativa de login o silencio custa acesso.
# --------------------------------------------------------------------------

class _Args:
    def __init__(self, sistema, **kw):
        self.sistema = sistema
        for nome in ("campo_usuario", "campo_senha", "campo_senha_oculto",
                     "botao_entrar", "campo_codigo", "botao_validar"):
            setattr(self, nome, kw.get(nome))


def test_esaj_recebe_os_seletores_conferidos_em_campo():
    from justica_mcp.portal import completar_seletores

    args = _Args("esaj")
    completar_seletores(args)
    assert args.campo_usuario == "#usernameForm"
    assert args.botao_entrar == "#pbEntrar"
    assert args.campo_codigo == "#tokenInformado"


def test_eproc_recebe_os_seletores_do_mapa():
    from justica_mcp.portal import completar_seletores

    args = _Args("eproc")
    completar_seletores(args)
    assert (args.campo_usuario, args.campo_senha, args.botao_entrar) == (
        "#txtUsuario", "#pwdSenha", "#sbmEntrar")


def test_pje_recebe_os_seletores_do_keycloak_lidos_no_mapa():
    from justica_mcp.portal import completar_seletores

    args = _Args("pje")
    completar_seletores(args)
    assert (args.campo_usuario, args.campo_senha, args.botao_entrar) == (
        "#username", "#password", "#kc-login")


def test_o_que_o_operador_passa_tem_precedencia_sobre_a_tabela():
    """Portal muda de tela sem avisar: o operador precisa poder corrigir na
    hora, sem esperar codigo novo."""
    from justica_mcp.portal import completar_seletores

    args = _Args("esaj", campo_usuario="#outro")
    completar_seletores(args)
    assert args.campo_usuario == "#outro"
    assert args.botao_entrar == "#pbEntrar"


def test_segundo_fator_que_nenhuma_tela_mostrou_fica_vazio(monkeypatch):
    """Preencher com um seletor plausivel seria adivinhar, e adivinhar aqui
    gasta tentativa de login. Foi assim que o PJe entrou na tabela, com os
    campos de codigo vazios, ate a tela real mostra-los em 22/09/2026."""
    from justica_mcp import portal as portal_mod
    from justica_mcp.portal import completar_seletores

    monkeypatch.setitem(portal_mod.SELETORES_POR_SISTEMA, "portal-novo", {
        "campo_usuario": "#usuario", "campo_senha": "#senha",
        "campo_senha_oculto": None, "botao_entrar": "#entrar",
        "campo_codigo": None, "botao_validar": None,
    })
    args = _Args("portal-novo")
    completar_seletores(args)
    assert args.campo_codigo is None
    assert args.botao_validar is None


def test_sistema_desconhecido_cai_no_padrao_historico_e_nao_em_vazio():
    from justica_mcp.portal import seletores_do_sistema

    assert seletores_do_sistema("projudi")["campo_usuario"] == "#txtUsuario"
    assert seletores_do_sistema("")["botao_entrar"] == "#sbmEntrar"


def test_a_tabela_nao_e_alterada_por_quem_a_consulta():
    """Devolver a propria tabela deixaria um comando estragar o seguinte."""
    from justica_mcp.portal import SELETORES_POR_SISTEMA, seletores_do_sistema

    copia = seletores_do_sistema("esaj")
    copia["campo_usuario"] = "#estragado"
    assert SELETORES_POR_SISTEMA["esaj"]["campo_usuario"] == "#usernameForm"


# --------------------------------------------------------------------------
# Portal sem segundo fator conhecido
#
# O PJe entrou no comando de autenticacao com os campos de segundo fator
# vazios, porque nenhuma tela os mostrou ainda. Procurar por um seletor vazio
# levanta erro no navegador, e o erro cairia DEPOIS de a credencial ter sido
# enviada: a tentativa de login gasta e, na tela, um erro de programa no lugar
# da tela do portal.
# --------------------------------------------------------------------------

class _PaginaQueExigeTexto:
    """Como o Playwright: seletor que nao e texto levanta erro."""

    def __init__(self, achados=None):
        self.achados = achados or {}

    def query_selector(self, seletor):
        if not isinstance(seletor, str):
            raise TypeError("Expected string, got NoneType")
        return self.achados.get(seletor)


def test_seletor_ausente_nao_vira_busca_no_navegador():
    from justica_mcp.portal import achar_opcional

    pagina = _PaginaQueExigeTexto()
    assert achar_opcional(pagina, None) is None
    assert achar_opcional(pagina, "") is None


def test_seletor_presente_continua_sendo_procurado():
    from justica_mcp.portal import achar_opcional

    pagina = _PaginaQueExigeTexto({"#codigo": "achei"})
    assert achar_opcional(pagina, "#codigo") == "achei"


def test_erro_do_navegador_nao_derruba_a_autenticacao():
    """Uma tela que morreu no meio nao pode virar traceback com a credencial
    ja enviada: o operador precisa ler o relato, nao a pilha."""
    from justica_mcp.portal import achar_opcional

    class Morta:
        def query_selector(self, seletor):
            raise RuntimeError("Target page, context or browser has been closed")

    assert achar_opcional(Morta(), "#codigo") is None


def test_a_permissao_nao_leva_seletor_vazio_para_a_guarda():
    """Seletor vazio na lista de permissao e lixo que atrapalha a leitura do
    relato e pode casar com o alvo errado."""
    sem_codigo = {"campo_usuario": "#usuario", "campo_senha": "#senha",
                  "campo_codigo": None}
    preenchiveis = tuple(
        s for s in (sem_codigo["campo_usuario"], sem_codigo["campo_senha"],
                    sem_codigo["campo_codigo"]) if s
    )
    assert preenchiveis == ("#usuario", "#senha")


# --------------------------------------------------------------------------
# O relato precisa mostrar os CAMPOS
#
# Eles vinham sendo coletados e nunca impressos. No e-SAJ os campos foram
# achados por acaso, na lista de elementos com identificador; na tela de
# segundo fator do PJe, em 22/09/2026, nao havia essa lista e o relato
# terminou sem dizer onde se digita o codigo, que era a unica coisa que
# faltava para escrever o adaptador.
# --------------------------------------------------------------------------

class _PaginaDeRelato:
    url = "https://sso.cloud.pje.jus.br/auth/realms/pje/login-actions/authenticate"
    viewport_size = {"width": 1280, "height": 720}

    def title(self):
        return "Bem vindo ao PJe"

    def query_selector_all(self, seletor):
        return []


def test_o_relato_mostra_os_campos_da_tela(monkeypatch, capsys):
    from justica_mcp import portal as portal_mod
    from justica_mcp.portal import Campo, _relatar_tela

    codigo = Campo(marcador="input", tipo="text", nome="otp", identificador="otp",
                   rotulo="Codigo", texto_visivel=None, e_senha=False, visivel=True)
    monkeypatch.setattr(portal_mod, "_coletar", lambda p: ([codigo], []))
    _relatar_tela(_PaginaDeRelato(), "TELA")

    saida = capsys.readouterr().out
    assert "CAMPOS NA TELA" in saida
    assert "#otp" in saida
    assert "Codigo" in saida


def test_campo_de_senha_e_marcado_no_relato(monkeypatch, capsys):
    from justica_mcp import portal as portal_mod
    from justica_mcp.portal import Campo, _relatar_tela

    senha = Campo(marcador="input", tipo="password", nome="password",
                  identificador="password", rotulo=None, texto_visivel=None,
                  e_senha=True, visivel=True)
    monkeypatch.setattr(portal_mod, "_coletar", lambda p: ([senha], []))
    _relatar_tela(_PaginaDeRelato(), "TELA")
    assert "SENHA" in capsys.readouterr().out


def test_campo_sem_identificador_aparece_pelo_nome(monkeypatch, capsys):
    from justica_mcp import portal as portal_mod
    from justica_mcp.portal import Campo, _relatar_tela

    sem_id = Campo(marcador="input", tipo="text", nome="codigo", identificador=None,
                   rotulo=None, texto_visivel=None, e_senha=False, visivel=True)
    monkeypatch.setattr(portal_mod, "_coletar", lambda p: ([sem_id], []))
    _relatar_tela(_PaginaDeRelato(), "TELA")
    assert "[name=codigo]" in capsys.readouterr().out


def test_tela_sem_campo_nenhum_diz_isso(monkeypatch, capsys):
    """Silencio aqui faria o leitor achar que o relato ficou incompleto."""
    from justica_mcp import portal as portal_mod
    from justica_mcp.portal import _relatar_tela

    monkeypatch.setattr(portal_mod, "_coletar", lambda p: ([], []))
    _relatar_tela(_PaginaDeRelato(), "TELA")
    assert "(nenhum)" in capsys.readouterr().out


def test_pje_recebe_o_segundo_fator_lido_da_tela_real():
    """Campo `#otp` e botao `#kc-login` ("Validar"), vistos na tela de segundo
    fator do PJe do Rio em 22/09/2026, depois de a credencial ser aceita."""
    from justica_mcp.portal import completar_seletores

    args = _Args("pje")
    completar_seletores(args)
    assert args.campo_codigo == "#otp"
    assert args.botao_validar == "#kc-login"


def test_o_botao_do_segundo_fator_do_pje_repete_o_do_login_de_proposito():
    """E outra tela do mesmo Keycloak, e nao um engano de copia."""
    from justica_mcp.portal import seletores_do_sistema

    pje = seletores_do_sistema("pje")
    assert pje["botao_entrar"] == pje["botao_validar"] == "#kc-login"


# --------------------------------------------------------------------------
# A recusa do codigo precisa dizer o que o portal falou
#
# Em 22/09/2026 o PJe recusou o codigo gerado pela semente e o relato disse
# apenas "nao passou". Codigo errado e codigo vencido levam a providencias
# diferentes: o primeiro e semente errada no cofre, o segundo e so tempo.
# --------------------------------------------------------------------------

class _ElementoComTexto:
    def __init__(self, texto):
        self._texto = texto

    def is_visible(self):
        return True

    def inner_text(self):
        return self._texto


class _PaginaComRecado:
    def __init__(self, seletor, texto):
        self._seletor, self._texto = seletor, texto

    def query_selector_all(self, seletor):
        return [_ElementoComTexto(self._texto)] if seletor == self._seletor else []


def test_recado_do_keycloak_e_lido():
    """O Keycloak, que atende o PJe, escreve em classe propria."""
    from justica_mcp.portal import _mensagens_de_erro

    pagina = _PaginaComRecado(".kc-feedback-text", "Código de autenticação inválido.")
    assert _mensagens_de_erro(pagina) == ["Código de autenticação inválido."]


def test_recado_do_campo_de_codigo_e_lido():
    from justica_mcp.portal import _mensagens_de_erro

    pagina = _PaginaComRecado("#input-error-otp-code", "Código inválido")
    assert _mensagens_de_erro(pagina) == ["Código inválido"]


def test_recado_antigo_continua_sendo_lido():
    """As classes que ja funcionavam no eproc e no e-SAJ nao podem sair."""
    from justica_mcp.portal import _mensagens_de_erro

    assert _mensagens_de_erro(_PaginaComRecado(".alert", "Senha invalida")) == [
        "Senha invalida"]


# --------------------------------------------------------------------------
# Recusar ANTES de autenticar
#
# Pedir consulta num sistema sem adaptador autenticava primeiro, gastava uma
# tentativa do teto da conta e so entao falhava, acusando a tela errada
# ("campo de busca rapida nao encontrado"), como se o portal tivesse mudado.
# --------------------------------------------------------------------------

def test_sistema_sem_consulta_e_recusado_sem_tocar_no_portal(capsys, monkeypatch):
    from justica_mcp import portal as portal_mod
    from justica_mcp.portal import consultar_processo

    def nao_pode(*a, **kw):
        raise AssertionError("autenticou antes de saber que nao sabia consultar")

    monkeypatch.setattr(portal_mod, "autenticar", nao_pode)
    # `projudi` nao tem adaptador escrito. O exemplo aqui era o PJe ate
    # 30/09/2026, quando a consulta autenticada dele foi escrita a partir do
    # caminho que o operador fotografou.
    saida = consultar_processo("https://exemplo", "TJRJ", "projudi",
                               "1000001-56.2023.8.26.0100")
    assert saida == 1
    erro = capsys.readouterr().err
    assert "NAO IMPLEMENTADO" in erro
    assert "nenhuma tentativa de login foi gasta" in erro


def test_os_sistemas_com_consulta_sao_os_conferidos():
    """O DCP do Tribunal de Justica do Rio de Janeiro entrou em 06/10/2026,
    com a consulta do Portal de Servicos lida em campo."""
    from justica_mcp.portal import SISTEMAS_COM_CONSULTA

    assert SISTEMAS_COM_CONSULTA == {"esaj", "eproc", "pje", "dcp"}


def test_numero_invalido_e_recusado_antes_de_tudo(capsys, monkeypatch):
    from justica_mcp import portal as portal_mod
    from justica_mcp.portal import consultar_processo

    monkeypatch.setattr(portal_mod, "autenticar", lambda *a, **kw: 0)
    assert consultar_processo("https://exemplo", "TJSP", "esaj", "123") == 1


# --------------------------------------------------------------------------
# Para onde ir depois do login, sem levar dado de cliente junto
# --------------------------------------------------------------------------

class _LigacaoSoHref:
    def __init__(self, href):
        self._href = href

    def get_attribute(self, nome):
        return self._href if nome == "href" else None


def test_os_parametros_do_endereco_nao_sao_impressos():
    """Os parametros carregam identificador de cliente; o caminho, sozinho,
    diz o que precisa ser dito."""
    from justica_mcp.portal import caminhos_de_navegacao

    achados = caminhos_de_navegacao([
        _LigacaoSoHref("https://tjrj.pje.jus.br/1g/ConsultaProcesso/listView.seam?idProcesso=99"),
    ])
    assert achados == ["https://tjrj.pje.jus.br/1g/ConsultaProcesso/listView.seam"]


def test_caminhos_repetidos_aparecem_uma_vez_so():
    from justica_mcp.portal import caminhos_de_navegacao

    achados = caminhos_de_navegacao([
        _LigacaoSoHref("/1g/painel.seam?a=1"), _LigacaoSoHref("/1g/painel.seam?a=2")])
    assert achados == ["/1g/painel.seam"]


def test_ligacao_de_script_e_ancora_nao_entram():
    from justica_mcp.portal import caminhos_de_navegacao

    achados = caminhos_de_navegacao([
        _LigacaoSoHref("javascript:void(0)"), _LigacaoSoHref("#topo"),
        _LigacaoSoHref("mailto:alguem@exemplo"), _LigacaoSoHref("/1g/util.seam")])
    assert achados == ["/1g/util.seam"]


def test_ligacao_sem_endereco_nao_derruba_a_leitura():
    from justica_mcp.portal import caminhos_de_navegacao

    class Quebrada:
        def get_attribute(self, nome):
            raise RuntimeError("elemento sumiu")

    assert caminhos_de_navegacao([Quebrada(), _LigacaoSoHref("/1g/ok.seam")]) == ["/1g/ok.seam"]


# --------------------------------------------------------------------------
# Senha vencida nao e credencial recusada
#
# Lido do PJe do Rio em 30/09/2026: "Senha expirada. Solicite uma nova senha".
# Sem distinguir, o conselho padrao ("confira o cofre") manda o operador
# procurar defeito onde nao ha, e repetir o comando gasta tentativas de uma
# conta cuja senha o portal ja nao aceita.
# --------------------------------------------------------------------------

def test_recado_do_pje_e_reconhecido_como_senha_vencida():
    from justica_mcp.portal import senha_vencida

    assert senha_vencida(["Senha expirada. Solicite uma nova senha"]) is True


def test_outras_formas_do_mesmo_recado():
    from justica_mcp.portal import senha_vencida

    for recado in ("Sua senha está vencida", "Password has expired",
                   "Por favor, redefina sua senha"):
        assert senha_vencida([recado]) is True, recado


def test_recusa_de_credencial_nao_vira_senha_vencida():
    """Confundir os dois manda o advogado renovar uma senha que esta certa."""
    from justica_mcp.portal import senha_vencida

    for recado in ("Usuário ou senha inválidos", "Credenciais inválidas",
                   "Código de autenticação inválido"):
        assert senha_vencida([recado]) is False, recado


def test_tela_sem_recado_nenhum_nao_inventa_diagnostico():
    from justica_mcp.portal import senha_vencida

    assert senha_vencida([]) is False
    assert senha_vencida(None) is False


# --------------------------------------------------------------------------
# Nem todo codigo e ENVIADO pelo portal
#
# O PJe pede o codigo do aplicativo autenticador, e o programa dizia "o portal
# enviou um codigo, confira sua mensagem ou e-mail", mandando o operador
# esperar uma mensagem que nunca chegaria. A tela do PJe traz o proprio
# rotulo: "Entre no seu aplicativo de autenticacao".
# --------------------------------------------------------------------------

def _pedir(monkeypatch, capsys, rotulo_do_campo=None, resposta="123456"):
    from justica_mcp import portal as portal_mod
    from justica_mcp.portal import _codigo_do_operador

    monkeypatch.setattr(portal_mod, "_esvaziar_teclado", lambda: None)
    monkeypatch.setattr("builtins.input", lambda _: resposta)

    class ComTerminal:
        def isatty(self):
            return True

    monkeypatch.setattr(portal_mod.sys, "stdin", ComTerminal())
    valor = _codigo_do_operador("TJRJ / pje", 6, False, rotulo_do_campo)
    return valor, capsys.readouterr().out


def test_o_rotulo_do_portal_e_repetido_em_vez_de_suposicao(monkeypatch, capsys):
    valor, saida = _pedir(monkeypatch, capsys,
                          "Entre no seu aplicativo de autenticacao")
    assert valor == "123456"
    assert "aplicativo de autenticacao" in saida
    assert "confira sua mensagem ou e-mail" not in saida.lower()


def test_sem_rotulo_o_texto_nao_afirma_de_onde_vem_o_codigo(monkeypatch, capsys):
    """Afirmar que o portal enviou algo que ele nao enviou faz o operador
    esperar uma mensagem que nunca chega."""
    _, saida = _pedir(monkeypatch, capsys)
    assert "conforme o tribunal" in saida
    assert "O portal enviou" not in saida


# --------------------------------------------------------------------------
# Janela fechada nao e defeito grave
#
# Em 30/09/2026, com a autenticacao ja concluida, o operador fechou a janela
# e o erro do Playwright subiu como traceback de trinta linhas. Parece defeito
# grave e nao e: a sessao ficou guardada no perfil.
# --------------------------------------------------------------------------

def test_janela_fechada_vira_recado_em_portugues(monkeypatch, capsys):
    from justica_mcp import portal as portal_mod

    def explode(*a, **kw):
        raise RuntimeError("ElementHandle.click: Target page, context or browser "
                           "has been closed")

    monkeypatch.setattr(portal_mod, "reconhecer", explode)
    saida = portal_mod.main(["reconhecer", "--url", "https://exemplo"])
    assert saida == 1
    erro = capsys.readouterr().err
    assert "janela do navegador nao esta mais aberta" in erro
    assert "Traceback" not in erro


def test_outro_erro_continua_subindo_inteiro(monkeypatch):
    """Esconder erro de verdade seria pior que o traceback."""
    import pytest

    from justica_mcp import portal as portal_mod

    def explode(*a, **kw):
        raise RuntimeError("erro de verdade, que precisa aparecer")

    monkeypatch.setattr(portal_mod, "reconhecer", explode)
    with pytest.raises(RuntimeError, match="erro de verdade"):
        portal_mod.main(["reconhecer", "--url", "https://exemplo"])


def test_recado_do_pje_em_richfaces_e_lido():
    """Sem as classes do RichFaces, a consulta publica voltava "0 resultados"
    sem dizer se nada foi encontrado ou se o portal recusou o que foi digitado,
    que sao problemas opostos."""
    from justica_mcp.portal import _mensagens_de_erro

    pagina = _PaginaComRecado(".rich-messages-label",
                              "Não existem processos para os critérios informados")
    assert _mensagens_de_erro(pagina) == [
        "Não existem processos para os critérios informados"]


def test_recado_de_campo_obrigatorio_do_pje_e_lido():
    from justica_mcp.portal import _mensagens_de_erro

    pagina = _PaginaComRecado(".msgError", "Informe ao menos um criterio de busca")
    assert "criterio" in _mensagens_de_erro(pagina)[0]


# ==========================================================================
# Falha de rede nao e defeito, e nao deve parecer um
#
# Em 30/09/2026 um ERR_NAME_NOT_RESOLVED subiu como traceback de Playwright no
# meio de uma autenticacao: trinta linhas de pilha para dizer que a internet
# oscilou, num endereco que tinha resolvido normalmente minutos antes. O
# operador nao tem como saber, olhando aquilo, se pode repetir o comando ou se
# acabou de queimar uma tentativa do teto da conta.
# ==========================================================================

class _TelaQueNaoAbre:
    def __init__(self, erro):
        self.erro = erro

    def goto(self, *a, **kw):
        raise RuntimeError(self.erro)


def test_nome_que_nao_resolve_vira_recado_e_nao_pilha():
    from justica_mcp.portal import PortalIndisponivel, _ir_para

    tela = _TelaQueNaoAbre(
        "Page.goto: net::ERR_NAME_NOT_RESOLVED at https://exemplo.jus.br/login.seam")
    with pytest.raises(PortalIndisponivel) as erro:
        _ir_para(tela, "https://exemplo.jus.br/login.seam", 30)
    texto = str(erro.value)
    assert "[REDE]" in texto
    # A frase que decide se o operador pode repetir o comando.
    assert "nenhuma tentativa foi gasta" in texto


def test_portal_que_nao_carrega_sugere_mais_tempo():
    from justica_mcp.portal import PortalIndisponivel, _ir_para

    tela = _TelaQueNaoAbre("Timeout 30000ms exceeded.")
    with pytest.raises(PortalIndisponivel, match="--segundos 60"):
        _ir_para(tela, "https://exemplo.jus.br/login.seam", 30)


def test_erro_que_nao_e_de_rede_continua_subindo_inteiro():
    """Traduzir tudo esconderia defeito de verdade, que e pior que pilha feia."""
    from justica_mcp.portal import _ir_para

    tela = _TelaQueNaoAbre("Coisa nunca vista")
    with pytest.raises(RuntimeError, match="Coisa nunca vista"):
        _ir_para(tela, "https://exemplo.jus.br/login.seam", 30)


def test_navegacao_que_da_certo_nao_levanta_nada():
    from justica_mcp.portal import _ir_para

    class _TelaBoa:
        def __init__(self):
            self.chamadas = []

        def goto(self, url, **kw):
            self.chamadas.append((url, kw))

    tela = _TelaBoa()
    _ir_para(tela, "https://exemplo.jus.br/login.seam", 30)
    assert tela.chamadas[0][1]["timeout"] == 30000


# ==========================================================================
# Segundo fator recusado encerra a execucao
#
# Visto em campo em 30/09/2026: o portal respondeu "Codigo invalido", o comando
# disse "a validacao NAO passou" e SEGUIU para a consulta. A consulta partiu de
# dentro da tela de login, o portal a devolveu para o servidor de autenticacao,
# e a trava a barrou por dominio diferente. O relato terminava com uma falha de
# navegacao, e o defeito de verdade ficava vinte linhas acima.
# ==========================================================================

def test_codigo_recusado_encerra_antes_de_seguir_para_a_consulta():
    import ast
    import inspect
    import textwrap

    from justica_mcp import portal

    arvore = ast.parse(textwrap.dedent(inspect.getsource(portal.autenticar)))
    ramos = [
        no for no in ast.walk(arvore)
        if isinstance(no, ast.If)
        and isinstance(no.test, ast.Name)
        and no.test.id == "ainda_pede_codigo"
    ]
    assert len(ramos) == 1, "o ramo do codigo recusado mudou de forma"
    assert any(isinstance(no, ast.Return) for no in ramos[0].body), (
        "o ramo do codigo recusado precisa ENCERRAR a execucao: sem "
        "autenticacao, nada do que vem depois faz sentido")


# ==========================================================================
# Campo de senha que nao se declara senha
#
# Mapa do eproc do Rio em 02/10/2026: `#pwdSenha  tipo=text  rotulo='Senha'`.
# O olhinho de mostrar a senha (span#showHidePwd) troca o tipo do campo. A
# regra antiga, `tipo == "password"`, deixava de marcar o campo como SENHA no
# relato e fazia `_tem_formulario_de_login` dizer que a tela de login do eproc
# nao tem formulario de login.
# ==========================================================================

def test_campo_declarado_password_e_senha():
    from justica_mcp.portal import parece_campo_de_senha

    assert parece_campo_de_senha("password", "pwd", "pwd", None)


def test_campo_do_eproc_com_tipo_trocado_pelo_olhinho_ainda_e_senha():
    from justica_mcp.portal import parece_campo_de_senha

    assert parece_campo_de_senha("text", "pwdSenha", "pwdSenha", "Senha")


def test_rotulo_com_acento_nao_atrapalha():
    from justica_mcp.portal import parece_campo_de_senha

    assert parece_campo_de_senha("text", None, "campo7", "Informe sua Senha")


def test_autocomplete_denuncia_o_campo_quando_o_nome_nao_denuncia():
    from justica_mcp.portal import parece_campo_de_senha

    assert parece_campo_de_senha("text", "f7", "f7", None, "current-password")


def test_campo_comum_nao_vira_senha():
    from justica_mcp.portal import parece_campo_de_senha

    assert not parece_campo_de_senha("text", "txtUsuario", "txtUsuario", "Usuario")
    assert not parece_campo_de_senha(
        "text", "sidebar-searchbox", "sidebar-searchbox", "Pesquisar no Menu")


def test_a_tela_do_eproc_passa_a_ser_reconhecida_como_login():
    """Era o efeito pratico do defeito: a conferencia de sessao caia em
    INDEFINIDO numa tela que e inequivoca."""
    from justica_mcp.portal import Campo, _tem_formulario_de_login, parece_campo_de_senha

    def _campo(tipo, nome, rotulo):
        return Campo(
            marcador="input", tipo=tipo, nome=nome, identificador=nome,
            rotulo=rotulo, texto_visivel=None,
            e_senha=parece_campo_de_senha(tipo, nome, nome, rotulo),
        )

    tela = [
        _campo("text", "sidebar-searchbox", "Pesquisar no Menu (Alt + m)"),
        _campo("text", "txtUsuario", "Usuario"),
        _campo("text", "pwdSenha", "Senha"),
    ]

    class _Pagina:
        pass

    import justica_mcp.portal as portal_mod

    original = portal_mod._coletar
    portal_mod._coletar = lambda _p: (tela, [])
    try:
        assert _tem_formulario_de_login(_Pagina()) is True
    finally:
        portal_mod._coletar = original


def test_new_password_sozinho_nao_faz_de_cpf_um_campo_de_senha():
    """Tela de cadastro do eproc do Rio, lida em 02/10/2026: CPF, RG, orgao
    emissor e data de emissao vem com `autocomplete=new-password`, que ali so
    pede ao navegador que nao preencha o campo. Aceitar isso como senha fazia a
    tela de cadastro passar por tela de login."""
    from justica_mcp.portal import parece_campo_de_senha

    assert not parece_campo_de_senha("text", "txtCpf", "txtCpf", "CPF:", "new-password")
    assert not parece_campo_de_senha(
        "text", "txtRgNum", "txtRgNum", "Identidade Civil (RG, CNH, Cert. Nasc.):",
        "new-password")
    assert not parece_campo_de_senha(
        "text", "txtDataEmissao", "txtDataEmissao", None, "new-password")


def test_campo_que_se_declara_senha_atual_continua_sendo_senha():
    from justica_mcp.portal import parece_campo_de_senha

    assert parece_campo_de_senha("text", "f7", "f7", None, "current-password")


def test_a_tela_de_cadastro_do_eproc_nao_e_tela_de_login():
    from justica_mcp.portal import Campo, _tem_formulario_de_login, parece_campo_de_senha

    def _campo(nome, rotulo, autocomplete=None):
        return Campo(
            marcador="input", tipo="text", nome=nome, identificador=nome,
            rotulo=rotulo, texto_visivel=None,
            e_senha=parece_campo_de_senha("text", nome, nome, rotulo, autocomplete),
        )

    cadastro = [
        _campo("txtNumProcessoPesquisaRapida", "Numero do processo"),
        _campo("txtCpf", "CPF:", "new-password"),
        _campo("txtRgNum", "Identidade Civil (RG, CNH, Cert. Nasc.):", "new-password"),
        _campo("txtIdentPrinc", None, "new-password"),
    ]

    import justica_mcp.portal as portal_mod

    original = portal_mod._coletar
    portal_mod._coletar = lambda _p: (cadastro, [])
    try:
        assert _tem_formulario_de_login(object()) is False
    finally:
        portal_mod._coletar = original


def test_consulta_sem_evento_entrega_o_relato_da_tela():
    """Sem isto o ponto vira beco: o comando diz que nao achou e nao entrega
    nada com que escrever a leitura certa. Visto no TRF2 em 02/10/2026, com
    'Tabelas na pagina: []' e mais nada."""
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    trecho = fonte.split("Nenhum evento extraido")[1].split("return 1")[0]
    for esperado in ("_relatar_tela", "_relatar_estrutura_de_dados",
                     "pagina.frames", "guarda.relato()"):
        assert esperado in trecho, esperado


# ==========================================================================
# Segundo clique da copia integral no eproc
#
# Tela real da Justica Federal do Rio, 02/10/2026: o primeiro clique
# (`#btnDownloadCompletoRS`) nao devolve arquivo. Leva a
# `acao=selecionar_processos_agendar_arquivo_completo`, cujos unicos botoes
# proprios sao `#btnGerar` ("Gerar Arquivo Completo") e `#btnVoltar`.
# ==========================================================================

URL_DE_AGENDAMENTO = ("https://eproc.exemplo/controlador.php"
                   "?acao=selecionar_processos_agendar_arquivo_completo&hash=x")


class _BotaoDeGeracao:
    def __init__(self, pagina):
        self.pagina = pagina

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 1, "y": 1, "width": 9, "height": 9}

    def click(self):
        self.pagina.cliques.append("#btnGerar")


class _TelaDeAgendamento:
    viewport_size = {"width": 1280, "height": 720}

    def __init__(self, url=URL_DE_AGENDAMENTO, tem_botao=True, baixa=True):
        self.url = url
        self.tem_botao = tem_botao
        self.baixa = baixa
        self.cliques = []

    def query_selector_all(self, seletor):
        if seletor == "#btnGerar" and self.tem_botao:
            return [_BotaoDeGeracao(self)]
        return []

    def expect_download(self, timeout=None):
        tela = self

        class _Espera:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                if not tela.baixa:
                    raise TimeoutError("nada veio")
                return False

            @property
            def value(self):
                return "arquivo-baixado"

        return _Espera()


def _guarda_de_copia():
    from justica_mcp.core.guarda_navegacao import GuardaNavegacao, Modo

    return GuardaNavegacao(modo=Modo.LEITURA, permissoes=[])


def test_o_segundo_clique_gera_e_devolve_o_arquivo():
    from justica_mcp.portal import _gerar_integra_do_eproc

    tela = _TelaDeAgendamento()
    assert _gerar_integra_do_eproc(tela, _guarda_de_copia(), 10) == "arquivo-baixado"
    assert tela.cliques == ["#btnGerar"]


def test_nao_clica_gerar_em_tela_que_nao_e_a_conferida():
    """Clicar num botao chamado 'Gerar' numa tela que nao e a conferida seria
    exatamente o chute que este projeto evita."""
    from justica_mcp.portal import _gerar_integra_do_eproc

    tela = _TelaDeAgendamento(url="https://eproc.exemplo/controlador.php?acao=outra_coisa")
    assert _gerar_integra_do_eproc(tela, _guarda_de_copia(), 10) is None
    assert tela.cliques == []


def test_tela_certa_sem_o_botao_nao_inventa_outro():
    from justica_mcp.portal import _gerar_integra_do_eproc

    tela = _TelaDeAgendamento(tem_botao=False)
    assert _gerar_integra_do_eproc(tela, _guarda_de_copia(), 10) is None
    assert tela.cliques == []


def test_geracao_que_nao_devolve_arquivo_nao_e_tratada_como_erro():
    """O nome da acao no portal fala em AGENDAR: o arquivo pode estar sendo
    montado para depois. Quem chama relata a tela, que e o unico jeito honesto
    de descobrir o que vem a seguir."""
    from justica_mcp.portal import _gerar_integra_do_eproc

    tela = _TelaDeAgendamento(baixa=False)
    assert _gerar_integra_do_eproc(tela, _guarda_de_copia(), 1) is None
    assert tela.cliques == ["#btnGerar"]


def test_pedido_aceito_e_desfecho_bom_e_nao_falha(capsys):
    """Tela real do eproc do Rio, 05/10/2026: "Status do download: Em
    processamento: 31%". O portal aceitou o pedido e esta montando o arquivo.
    Tratar isso como falha fazia o relato terminar em "copia nao concluida
    (TimeoutError)" depois de tudo ter dado certo."""
    from justica_mcp.portal import GERACAO_PEDIDA, _gerar_integra_do_eproc

    class _TelaQuePediu(_TelaDeAgendamento):
        def query_selector(self, seletor):
            class _Area:
                def inner_text(self_):
                    return ("Status do download: Em processamento: 31% "
                            "(solicitação foi feita em 05/10/2026 19:47:57).")

            return _Area() if seletor == "#divInfraAreaDados" else None

    tela = _TelaQuePediu(baixa=False)
    assert _gerar_integra_do_eproc(tela, _guarda_de_copia(), 1) is GERACAO_PEDIDA
    saida = capsys.readouterr().out
    assert "ACEITOU o pedido" in saida
    assert "Nao ha nada a corrigir" in saida


def test_o_fim_da_saida_nao_desmente_o_que_aconteceu():
    """Dizia "botao de copia integral nao encontrado nesta tela" mesmo quando o
    botao fora encontrado, clicado e o portal respondera que esta montando o
    arquivo."""
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    assert "botao de copia integral nao encontrado nesta tela." not in fonte
    assert "o motivo " in fonte


def test_a_trava_registra_o_clique_de_gerar_nominalmente():
    from justica_mcp.portal import _gerar_integra_do_eproc

    guarda = _guarda_de_copia()
    _gerar_integra_do_eproc(_TelaDeAgendamento(), guarda, 10)
    assert [r["alvo"] for r in guarda.registro] == ["#btnGerar"]
    assert guarda.registro[0]["permitido"] is True


# ==========================================================================
# Sessao aberta nao se reautentica
#
# Ate 02/10/2026 o comando mandava credencial e codigo SEMPRE, e so depois
# reparava que o portal nao tinha pedido o segundo fator porque a sessao ja
# valia. O navegador roda com perfil persistente, entao a sessao do eproc
# sobrevive entre execucoes: cada consulta gastava um login a toa. Varios
# logins seguidos do mesmo lugar foi o que levantou o desafio do Cloudflare no
# TRF2. A autenticacao que nao precisava acontecer e a que nao deve acontecer.
# ==========================================================================

class _TelaDeSessao:
    """Fake de tela, com ou sem formulario de login e com ou sem a prova."""

    viewport_size = {"width": 1280, "height": 720}

    def __init__(self, com_login=False, com_busca=False):
        self.com_login, self.com_busca = com_login, com_busca

    def query_selector_all(self, seletor):
        if seletor == "#txtNumProcessoPesquisaRapida" and self.com_busca:
            class _Elemento:
                def is_visible(self):
                    return True

                def bounding_box(self):
                    return {"x": 1, "y": 1, "width": 9, "height": 9}

            return [_Elemento()]
        return []


def _fingir_coletar(monkeypatch, tem_senha, perfis=()):
    from justica_mcp.portal import Campo

    campos = [Campo(marcador="input", tipo="password", nome="pwd", identificador="pwd",
                    rotulo="Senha", texto_visivel=None, e_senha=True)] if tem_senha else []
    monkeypatch.setattr("justica_mcp.portal._coletar", lambda p: (campos, list(perfis)))


def test_tela_de_login_nunca_conta_como_sessao_aberta(monkeypatch):
    from justica_mcp.portal import _sessao_ja_aberta

    _fingir_coletar(monkeypatch, tem_senha=True)
    assert _sessao_ja_aberta(_TelaDeSessao(com_busca=True), "eproc") is False


def test_a_barra_de_busca_do_eproc_prova_que_a_sessao_vale(monkeypatch):
    """A tela de entrada do eproc NAO tem essa barra; a de dentro tem. Os dois
    mapas sao de 02/10/2026."""
    from justica_mcp.portal import _sessao_ja_aberta

    _fingir_coletar(monkeypatch, tem_senha=False)
    assert _sessao_ja_aberta(_TelaDeSessao(com_busca=True), "eproc") is True


def test_ausencia_de_login_sozinha_nao_prova_nada(monkeypatch):
    """Tela de erro, de manutencao ou de aviso tambem nao tem formulario de
    login. Concluir por ausencia faria o comando seguir como autenticado sem
    estar, e o operador leria 'processo nao encontrado' sobre processo que
    existe."""
    from justica_mcp.portal import _sessao_ja_aberta

    _fingir_coletar(monkeypatch, tem_senha=False)
    assert _sessao_ja_aberta(_TelaDeSessao(), "eproc") is False


def test_sistema_sem_prova_conferida_nao_ganha_prova_inventada(monkeypatch):
    """Nenhuma tela interna do PJe foi lida ainda."""
    from justica_mcp.portal import _sessao_ja_aberta

    _fingir_coletar(monkeypatch, tem_senha=False)
    assert _sessao_ja_aberta(_TelaDeSessao(com_busca=True), "pje") is False


def test_tela_de_selecao_de_perfil_prova_sessao_em_qualquer_sistema(monkeypatch):
    from justica_mcp.portal import Campo, _sessao_ja_aberta

    # `formulario` importa: no eproc os botoes de perfil vivem em
    # `frmEscolherUsuario`, e e por isso que `_perfis_disponiveis` os reconhece.
    botao = Campo(marcador="tr", tipo="", nome=None, identificador="tr0",
                  rotulo=None, texto_visivel="RJ000111\nADVOGADO", e_senha=False,
                  formulario="frmEscolherUsuario")
    _fingir_coletar(monkeypatch, tem_senha=False, perfis=[botao])
    assert _sessao_ja_aberta(_TelaDeSessao(), "pje") is True


def test_a_credencial_so_e_enviada_quando_a_sessao_nao_vale():
    """Guarda a forma do codigo: as duas etapas ficam sob `if not
    sessao_aberta`, e a pergunta vem ANTES delas."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    antes, depois = fonte.split("if not sessao_aberta:", 1)
    assert "_sessao_ja_aberta(" in antes
    assert "etapa 1: credencial" not in antes
    assert "etapa 1: credencial" in depois
    assert "etapa 2: segundo fator" in depois


def test_falha_do_acervo_nao_derruba_a_consulta_ja_concluida():
    """A consulta termina e e gravada ANTES da copia. Em 05/10/2026 um
    WinError 1450 do Google Drive matou o comando com traceback depois de a
    extracao ja ter dado certo: o trabalho que funcionou foi jogado fora por
    causa do que falhou depois."""
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    assert fonte.count("except AcervoIndisponivel as exc:") == 2, (
        "os dois ramos, e-SAJ e eproc, precisam sobreviver a falha do acervo")
    # A gravacao da consulta acontece antes, e o aviso aponta para ela.
    assert "A consulta acima vale e ja esta no arquivo indicado abaixo." in fonte


# ==========================================================================
# A tela de sistema precisa ser LIDA, e nao so descrita
#
# O relato desta casa imprime estrutura e nunca conteudo, por causa de dado de
# cliente. Certo para tela de processo. Para a tela que confirma o pedido de
# geracao de arquivo, virou buraco: em 05/10/2026 os dois cliques funcionaram,
# o portal aceitou o pedido, e ninguem ficou sabendo onde o arquivo vai parar
# porque o texto da tela nunca foi lido.
# ==========================================================================

class _TelaComRecado:
    def __init__(self, areas=None, menu=()):
        self.areas = areas or {}
        self.menu = list(menu)

    def query_selector(self, seletor):
        valor = self.areas.get(seletor)
        if valor is None:
            return None

        class _Area:
            def inner_text(self_):
                return valor

        return _Area()

    def query_selector_all(self, _seletor):
        itens = self.menu

        class _Item:
            def __init__(self_, texto):
                self_.texto = texto

            def inner_text(self_):
                return self_.texto

        return [_Item(t) for t in itens]


def test_o_recado_vem_da_area_mais_estreita_que_existir():
    from justica_mcp.portal import _recado_da_tela

    tela = _TelaComRecado({
        "#divInfraAreaDados": "  O arquivo   sera gerado\n e ficara disponivel. ",
        "#divInfraAreaTela": "texto largo demais",
    })
    assert _recado_da_tela(tela) == "O arquivo sera gerado e ficara disponivel."


def test_area_ausente_cai_para_a_seguinte():
    from justica_mcp.portal import _recado_da_tela

    tela = _TelaComRecado({"body": "recado de ultimo recurso"})
    assert _recado_da_tela(tela) == "recado de ultimo recurso"


def test_tela_muda_devolve_vazio_e_nao_explode():
    from justica_mcp.portal import _recado_da_tela

    assert _recado_da_tela(_TelaComRecado()) == ""


def test_o_recado_e_encurtado():
    from justica_mcp.portal import _recado_da_tela

    tela = _TelaComRecado({"#divInfraAreaDados": "x" * 5000})
    assert len(_recado_da_tela(tela, limite=100)) == 100


def test_itens_do_menu_sem_repeticao():
    """O eproc monta duas barras, uma para tela grande e outra para telefone,
    com os mesmos rotulos. Repetir tudo dobraria a lista sem acrescentar nada."""
    from justica_mcp.portal import _itens_do_menu

    tela = _TelaComRecado(menu=["Consultas", "Relatorios", "Consultas", "  "])
    assert _itens_do_menu(tela) == ["Consultas", "Relatorios"]


# ==========================================================================
# A copia integral do eproc vem PARTIDA, em outro endereco, e em ABA NOVA
#
# Tela real da Justica Federal do Rio, 05/10/2026. A MESMA tela que antes
# trazia "Gerar Arquivo Completo" passou a trazer, com o arquivo pronto:
#
#     'BAIXAR ARQUIVO PARTE 1'  -> https://eproc-down.jfrj.jus.br/...
#     'BAIXAR ARQUIVO PARTE 2'  -> https://eproc-down.jfrj.jus.br/...
#     'forcar nova geracao de download completo'
#
# E o clique abre ABA NOVA: as duas abas apareceram com os PDFs, enquanto a
# espera do download morria na aba velha, onde download nenhum acontece.
# ==========================================================================

PDF_FALSO = b"%PDF-1.4 conteudo de teste"

URL_PARTE = ("https://eproc-down.jfrj.jus.br/eproc/controlador.php"
             "?acao=download_completo_download_pronto_enviar"
             "&file=/download72h/999/RJ-123-2026-10-5_PARTE_{n}.PDF&hash=abc")


class _AbaDoArquivo:
    def __init__(self, url):
        self.url = url
        self.fechada = False

    def wait_for_load_state(self, *a, **kw):
        pass

    def close(self):
        self.fechada = True


class _RespostaDoPortal:
    def __init__(self, corpo, ok=True, status=200, tipo="application/pdf"):
        self._corpo, self.ok, self.status = corpo, ok, status
        self.headers = {"content-type": tipo}

    def body(self):
        return self._corpo


class _Requisicoes:
    def __init__(self, respostas):
        self.respostas = respostas
        self.pedidos = []

    def get(self, endereco):
        self.pedidos.append(endereco)
        return self.respostas.get(endereco) or _RespostaDoPortal(PDF_FALSO)


class _ContextoDoNavegador:
    def __init__(self, tela, respostas=None, abre_aba=True):
        self.tela, self.abre_aba = tela, abre_aba
        self.request = _Requisicoes(respostas or {})
        self.abas = []

    def expect_page(self, timeout=None):
        contexto = self

        class _Espera:
            def __enter__(self_):
                return self_

            def __exit__(self_, *a):
                if not contexto.abre_aba:
                    raise TimeoutError("nenhuma aba abriu")
                return False

            @property
            def value(self_):
                alvo = contexto.tela.links[len(contexto.tela.cliques) - 1]
                aba = _AbaDoArquivo(alvo.href)
                contexto.abas.append(aba)
                return aba

        return _Espera()


class _LinkDeParte:
    def __init__(self, tela, texto, href):
        self.tela, self.texto, self.href = tela, texto, href

    def inner_text(self):
        return self.texto

    def get_attribute(self, nome):
        return self.href if nome == "href" else None

    def click(self):
        self.tela.cliques.append(self.texto)


class _TelaDePartes:
    viewport_size = {"width": 1280, "height": 720}

    def __init__(self, com_partes=True, **kw):
        self.url = ("https://eproc.jfrj.jus.br/eproc/controlador.php"
                    "?acao=selecionar_processos_agendar_arquivo_completo&hash=x")
        self.cliques = []
        self.links = []
        if com_partes:
            self.links = [
                _LinkDeParte(self, "BAIXAR ARQUIVO PARTE 1", URL_PARTE.format(n=1)),
                _LinkDeParte(self, "BAIXAR ARQUIVO PARTE 2", URL_PARTE.format(n=2)),
                _LinkDeParte(self, "forçar nova geração de download completo",
                             "controlador.php?acao=selecionar_processos_agendar"),
            ]
        self.context = _ContextoDoNavegador(self, **kw)

    def query_selector_all(self, seletor):
        return list(self.links) if seletor == "a[href]" else []


def _guarda_que_baixa():
    from justica_mcp.core.guarda_navegacao import GuardaNavegacao, Modo

    guarda = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[])
    guarda.permitir_download = True
    return guarda


def test_as_partes_sao_achadas_pelo_rotulo():
    from justica_mcp.portal import _links_das_partes

    assert [l.texto for l in _links_das_partes(_TelaDePartes())] == [
        "BAIXAR ARQUIVO PARTE 1", "BAIXAR ARQUIVO PARTE 2"]


def test_o_link_de_forcar_nova_geracao_nunca_entra():
    """Ele descarta o arquivo pronto e devolve o processo para a fila."""
    from justica_mcp.portal import _links_das_partes

    achados = _links_das_partes(_TelaDePartes())
    assert all("geração" not in l.texto for l in achados)


def test_as_duas_partes_sao_gravadas_na_ordem(tmp_path):
    from justica_mcp.portal import _baixar_partes_do_eproc

    tela = _TelaDePartes()
    gravados = _baixar_partes_do_eproc(tela, _guarda_que_baixa(), tmp_path, "123", 5)

    assert len(gravados) == 2
    assert pathlib.Path(gravados[0]).read_bytes() == PDF_FALSO
    # O nome vem do parametro `file` do endereco, que ja traz processo e data.
    assert gravados[0].endswith("integra-parte1-RJ-123-2026-10-5_PARTE_1.PDF")
    assert gravados[1].endswith("integra-parte2-RJ-123-2026-10-5_PARTE_2.PDF")


def test_o_endereco_buscado_e_o_da_ABA_NOVA(tmp_path):
    """O clique abre aba nova, e o endereco que vale e o dela: e o que o
    navegador de fato resolveu, com ticket e sessao."""
    from justica_mcp.portal import _baixar_partes_do_eproc

    tela = _TelaDePartes()
    _baixar_partes_do_eproc(tela, _guarda_que_baixa(), tmp_path, "123", 5)
    assert tela.context.request.pedidos == [URL_PARTE.format(n=1), URL_PARTE.format(n=2)]
    assert all(aba.fechada for aba in tela.context.abas)


def test_pagina_de_erro_com_nome_de_pdf_e_recusada(tmp_path, capsys):
    """Pagina de erro tem endereco de arquivo e corpo de HTML. Gravada com nome
    de PDF, ela entra no acervo como se fossem autos, e o advogado so descobre
    ao abrir, meses depois."""
    from justica_mcp.portal import _baixar_partes_do_eproc

    erro = _RespostaDoPortal(b"<html>Sessao expirada</html>", tipo="text/html")
    tela = _TelaDePartes(respostas={URL_PARTE.format(n=1): erro})
    gravados = _baixar_partes_do_eproc(tela, _guarda_que_baixa(), tmp_path, "123", 5)

    assert len(gravados) == 1
    saida = capsys.readouterr().out
    assert "nao e PDF" in saida
    assert "INCOMPLETA" in saida


def test_sem_aba_nova_sobra_o_endereco_do_link(tmp_path):
    from justica_mcp.portal import _baixar_partes_do_eproc

    tela = _TelaDePartes(abre_aba=False)
    gravados = _baixar_partes_do_eproc(tela, _guarda_que_baixa(), tmp_path, "123", 1)
    assert len(gravados) == 2


def test_tela_sem_parte_pronta_devolve_lista_vazia(tmp_path):
    """Caso normal logo depois de pedir a geracao."""
    from justica_mcp.portal import _baixar_partes_do_eproc

    tela = _TelaDePartes(com_partes=False)
    assert _baixar_partes_do_eproc(tela, _guarda_que_baixa(), tmp_path, "123", 5) == []


def test_o_download_passa_pela_trava_parte_a_parte(tmp_path):
    from justica_mcp.portal import _baixar_partes_do_eproc

    guarda = _guarda_que_baixa()
    _baixar_partes_do_eproc(_TelaDePartes(), guarda, tmp_path, "123", 5)
    assert [(r["acao"], r["permitido"]) for r in guarda.registro] == [
        ("baixar", True), ("baixar", True)]


def test_o_pronto_vem_antes_de_pedir_geracao_nova():
    """Pedir geracao por cima de um arquivo pronto o descartaria e devolveria o
    processo para a fila."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._fluxo_do_botao_de_copia)
    assert fonte.index("_baixar_partes_do_eproc") < fonte.index("_gerar_integra_do_eproc")


def test_a_espera_do_primeiro_clique_e_curta():
    """Em duas execucoes reais, 02 e 05/10/2026, o botao da tela do processo
    NUNCA devolveu arquivo: o efeito dele e navegar para a tela de geracao.
    Esperar os 45s da operacao inteira jogava fora 45 segundos por consulta."""
    import inspect

    from justica_mcp import portal

    assert portal.TETO_DO_DOWNLOAD_DIRETO <= 10
    fonte = inspect.getsource(portal._fluxo_do_botao_de_copia)
    assert "expect_download(timeout=TETO_DO_DOWNLOAD_DIRETO * 1000)" in fonte


def test_o_caminho_normal_nao_se_anuncia_como_erro():
    """Dizer 'nao devolveu arquivo' fazia o relato comecar por um erro que nao
    existe, e quem lesse so o comeco concluiria que a copia deu errado."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._fluxo_do_botao_de_copia)
    assert "O clique nao devolveu arquivo" not in fonte
    assert "leva a tela de geracao" in fonte


# ==========================================================================
# A etapa de credencial precisa do campo VISIVEL
#
# O eproc monta a mesma tela duas vezes, uma para tela grande e outra para
# telefone, com os MESMOS identificadores. `query_selector` devolve a primeira
# do documento, que pode ser a oculta. `elemento_visivel` existe no projeto
# desde setembro por causa disso, e a etapa de credencial era o unico lugar que
# ainda nao a usava.
#
# Conferido em campo em 05/10/2026, no eproc do Rio: o clique passou 30
# segundos tentando acertar um campo invisivel e terminou em traceback.
# ==========================================================================

def test_a_credencial_procura_o_campo_visivel():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    etapa = fonte.split("etapa 1: credencial")[1].split("etapa 2")[0]
    assert "elemento_visivel(pagina, seletor)" in etapa
    assert "elemento = pagina.query_selector(seletor)" not in etapa
    # O campo espelho continua sendo procurado SEM filtro de visibilidade, de
    # proposito: ele existe justamente para conferir se a senha chegou ao campo
    # que vai ser enviado, e esse e oculto por natureza. `achar_opcional` com
    # seletor CSS faz exatamente isso; o que ela acrescenta e entender o
    # prefixo `texto=`, que o navegador nao conhece.
    assert "achar_opcional(pagina, campo_senha_oculto)" in etapa


def test_campo_que_existe_mas_nao_aparece_e_dito_com_todas_as_letras():
    """Insistir nele seria digitar onde ninguem ve, e o relato precisa separar
    isso de 'campo nao encontrado', que tem outra causa e outro conserto."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    assert "nenhuma copia dele esta visivel" in fonte
    assert "encontrado. Nada enviado." in fonte


def test_o_botao_de_entrar_tambem_tem_de_estar_visivel():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    assert "entrar_visivel = elemento_visivel(pagina, botao_entrar)" in fonte
    assert "pagina.query_selector(botao_entrar).click()" not in fonte


# ==========================================================================
# A tela de login manda mais que a configuracao
#
# A tabela por sistema presumia que eproc tem a tela do eproc. O eproc do Rio
# desmentiu isso em 05/10/2026: ele nao mostra a propria tela, redireciona para
# um Keycloak em `eproc-sso.tjrj.jus.br`, com `#username`, `#password` e
# `#kc-login`, os MESMOS identificadores do PJe.
# ==========================================================================

class _TelaDeLogin:
    viewport_size = {"width": 1280, "height": 720}

    def __init__(self, visiveis):
        self.visiveis = set(visiveis)

    def query_selector_all(self, seletor):
        if seletor not in self.visiveis:
            return []

        class _Campo:
            def is_visible(self):
                return True

            def bounding_box(self):
                return {"x": 1, "y": 1, "width": 9, "height": 9}

        return [_Campo()]


def test_a_tela_do_eproc_e_reconhecida():
    from justica_mcp.portal import familia_da_tela

    familia = familia_da_tela(_TelaDeLogin({"#txtUsuario"}))
    assert familia["nome"] == "eproc"
    assert familia["botao_entrar"] == "#sbmEntrar"


def test_a_tela_de_keycloak_e_reconhecida():
    from justica_mcp.portal import familia_da_tela

    familia = familia_da_tela(_TelaDeLogin({"#username"}))
    assert familia["nome"] == "keycloak"
    assert familia["botao_entrar"] == "#kc-login"
    assert familia["campo_codigo"] == "#otp"


def test_o_campo_de_senha_do_keycloak_nao_e_procurado_pelo_tipo():
    """A tela traz o olhinho de mostrar a senha, que troca o tipo do campo para
    `text`: procurar por `input[type=password]` nao acharia nada."""
    from justica_mcp.portal import FAMILIAS_DE_LOGIN

    keycloak = [f for f in FAMILIAS_DE_LOGIN if f["nome"] == "keycloak"][0]
    assert "type=password" not in keycloak["campo_senha_oculto"]
    assert "type=password" not in keycloak["campo_senha"]


def test_o_keycloak_confere_a_senha_no_campo_que_o_formulario_posta():
    """Digita-se na mascara; confere-se no campo que vai ao servidor.

    A tela de `sso.tjsp.jus.br`, lida em 24/11/2026, traz DOIS campos de senha
    no mesmo formulario: um oculto com `name=password` e sem id, e um visivel
    com `id=password` e sem name. Quem posta e o `name`. Conferir pelo `id`
    encontraria a senha na mascara e mandaria clicar em Entrar, gastando uma
    tentativa da credencial unica para receber "preencha o campo".

    No eproc do Rio os dois seletores caem no MESMO elemento, porque a tela
    padrao do Keycloak traz `id` e `name` juntos; por isso conferir pelo `name`
    nao tira nada de la.
    """
    from justica_mcp.portal import FAMILIAS_DE_LOGIN

    keycloak = [f for f in FAMILIAS_DE_LOGIN if f["nome"] == "keycloak"][0]
    assert keycloak["campo_senha_oculto"] == "input[name=password]", (
        "a conferencia anterior ao clique precisa ler o campo POSTADO, e nao "
        "a mascara visivel")
    # E a digitacao continua indo ao campo visivel: digitar no oculto nao
    # dispara o que a pagina usa para espelhar o valor.
    assert keycloak["campo_senha"] == "#password"
    assert keycloak["campo_senha"] != keycloak["campo_senha_oculto"]


def test_tela_desconhecida_nao_vira_palpite():
    from justica_mcp.portal import familia_da_tela

    assert familia_da_tela(_TelaDeLogin({"#campoQualquer"})) is None


def test_a_troca_so_acontece_quando_o_configurado_nao_aparece():
    """O que o operador passou na linha de comando continua tendo a ultima
    palavra quando funciona."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("A tela manda mais que a configuracao")[1]
    assert "if elemento_visivel(pagina, campo_usuario) is None:" in trecho.split(
        "etapa 1: credencial")[0]


def test_a_tela_reconhecida_entra_na_trava_nominalmente():
    """Trocar os seletores sem autorizar os novos deixaria a trava barrar o
    proprio login que ela deveria permitir."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("A tela manda mais que a configuracao")[1].split(
        "etapa 1: credencial")[0]
    assert "guarda.permissoes.append(permissao)" in trecho
    assert "seletores_preenchiveis=(campo_usuario, campo_senha," in trecho


def test_sem_botao_de_copia_o_comando_relata_a_tela():
    """Conferido em campo em 05/10/2026: o eproc do Rio nao tem
    `#btnDownloadCompletoRS`, e o comando parava dizendo so que nao achou, sem
    entregar nada com que descobrir qual e o botao de la."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._baixar_integra)
    trecho = fonte.split("seletor, botao = achar_botao_da_integra(pagina)")[1]
    cabeca = trecho.split("return []")[0]
    assert '_relatar_tela(pagina, "TELA DO PROCESSO")' in cabeca


def test_botao_de_icone_mostra_o_rotulo_acessivel():
    """Botao de icone nao tem texto. Sem o rotulo acessivel ele aparece no
    relato como `(sem id)  ''`, e podia ser qualquer coisa, inclusive o de
    copiar os autos. Quatro deles apareceram assim na tela do processo do eproc
    do Rio em 05/10/2026."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._coletar)
    trecho = fonte.split("botoes: list[Campo] = []")[1]
    assert '"aria-label", "title", "alt"' in trecho
    assert "rotulo=rotulo_acessivel," in trecho

    # O relato imprime os botoes por `linhas_de_botoes`, e e la que o rotulo
    # acessivel aparece, agora passado pela rede que tira dado de processo.
    relato = inspect.getsource(portal._relatar_tela)
    assert "linhas_de_botoes(visiveis" in relato
    montagem = inspect.getsource(portal.linhas_de_botoes)
    assert "rotulo={sem_dado_de_processo(botao.rotulo)!r}" in montagem


def test_sem_botao_de_copia_o_menu_tambem_e_listado():
    """A copia pode morar no menu, e nao na tela do processo."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._baixar_integra)
    cabeca = fonte.split("return []")[0]
    assert "_itens_do_menu(pagina)" in cabeca


# ==========================================================================
# O botao de copia do eproc do Rio, perdido por um acento
#
# A tela do processo do Rio tem, no quadro "Acoes", um link escrito
# "Acesso íntegra do processo". O relato jurou duas vezes que nao havia botao de
# copia ali, porque o filtro procurava "integra" e `"integra" in "íntegra"` e
# falso. Ja "Arrecadacao Integrada", sem acento, passava e virava ruido.
#
# O operador informou em 05/10/2026 que clicar nesse link dispara um SEGUNDO
# FATOR, como no login: estar autenticado nao basta para abrir os autos.
# ==========================================================================

class _AlvoComTexto:
    def __init__(self, texto, visivel=True):
        self.texto, self.visivel = texto, visivel
        self.cliques = 0

    def is_visible(self):
        return self.visivel

    def bounding_box(self):
        return {"x": 1, "y": 1, "width": 9, "height": 9}

    def inner_text(self):
        return self.texto

    def get_attribute(self, nome):
        return None

    def click(self):
        self.cliques += 1


class _TelaDeAcoes:
    viewport_size = {"width": 1280, "height": 720}

    def __init__(self, textos):
        self.url = "https://eproc1g.tjrj.jus.br/eproc/controlador.php?acao=processo_selecionar"
        self.alvos = [_AlvoComTexto(x) for x in textos]

    def query_selector_all(self, seletor):
        return list(self.alvos) if seletor == "a, button" else []


def test_o_acento_nao_pode_mais_esconder_o_acesso_a_integra():
    from justica_mcp.portal import _acesso_a_integra

    tela = _TelaDeAcoes([
        "Arrecadação Integrada na Web",
        "Acesso íntegra do processo",
        "Movimentar/Peticionar",
    ])
    achado = _acesso_a_integra(tela)
    assert achado is tela.alvos[1]


def test_arrecadacao_integrada_nao_e_confundida_com_a_integra():
    from justica_mcp.portal import _acesso_a_integra

    tela = _TelaDeAcoes(["Arrecadação Integrada na Web", "Guias Depósito Judicial"])
    assert _acesso_a_integra(tela) is None


def test_alvo_invisivel_nao_conta():
    from justica_mcp.portal import _acesso_a_integra

    tela = _TelaDeAcoes(["Acesso íntegra do processo"])
    tela.alvos[0].visivel = False
    assert _acesso_a_integra(tela) is None


def test_o_filtro_do_relato_compara_sem_acento():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._relatar_tela)
    assert "sem_acento(texto)" in fonte
    assert "integra" in portal.TERMOS_DE_COPIA


class _CampoDeCodigo:
    def __init__(self, tela, seletor):
        self.tela, self.seletor = tela, seletor
        self.valor = None

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 1, "y": 1, "width": 9, "height": 9}

    def click(self):
        pass

    def fill(self, valor):
        self.valor = valor
        self.tela.digitado[self.seletor] = valor


class _BotaoDeCodigo:
    def __init__(self, tela, seletor):
        self.tela, self.seletor = tela, seletor

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 1, "y": 1, "width": 9, "height": 9}

    def click(self):
        self.tela.cliques.append(self.seletor)


class _TelaDeCodigo:
    viewport_size = {"width": 1280, "height": 720}

    def __init__(self, presentes):
        self.url = "https://eproc1g.tjrj.jus.br/eproc/controlador.php?acao=integra"
        self.presentes = set(presentes)
        self.digitado, self.cliques = {}, []

    def query_selector_all(self, seletor):
        if seletor not in self.presentes:
            return []
        if seletor.startswith("#btn") or seletor == "#kc-login":
            return [_BotaoDeCodigo(self, seletor)]
        return [_CampoDeCodigo(self, seletor)]

    def wait_for_load_state(self, *a, **kw):
        pass

    def wait_for_selector(self, *a, **kw):
        pass


class _CofreFalso:
    def __init__(self, com_semente=True):
        self.com_semente = com_semente

    def tem_semente(self, identidade):
        return self.com_semente

    def segundos_restantes_do_codigo(self):
        return 25

    def _codigo_segundo_fator(self, identidade, minimo_segundos=8):
        return "123456"


class _Identidade:
    tribunal, sistema, rotulo = "TJRJ", "eproc", "TJRJ / eproc"


def _guarda_simples():
    from justica_mcp.core.guarda_navegacao import GuardaNavegacao, Modo

    return GuardaNavegacao(modo=Modo.LEITURA, permissoes=[])


def test_tela_sem_campo_de_codigo_nao_pede_nada(monkeypatch):
    """Nem todo clique na integra pede segundo fator; dizer que pediu levaria o
    operador a procurar um codigo que ninguem quis."""
    from justica_mcp.portal import _responder_segundo_fator

    assert _responder_segundo_fator(
        _TelaDeCodigo([]), _guarda_simples(), _Identidade(), 5) is False


def test_o_codigo_sai_do_cofre_e_e_enviado(monkeypatch):
    from justica_mcp import portal

    monkeypatch.setattr(portal, "Cofre", lambda: _CofreFalso())
    tela = _TelaDeCodigo(["#otp", "#kc-login"])
    guarda = _guarda_simples()

    assert portal._responder_segundo_fator(tela, guarda, _Identidade(), 5) is True
    assert tela.digitado == {"#otp": "123456"}
    assert tela.cliques == ["#kc-login"]
    assert [r["acao"] for r in guarda.registro] == ["preencher", "clicar"]


def test_a_familia_do_eproc_tambem_serve(monkeypatch):
    from justica_mcp import portal

    monkeypatch.setattr(portal, "Cofre", lambda: _CofreFalso())
    tela = _TelaDeCodigo(["#txtAcessoCodigo", "#btnValidar"])
    assert portal._responder_segundo_fator(tela, _guarda_simples(), _Identidade(), 5)
    assert tela.digitado == {"#txtAcessoCodigo": "123456"}


def test_sem_semente_o_pedido_de_codigo_vira_recusa_com_motivo(monkeypatch):
    """A consulta ja terminou; dizer so 'copia nao concluida' mandaria procurar
    defeito onde ha falta de semente."""
    from justica_mcp import portal

    monkeypatch.setattr(portal, "Cofre", lambda: _CofreFalso(com_semente=False))
    with pytest.raises(portal.ConteudoInesperado, match="semente"):
        portal._responder_segundo_fator(
            _TelaDeCodigo(["#otp", "#kc-login"]), _guarda_simples(), _Identidade(), 5)


def test_campo_sem_botao_nao_digita_o_codigo(monkeypatch):
    """Digitar um codigo que nao sera enviado queima a janela de validade dele
    por nada."""
    from justica_mcp import portal

    monkeypatch.setattr(portal, "Cofre", lambda: _CofreFalso())
    tela = _TelaDeCodigo(["#otp"])
    with pytest.raises(portal.ConteudoInesperado, match="botao"):
        portal._responder_segundo_fator(tela, _guarda_simples(), _Identidade(), 5)
    assert tela.digitado == {}


# ==========================================================================
# Pagina de erro do navegador nao e recusa de credencial
#
# Visto em campo em 05/10/2026: depois da credencial enviada ao eproc do Rio, a
# tela era `chrome-error://chromewebdata/`, com titulo `eproc-sso.tjrj.jus.br`.
# O servidor de autenticacao nao respondeu. O comando disse "a tela do segundo
# fator nao apareceu" e mandou NAO repetir, por poder ser recusa de credencial.
# Era o pior conselho possivel: nao houve resposta, nao ha o que tenha sido
# recusado, e repetir e justamente o certo.
# ==========================================================================

def test_pagina_de_erro_do_navegador_e_reconhecida():
    from justica_mcp.portal import pagina_de_erro_do_navegador

    assert pagina_de_erro_do_navegador("chrome-error://chromewebdata/")
    assert pagina_de_erro_do_navegador("about:neterror?e=dnsNotFound")


def test_tela_de_portal_nao_e_confundida_com_erro_do_navegador():
    from justica_mcp.portal import pagina_de_erro_do_navegador

    assert not pagina_de_erro_do_navegador(
        "https://eproc1g.tjrj.jus.br/eproc/controlador.php?acao=principal")
    assert not pagina_de_erro_do_navegador("")


def test_o_conselho_muda_quando_o_portal_nao_respondeu():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("A tela do segundo fator nao apareceu")[1]
    assert "pagina_de_erro_do_navegador(pagina.url)" in trecho
    # O conselho oposto ao padrao: aqui repetir e o certo.
    assert "Repita o comando" in trecho
    assert "Nao ha nada a conferir no cofre" in trecho


# ==========================================================================
# Clique feito e navegacao lenta nao e clique que falhou
#
# O Playwright espera, depois do clique, pelas navegacoes que ele disparou. Se o
# portal demora, essa espera estoura e o erro sai como se o CLIQUE tivesse
# falhado. Visto em campo em 05/10/2026 no eproc do Rio, logo depois de o portal
# ficar fora do ar: credencial e codigo ja enviados, e o comando caiu em
# traceback com "click action done" escrito no proprio registro do erro.
# ==========================================================================

class _ElementoLento:
    REGISTRO_DO_CLIQUE_FEITO = (
        "ElementHandle.click: Timeout 30000ms exceeded.\n"
        "Call log:\n  - performing click action\n  - click action done\n"
        "  - waiting for scheduled navigations to finish\n")
    REGISTRO_DO_CLIQUE_NAO_FEITO = (
        "ElementHandle.click: Timeout 30000ms exceeded.\n"
        "Call log:\n  - waiting for element to be visible, enabled and stable\n"
        "    - element is not visible\n")

    def __init__(self, erro=None):
        self.erro, self.cliques = erro, 0

    def click(self, timeout=None):
        self.cliques += 1
        if self.erro:
            raise TimeoutError(self.erro)


def test_navegacao_lenta_depois_do_clique_nao_derruba(capsys):
    from justica_mcp.portal import clicar_tolerando_lentidao

    alvo = _ElementoLento(_ElementoLento.REGISTRO_DO_CLIQUE_FEITO)
    clicar_tolerando_lentidao(alvo, "#kc-login", 30)
    assert alvo.cliques == 1, "o clique NAO pode ser refeito: ele ja aconteceu"
    assert "ACONTECEU" in capsys.readouterr().out


def test_clique_que_nao_saiu_continua_subindo():
    """Ai o clique realmente nao aconteceu, e esconder isso faria o comando
    seguir como se a credencial tivesse sido enviada."""
    from justica_mcp.portal import clicar_tolerando_lentidao

    with pytest.raises(TimeoutError):
        clicar_tolerando_lentidao(
            _ElementoLento(_ElementoLento.REGISTRO_DO_CLIQUE_NAO_FEITO), "#x", 30)


def test_clique_normal_nao_imprime_nada(capsys):
    from justica_mcp.portal import clicar_tolerando_lentidao

    clicar_tolerando_lentidao(_ElementoLento(), "#x", 30)
    assert capsys.readouterr().out == ""


def test_os_dois_cliques_do_login_toleram_lentidao():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    assert "clicar_tolerando_lentidao(entrar_visivel, botao_entrar, segundos)" in fonte
    assert "clicar_tolerando_lentidao(validar_visivel, botao_validar, segundos)" in fonte


# ==========================================================================
# No Rio a integra abre em QUADRO EMBUTIDO, e nao em aba nova
#
# Tela real de 05/10/2026, depois do clique em "Acesso íntegra do processo":
#
#     'Acesso íntegra do processo'  ->  javascript:void(0);
#     QUADROS EMBUTIDOS (2):
#       src=controlador.php?acao=processo_vista_sem_procuracao&txtNumProcesso=...
#
# O link nao tem endereco para seguir, so o efeito do script. E o segundo fator
# e os arquivos ficam DENTRO do quadro: procura-los no documento de cima nao
# acha nada.
# ==========================================================================

class _QuadroEmbutido:
    def __init__(self, url):
        self.url = url


class _PaginaDeQuadrosEmbutidos:
    def __init__(self, urls):
        self.frames = [_QuadroEmbutido(u) for u in urls]


def test_o_quadro_da_integra_e_achado_pelo_endereco():
    from justica_mcp.portal import quadro_da_integra

    pagina = _PaginaDeQuadrosEmbutidos([
        "https://eproc1g.tjrj.jus.br/eproc/controlador.php?acao=processo_selecionar",
        "https://eproc1g.tjrj.jus.br/eproc/controlador.php"
        "?acao=processo_vista_sem_procuracao&txtNumProcesso=123",
    ])
    assert quadro_da_integra(pagina) is pagina.frames[1]


def test_pagina_sem_o_quadro_devolve_nada():
    from justica_mcp.portal import quadro_da_integra

    assert quadro_da_integra(_PaginaDeQuadrosEmbutidos(["https://exemplo/outra"])) is None


def test_quadro_embutido_nao_quebra_a_leitura_da_estrutura():
    """Quadro nao tem `viewport_size`: so a pagina tem. Ler de dentro dele
    quebrava com AttributeError."""
    from justica_mcp.portal import janela_de

    class _SoQuadro:
        pass

    assert janela_de(_SoQuadro()) == {"width": 1280, "height": 720}

    class _Pagina:
        viewport_size = {"width": 800, "height": 600}

    assert janela_de(_Pagina()) == {"width": 800, "height": 600}


def test_o_download_de_dentro_do_quadro_usa_a_pagina():
    """Quadro nao tem contexto nem espera de download: quem tem e a pagina que
    o contem."""
    from justica_mcp.portal import pagina_de

    class _Pagina:
        nome = "pagina"

    pagina = _Pagina()

    class _Frame:
        page = pagina

    assert pagina_de(_Frame()) is pagina
    assert pagina_de(pagina) is pagina


# ==========================================================================
# Nem todo botao de validar tem identificador
#
# Tela "Acesso à Íntegra do Processo" do eproc do Rio, lida em 05/10/2026 dentro
# do quadro embutido: `#txtAcessoCodigo` e dois botoes SEM ID, "Confirmar" e
# "Cancelar", lado a lado. O codigo nao chegou a ser digitado, que e o certo:
# digitar um codigo que nao seria enviado queima a validade dele por nada.
# ==========================================================================

class _BotaoDeTexto:
    def __init__(self, tela, texto, identificador=None):
        self.tela, self.texto, self.identificador = tela, texto, identificador
        self.cliques = 0

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 1, "y": 1, "width": 9, "height": 9}

    def inner_text(self):
        return self.texto

    def get_attribute(self, nome):
        return self.identificador if nome == "id" else None

    def click(self):
        self.cliques += 1


class _TelaDeConfirmacao:
    viewport_size = {"width": 1280, "height": 720}

    def __init__(self, textos, com_id=None):
        self.alvos = [_BotaoDeTexto(self, x) for x in textos]
        self.com_id = com_id or {}

    def query_selector_all(self, seletor):
        if seletor in self.com_id:
            return [self.com_id[seletor]]
        if seletor.startswith("#"):
            return []
        return list(self.alvos)


def test_o_botao_de_confirmar_e_achado_pelo_texto():
    from justica_mcp.portal import _botao_de_confirmar

    tela = _TelaDeConfirmacao(["Confirmar", "Cancelar"])
    botao, rotulo = _botao_de_confirmar(tela)
    assert botao is tela.alvos[0]
    assert "Confirmar" in rotulo


def test_cancelar_nunca_e_escolhido():
    """Naquela tela ele fica lado a lado com Confirmar, e clicar no errado fecha
    o acesso que acabou de ser pedido."""
    from justica_mcp.portal import _botao_de_confirmar

    tela = _TelaDeConfirmacao(["Cancelar", "Fechar", "Voltar"])
    assert _botao_de_confirmar(tela) == (None, None)


def test_o_identificador_tem_precedencia_sobre_o_texto():
    """Quando ha identificador conferido em campo, ele vale mais: texto e o que
    resta quando nao ha identificador."""
    from justica_mcp.portal import _botao_de_confirmar

    porid = _BotaoDeTexto(None, "Validar", "btnValidar")
    tela = _TelaDeConfirmacao(["Confirmar"], com_id={"#btnValidar": porid})
    botao, rotulo = _botao_de_confirmar(tela)
    assert botao is porid
    assert rotulo == "#btnValidar"


def test_o_rotulo_do_botao_sem_id_entra_no_relato_da_trava(monkeypatch):
    from justica_mcp import portal

    class _Campo:
        def is_visible(self):
            return True

        def bounding_box(self):
            return {"x": 1, "y": 1, "width": 9, "height": 9}

        def click(self):
            pass

        def fill(self, valor):
            self.valor = valor

    class _Tela(_TelaDeConfirmacao):
        url = "https://eproc1g.tjrj.jus.br/eproc/controlador.php?acao=processo_vista"

        def query_selector_all(self, seletor):
            if seletor == "#txtAcessoCodigo":
                return [_Campo()]
            return super().query_selector_all(seletor)

        def wait_for_load_state(self, *a, **kw):
            pass

        def wait_for_selector(self, *a, **kw):
            pass

    monkeypatch.setattr(portal, "Cofre", lambda: _CofreFalso())
    tela = _Tela(["Confirmar", "Cancelar"])
    guarda = _guarda_simples()
    assert portal._responder_segundo_fator(tela, guarda, _Identidade(), 5) is True
    assert tela.alvos[0].cliques == 1
    assert tela.alvos[1].cliques == 0, "Cancelar nao pode ter sido clicado"
    assert [r["alvo"] for r in guarda.registro] == [
        "#txtAcessoCodigo", 'botao:"Confirmar"']


def test_o_quadro_e_reacolhido_depois_do_codigo_aceito():
    """Ao aceitar o codigo, o portal troca o conteudo do quadro, e o objeto
    antigo fica solto: qualquer leitura nele levanta erro do Playwright sem
    mensagem util. Foi assim que a execucao de 05/10/2026 terminou em '(Error)'
    seco, depois de o codigo ter sido aceito."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._integra_pelo_acesso)
    depois = fonte.split("_responder_segundo_fator(")[1]
    assert "renovado = quadro_da_integra(pagina)" in depois
    assert "janela = renovado if renovado is not None else pagina" in depois


def test_a_falha_da_copia_diz_mais_que_o_nome_da_classe():
    """O Playwright chama tudo de `Error`: o nome sozinho nao permite decidir
    nada."""
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    trecho = fonte.split("Copia integral nao concluida")[1][:200]
    assert "{detalhe}" in trecho


def test_depois_do_aceite_o_botao_de_download_e_procurado_de_novo():
    """O achado de 05/10/2026: liberado o acesso a integra, a PAGINA DE CIMA
    ganha `#btnDownloadCompletoRS`, que antes nao existia nela. E o mesmo botao
    do Tribunal Regional Federal da 2a Regiao, e daqui em diante os dois
    tribunais sao o mesmo portal."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._integra_pelo_acesso)
    depois = fonte.split("_responder_segundo_fator(")[1]
    assert "achar_botao_da_integra(pagina)" in depois
    assert "_fluxo_do_botao_de_copia(" in depois

    # A ORDEM EXIGIDA AQUI ERA O DEFEITO, e foi invertida em 30/10/2026.
    #
    # Ate entao este teste exigia que `_fluxo_do_botao_de_copia` viesse ANTES
    # de procurar as partes, tratando a busca pelo arquivo pronto como
    # "caminho de excecao". Em campo foi o contrario: com oito processos do
    # eproc parados, a tela ja mostrava os links "BAIXAR ARQUIVO" e o codigo
    # clicava no botao assim mesmo, esperava oito segundos e desistia.
    #
    # O que este teste existe para guardar continua de pe: depois do segundo
    # fator, o botao tem de ser procurado DE NOVO na pagina de cima, porque e
    # so ali que ele passa a existir. O que saiu foi a ordem, que nao era
    # regra: era a conclusao de quem ainda nao tinha visto um arquivo pronto
    # na tela.
    assert depois.index("_partes_ja_prontas(") < depois.index(
        "achar_botao_da_integra("), (
        "o arquivo pronto se recolhe antes de clicar em qualquer coisa")


# ==========================================================================
# Botao sem identificador: alvo pelo TEXTO EXATO
#
# Dois portais exigiram isso. A tela "Acesso à Íntegra do Processo" do eproc do
# Rio, com "Confirmar" e "Cancelar" sem id nenhum, e a Central do Processo
# Eletronico do Superior Tribunal de Justica, cujo mapa de 05/10/2026 trouxe:
#
#     CAMPOS NA TELA (2 de 2):
#       #cpf                 tipo=input
#       [name=password]      tipo=password SENHA
#     BOTOES NA TELA (3 de 3):
#       (sem id)  'Cadastrar com certificado digital'
#       (sem id)  'Entrar'
#       (sem id)  'Entrar com gov.br'
# ==========================================================================

class _TelaDeTextos:
    viewport_size = {"width": 1280, "height": 720}

    def __init__(self, textos):
        self.alvos = [_AlvoComTexto(x) for x in textos]

    def query_selector_all(self, seletor):
        from justica_mcp.portal import ALVOS_CLICAVEIS

        return list(self.alvos) if seletor == ALVOS_CLICAVEIS else []


def test_alvo_por_texto_exato():
    from justica_mcp.portal import elemento_visivel

    tela = _TelaDeTextos(["Cadastrar com certificado digital", "Entrar",
                          "Entrar com gov.br"])
    assert elemento_visivel(tela, "texto=Entrar") is tela.alvos[1]


def test_entrar_com_govbr_nunca_e_confundido_com_entrar():
    """Casar por inicio de palavra escolheria qualquer um dos dois, e entrar
    pelo gov.br e outro caminho de autenticacao, que ninguem pediu."""
    from justica_mcp.portal import elemento_visivel

    tela = _TelaDeTextos(["Entrar com gov.br"])
    assert elemento_visivel(tela, "texto=Entrar") is None


def test_o_texto_exato_ignora_acento_e_caixa():
    from justica_mcp.portal import elemento_visivel

    tela = _TelaDeTextos(["CONFIRMAR"])
    assert elemento_visivel(tela, "texto=confirmar") is tela.alvos[0]


def test_seletor_comum_continua_funcionando():
    from justica_mcp.portal import elemento_visivel

    tela = _TelaDeSessao(com_busca=True)
    assert elemento_visivel(tela, "#txtNumProcessoPesquisaRapida") is not None


def test_os_seletores_do_stj_vieram_do_mapa_de_05_10():
    """Mapa de cpe.web.stj.jus.br em 05/10/2026: `input#cpf`,
    `input[name=password]` e botao 'Entrar' sem identificador."""
    from justica_mcp.portal import seletores_do_sistema

    stj = seletores_do_sistema("cpe")
    assert stj["campo_usuario"] == "#cpf"
    assert stj["campo_senha"] == "input[name=password]"
    assert stj["botao_entrar"] == "texto=Entrar"


def test_o_stj_nao_finge_saber_o_segundo_fator():
    """A tela de entrada nao o mostra. Seletor vazio quer dizer 'esta tela nao
    tem este campo neste portal', e nao 'procure por nada'."""
    from justica_mcp.portal import seletores_do_sistema

    stj = seletores_do_sistema("cpe")
    assert stj["campo_codigo"] == ""
    assert stj["botao_validar"] == ""


def test_a_tela_do_stj_e_reconhecida_entre_as_familias():
    from justica_mcp.portal import familia_da_tela

    familia = familia_da_tela(_TelaDeLogin({"#cpf"}))
    assert familia["nome"] == "stj-cpe"


# ==========================================================================
# O aviso que o portal abre por cima da tela
#
# Central do Processo Eletronico do Superior Tribunal de Justica, 05/10/2026.
# Depois de a credencial ser enviada, a tela continuou a mesma, so que com DOIS
# botoes "✕" novos e nenhuma mensagem no relato. Havia um aviso aberto, e
# ninguem o leu: o relato mostra estrutura, e o unico dado util ali era texto.
# ==========================================================================

class _AlvoDeAviso:
    def __init__(self, texto, pai=""):
        self.texto, self.pai = texto, pai

    def is_visible(self):
        return True

    def inner_text(self):
        return self.texto

    def get_attribute(self, nome):
        return None

    def evaluate(self, _):
        return self.pai


class _TelaComAviso:
    def __init__(self, por_marca=None, fechaveis=()):
        self.por_marca = por_marca or {}
        self.fechaveis = list(fechaveis)

    def query_selector_all(self, seletor):
        from justica_mcp.portal import ALVOS_CLICAVEIS

        if seletor == ALVOS_CLICAVEIS:
            return list(self.fechaveis)
        return list(self.por_marca.get(seletor, ()))


def test_aviso_em_classe_conhecida_e_lido():
    from justica_mcp.portal import avisos_na_tela

    tela = _TelaComAviso({".toast": [_AlvoDeAviso("  CPF  ou senha\n invalidos ")]})
    assert avisos_na_tela(tela) == ["CPF ou senha invalidos"]


def test_o_botao_de_fechar_entrega_o_aviso_sem_classe_conhecida():
    """Quando a aplicacao nao usa nenhuma classe que conhecemos, o "x" e a
    pista: ele apareceu porque algo foi aberto para ser lido e fechado."""
    from justica_mcp.portal import avisos_na_tela

    tela = _TelaComAviso(fechaveis=[_AlvoDeAviso("✕", pai="Senha expirada ✕")])
    assert avisos_na_tela(tela) == ["Senha expirada ✕"]


def test_botao_comum_nao_e_confundido_com_fechar():
    from justica_mcp.portal import avisos_na_tela

    tela = _TelaComAviso(fechaveis=[_AlvoDeAviso("Entrar", pai="formulario inteiro")])
    assert avisos_na_tela(tela) == []


def test_aviso_repetido_aparece_uma_vez_so():
    """A mesma caixa costuma casar com mais de uma marca."""
    from justica_mcp.portal import avisos_na_tela

    igual = "Credencial invalida"
    tela = _TelaComAviso({".toast": [_AlvoDeAviso(igual)],
                          ".alert": [_AlvoDeAviso(igual)]})
    assert avisos_na_tela(tela) == [igual]


def test_o_aviso_e_encurtado():
    from justica_mcp.portal import avisos_na_tela

    tela = _TelaComAviso({".alert": [_AlvoDeAviso("a" * 5000)]})
    assert len(avisos_na_tela(tela, teto=50)[0]) == 50


def test_a_parada_do_login_le_o_aviso_antes_de_aconselhar():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("A tela do segundo fator nao apareceu")[1]
    assert "avisos_na_tela(pagina)" in trecho.split("pagina_de_erro_do_navegador")[0]


# ==========================================================================
# Campo que nao aceita o preenchimento direto
#
# Central do Processo Eletronico do Superior Tribunal de Justica, 05/10/2026. O
# `fill` nao levantou erro, o botao foi clicado, a tentativa foi gasta, e o
# portal respondeu "O campo CPF deve ser preenchido". O campo chegou VAZIO do
# outro lado: e aplicacao de pagina unica, e campo controlado por framework as
# vezes so reconhece o que veio de teclado de verdade.
# ==========================================================================

class _CampoDeFormulario:
    def __init__(self, aceita_fill=True, aceita_type=True):
        self.aceita_fill, self.aceita_type = aceita_fill, aceita_type
        self.valor = ""
        self.digitado = False

    def click(self):
        pass

    def fill(self, valor):
        if valor == "" or self.aceita_fill:
            self.valor = valor

    def type(self, valor, delay=None):
        if not self.aceita_type:
            raise RuntimeError("campo nao aceita digitacao")
        self.digitado = True
        self.valor = valor

    def evaluate(self, _):
        return self.valor


def test_campo_comum_aceita_o_preenchimento_direto():
    from justica_mcp.portal import preencher_conferindo

    campo = _CampoDeFormulario()
    assert preencher_conferindo(campo, "12345678901", "cpf") is True
    assert campo.valor == "12345678901"
    assert campo.digitado is False, "digitar tecla a tecla so quando preciso"


def test_campo_de_pagina_unica_cai_para_a_digitacao(capsys):
    from justica_mcp.portal import preencher_conferindo

    campo = _CampoDeFormulario(aceita_fill=False)
    assert preencher_conferindo(campo, "12345678901", "cpf") is True
    assert campo.digitado is True
    assert "tecla a tecla" in capsys.readouterr().out


def test_campo_que_nao_aceita_nada_devolve_falso():
    """E essa diferenca que decide se repetir o comando e util ou se so queima
    mais uma tentativa da conta."""
    from justica_mcp.portal import preencher_conferindo

    campo = _CampoDeFormulario(aceita_fill=False, aceita_type=False)
    assert preencher_conferindo(campo, "12345678901", "cpf") is False


# ==========================================================================
# Mascara muda a APARENCIA, nao o conteudo
#
# Mesma tela do Superior Tribunal de Justica, no dia seguinte. Digita-se
# 13169898795 e o campo passa a mostrar 131.698.987-95. A conferencia letra a
# letra via dois textos diferentes e concluia que nada tinha sido escrito,
# quando o campo estava certo. O comando abortava sozinho, com o campo cheio.
# ==========================================================================

class _CampoComMascara(_CampoDeFormulario):
    """Guarda o que recebeu ja pontuado, como faz a mascara de CPF."""

    def _mascarar(self, valor):
        d = valor
        if len(d) == 11 and d.isdigit():
            return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
        return d

    def fill(self, valor):
        if valor == "" or self.aceita_fill:
            self.valor = self._mascarar(valor)

    def type(self, valor, delay=None):
        super().type(valor, delay=delay)
        self.valor = self._mascarar(valor)


def test_campo_com_mascara_conta_como_preenchido():
    from justica_mcp.portal import preencher_conferindo

    campo = _CampoComMascara()
    assert preencher_conferindo(campo, "13169898795", "cpf") is True
    assert campo.valor == "131.698.987-95"
    assert campo.digitado is False, "a mascara nao e motivo para digitar de novo"


def test_mascara_tambem_vale_quando_so_a_digitacao_pega():
    from justica_mcp.portal import preencher_conferindo

    campo = _CampoComMascara(aceita_fill=False)
    assert preencher_conferindo(campo, "13169898795", "cpf") is True
    assert campo.digitado is True


def test_senha_continua_conferida_letra_a_letra():
    """Afrouxar a conferencia na senha seria aceitar senha errada como certa."""
    from justica_mcp.portal import mesmo_conteudo

    assert mesmo_conteudo("ab.cd", "abcd") is False
    assert mesmo_conteudo("abcd", "abcd") is True


def test_campo_vazio_nao_passa_por_mascara():
    from justica_mcp.portal import mesmo_conteudo

    assert mesmo_conteudo("", "13169898795") is False


def test_valor_curto_de_digitos_continua_exato():
    """Codigo de quatro digitos e curto demais: 1234 e 12.34 sao a mesma coisa
    por digito, mas nenhum portal do escopo mascara campo tao pequeno, e aceitar
    a diferenca so esconderia erro."""
    from justica_mcp.portal import mesmo_conteudo

    assert mesmo_conteudo("12.34", "1234") is False


def test_valor_errado_nao_passa_por_ser_do_mesmo_tamanho():
    from justica_mcp.portal import mesmo_conteudo

    assert mesmo_conteudo("131.698.987-96", "13169898795") is False


def test_campo_vazio_aborta_antes_de_gastar_a_tentativa():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    etapa = fonte.split("etapa 1: credencial")[1].split("etapa 2")[0]
    assert "preencher_conferindo(elemento, valor, rotulo)" in etapa
    assert "nenhuma tentativa foi gasta" in etapa
    # O aborto vem ANTES do clique em Entrar.
    assert etapa.index("[ABORTADO]") < etapa.index("Etapa 1: credencial enviada")


def test_caixa_que_so_tem_o_x_nao_vira_aviso():
    from justica_mcp.portal import avisos_na_tela

    tela = _TelaComAviso(fechaveis=[_AlvoDeAviso("✕", pai="✕")])
    assert avisos_na_tela(tela) == []


# ==========================================================================
# De onde vem o codigo do segundo fator
#
# A tela do PJe do Rio, lida em 22/09/2026, diz "Entre no seu aplicativo de
# autenticacao". A do e-SAJ de Sao Paulo, lida em 21/09/2026, traz "Receber
# novo codigo". Sao pedidos de coisas diferentes com a mesma aparencia, e ter
# semente guardada decidia sozinho qual usar.
# ==========================================================================

def test_tela_do_pje_e_de_aplicativo_autenticador():
    from justica_mcp.portal import classificar_origem_do_codigo

    lido = "Entre no seu aplicativo de autenticação e informe o código. Validar"
    assert classificar_origem_do_codigo(lido) == "aplicativo"


def test_tela_que_enviou_o_codigo_e_reconhecida():
    from justica_mcp.portal import classificar_origem_do_codigo

    lido = "Informe o código. Não recebeu? Receber novo código"
    assert classificar_origem_do_codigo(lido) == "enviado"


def test_aplicativo_ganha_quando_as_duas_marcas_aparecem():
    """"Enviar" cabe no botao de qualquer uma das duas telas; "aplicativo de
    autenticacao" nao aparece por acaso numa tela que manda codigo por e-mail."""
    from justica_mcp.portal import classificar_origem_do_codigo

    lido = "Entre no seu aplicativo de autenticação. Enviamos para você. Enviar"
    assert classificar_origem_do_codigo(lido) == "aplicativo"


def test_tela_calada_nao_vira_palpite():
    """None NAO e "enviado": na duvida o comando segue como seguia, porque
    chutar a origem errada e o defeito que esta leitura existe para evitar."""
    from justica_mcp.portal import classificar_origem_do_codigo

    assert classificar_origem_do_codigo("Código Validar") is None
    assert classificar_origem_do_codigo("") is None


def test_acento_nao_decide_a_origem():
    from justica_mcp.portal import classificar_origem_do_codigo

    assert classificar_origem_do_codigo("APLICATIVO DE AUTENTICACAO") == "aplicativo"


class _CampoNumFormulario:
    def __init__(self, texto):
        self.texto = texto

    def evaluate(self, _):
        return self.texto


class _TelaDoSegundoFator:
    def __init__(self, corpo=""):
        self.corpo = corpo

    def inner_text(self, _):
        return self.corpo


def test_le_o_formulario_em_volta_do_campo():
    from justica_mcp.portal import origem_do_codigo

    tela = _TelaDoSegundoFator("nada aqui")
    campo = _CampoNumFormulario("Entre no seu aplicativo de autenticação")
    assert origem_do_codigo(tela, campo) == "aplicativo"


def test_sem_formulario_cai_para_o_corpo_da_tela():
    from justica_mcp.portal import origem_do_codigo

    tela = _TelaDoSegundoFator("Enviamos um código para o seu e-mail cadastrado")
    assert origem_do_codigo(tela, _CampoNumFormulario("")) == "enviado"


def test_semente_nao_e_usada_quando_a_tela_diz_que_enviou():
    """Numa conta que bloqueia por tentativa, gerar da semente um numero que a
    tela nunca aceitaria custa uma das tentativas sem ninguem saber por que."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("etapa 2: segundo fator")[1]
    assert 'origem = origem_do_codigo(pagina, campo)' in trecho
    assert 'cofre.tem_semente(identidade) and origem != "enviado"' in trecho
    # E o operador precisa saber que a semente ficou de fora, e por que.
    assert "NAO foi usada" in trecho


# ==========================================================================
# Portal que pede codigo sem ter o campo registrado
#
# Central do Processo Eletronico do Superior Tribunal de Justica, 05/10/2026.
# A credencial foi aceita e a tela passou a pedir o segundo fator, mas na
# tabela deste projeto o campo de codigo daquele portal ainda esta vazio. Como
# vazio e ausente eram tratados igual, o comando anunciaria que a tela do
# segundo fator nao apareceu e mandaria conferir a senha, que ja tinha sido
# aceita.
# ==========================================================================

def _campo_qualquer(**troca):
    from justica_mcp.portal import Campo

    base = dict(marcador="input", tipo="text", nome=None, identificador=None,
                rotulo=None, texto_visivel=None, e_senha=False, extras={})
    base.update(troca)
    return Campo(**base)


class _TelaComCampos:
    def __init__(self, campos):
        self.campos = campos


def test_acha_o_campo_de_codigo_que_a_tela_mostra(monkeypatch):
    from justica_mcp import portal

    campo = _campo_qualquer(identificador="codigoAcesso", rotulo="Código")
    monkeypatch.setattr(portal, "_coletar", lambda _: ([campo], []))
    assert portal.seletor_de_codigo_a_vista(object()) == "#codigoAcesso"


def test_campo_sem_identificador_vira_seletor_por_nome(monkeypatch):
    from justica_mcp import portal

    campo = _campo_qualquer(nome="otpCode", extras={"maxlength": "6"})
    monkeypatch.setattr(portal, "_coletar", lambda _: ([campo], []))
    assert portal.seletor_de_codigo_a_vista(object()) == "input[name=otpCode]"


def test_campo_de_senha_nunca_e_oferecido_como_campo_de_codigo(monkeypatch):
    from justica_mcp import portal

    campo = _campo_qualquer(identificador="password", e_senha=True,
                            extras={"maxlength": "8"})
    monkeypatch.setattr(portal, "_coletar", lambda _: ([campo], []))
    assert portal.seletor_de_codigo_a_vista(object()) is None


def test_tela_sem_campo_de_codigo_devolve_nada(monkeypatch):
    from justica_mcp import portal

    campo = _campo_qualquer(identificador="pesquisa", rotulo="Buscar")
    monkeypatch.setattr(portal, "_coletar", lambda _: ([campo], []))
    assert portal.seletor_de_codigo_a_vista(object()) is None


def test_campo_descoberto_e_relatado_e_nao_preenchido():
    """Preencher campo que o programa mesmo descobriu, sem o aval do operador,
    esvaziaria a guarda que impede agir em tela desconhecida."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("campo is None and not campo_codigo")[1].split(
        "if campo is None:")[0]
    assert "--campo-codigo" in trecho
    assert "nao e caso de conferir a senha" in trecho
    # Relata e PARA. Nenhum preenchimento nem clique no caminho.
    assert "return 1" in trecho
    assert "pode_executar" not in trecho


# ==========================================================================
# Codigo de uso unico nao se manda duas vezes
#
# O portal marca como consumido o codigo que recebeu. O mesmo numero mandado
# de novo volta recusado com a MESMA mensagem de codigo errado, e quem repete
# o comando dentro dos mesmos 30 segundos manda exatamente o mesmo numero. O
# operador le "codigo invalido" sobre uma semente que esta certa, e vai
# procurar defeito no cofre.
# ==========================================================================

def test_janela_ja_gasta_espera_a_proxima_antes_de_gerar():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("etapa 2: segundo fator")[1]
    assert 'chave_janela = f"segundo_fator:{identidade.chave}"' in trecho
    assert "gasta == cofre.janela_do_codigo()" in trecho
    # Espera ANTES de gerar: gerar e so depois esperar devolveria o mesmo numero.
    assert trecho.index("time.sleep(espera)") < trecho.index("_codigo_segundo_fator")


def test_o_que_fica_guardado_e_a_janela_e_nunca_o_codigo():
    """Guardar o codigo seria guardar credencial de uso unico num banco que
    nao e cofre."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("etapa 2: segundo fator")[1]
    assert "gravar_cache(chave_janela, cofre.janela_do_codigo()" in trecho
    assert "gravar_cache(chave_janela, codigo" not in trecho


# ==========================================================================
# Portal fora do ar nao e seletor mudado
#
# PJe do Rio, 06/10/2026: a tela veio com zero campo e titulo "503 Service
# Temporarily Unavailable". O comando anunciou que o campo de usuario nao foi
# encontrado. As duas frases sao verdadeiras e levam a lugares opostos: uma
# manda procurar seletor que mudou, a outra manda esperar o portal voltar.
# ==========================================================================

class _TelaComTitulo:
    def __init__(self, titulo):
        self.titulo = titulo

    def title(self):
        return self.titulo


def test_o_503_do_pje_do_rio_e_reconhecido():
    from justica_mcp.portal import erro_do_servidor

    tela = _TelaComTitulo("503 Service Temporarily Unavailable")
    assert erro_do_servidor(tela) == "503 Service Temporarily Unavailable"


def test_outros_erros_de_servidor_tambem():
    from justica_mcp.portal import erro_do_servidor

    for titulo in ("502 Bad Gateway", "504 Gateway Time-out",
                   "500 Internal Server Error", "Portal em manutenção"):
        assert erro_do_servidor(_TelaComTitulo(titulo)) == titulo


def test_tela_de_login_de_verdade_nao_vira_pagina_de_erro():
    from justica_mcp.portal import erro_do_servidor

    assert erro_do_servidor(_TelaComTitulo("PJe - Processo Judicial Eletrônico")) is None
    assert erro_do_servidor(_TelaComTitulo("")) is None


def test_numero_no_meio_do_titulo_nao_transforma_a_tela_em_erro():
    """Exigir o numero no COMECO e de proposito: um 503 solto no meio de um
    titulo qualquer nao e pagina de erro."""
    from justica_mcp.portal import erro_do_servidor

    assert erro_do_servidor(_TelaComTitulo("Processo 503 do acervo")) is None


def test_tela_que_nao_devolve_titulo_nao_quebra():
    from justica_mcp.portal import erro_do_servidor

    class _Mudo:
        def title(self):
            raise RuntimeError("janela fechada")

    assert erro_do_servidor(_Mudo()) is None


def test_portal_fora_do_ar_e_dito_antes_de_culpar_o_seletor():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("fora_do_ar = erro_do_servidor(pagina)")[1].split(
        "_relatar_tela")[0]
    assert "portal esta fora do ar" in trecho
    assert "nenhuma" in trecho and "tentativa foi gasta" in trecho
    assert "Nao ha o que conferir no cofre" in trecho


# ==========================================================================
# Portal que nunca foi lido
#
# `seletores_do_sistema` cai nos seletores do eproc quando o sistema nao esta
# na tabela. O desfecho e seguro, e mente no relato: procurar `#txtUsuario`
# num portal que nunca foi lido termina em "campo de usuario nao encontrado",
# que manda o operador procurar seletor que mudou quando nunca houve seletor.
# ==========================================================================

def test_sistemas_ja_lidos_sao_reconhecidos():
    from justica_mcp.portal import sistema_tem_seletores

    for sistema in ("eproc", "esaj", "pje", "cpe"):
        assert sistema_tem_seletores(sistema), sistema


def test_sistema_nunca_lido_nao_passa_por_registrado():
    """Foi o caso do DCP do Tribunal de Justica do Rio ate 06/10/2026:
    credencial declarada, nenhuma tela lida, e os seletores do eproc herdados
    em silencio. A tela dele ja foi lida, entao o guarda e exercitado aqui com
    um sistema que de fato nao existe."""
    from justica_mcp.portal import sistema_tem_seletores

    assert sistema_tem_seletores("projudi") is False
    assert sistema_tem_seletores("") is False


def test_maiuscula_e_espaco_nao_mudam_o_veredicto():
    from justica_mcp.portal import sistema_tem_seletores

    assert sistema_tem_seletores("  EPROC ") is True


def test_autenticar_para_antes_de_abrir_o_navegador():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("sistema_tem_seletores(identidade.sistema)")[1]
    cabeca = trecho.split("executavel = os.environ")[0]
    assert "nenhuma tentativa foi gasta" in cabeca
    assert "justica-portal mapear" in cabeca
    assert "return 1" in cabeca
    # A recusa vem ANTES de abrir o navegador: nada de rede acontece.
    # Compara com a CHAMADA, e nao com o nome: o import dela abre a funcao.
    assert fonte.index("sistema_tem_seletores") < fonte.index("with sync_playwright()")


# ==========================================================================
# reCAPTCHA e aviso, nao veredicto
#
# Tela de entrada do DCP do Tribunal de Justica do Rio de Janeiro, lida em
# 06/10/2026: `div#recaptcha` na pagina e o relato anunciando "desafio de
# verificacao humana detectado: nao". As duas coisas eram verdadeiras ao mesmo
# tempo, e juntas enganavam.
# ==========================================================================

class _TelaComSeletores:
    def __init__(self, presentes):
        self.presentes = set(presentes)

    def query_selector(self, seletor):
        return object() if seletor in self.presentes else None


def test_o_recaptcha_do_dcp_e_apontado():
    from justica_mcp.portal import recaptcha_na_pagina

    assert recaptcha_na_pagina(_TelaComSeletores({"#recaptcha"})) == "#recaptcha"


def test_tela_sem_recaptcha_nao_inventa_um():
    from justica_mcp.portal import recaptcha_na_pagina

    assert recaptcha_na_pagina(_TelaComSeletores(set())) is None


def test_recaptcha_nao_faz_o_comando_esperar_o_operador():
    """Esperar aqui travaria TODA execucao daquele portal numa caixa que talvez
    nunca apareca: o reCAPTCHA mora na pagina o tempo todo, ao contrario da
    marca do Cloudflare, que so aparece quando o desafio esta sendo cobrado."""
    from justica_mcp.portal import _ha_desafio_humano

    assert _ha_desafio_humano(_TelaComSeletores({"#recaptcha"})) is False


def test_o_desafio_do_cloudflare_continua_sendo_veredicto():
    from justica_mcp.portal import _ha_desafio_humano

    assert _ha_desafio_humano(_TelaComSeletores({".cf-turnstile"})) is True


# ---------------- a tela de entrada do DCP ----------------

def test_o_dcp_tem_os_seletores_lidos_em_campo():
    from justica_mcp.portal import seletores_do_sistema

    s = seletores_do_sistema("dcp")
    assert s["campo_usuario"] == "#usuario"
    assert s["campo_senha"] == "#senha"
    # O botao "Entrar" do IdServerJus nao tem identificador.
    assert s["botao_entrar"] == "texto=Entrar"
    # Sem segundo fator, e DITO com todas as letras. Vazio aqui significaria
    # "ainda nao foi lido", que e o caso da Central do Processo Eletronico do
    # Superior Tribunal de Justica, e e o contrario do que vale no DCP.
    from justica_mcp.portal import SEM_SEGUNDO_FATOR

    assert s["campo_codigo"] == SEM_SEGUNDO_FATOR
    assert s["botao_validar"] == ""


def test_o_dcp_nao_herda_mais_os_seletores_do_eproc():
    from justica_mcp.portal import SELETORES_POR_SISTEMA, seletores_do_sistema

    assert seletores_do_sistema("dcp") != SELETORES_POR_SISTEMA["eproc"]


def test_entrar_do_idserverjus_nao_casa_com_os_outros_botoes_da_tela():
    """A comparacao por texto e EXATA, e aqui isso basta: nenhum dos outros
    botoes da tela comeca por "Entrar"."""
    from justica_mcp.portal import PREFIXO_DE_TEXTO, seletores_do_sistema

    alvo = seletores_do_sistema("dcp")["botao_entrar"]
    assert alvo.startswith(PREFIXO_DE_TEXTO)
    procurado = alvo[len(PREFIXO_DE_TEXTO):]
    for outro in ("Esqueci Minha Senha", "Libras", "Voz", "+ Acessibilidade"):
        assert outro != procurado


def test_o_mapa_e_gravado_com_marca_de_ordem_de_byte():
    """Sem ela o Get-Content do PowerShell le o arquivo pela pagina de codigo
    do sistema, e o mapa chega ao operador com os acentos trocados."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.mapear)
    assert 'encoding="utf-8-sig"' in fonte


# ==========================================================================
# `texto=` e invencao deste projeto, e o navegador nao a conhece
#
# Primeiro ensaio do DCP do Tribunal de Justica do Rio de Janeiro, 06/10/2026.
# O botao "Entrar" do IdServerJus nao tem identificador, entao o seletor dele
# e `texto=Entrar`. So `elemento_visivel` sabia ler o prefixo, e varios pontos
# chamavam o navegador sem passar por ela: o Playwright respondeu
# 'Unknown engine "texto"' e o comando terminou em traceback.
# ==========================================================================

class _NavegadorExigente:
    """Recusa seletor que nao seja CSS, como o Playwright de verdade recusa."""

    def __init__(self, textos=()):
        self.textos = list(textos)

    def query_selector(self, seletor):
        if seletor.startswith("texto="):
            raise RuntimeError('Unknown engine "texto" while parsing selector')
        return None

    def query_selector_all(self, _):
        return list(self.textos)

    # Atributo, nao metodo: e assim que o Playwright o expoe, e e assim que
    # `janela_de` o le.
    viewport_size = {"width": 1280, "height": 800}


class _BotaoEscrito:
    def __init__(self, rotulo):
        self.rotulo = rotulo

    def inner_text(self):
        return self.rotulo

    def get_attribute(self, _):
        return None

    def is_visible(self):
        return True

    def bounding_box(self):
        return {"x": 10, "y": 10, "width": 90, "height": 30}


def test_achar_opcional_le_o_prefixo_de_texto():
    from justica_mcp.portal import achar_opcional

    tela = _NavegadorExigente([_BotaoEscrito("Entrar")])
    assert achar_opcional(tela, "texto=Entrar") is not None


def test_achar_opcional_nao_entrega_botao_de_outro_texto():
    from justica_mcp.portal import achar_opcional

    tela = _NavegadorExigente([_BotaoEscrito("Esqueci Minha Senha")])
    assert achar_opcional(tela, "texto=Entrar") is None


def test_seletor_css_continua_indo_ao_navegador():
    from justica_mcp.portal import achar_opcional

    assert achar_opcional(_NavegadorExigente(), "#usuario") is None


def test_seletor_vazio_nao_chega_ao_navegador():
    from justica_mcp.portal import achar_opcional

    assert achar_opcional(_NavegadorExigente(), "") is None


def test_nenhum_seletor_da_tabela_vai_cru_para_o_navegador():
    """Guarda de regressao. Estes nomes guardam seletor vindo da tabela de
    portais, e qualquer um deles pode trazer o prefixo `texto=`. Entregar um
    desses ao `query_selector` derruba o comando com traceback de Playwright,
    que parece defeito grave do navegador e e so a porta errada."""
    import re
    from pathlib import Path

    fonte = Path("src/justica_mcp/portal.py").read_text(encoding="utf-8")
    # Fora a porta, que e quem pode e deve chamar o navegador.
    fonte = fonte.split("def achar_opcional(")[0] + \
        fonte.split("def achar_opcional(")[1].split("\ndef ", 1)[1]
    nomes = ("botao_entrar", "botao_validar", "campo_usuario", "campo_senha",
             "campo_senha_oculto", "campo_codigo")
    padrao = re.compile(r"\bquery_selector\(\s*(" + "|".join(nomes) + r")\s*\)")
    assert padrao.search(fonte) is None, padrao.search(fonte).group(0)


# ==========================================================================
# Portal sem segundo fator
#
# O DCP do Tribunal de Justica do Rio de Janeiro nao tem segundo fator: o
# cofre confirma e a tela confirma. Ate aqui, chegar ao fim do login nele
# cairia em "[PARADO] A tela do segundo fator nao apareceu", acompanhado de
# "NAO repita, pode ser recusa de credencial". O operador desconfiaria da
# credencial no instante seguinte ao de ela ter funcionado.
# ==========================================================================

def _etapa_sem_codigo():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    return fonte.split("campo is None and not campo_codigo")[1].split(
        "elif campo is None:")[0]


def test_portal_sem_campo_de_codigo_nao_e_tratado_como_falta_de_tela():
    trecho = _etapa_sem_codigo()
    assert "este portal nao tem segundo fator" in trecho
    assert "A tela do segundo fator nao apareceu" not in trecho


def test_formulario_de_login_de_volta_continua_sendo_recusa():
    """Sem segundo fator, voltar ao formulario so pode ser a credencial: nao ha
    codigo que possa estar faltando. Mas so depois de ESPERAR a tela sair."""
    trecho = _etapa_sem_codigo()
    assert "esperar_sair_do_login(pagina)" in trecho
    assert "a credencial e que nao passou" in trecho
    assert "queima tentativa da conta" in trecho


def test_as_duas_paginas_de_erro_vem_antes_de_culpar_a_credencial():
    """Nem portal fora do ar nem portal que nao respondeu sao recusa, e nos
    dois casos repetir e justamente o certo."""
    trecho = _etapa_sem_codigo()
    assert trecho.index("pagina_de_erro_do_navegador") < trecho.index(
        "esperar_sair_do_login")
    assert trecho.index("erro_do_servidor(pagina)") < trecho.index(
        "esperar_sair_do_login")
    assert "Nao e recusa de credencial" in trecho


def test_o_caminho_antigo_continua_para_quem_tem_campo_de_codigo():
    """A mudanca nao pode afrouxar o portal que TEM segundo fator: ali a
    ausencia da tela continua sendo motivo para parar e nao repetir."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    antigo = fonte.split("elif campo is None:")[1].split("else:")[0]
    assert "A tela do segundo fator nao apareceu" in antigo
    assert "NAO repita o comando antes de conferir" in antigo


# ==========================================================================
# Rota de aplicacao de pagina unica e caminho, nao ancora
#
# IdServerJus do Tribunal de Justica do Rio de Janeiro, 06/10/2026. O login
# terminou em `#/selecao-sistemas`, a tela que diz para onde ir, e o relato
# saiu sem um caminho sequer: `caminhos_de_navegacao` descartava tudo que
# comecava por `#`. Descobrir isso custaria outra tentativa de login.
# ==========================================================================

class _SoHref:
    """Ligacao que tem endereco e mais nada: e o endereco que vira caminho."""

    def __init__(self, href):
        self.href = href

    def get_attribute(self, _):
        return self.href


def test_rota_de_pagina_unica_vira_caminho():
    from justica_mcp.portal import caminhos_de_navegacao

    achados = caminhos_de_navegacao([_SoHref("#/selecao-sistemas")])
    assert achados == ["#/selecao-sistemas"]


def test_ancora_na_propria_pagina_continua_fora():
    from justica_mcp.portal import caminhos_de_navegacao

    assert caminhos_de_navegacao(
        [_SoHref("#"), _SoHref("#conteudo"), _SoHref("#top")]) == []


def test_parametro_da_rota_nao_entra_no_relato():
    """A regra de nao imprimir parametro vale aqui igual: e nele que viajam
    identificador de cliente e numero de processo."""
    from justica_mcp.portal import caminhos_de_navegacao

    achados = caminhos_de_navegacao([_SoHref("#/processo?id=12345&parte=Fulano")])
    assert achados == ["#/processo"]


def test_rota_repetida_aparece_uma_vez_so():
    from justica_mcp.portal import caminhos_de_navegacao

    achados = caminhos_de_navegacao(
        [_SoHref("#/consulta"), _SoHref("#/consulta?x=1")])
    assert achados == ["#/consulta"]


def test_endereco_comum_continua_funcionando():
    from justica_mcp.portal import caminhos_de_navegacao

    achados = caminhos_de_navegacao(
        [_SoHref("https://www3.tjrj.jus.br/portal/index.html?a=1"),
         _SoHref("javascript:void(0)"), _SoHref("mailto:x@y.z")])
    assert achados == ["https://www3.tjrj.jus.br/portal/index.html"]


def test_relato_de_chegada_mostra_caminhos_e_estrutura():
    """Campo e botao nao descrevem tela de escolha: ali o que leva adiante sao
    ligacoes e blocos com identificador."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("ESTRUTURA DA TELA ONDE PAROU")[1]
    assert "caminhos_de_navegacao(" in trecho
    assert "_relatar_estrutura_de_dados(pagina)" in trecho
    # Caminho sem texto e sem parametro: a promessa do relato nao muda.
    assert "sem texto" in trecho


# ==========================================================================
# Lista de escolha sem as opcoes e indocumentavel
#
# Tela de selecao de sistemas do Tribunal de Justica do Rio de Janeiro,
# 06/10/2026: o relato mostrou `select#sistema` e nao disse o que escolher.
# Imprimir tudo tambem nao serve: a mesma etiqueta serve para escolher o
# sistema e para escolher entre processos de clientes, e o relato e colado em
# conversa. O corte e pela FORMA do valor.
# ==========================================================================

def test_sigla_de_sistema_e_codigo():
    from justica_mcp.portal import parece_codigo

    for valor in ("DCP", "EPROC", "PJE", "e-SAJ", "SISTEMA_1"):
        assert parece_codigo(valor), valor


def test_sigla_longa_nao_e_cortada_por_tamanho():
    """A primeira versao cortava em doze caracteres e escondeu justamente o que
    o operador procurava: `PORTALSERVICOS` tem quatorze. Tamanho era a medida
    errada."""
    from justica_mcp.portal import parece_codigo

    assert parece_codigo("PORTALSERVICOS") is True


def test_numero_de_processo_nao_e_codigo():
    """Nas duas formas. Com pontuacao cai pela pontuacao; sem pontuacao sao
    vinte digitos, e e a regra dos digitos que o pega."""
    from justica_mcp.portal import parece_codigo

    assert parece_codigo("0809090-88.2023.8.19.0001") is False
    assert parece_codigo("08090908820238190001") is False


def test_cadastro_de_pessoa_nao_e_codigo():
    """Onze digitos na pessoa fisica, quatorze na juridica. Nenhum passa, e e
    esta linha que protege o que o corte por tamanho nunca protegeu."""
    from justica_mcp.portal import parece_codigo

    assert parece_codigo("13169898795") is False
    assert parece_codigo("12345678000199") is False


def test_indice_curto_de_lista_continua_passando():
    """Valor so de digitos e curto e indice de lista, e nao diz nada sobre
    ninguem."""
    from justica_mcp.portal import parece_codigo

    assert parece_codigo("1") is True
    assert parece_codigo("2") is True


def test_nome_de_parte_nao_e_codigo():
    from justica_mcp.portal import parece_codigo

    assert parece_codigo("Fulano de Tal") is False
    assert parece_codigo("") is False


class _ListaDeEscolha:
    def __init__(self, valores):
        self.valores = valores

    def evaluate(self, _):
        return list(self.valores)


def test_os_codigos_entram_e_o_resto_e_so_contado():
    from justica_mcp.portal import opcoes_de_escolha

    resumo = opcoes_de_escolha(_ListaDeEscolha(
        ["DCP", "EPROC", "0809090-88.2023.8.19.0001", "Fulano de Tal"]))
    assert "DCP|EPROC" in resumo
    assert resumo.startswith("4:")
    assert "2 sem forma de codigo, nao impressa(s)" in resumo
    assert "0809090" not in resumo and "Fulano" not in resumo


def test_lista_so_de_dados_nao_imprime_nenhum_valor():
    from justica_mcp.portal import opcoes_de_escolha

    resumo = opcoes_de_escolha(_ListaDeEscolha(
        ["0809090-88.2023.8.19.0001", "0000001-11.2020.8.19.0002"]))
    assert "0809090" not in resumo
    assert "2 sem forma de codigo" in resumo


def test_lista_vazia_nao_vira_linha_no_relato():
    from justica_mcp.portal import opcoes_de_escolha

    assert opcoes_de_escolha(_ListaDeEscolha([])) is None


def test_lista_enorme_de_codigos_e_cortada_com_a_conta_a_vista():
    from justica_mcp.portal import TETO_DE_OPCOES, opcoes_de_escolha

    resumo = opcoes_de_escolha(_ListaDeEscolha(
        [f"COD{i}" for i in range(TETO_DE_OPCOES + 5)]))
    assert f"e mais 5" in resumo


def test_so_select_ganha_a_linha_de_opcoes(monkeypatch):
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._coletar)
    assert 'if marcador == "select":' in fonte
    assert 'extras["opcoes"] = resumo' in fonte


# ==========================================================================
# O operador mostra o caminho clicando
#
# Pergunta do advogado em 06/10/2026: "eu posso mostrar o caminho clicando?".
# Ate aqui, descobrir um caminho de portal custava uma rodada inteira por
# tela: eu pedia um relato, ele colava, eu escrevia o passo seguinte as cegas,
# e quando o passo errava o preco as vezes era uma tentativa de login.
# ==========================================================================

class _AbaDeAcompanhamento:
    def __init__(self, fechada=False):
        self.fechada = fechada

    def is_closed(self):
        return self.fechada


class _NavegadorComAbas:
    def __init__(self, abas):
        self.pages = abas


def test_a_tela_lida_e_a_ultima_aba_aberta():
    """O IdServerJus abre o sistema escolhido em JANELA NOVA. Ler a aba
    inicial descreveria a tela de selecao, que o operador ja deixou para tras."""
    from justica_mcp.portal import _aba_em_foco

    primeira, nova = _AbaDeAcompanhamento(), _AbaDeAcompanhamento()
    assert _aba_em_foco(_NavegadorComAbas([primeira, nova]), primeira) is nova


def test_aba_fechada_nao_conta():
    from justica_mcp.portal import _aba_em_foco

    viva, morta = _AbaDeAcompanhamento(), _AbaDeAcompanhamento(fechada=True)
    assert _aba_em_foco(_NavegadorComAbas([viva, morta]), morta) is viva


def test_sem_aba_viva_volta_para_a_inicial():
    """Relatar a tela errada e melhor que sumir com erro de atributo."""
    from justica_mcp.portal import _aba_em_foco

    inicial = _AbaDeAcompanhamento()
    assert _aba_em_foco(_NavegadorComAbas([]), inicial) is inicial
    assert _aba_em_foco(object(), inicial) is inicial


def test_o_programa_nao_age_no_acompanhamento():
    """A trava fica em modo ensaio para que isso nao dependa de memoria:
    qualquer acao do programa seria barrada por ela."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.acompanhar)
    assert "modo=Modo.ENSAIO" in fonte
    for proibido in (".click()", ".fill(", ".type(", "preencher_conferindo"):
        assert proibido not in fonte, proibido


def test_o_acompanhamento_exige_terminal():
    """Quem conduz e a pessoa: sem terminal nao ha a quem perguntar."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.acompanhar)
    assert "isatty()" in fonte
    assert fonte.index("isatty()") < fonte.index("sync_playwright()")


def test_o_acompanhamento_tem_teto_de_telas():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.acompanhar)
    assert "registradas < teto" in fonte


def test_o_acompanhamento_promete_o_que_o_relato_cumpre():
    """Nao pode prometer menos do que imprime. `_relatar_tela` traz campos e
    botoes; `_relatar_estrutura_de_dados` traz tabela e identificador, e os
    dois ja omitem texto de celula."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.acompanhar)
    assert "_relatar_tela(" in fonte and "_relatar_estrutura_de_dados(" in fonte
    assert "NAO traz texto de celula" in fonte
    assert "quem decide qual tela registrar e voce" in fonte


# ==========================================================================
# O conteudo que mora dentro de um quadro
#
# Portal de Servicos do Tribunal de Justica do Rio de Janeiro, 06/10/2026. O
# relato disse "CAMPOS NA TELA (0 de 10)" e listou campos de um formulario de
# fale-conosco. A consulta processual inteira estava dentro de um `iframe`, e
# o relato nao descia ate la: para quem le, a tela parecia vazia.
# ==========================================================================

class _QuadroEmbutido:
    def __init__(self, url):
        self.url = url


class _PaginaComQuadrosEmbutidos:
    def __init__(self, url, quadros):
        self.url = url
        # O primeiro da lista e o proprio documento, como no Playwright.
        self.frames = [_QuadroEmbutido(url)] + quadros


def test_quadro_do_mesmo_portal_entra():
    from justica_mcp.portal import quadros_do_mesmo_portal

    pagina = _PaginaComQuadrosEmbutidos(
        "https://www3.tjrj.jus.br/portalservicos/#/consproc/consultaportal",
        [_QuadroEmbutido("https://www3.tjrj.jus.br/consultaprocessual/#/consultaportal")])
    achados = quadros_do_mesmo_portal(pagina)
    assert [q.url for q in achados] == [
        "https://www3.tjrj.jus.br/consultaprocessual/#/consultaportal"]


def test_video_de_terceiro_fica_de_fora():
    """Ler dentro de um video embutido nao diz nada sobre o portal e manda o
    programa a um lugar que nao e do tribunal."""
    from justica_mcp.portal import quadros_do_mesmo_portal

    pagina = _PaginaComQuadrosEmbutidos(
        "https://www.tjrj.jus.br/",
        [_QuadroEmbutido("https://www.youtube.com/embed/MwGivujGg5g")])
    assert quadros_do_mesmo_portal(pagina) == []


def test_quadro_em_branco_nao_conta():
    from justica_mcp.portal import quadros_do_mesmo_portal

    pagina = _PaginaComQuadrosEmbutidos(
        "https://www3.tjrj.jus.br/x", [_QuadroEmbutido("about:blank"),
                                       _QuadroEmbutido("")])
    assert quadros_do_mesmo_portal(pagina) == []


def test_o_proprio_documento_nao_se_conta_como_quadro():
    from justica_mcp.portal import quadros_do_mesmo_portal

    pagina = _PaginaComQuadrosEmbutidos("https://www3.tjrj.jus.br/x", [])
    assert quadros_do_mesmo_portal(pagina) == []


def test_ha_teto_de_quadros():
    from justica_mcp.portal import quadros_do_mesmo_portal

    muitos = [_QuadroEmbutido(f"https://www3.tjrj.jus.br/q{i}") for i in range(9)]
    pagina = _PaginaComQuadrosEmbutidos("https://www3.tjrj.jus.br/x", muitos)
    assert len(quadros_do_mesmo_portal(pagina, teto=3)) == 3


def test_pagina_que_nao_expoe_quadros_nao_quebra():
    from justica_mcp.portal import quadros_do_mesmo_portal

    assert quadros_do_mesmo_portal(object()) == []


def test_o_relato_desce_ao_quadro_antes_do_resto():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._relatar_tela)
    assert "quadros_do_mesmo_portal(pagina)" in fonte
    assert "CAMPOS NO QUADRO" in fonte


# ---------------- elemento que some no meio da leitura ----------------

class _ElementoQueSome:
    def __init__(self, bom):
        self.bom = bom

    def evaluate(self, _):
        if not self.bom:
            raise RuntimeError("Element is not attached to the DOM")
        return "input"

    def get_attribute(self, nome):
        return {"type": "text", "id": "vivo"}.get(nome)

    def is_visible(self):
        return True

    def is_enabled(self):
        return True

    def bounding_box(self):
        return {"x": 1, "y": 1, "width": 10, "height": 10}

    def inner_text(self):
        return ""


class _TelaQueRemonta:
    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, elementos):
        self.elementos = elementos

    def query_selector_all(self, seletor):
        if "input" in seletor:
            return list(self.elementos)
        return []

    def query_selector(self, _):
        return None


def test_elemento_morto_nao_derruba_o_relato_inteiro():
    """Aplicacao de pagina unica remonta a tela sozinha, e o identificador que
    ja tinha sido pego vira referencia morta. Em 06/10/2026 isso derrubou a
    leitura do visualizador de processos, que era a tela que importava."""
    from justica_mcp.portal import _coletar

    campos, _ = _coletar(_TelaQueRemonta(
        [_ElementoQueSome(False), _ElementoQueSome(True), _ElementoQueSome(False)]))
    assert [c.identificador for c in campos] == ["vivo"]


# ==========================================================================
# Rotulo de botao tambem e conteudo
#
# Visualizador de Processos do Tribunal de Justica do Rio de Janeiro,
# 06/10/2026. A arvore de documentos e feita de botoes, e o rotulo de cada um
# e o proprio andamento. O relato prometia nao imprimir texto de celula e
# imprimiu os andamentos, porque ali eles nao estao em celula nenhuma. A
# promessa estava certa e a regra que a sustentava era estreita demais, e o
# relato foi colado numa conversa.
# ==========================================================================

def test_numero_de_processo_sai_do_rotulo():
    from justica_mcp.portal import sem_dado_de_processo

    assert sem_dado_de_processo("Alternar Processo: 0096102-52.2018.8.19.0001") == (
        "Alternar Processo: <numero de processo>")


def test_data_de_andamento_sai_do_rotulo():
    from justica_mcp.portal import sem_dado_de_processo

    assert "27/04/2018" not in sem_dado_de_processo(
        "Alternar 45 - Juntada - Extrato da GRERJ - dia 27/04/2018")


def test_sequencia_longa_de_digitos_sai_do_rotulo():
    from justica_mcp.portal import sem_dado_de_processo

    assert "201803058210" not in sem_dado_de_processo(
        "Alternar 53 - 201803058210 - Peticao")


def test_rotulo_de_controle_fica_intacto():
    from justica_mcp.portal import sem_dado_de_processo

    for rotulo in ("Baixar o processo atual em PDF", "Ocultar Menu",
                   "Exibir caixa de selecao", "Dados do processo"):
        assert sem_dado_de_processo(rotulo) == rotulo


def _botao_de_tela(texto, rotulo=None, identificador=None):
    from justica_mcp.portal import Campo

    return Campo(marcador="button", tipo="button", nome=None,
                 identificador=identificador, rotulo=rotulo,
                 texto_visivel=texto, e_senha=False, extras={})


def test_botao_unico_de_barra_de_ferramentas_e_descrito():
    from justica_mcp.portal import linhas_de_botoes

    linhas = linhas_de_botoes([
        _botao_de_tela("download_for_offline", "Baixar o processo atual em PDF"),
        _botao_de_tela("info", "Dados do processo"),
    ])
    assert any("Baixar o processo atual em PDF" in l for l in linhas)
    assert any("Dados do processo" in l for l in linhas)


def test_arvore_de_documentos_vira_contagem_sem_rotulo():
    """Item de arvore vem aos montes, todos com o mesmo texto visivel, cada um
    com um rotulo diferente, e e o rotulo que carrega o dado."""
    from justica_mcp.portal import linhas_de_botoes

    arvore = [
        _botao_de_tela("expand_more", "Alternar Processo: 0096102-52.2018.8.19.0001"),
        _botao_de_tela("expand_more", "Alternar 45 - Juntada - Extrato da GRERJ"),
        _botao_de_tela("expand_more", "Alternar 52 - Juntada - Peticao"),
        _botao_de_tela("expand_more", "Alternar 60 - Conclusao ao Juiz - Decisao"),
    ]
    linhas = linhas_de_botoes(arvore)
    assert len(linhas) == 1
    assert "x4" in linhas[0]
    for proibido in ("GRERJ", "Conclusao", "0096102", "Juntada"):
        assert proibido not in linhas[0], proibido


def test_o_botao_de_baixar_sobrevive_ao_lado_da_arvore():
    """A regra nao pode comer o controle que interessa."""
    from justica_mcp.portal import linhas_de_botoes

    botoes = [_botao_de_tela("download_for_offline", "Baixar o processo atual em PDF")]
    botoes += [_botao_de_tela("expand_more", f"Alternar {i} - Juntada") for i in range(12)]
    linhas = linhas_de_botoes(botoes)
    assert any("Baixar o processo atual em PDF" in l for l in linhas)
    assert any("x12" in l for l in linhas)
    assert not any("Juntada" in l for l in linhas)


def test_dois_botoes_iguais_ainda_contam_como_controle():
    from justica_mcp.portal import linhas_de_botoes

    linhas = linhas_de_botoes([
        _botao_de_tela("expand_more", "Proximo documento"),
        _botao_de_tela("expand_more", "Documento anterior"),
    ])
    assert len(linhas) == 2


def test_o_rotulo_que_imprime_ainda_passa_pela_rede():
    """Segunda rede: grupo pequeno imprime rotulo, e o rotulo pode trazer
    numero de processo do mesmo jeito."""
    from justica_mcp.portal import linhas_de_botoes

    linhas = linhas_de_botoes([_botao_de_tela("info", "Processo 0096102-52.2018.8.19.0001")])
    assert "0096102" not in linhas[0]
    assert "<numero de processo>" in linhas[0]


def test_a_linha_do_campo_tambem_e_limpa():
    from justica_mcp.portal import Campo

    campo = Campo(marcador="input", tipo="text", nome=None, identificador="x",
                  rotulo="Processo 0096102-52.2018.8.19.0001", texto_visivel=None,
                  e_senha=False, extras={})
    assert "0096102" not in campo.linha()


# ==========================================================================
# Numero de irmao nao e informacao; a familia e
#
# O indice do Visualizador de Processos tem 1633 elementos com identificador,
# dos quais mais de oitocentos sao `div#node-1`, `div#node-2` e assim por
# diante. O relato gastava quinhentas linhas com eles e empurrava para fora do
# corte o que de fato distingue a tela.
# ==========================================================================

def test_familia_numerosa_vira_uma_linha():
    from justica_mcp.portal import agrupar_identificadores

    achados = agrupar_identificadores([f"div#node-{i}" for i in range(1, 810)])
    assert achados == ["div#node-<n> x809"]


def test_identificador_unico_fica_como_esta():
    from justica_mcp.portal import agrupar_identificadores

    achados = agrupar_identificadores(
        ["div#toolbar-idx", "div#div-idx", "input#mat-slide-toggle-1-input"])
    assert achados == ["div#toolbar-idx", "div#div-idx",
                       "input#mat-slide-toggle-1-input"]


def test_familia_pequena_nao_e_agrupada():
    """Dois ou tres irmaos ainda cabem por extenso, e as vezes e justamente o
    numero deles que importa."""
    from justica_mcp.portal import agrupar_identificadores

    achados = agrupar_identificadores(["input#parte1ProcCNJ", "input#parte2ProcCNJ"])
    assert achados == ["input#parte1ProcCNJ", "input#parte2ProcCNJ"]


def test_o_que_distingue_a_tela_sobrevive_ao_lado_da_familia():
    """O ponto do agrupamento: o botao e a barra nao podem ser empurrados para
    fora do corte por oitocentos nos de arvore."""
    from justica_mcp.portal import agrupar_identificadores

    nomes = [f"div#node-{i}" for i in range(1, 810)] + ["div#toolbar-idx"]
    achados = agrupar_identificadores(nomes)
    assert "div#toolbar-idx" in achados
    assert len(achados) == 2


def test_o_agrupamento_acontece_antes_do_corte():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._relatar_estrutura_de_dados)
    assert fonte.index("agrupar_identificadores(nomes)") < fonte.index("[:teto_ids]")


def test_o_acompanhamento_avisa_antes_de_abrir_o_navegador():
    """O perfil persistente so aceita um navegador por vez. Com outra janela
    deste programa aberta, a abertura espera em silencio: o operador ve o
    cabecalho, nao ve janela nenhuma e nao tem como saber o que esta havendo.
    Aconteceu em 06/10/2026."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.acompanhar)
    aviso = fonte.split("Abrindo o navegador no perfil")[1].split("with sync_playwright")[0]
    assert "so uma por vez" in aviso
    # O aviso precisa sair ANTES da abertura, ou nao serve para nada.
    assert fonte.index("Abrindo o navegador no perfil") < fonte.index(
        "abrir_navegador(p, False, executavel)")


# ==========================================================================
# "Nao tem segundo fator" e "ainda nao sei" nao sao a mesma coisa
#
# Ate 06/10/2026 os dois eram o mesmo vazio. O caminho escrito para o DCP do
# Tribunal de Justica do Rio de Janeiro, que de fato nao pede codigo, passava
# a valer para a Central do Processo Eletronico do Superior Tribunal de
# Justica, que PEDE. O comando anunciaria sessao aberta com o portal parado
# pedindo um codigo, e tudo o que viesse depois seria lido como se a sessao
# valesse.
# ==========================================================================

def test_quem_nao_pede_codigo_diz_isso_com_todas_as_letras():
    from justica_mcp.portal import SEM_SEGUNDO_FATOR, seletores_do_sistema

    assert seletores_do_sistema("dcp")["campo_codigo"] == SEM_SEGUNDO_FATOR


def test_portal_ainda_nao_lido_continua_vazio():
    """A Central do Processo Eletronico do Superior Tribunal de Justica pede
    segundo fator, e o campo dele ainda nao foi lido."""
    from justica_mcp.portal import SEM_SEGUNDO_FATOR, seletores_do_sistema

    codigo = seletores_do_sistema("cpe")["campo_codigo"]
    assert codigo == ""
    assert codigo != SEM_SEGUNDO_FATOR


def test_a_marca_nunca_chega_ao_navegador():
    """Como o vazio, ela nao e seletor: entrega-la ao `query_selector` levanta
    erro depois de a credencial ja ter sido enviada."""
    from justica_mcp.portal import SEM_SEGUNDO_FATOR, achar_opcional

    class _Recusa:
        def query_selector(self, seletor):
            raise AssertionError(f"nao devia procurar por {seletor!r}")

    assert achar_opcional(_Recusa(), SEM_SEGUNDO_FATOR) is None


def test_portal_nao_lido_nunca_e_dado_como_autenticado():
    """O pior desfecho possivel deste programa e dizer 'autenticado' sem
    estar."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("campo is None and not campo_codigo")[1].split(
        "campo is None and campo_codigo == SEM_SEGUNDO_FATOR")[0]
    assert "Nao sei se este portal pede segundo fator" in trecho
    assert "NAO estou dizendo que a sessao abriu" in trecho
    # Este ramo termina SEMPRE em parada: nunca cai no desfecho de sucesso.
    assert "nao tem segundo fator, e a tela de" not in trecho


def test_o_caminho_de_sucesso_exige_a_declaracao_explicita():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    sucesso = fonte.split("campo is None and campo_codigo == SEM_SEGUNDO_FATOR")[1]
    sucesso = sucesso.split("elif campo is None:")[0]
    assert "este portal nao tem segundo fator" in sucesso


# ==========================================================================
# Botao de icone, achado pelo rotulo acessivel
#
# A barra do Visualizador de Processos do Tribunal de Justica do Rio de
# Janeiro nao da identificador a nenhum botao, e o texto visivel de cada um e
# o nome do icone (`download_for_offline`). Quem diz o que ele faz e o
# `aria-label`, que no navegador aparece como a dica ao passar o mouse.
# ==========================================================================

class _BotaoComRotulo:
    def __init__(self, rotulo, visivel=True):
        self.rotulo, self.visivel = rotulo, visivel

    def get_attribute(self, nome):
        return self.rotulo if nome == "aria-label" else None

    def is_visible(self):
        return self.visivel

    def bounding_box(self):
        return {"x": 5, "y": 5, "width": 40, "height": 40}


class _BarraDeIcones:
    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, botoes):
        self.botoes = botoes

    def query_selector_all(self, seletor):
        return list(self.botoes) if seletor.startswith("[aria-label") else []


def test_o_botao_de_baixar_e_achado_pelo_rotulo():
    from justica_mcp.portal import elemento_por_rotulo

    barra = _BarraDeIcones([
        _BotaoComRotulo("Ocultar Menu"),
        _BotaoComRotulo("Baixar o processo atual em PDF"),
    ])
    achado = elemento_por_rotulo(barra, "Baixar o processo atual em PDF")
    assert achado is not None and achado.rotulo == "Baixar o processo atual em PDF"


def test_a_comparacao_do_rotulo_e_exata():
    """Dois rotulos podem comecar igual, e aqui um deles e o de baixar."""
    from justica_mcp.portal import elemento_por_rotulo

    barra = _BarraDeIcones([_BotaoComRotulo("Baixar o processo atual em PDF e imprimir")])
    assert elemento_por_rotulo(barra, "Baixar o processo atual em PDF") is None


def test_o_acento_nao_decide_o_rotulo():
    from justica_mcp.portal import elemento_por_rotulo

    barra = _BarraDeIcones([_BotaoComRotulo("Exibir caixa de seleção")])
    assert elemento_por_rotulo(barra, "Exibir caixa de selecao") is not None


def test_botao_invisivel_nao_e_entregue():
    from justica_mcp.portal import elemento_por_rotulo

    barra = _BarraDeIcones([_BotaoComRotulo("Dados do processo", visivel=False)])
    assert elemento_por_rotulo(barra, "Dados do processo") is None


def test_barra_ilegivel_nao_quebra():
    from justica_mcp.portal import elemento_por_rotulo

    class _Muda:
        viewport_size = {"width": 800, "height": 600}

        def query_selector_all(self, _):
            raise RuntimeError("janela fechada")

    assert elemento_por_rotulo(_Muda(), "qualquer") is None


# ==========================================================================
# Janela em branco
#
# Relatado em 06/10/2026: a janela do acompanhamento abre e fica em branco, no
# dia seguinte ao de o mesmo comando ter lido seis telas sem problema. Duas
# causas se parecem na tela e exigem providencias opostas: a pagina carregou e
# nao esta sendo desenhada, ou a pagina nao chegou.
# ==========================================================================

def test_sem_variavel_so_o_tamanho_da_janela_e_passado(monkeypatch):
    """Desde 14/10/2026 ha uma bandeira que o programa poe sozinho: o tamanho
    da janela, de que depende o indice do Visualizador aparecer."""
    from justica_mcp.portal import JANELA_LARGA, bandeiras_do_navegador

    monkeypatch.delenv("JUSTICA_NAVEGADOR_ARGS", raising=False)
    monkeypatch.delenv("JUSTICA_ESCALA", raising=False)
    assert bandeiras_do_navegador() == _bandeiras_da_casa()


def _bandeiras_da_casa() -> list[str]:
    """As que o programa acrescenta sozinho. So o tamanho da JANELA: a area da
    PAGINA e imposta no lancamento, nao por bandeira, e a escala do desenho
    deixou de ser padrao quando a area voltou a ser imposta."""
    from justica_mcp.portal import JANELA_LARGA

    return [f"--window-size={JANELA_LARGA}"]


def test_bandeiras_vem_separadas_por_espaco(monkeypatch):
    from justica_mcp.portal import bandeiras_do_navegador

    monkeypatch.setenv("JUSTICA_NAVEGADOR_ARGS", "--disable-gpu --no-sandbox")
    monkeypatch.delenv("JUSTICA_ESCALA", raising=False)
    assert bandeiras_do_navegador() == [
        "--disable-gpu", "--no-sandbox"] + _bandeiras_da_casa()


def test_variavel_vazia_nao_vira_bandeira_vazia(monkeypatch):
    """`ARGS=` mandaria uma string vazia ao navegador."""
    from justica_mcp.portal import bandeiras_do_navegador

    monkeypatch.setenv("JUSTICA_NAVEGADOR_ARGS", "   ")
    monkeypatch.delenv("JUSTICA_ESCALA", raising=False)
    assert bandeiras_do_navegador() == _bandeiras_da_casa()


def test_espaco_a_mais_entre_bandeiras_nao_atrapalha(monkeypatch):
    from justica_mcp.portal import bandeiras_do_navegador

    monkeypatch.setenv("JUSTICA_NAVEGADOR_ARGS", "--disable-gpu   --mute-audio")
    monkeypatch.delenv("JUSTICA_ESCALA", raising=False)
    assert bandeiras_do_navegador() == [
        "--disable-gpu", "--mute-audio"] + _bandeiras_da_casa()


def test_as_bandeiras_chegam_aos_dois_jeitos_de_abrir():
    """Perfil persistente e perfil descartavel, para a saida de emergencia
    valer nos dois."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.abrir_navegador)
    assert fonte.count("args=bandeiras") == 2


def test_o_acompanhamento_diz_o_que_a_pagina_tem_ao_abrir():
    """Janela em branco com endereco e titulo certos quer dizer que a pagina
    carregou e nao esta sendo desenhada, que e problema de maquina. Janela em
    branco sem titulo e pagina que nao chegou. Sem esta linha, as duas se
    parecem."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.acompanhar)
    abertura = fonte.split("_assentar(pagina, segundos)")[1].split(
        "while registradas < teto")[0]
    assert "pagina.url" in abertura
    assert "pagina.title()" in abertura
    assert "Nao consegui ler a pagina" in abertura


# ==========================================================================
# A tela de login que ainda nao saiu nao e credencial recusada
#
# DCP do Tribunal de Justica do Rio de Janeiro, 06/10/2026. A credencial FOI
# aceita, o portal ja estava indo para a tela de selecao de sistemas, e o
# comando anunciou "a credencial e que nao passou", com o conselho de nao
# repetir. Pior erro possivel nessa posicao: manda conferir um cofre que esta
# certo e para o acesso que ja tinha funcionado.
# ==========================================================================

class _TelaQueTroca:
    """Formulario de login que sai da tela depois de algumas olhadas."""

    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, olhadas_ate_sair=None, erros=()):
        self.olhadas = 0
        # None quer dizer que NUNCA sai: contagem alta nao serve, porque o laco
        # gira depressa e a conta acabaria antes do teto de tempo.
        self.ate_sair = olhadas_ate_sair
        self.erros = list(erros)
        self.esperas = 0

    def query_selector_all(self, seletor):
        if "input" not in seletor:
            return []
        self.olhadas += 1
        if self.ate_sair is not None and self.olhadas > self.ate_sair:
            return []
        return [_ElementoDeSenha(self)]

    def query_selector(self, _):
        return None

    def wait_for_timeout(self, _):
        self.esperas += 1


class _ElementoDeSenha:
    def __init__(self, pagina):
        self.pagina = pagina

    def evaluate(self, roteiro):
        return "input" if "tagName" in roteiro else None

    def get_attribute(self, nome):
        return {"type": "password", "id": "senha"}.get(nome)

    def is_visible(self):
        return True

    def is_enabled(self):
        return True

    def bounding_box(self):
        return {"x": 5, "y": 5, "width": 200, "height": 30}

    def inner_text(self):
        return ""


def test_formulario_que_sai_logo_depois_conta_como_saida(monkeypatch):
    from justica_mcp import portal

    tela = _TelaQueTroca(olhadas_ate_sair=2)
    monkeypatch.setattr(portal, "_mensagens_de_erro", lambda _: [])
    assert portal.esperar_sair_do_login(tela, segundos=5) is True


def test_formulario_que_nao_sai_conta_como_recusa(monkeypatch):
    from justica_mcp import portal

    tela = _TelaQueTroca()
    monkeypatch.setattr(portal, "_mensagens_de_erro", lambda _: [])
    assert portal.esperar_sair_do_login(tela, segundos=1) is False


def test_mensagem_de_erro_encerra_a_espera_na_hora(monkeypatch):
    """Credencial recusada o portal diz, e dizer isso e justamente o que uma
    tela de login recusada faz."""
    from justica_mcp import portal

    tela = _TelaQueTroca()
    monkeypatch.setattr(portal, "_mensagens_de_erro",
                        lambda _: ["Usuario ou senha invalidos"])
    assert portal.esperar_sair_do_login(tela, segundos=30) is False
    assert tela.esperas == 0, "nao espera quando o portal ja respondeu"


def test_a_recusa_so_e_anunciada_depois_da_espera():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    trecho = fonte.split("campo is None and campo_codigo == SEM_SEGUNDO_FATOR")[1]
    assert "if not esperar_sair_do_login(pagina):" in trecho
    assert "_tem_formulario_de_login(pagina):" not in trecho.split("elif campo is None")[0]


# ==========================================================================
# Tela de aplicacao de pagina unica chega vazia e se monta depois
#
# Portal de Servicos do Tribunal de Justica do Rio de Janeiro, 06/10/2026,
# duas corridas seguidas: o relato dizia "0 campos, 0 botoes" numa tela que o
# reconhecimento, feito sem pressa, mostrava com tres campos e dez botoes. A
# mensagem acusava falta de `#sistema`, o que soava como tela mudada, e era so
# pressa.
# ==========================================================================

class _BotaoMontado:
    """Botao com tudo o que `_coletar` e `_por_texto_exato` tocam."""

    def __init__(self, pagina):
        self.pagina = pagina

    def inner_text(self):
        return "Entrar"

    def get_attribute(self, _):
        return None

    def evaluate(self, roteiro):
        return "button" if "tagName" in roteiro else None

    def is_visible(self):
        return True

    def is_enabled(self):
        return True

    def bounding_box(self):
        return {"x": 5, "y": 5, "width": 80, "height": 30}


class _TelaQueSeMonta:
    viewport_size = {"width": 1280, "height": 800}

    def __init__(self, olhadas_ate_montar):
        self.olhadas = 0
        self.ate_montar = olhadas_ate_montar
        self.esperas = 0

    def query_selector_all(self, seletor):
        self.olhadas += 1
        if self.olhadas < self.ate_montar:
            return []
        # A consulta de CAMPOS e exatamente "input, select, textarea"; a de
        # botoes tambem cita `input`, entao comparar por conter "input"
        # devolvia vazio para as duas.
        if seletor == "input, select, textarea":
            return []
        return [_BotaoMontado(self)]

    def query_selector(self, _):
        return None

    def wait_for_timeout(self, _):
        self.esperas += 1


def test_elemento_que_demora_a_aparecer_e_esperado():
    from justica_mcp.portal import esperar_elemento

    tela = _TelaQueSeMonta(olhadas_ate_montar=3)
    assert esperar_elemento(tela, "texto=Entrar", segundos=5) is not None


def test_elemento_que_nunca_aparece_devolve_nada_no_prazo():
    from justica_mcp.portal import esperar_elemento

    tela = _TelaQueSeMonta(olhadas_ate_montar=10**9)
    assert esperar_elemento(tela, "texto=Entrar", segundos=1) is None


def test_tela_vazia_nao_conta_como_montada():
    """Tela de verdade tem algo; tela vazia e tela que ainda nao existe."""
    from justica_mcp.portal import esperar_tela_montar

    assert esperar_tela_montar(_TelaQueSeMonta(10**9), segundos=1) is False


def test_tela_que_termina_de_montar_e_reconhecida():
    from justica_mcp.portal import esperar_tela_montar

    assert esperar_tela_montar(_TelaQueSeMonta(olhadas_ate_montar=2), segundos=5) is True


# ==========================================================================
# O formulario de login tambem chega depois do endereco
#
# IdServerJus do Tribunal de Justica do Rio de Janeiro, 06/10/2026: a tela de
# login veio com "CAMPOS NA TELA (0 de 0)" e tres botoes de acessibilidade. O
# comando anunciou que o campo de usuario nao existia, numa tela que estava so
# terminando de se montar. Mesmo defeito ja corrigido nas telas de dentro, e
# que faltava na primeira.
# ==========================================================================

def test_a_credencial_espera_o_formulario_montar():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    etapa = fonte.split("etapa 1: credencial")[1].split("etapa 2")[0]
    assert "esperar_elemento(pagina, campo_usuario" in etapa
    # A espera vem ANTES de procurar o campo, ou nao serve para nada.
    assert etapa.index("esperar_elemento(pagina, campo_usuario") < etapa.index(
        "elemento_visivel(pagina, seletor)")


def test_campo_ausente_distingue_tela_que_nao_montou():
    """Tela que nao montou nao e seletor mudado, e ali repetir e o certo."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    etapa = fonte.split("etapa 1: credencial")[1].split("etapa 2")[0]
    assert "esperar_tela_montar(pagina" in etapa
    assert "repetir o comando e o certo" in etapa


# ==========================================================================
# Quais abas existem
#
# Portal que abre janela propria e depois devolve a aba de origem para outro
# lugar faz o programa e o operador olharem telas diferentes sem perceber.
# Listar as abas mostra isso de uma vez, em vez de uma deducao por rodada.
# ==========================================================================

def test_as_abas_vivas_sao_listadas():
    from justica_mcp.portal import abas_abertas

    class _Aba:
        def __init__(self, url, fechada=False):
            self.url, self.fechada = url, fechada

        def is_closed(self):
            return self.fechada

    class _Nav:
        pages = [_Aba("https://www.tjrj.jus.br/"),
                 _Aba("https://www3.tjrj.jus.br/portalservicos/#/dashboard"),
                 _Aba("https://x/morta", fechada=True)]

    assert abas_abertas(_Nav()) == [
        "1: https://www.tjrj.jus.br/",
        "2: https://www3.tjrj.jus.br/portalservicos/#/dashboard"]


def test_o_parametro_nao_entra_na_lista_de_abas():
    """E neles que viajam identificador de cliente e numero de processo."""
    from justica_mcp.portal import abas_abertas

    class _Aba:
        url = "https://www3.tjrj.jus.br/consulta?processo=0000004&parte=Fulano"

        def is_closed(self):
            return False

    class _Nav:
        pages = [_Aba()]

    assert abas_abertas(_Nav()) == ["1: https://www3.tjrj.jus.br/consulta"]


def test_navegador_sem_abas_nao_quebra():
    from justica_mcp.portal import abas_abertas

    assert abas_abertas(object()) == []


def test_o_acompanhamento_lista_as_abas_antes_da_tela():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.acompanhar)
    assert "enderecos_das_abas(abas)" in fonte
    assert fonte.index("enderecos_das_abas(abas)") < fonte.index("_relatar_tela(alvo")


def test_a_aba_anunciada_e_a_mesma_que_e_lida():
    """Anunciar uma aba e descrever outra foi o defeito de 06/10/2026.

    A lista e a escolha saiam de duas leituras de `pages`; entre elas a janela
    do portal abriu, e o relato disse "Lendo a aba 2" descrevendo a aba 1. A
    fotografia tem de ser UMA so, e e o codigo que precisa provar isso: um
    teste de saida nao distingue as duas formas quando nada abre no meio.
    """
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.acompanhar)
    assert "abas = paginas_vivas(navegador)" in fonte
    assert "alvo = abas[-1] if abas else pagina" in fonte
    # A escolha sai da fotografia, e nao de uma segunda ida ao navegador.
    assert "_aba_em_foco(navegador" not in fonte
    assert "abas_abertas(navegador)" not in fonte
    # E a fotografia vem ANTES de a aba ser escolhida e de a lista ser montada.
    assert fonte.index("abas = paginas_vivas(navegador)") < fonte.index(
        "alvo = abas[-1]")
    assert fonte.index("alvo = abas[-1]") < fonte.index("enderecos_das_abas(abas)")


def test_a_fotografia_das_abas_descarta_as_fechadas():
    from justica_mcp.portal import paginas_vivas

    class _Aba:
        def __init__(self, fechada):
            self.fechada = fechada

        def is_closed(self):
            return self.fechada

    viva, morta = _Aba(False), _Aba(True)

    class _Nav:
        pages = [viva, morta]

    assert paginas_vivas(_Nav()) == [viva]
    assert paginas_vivas(object()) == []


def test_os_enderecos_saem_da_lista_recebida_e_nao_do_navegador():
    """Receber a lista pronta e o que mantem relato e leitura na mesma foto."""
    from justica_mcp.portal import enderecos_das_abas

    class _Aba:
        def __init__(self, url):
            self.url = url

    assert enderecos_das_abas([]) == []
    assert enderecos_das_abas(None) == []
    assert enderecos_das_abas([_Aba("https://x/a?processo=1"), _Aba("https://x/b")]) == [
        "1: https://x/a", "2: https://x/b"]


# ==========================================================================
# Endereco impresso nao e estrutura: depois da busca, e dado
#
# O relato prometia nao imprimir dado de cliente e imprimia o endereco cru,
# com parametros, exatamente nas telas onde ja ha processo: a do processo e a
# "TELA ONDE PAROU" da consulta. A promessa estava certa e a regra que a
# sustentava nao alcancava o endereco.
# ==========================================================================

def test_o_parametro_sai_do_endereco_impresso():
    from justica_mcp.portal import endereco_sem_dado

    limpo = endereco_sem_dado(
        "https://www3.tjrj.jus.br/consultaprocessual/#/detalhes"
        "?numProcesso=00000049420218190002&parte=Fulano")
    assert limpo == "https://www3.tjrj.jus.br/consultaprocessual/#/detalhes"
    assert "0000004" not in limpo
    assert "Fulano" not in limpo


def test_a_rota_continua_inteira_no_endereco_impresso():
    """Sem a rota o relato nao serve para nada: e ela que diz onde o programa
    parou. Cortar o endereco todo resolveria o vazamento e criaria outro
    problema, do tamanho exato dos que esta semana custou."""
    from justica_mcp.portal import endereco_sem_dado

    assert endereco_sem_dado(
        "https://www3.tjrj.jus.br/portalservicos/#/usuarios/alterar-perfil"
    ) == "https://www3.tjrj.jus.br/portalservicos/#/usuarios/alterar-perfil"


def test_o_numero_no_caminho_tambem_sai():
    """Ha portal que poe o numero no proprio caminho, e ai cortar o parametro
    nao resolveria nada."""
    from justica_mcp.portal import endereco_sem_dado

    limpo = endereco_sem_dado("https://x/autos/0000004-94.2021.8.19.0002/ver")
    assert "0000004" not in limpo
    assert "<numero de processo>" in limpo


def test_endereco_vazio_nao_quebra():
    from justica_mcp.portal import endereco_sem_dado

    assert endereco_sem_dado("") == ""
    assert endereco_sem_dado(None) == ""


def test_nenhum_endereco_e_impresso_cru():
    """Guarda de fonte: cada `print` de endereco passa pela limpeza.

    Um `print(f"...{pagina.url}")` novo nao levanta erro nenhum e nao aparece
    em teste de comportamento: so aparece quando ja foi colado numa conversa.
    """
    import pathlib

    raiz = pathlib.Path(__file__).resolve().parent.parent / "src" / "justica_mcp"
    cruas = []
    for arquivo in raiz.rglob("*.py"):
        for n, linha in enumerate(arquivo.read_text(encoding="utf-8").splitlines(), 1):
            if "print(" not in linha:
                continue
            for cru in (".url}", ".url[:", ".url!r"):
                if cru in linha:
                    cruas.append(f"{arquivo.name}:{n}: {linha.strip()}")
    assert not cruas, "endereco impresso sem limpeza:\n" + "\n".join(cruas)


# ==========================================================================
# A pagina que navega enquanto esta sendo lida
#
# 07/10/2026, com a autenticacao JA CONCLUIDA: o titulo lido era
# 'Loading https://www.tjrj.jus.br/', ou seja, a aba de origem estava indo
# embora para a pagina publica do tribunal enquanto era lida. A leitura
# seguinte terminou em traceback de Playwright na cara do advogado, com
# quarenta linhas de pilha, e nada do trabalho ja feito foi aproveitado.
#
# No fim do login isso e a REGRA, nao a excecao: e quando o portal entrega a
# sessao para outra janela e devolve a de origem para outro lugar.
# ==========================================================================

class _PaginaQueNavegou:
    """Tudo o que se perguntar a ela morre como a pagina que trocou de tela."""

    url = "https://www.tjrj.jus.br/"

    @staticmethod
    def _morrer():
        raise RuntimeError(
            "Page.query_selector_all: Execution context was destroyed, "
            "most likely because of a navigation")

    def query_selector_all(self, _seletor):
        self._morrer()

    def title(self):
        self._morrer()


def test_a_navegacao_e_reconhecida_e_nao_confundida_com_defeito():
    from justica_mcp.portal import leitura_perdida_para_navegacao

    assert leitura_perdida_para_navegacao(RuntimeError(
        "Execution context was destroyed, most likely because of a navigation"))
    # Maiusculas nao decidem nada: a mensagem vem do Playwright como vier.
    assert leitura_perdida_para_navegacao(RuntimeError(
        "execution context was destroyed"))
    # E um erro de verdade continua sendo um erro de verdade.
    assert not leitura_perdida_para_navegacao(RuntimeError("Unknown engine 'texto'"))
    assert not leitura_perdida_para_navegacao(RuntimeError("Target closed"))


def test_as_mensagens_de_erro_nao_derrubam_o_comando_quando_a_tela_vai_embora():
    """Lista vazia e a resposta CERTA: se a tela que tinha a mensagem ja nao
    esta ali, nao ha mensagem naquela tela."""
    from justica_mcp.portal import _mensagens_de_erro

    assert _mensagens_de_erro(_PaginaQueNavegou()) == []


def test_o_elemento_que_fica_orfao_no_meio_da_lista_e_pulado():
    """A pagina pode navegar ENTRE dois elementos, e ai a lista ja esta em maos
    e os elementos e que ficaram orfaos."""
    from justica_mcp.portal import _mensagens_de_erro

    class _Orfao:
        def is_visible(self):
            raise RuntimeError("Execution context was destroyed")

    class _Vivo:
        def is_visible(self):
            return True

        def inner_text(self):
            return "Senha invalida"

    class _MeioAMeio:
        def query_selector_all(self, seletor):
            return [_Orfao(), _Vivo()] if seletor == ".alert" else []

    assert _mensagens_de_erro(_MeioAMeio()) == ["Senha invalida"]


def test_o_titulo_de_pagina_que_navegou_sai_legivel():
    from justica_mcp.portal import titulo_tolerando_navegacao

    assert "mudou" in titulo_tolerando_navegacao(_PaginaQueNavegou())


def test_a_busca_de_elementos_devolve_lista_vazia_e_nao_levanta():
    from justica_mcp.portal import elementos_tolerando_navegacao

    assert elementos_tolerando_navegacao(_PaginaQueNavegou(), ".alert") == []
    assert elementos_tolerando_navegacao(object(), ".alert") == []


def test_a_rede_de_seguranca_do_main_continua_estreita():
    """Guarda de fonte. A rede existente diz, em comentario, que esconder erro
    em geral seria pior, e isso continua valendo: foram acrescentados UM caso
    nomeado, nao um `except Exception` mudo."""
    import inspect

    from justica_mcp import cli

    from justica_mcp import cli

    fonte = inspect.getsource(cli.main)
    assert "leitura_perdida_para_navegacao(exc)" in fonte
    assert '"has been closed" not in str(exc)' in fonte
    # O `raise` que deixa passar todo o resto continua la.
    assert "            raise\n" in fonte


# ==========================================================================
# A casca e o campo carregam o MESMO rotulo
#
# Lido no console do navegador pelo advogado em 07/10/2026, e e a causa que
# travou tres corridas. No Portal de Servicos do Tribunal de Justica do Rio
# de Janeiro:
#
#   <app-dropdown id="dropdownPerfil" placeholder="Selecione perfil do usuario"
#                 aria-haspopup="true" aria-expanded="false">
#     <div class="select-autocomplete">
#       <input type="text" role="combobox" aria-autocomplete="both"
#              class="autocomplete-serventia"
#              placeholder="Selecione perfil do usuario">
#
# `query_selector_all` devolve na ordem do documento, e o hospedeiro vem
# antes. O programa clicava e digitava na CASCA: nao aciona o que o Angular
# escuta no `input`, e custom element nao tem valor para receber texto. Nada
# falhava e nada acontecia, e o relato dizia "clicar" e "preencher" com toda
# a razao.
#
# As tres explicacoes que eu dei antes disso estavam todas erradas: a lista
# que nao abria, a posicao fora da janela, e a caixa somente de leitura.
# ==========================================================================

class _ElementoComRotulo:
    def __init__(self, tag, rotulos, dentro=None, visivel=True):
        self.tag, self.rotulos, self.dentro = tag, rotulos, dentro
        self._visivel = visivel

    def get_attribute(self, nome):
        return self.rotulos.get(nome)

    def evaluate(self, codigo):
        return self.tag if "tagName" in codigo else None

    def is_visible(self):
        return self._visivel

    def bounding_box(self):
        return {"x": 10, "y": 10, "width": 300, "height": 38}

    def query_selector(self, seletor):
        if self.dentro is not None and "input" in seletor:
            return self.dentro
        return None


def _tela_com(elementos):
    class _Tela:
        viewport_size = {"width": 1280, "height": 800}

        def query_selector_all(self, seletor):
            atributo = seletor.strip("[]")
            return [e for e in elementos if e.get_attribute(atributo) is not None]

        def evaluate(self, _c):
            return self.viewport_size

    return _Tela()


ROTULO = "Selecione perfil do usuário"


def test_o_campo_vence_a_casca_que_tem_o_mesmo_rotulo():
    from justica_mcp.portal import elemento_por_rotulo

    campo = _ElementoComRotulo("INPUT", {"placeholder": ROTULO})
    casca = _ElementoComRotulo("APP-DROPDOWN", {"placeholder": ROTULO}, dentro=campo)

    # Na ordem do documento a casca vem PRIMEIRO, como no portal real.
    assert elemento_por_rotulo(_tela_com([casca, campo]), ROTULO) is campo


def test_o_campo_de_dentro_serve_quando_so_a_casca_tem_o_rotulo():
    """Ha componente que poe o rotulo so no hospedeiro. O texto digitado
    continua tendo de ir para o controle de dentro."""
    from justica_mcp.portal import elemento_por_rotulo

    campo = _ElementoComRotulo("INPUT", {})
    casca = _ElementoComRotulo("APP-DROPDOWN", {"placeholder": ROTULO}, dentro=campo)

    assert elemento_por_rotulo(_tela_com([casca]), ROTULO) is campo


def test_botao_de_icone_continua_sendo_achado_pelo_rotulo():
    """O caminho que ja existia nao pode regredir: o botao de baixar do
    Visualizador de Processos nao tem texto, so `aria-label`, e botao nao e
    controle de formulario nem tem `input` dentro."""
    from justica_mcp.portal import elemento_por_rotulo

    botao = _ElementoComRotulo(
        "BUTTON", {"aria-label": "Baixar o processo atual em PDF"})

    assert elemento_por_rotulo(
        _tela_com([botao]), "Baixar o processo atual em PDF") is botao


def test_sem_candidato_nenhum_continua_devolvendo_nada():
    from justica_mcp.portal import elemento_por_rotulo

    assert elemento_por_rotulo(_tela_com([]), ROTULO) is None


def test_a_escolha_entre_candidatos_e_feita_por_uma_funcao_so():
    """Guarda de fonte: o desempate mora num lugar, e nao espalhado."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.elemento_por_rotulo)
    # Os candidatos passam pelo corte de posicao e so entao pelo desempate: o
    # argumento e a lista que sobrou, nao a lista crua.
    assert "_controle_preferido(cabem)" in fonte
    assert "return elemento" not in fonte


def test_o_desempate_nao_quebra_com_lista_vazia():
    from justica_mcp.portal import _controle_preferido

    assert _controle_preferido([]) is None


# ---------------- a consulta do DCP le, grava e alimenta o monitoramento ----
#
# Ate 13/10/2026 o ramo do DCP ia da busca direto para os documentos. Nenhum
# numero de processo real entra nestes testes: o repositorio e publico.


class _NumeroFalso:
    formatado = "0000000-00.0000.0.00.0000"
    apenas_digitos = "00000000000000000000"
    grau = 1


class _IdentidadeFalsa:
    tribunal = "TJRJ"
    sistema = "dcp"


class _EstadoFalso:
    def __init__(self):
        self.snapshots = []
        self.registros = []

    def gravar_snapshot(self, chave, linhas):
        self.snapshots.append((chave, linhas))

    def registrar(self, **campos):
        self.registros.append(campos)


class _GuardaFalsa:
    def __init__(self):
        self.permissoes = []
        self.autorizados = []

    def pode_executar(self, acao, seletor, url=None):
        self.autorizados.append(seletor)


class _QuadroDoProcesso:
    url = "https://www3.tjrj.jus.br/portalservicos/#/consultar/detalhes-processo"

    # Sem botao "Todos Os Movimentos" na tela: a leitura precisa seguir, e
    # dizer que o historico pode estar incompleto.
    def query_selector_all(self, _seletor):
        return []

    def evaluate(self, _js):
        return {
            "pares": [["Classe", "Procedimento Comum Civel"]],
            "movimentacoes": [["27/04/2018", "", "Juntada de Peticao"],
                              ["03/05/2018", "14:22", "Conclusao ao Juiz"]],
            "tabelas": [], "familias": {},
        }


def _preparar_leitura(monkeypatch, tmp_path):
    from justica_mcp import dcp
    from justica_mcp.core import estado as _estado

    monkeypatch.setattr(dcp, "esperar_a_tela_do_processo",
                        lambda pagina, segundos=45: (_QuadroDoProcesso(), object()))
    monkeypatch.setattr(_estado, "diretorio_estado", lambda: tmp_path)


def test_a_consulta_do_dcp_grava_o_arquivo_e_o_snapshot(monkeypatch, tmp_path):
    import json

    from justica_mcp.portal import _ler_a_tela_do_dcp

    _preparar_leitura(monkeypatch, tmp_path)
    estado = _EstadoFalso()
    dados = _ler_a_tela_do_dcp(object(), _GuardaFalsa(), _NumeroFalso(), _IdentidadeFalsa(), estado)

    assert dados["totais"] == {"principais": 1, "partes": 0, "mandados": 0,
                               "movimentacoes": 2, "documentos_listados": 0}
    # Sem o botao na tela falsa, a leitura segue e avisa.
    # A redacao mudou em 28/10/2026: a recusa passou a nomear as DUAS caras do
    # comando, o botao de texto e o icone da barra.
    assert "nem o icone" in dados["leitura"]["todos_os_movimentos"]
    gravado = json.loads(
        __import__("pathlib").Path(dados["arquivo"]).read_text(encoding="utf-8"))
    assert gravado["principais"]["Classe"] == "Procedimento Comum Civel"
    assert gravado["numero"] == _NumeroFalso.formatado
    assert gravado["tribunal"] == "TJRJ"
    assert gravado["sistema"] == "dcp"

    # Sem o snapshot, processo do Rio de Janeiro fica fora do monitoramento: a
    # consulta traria os dados e `verificar_novos_andamentos` nunca saberia que
    # eles existiram.
    chave, linhas = estado.snapshots[0]
    assert chave == _NumeroFalso.apenas_digitos
    assert linhas[0] == {"data_hora": "27/04/2018", "codigo": "27/04/2018",
                         "nome": "Juntada de Peticao"}
    assert len(linhas) == 2
    assert estado.registros[0]["acao"] == "leitura_da_tela_do_processo"


def test_o_arquivo_do_dcp_avisa_que_a_leitura_nao_foi_conferida(monkeypatch, tmp_path):
    """Quem abrir o arquivo daqui a seis meses nao tem como saber de outro
    jeito que a tela nunca foi vista por este programa."""
    import json
    import pathlib

    from justica_mcp.portal import _ler_a_tela_do_dcp

    _preparar_leitura(monkeypatch, tmp_path)
    dados = _ler_a_tela_do_dcp(object(), _GuardaFalsa(), _NumeroFalso(), _IdentidadeFalsa(),
                               _EstadoFalso())
    gravado = json.loads(pathlib.Path(dados["arquivo"]).read_text(encoding="utf-8"))
    assert gravado["leitura"]["confirmada_em_tela_real"] is False
    assert "nunca viu" in gravado["leitura"]["aviso"]


def test_o_endereco_gravado_nao_carrega_o_numero_do_processo(monkeypatch, tmp_path):
    from justica_mcp.portal import _ler_a_tela_do_dcp

    _preparar_leitura(monkeypatch, tmp_path)
    dados = _ler_a_tela_do_dcp(object(), _GuardaFalsa(), _NumeroFalso(), _IdentidadeFalsa(),
                               _EstadoFalso())
    assert "?" not in dados["endereco"]
    assert _NumeroFalso.apenas_digitos not in dados["endereco"]


def test_a_ferramenta_do_servidor_alcanca_o_dcp():
    """Ate 13/10/2026 ela recusava: o caminho existia so pela linha de comando."""
    from justica_mcp.tools import SISTEMAS_AUTENTICADOS

    assert "dcp" in SISTEMAS_AUTENTICADOS
    assert "eproc" in SISTEMAS_AUTENTICADOS


def test_o_caminho_do_servidor_para_na_tela_do_processo():
    """A ferramenta promete somente leitura. Abrir o Visualizador e entrar nos
    autos, e isso continua exigindo pedido do advogado pela linha de comando."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._capturar_dcp)
    for proibido in ("abrir_visualizador", "baixar_integra", "baixar_em_lotes",
                     "baixar_uma_peca", "motivo"):
        assert proibido not in fonte, proibido


def test_a_ferramenta_marca_a_leitura_nao_conferida_como_tal():
    """Dizer confianca 'alta' para uma leitura por estrutura apaga a diferenca
    justamente onde ela pesa."""
    import inspect

    from justica_mcp import tools

    fonte = inspect.getsource(tools.registrar)
    assert 'confirmada_em_tela_real' in fonte
    assert '"alta" if conferida else "nao conferida"' in fonte


def test_a_leitura_do_dcp_prova_que_leu_a_tela_do_processo(monkeypatch, tmp_path):
    """O formulario de busca mora no mesmo quadro que a tela do processo."""
    from justica_mcp import dcp
    from justica_mcp.portal import _ler_a_tela_do_dcp

    _preparar_leitura(monkeypatch, tmp_path)
    dados = _ler_a_tela_do_dcp(object(), _GuardaFalsa(), _NumeroFalso(), _IdentidadeFalsa(),
                               _EstadoFalso())
    # O falso devolve o botao do Visualizador, que so existe depois que a busca
    # devolve o processo.
    assert dados["leitura"]["tela_do_processo_confirmada"] is True
    assert "detalhes-processo" in dados["leitura"]["endereco_do_quadro"]

    class _QuadroDaBusca(_QuadroDoProcesso):
        url = "https://www3.tjrj.jus.br/portalservicos/#/consproc/consultaportal"

    monkeypatch.setattr(dcp, "esperar_a_tela_do_processo",
                        lambda pagina, segundos=45: (_QuadroDaBusca(), None))
    dados = _ler_a_tela_do_dcp(object(), _GuardaFalsa(), _NumeroFalso(), _IdentidadeFalsa(),
                               _EstadoFalso())
    assert dados["leitura"]["tela_do_processo_confirmada"] is False
    assert "consultaportal" in dados["leitura"]["endereco_do_quadro"]


def test_a_rota_do_processo_basta_mesmo_sem_o_botao(monkeypatch, tmp_path):
    """Duas provas, e qualquer uma basta: o botao pode ter sido clicado antes."""
    from justica_mcp import dcp
    from justica_mcp.portal import _ler_a_tela_do_dcp

    _preparar_leitura(monkeypatch, tmp_path)

    class _SoARota(_QuadroDoProcesso):
        url = "https://www3.tjrj.jus.br/portalservicos/#/consultar/detalhes-processo"

    monkeypatch.setattr(dcp, "esperar_a_tela_do_processo",
                        lambda pagina, segundos=45: (_SoARota(), None))
    dados = _ler_a_tela_do_dcp(object(), _GuardaFalsa(), _NumeroFalso(), _IdentidadeFalsa(),
                               _EstadoFalso())
    assert dados["leitura"]["tela_do_processo_confirmada"] is True


def test_a_leitura_pode_pular_o_historico(monkeypatch, tmp_path):
    """Ler o historico custa abrir, esperar montar e percorrer 21 paginas. Quem
    so quer um documento nao precisa pagar isso."""
    from justica_mcp import dcp
    from justica_mcp.portal import _ler_a_tela_do_dcp

    _preparar_leitura(monkeypatch, tmp_path)

    def _nao_deveria(*a, **k):
        raise AssertionError("o historico nao devia ter sido pedido")

    monkeypatch.setattr(dcp, "mostrar_todos_os_movimentos", _nao_deveria)
    monkeypatch.setattr(dcp, "percorrer_as_paginas_de_movimentos", _nao_deveria)

    dados = _ler_a_tela_do_dcp(object(), _GuardaFalsa(), _NumeroFalso(),
                               _IdentidadeFalsa(), _EstadoFalso(),
                               com_movimentacoes=False)
    assert "nao pedido" in dados["leitura"]["todos_os_movimentos"]
    assert "nao percorridas" in dados["leitura"]["paginas_de_movimentacao"]
    # A capa e as partes continuam saindo.
    assert dados["totais"]["principais"] == 1


def test_a_bandeira_de_pular_o_historico_chega_na_leitura():
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    assert "com_movimentacoes=not sem_movimentacoes" in fonte


# ---------------- um perfil por NAVEGADOR ----------------
#
# O perfil guarda sessao e liberacao do desafio, e e escrito pelo navegador que
# o abriu. Abrir com o Microsoft Edge um perfil criado pelo Chromium do
# Playwright, ou o contrario, e pedir defeito silencioso: as duas coisas sao
# Chromium, mas nao sao a mesma compilacao.


def test_sem_navegador_escolhido_o_perfil_e_o_de_sempre(monkeypatch):
    from justica_mcp.portal import nome_do_perfil

    monkeypatch.delenv("JUSTICA_CHROMIUM", raising=False)
    assert nome_do_perfil() == "navegador"


def test_cada_navegador_tem_o_seu_perfil(monkeypatch):
    from justica_mcp.portal import nome_do_perfil

    monkeypatch.setenv(
        "JUSTICA_CHROMIUM",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    assert nome_do_perfil() == "navegador-msedge"

    monkeypatch.setenv("JUSTICA_CHROMIUM", "/usr/bin/google-chrome")
    assert nome_do_perfil() == "navegador-googlechrome"


def test_caminho_estranho_nao_vira_nome_de_pasta_estranho(monkeypatch):
    """O nome do perfil vira pasta no disco do advogado."""
    from justica_mcp.portal import nome_do_perfil

    monkeypatch.setenv("JUSTICA_CHROMIUM", "/tmp/../x/.hidden")
    nome = nome_do_perfil()
    assert nome.startswith("navegador-")
    for proibido in ("/", "\\", "..", " "):
        assert proibido not in nome, proibido


def test_a_troca_de_navegador_e_dita_em_voz_alta():
    """A sessao e outra e o comportamento pode ser outro: o operador precisa
    saber que nao esta no navegador padrao."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.abrir_navegador)
    assert "JUSTICA_CHROMIUM" in fonte
    assert "nome_do_perfil()" in fonte


# ---------------- a janela precisa ser LARGA ----------------
#
# O Visualizador de Processos poe o indice numa gaveta do Angular Material. Em
# tela estreita a gaveta vira modo `over` e o conteudo dela nao e desenhado; em
# tela larga ela fica ao lado e o indice existe.
#
# Em 14/10/2026 o acompanhamento conduzido pelo advogado, na janela de verdade,
# mostrou `div#node-<n> x530` e 543 botoes. A corrida automatica, na mesma tela
# e no mesmo processo, mostrou 12 botoes e nenhum item, e o relato trazia
# `mat-drawer-backdrop`, que e a marca do modo `over`.


def test_a_janela_abre_larga_por_padrao(monkeypatch):
    from justica_mcp.portal import JANELA_LARGA, bandeiras_do_navegador

    monkeypatch.delenv("JUSTICA_NAVEGADOR_ARGS", raising=False)
    assert f"--window-size={JANELA_LARGA}" in bandeiras_do_navegador()


def test_o_operador_pode_escolher_outro_tamanho(monkeypatch):
    """A bandeira do operador manda: ela existe para a maquina que precisa de
    um detalhe que o programa nao tem como adivinhar."""
    from justica_mcp.portal import bandeiras_do_navegador

    monkeypatch.setenv("JUSTICA_NAVEGADOR_ARGS", "--window-size=1366,768")
    bandeiras = bandeiras_do_navegador()
    assert bandeiras.count("--window-size=1366,768") == 1
    assert not any(b == "--window-size=1920,1080" for b in bandeiras)


def test_bandeira_do_operador_nao_perde_as_outras(monkeypatch):
    from justica_mcp.portal import JANELA_LARGA, bandeiras_do_navegador

    monkeypatch.setenv("JUSTICA_NAVEGADOR_ARGS", "--disable-gpu")
    bandeiras = bandeiras_do_navegador()
    assert "--disable-gpu" in bandeiras
    assert f"--window-size={JANELA_LARGA}" in bandeiras


def test_a_pagina_vale_o_tamanho_da_JANELA_e_nao_720_fixos():
    """Sem `no_viewport`, o Playwright impoe 1280x720 a pagina por mais larga
    que a janela esteja, e o Angular Material decide pela area da pagina."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.abrir_navegador)
    # A area volta a ser IMPOSTA, nos dois jeitos de abrir, e a largura passa a
    # ser dada por tela. Ver AREA_DA_CONSULTA: alargar tudo consertou a gaveta
    # do indice em 15/10/2026 e quebrou a consulta, que funcionava a 1280.
    assert "no_viewport" not in fonte
    assert fonte.count("viewport=dict(AREA_DA_CONSULTA)") == 2


# ---------------- a janela sem area imposta ainda tem tamanho ----------------
#
# Com `no_viewport`, que existe para a pagina valer o tamanho real da janela, o
# Playwright nao impoe area nenhuma e `viewport_size` devolve nada. O chute de
# 1280x720 passava a valer numa janela de 1920x1080, e tudo alem dessa dobra
# era lido como "fora da tela": o relato de 16/10/2026 mostrou "0 de 29"
# botoes, com a pagina inteira desenhada, e o comando parou dizendo que o botao
# 'Pesquisar' nao estava na tela quando havia oito deles.


class _PaginaComArea:
    viewport_size = {"width": 1280, "height": 720}

    def evaluate(self, _js):
        raise AssertionError("nao devia perguntar: a area ja veio")


class _PaginaSemArea:
    viewport_size = None

    def __init__(self, largura=1920, altura=1080):
        self.largura, self.altura = largura, altura
        self.perguntas = 0

    def evaluate(self, _js):
        self.perguntas += 1
        return {"width": self.largura, "height": self.altura}


class _QuadroDeUmaPagina:
    """Quadro embutido: nao tem `viewport_size`, tem `page`."""

    def __init__(self, dona):
        self.page = dona

    def evaluate(self, js):
        return self.page.evaluate(js)


def test_area_imposta_e_usada_como_esta():
    from justica_mcp.portal import janela_de

    assert janela_de(_PaginaComArea()) == {"width": 1280, "height": 720}


def test_sem_area_imposta_a_pagina_e_perguntada():
    from justica_mcp.portal import janela_de

    pagina = _PaginaSemArea(1920, 1080)
    assert janela_de(pagina) == {"width": 1920, "height": 1080}
    assert pagina.perguntas == 1


def test_quadro_embutido_usa_a_area_da_pagina_dona():
    from justica_mcp.portal import janela_de

    assert janela_de(_QuadroDeUmaPagina(_PaginaComArea())) == {
        "width": 1280, "height": 720}


def test_quadro_de_pagina_sem_area_tambem_pergunta():
    from justica_mcp.portal import janela_de

    dona = _PaginaSemArea(1600, 900)
    assert janela_de(_QuadroDeUmaPagina(dona)) == {"width": 1600, "height": 900}


def test_pagina_que_nao_responde_volta_ao_chute():
    """Perder a consulta porque a medida nao veio seria desproporcional."""
    from justica_mcp.portal import JANELA_SUPOSTA, janela_de

    class _Muda:
        viewport_size = None

        def evaluate(self, _js):
            raise RuntimeError("execution context was destroyed")

    assert janela_de(_Muda()) == JANELA_SUPOSTA


def test_medida_zerada_nao_vale():
    """Janela minimizada responde 0, e 0 esconderia a tela inteira."""
    from justica_mcp.portal import JANELA_SUPOSTA, janela_de

    assert janela_de(_PaginaSemArea(0, 0)) == JANELA_SUPOSTA


def test_o_chute_nao_e_compartilhado_por_referencia():
    """Quem receber o chute e mexer nele nao pode estragar o do proximo."""
    from justica_mcp.portal import JANELA_SUPOSTA, janela_de

    medida = janela_de(_PaginaSemArea(0, 0))
    medida["width"] = 1
    assert JANELA_SUPOSTA["width"] != 1


# ==========================================================================
# Abaixo da dobra NAO e escondido
#
# A consulta do Portal de Servicos do Tribunal de Justica do Rio de Janeiro
# parou em 09/10/2026 com a recusa "o botao 'Pesquisar' nao esta na tela",
# tendo no quadro embutido OITO botoes `Pesquisar` e os quatro campos do
# formulario marcados "na tela". Os campos ficam no alto e passavam; o botao
# vem depois deles e nao passava.
#
# Numa tela cujo conteudo mora em quadro embutido, a caixa que o Playwright
# devolve e contada a partir da janela DE FORA: basta o quadro ser mais alto
# que a janela para o botao medir `y` maior que a altura. A recusa estava
# tecnicamente certa e praticamente errada: o botao esta na pagina, a um rolar
# de distancia.
#
# A protecao contra campo espelho (`left:-9999px`) continua, e por isso a
# medida e lida DE NOVO depois de rolar: pagina nao rola para coordenada
# negativa, entao o espelho volta igual e segue recusado.
# ==========================================================================

class _ElementoQueRola:
    """Elemento cuja caixa MUDA quando a pagina rola ate ele, como no
    navegador de verdade."""

    def __init__(self, antes, depois, erro_ao_rolar=False):
        self._caixa = antes
        self._depois = depois
        self._erro = erro_ao_rolar
        self.rolagens = 0

    def bounding_box(self):
        return self._caixa

    def scroll_into_view_if_needed(self, timeout=None):
        self.rolagens += 1
        if self._erro:
            raise RuntimeError("elemento nao pode ser rolado")
        self._caixa = self._depois


def test_botao_abaixo_da_dobra_entra_na_tela_depois_de_rolar():
    from justica_mcp.portal import na_tela_ou_rolar

    botao = _ElementoQueRola(_caixa(300, 1340), _caixa(300, 620))
    assert na_tela_ou_rolar(botao, 1280, 720) is True
    assert botao.rolagens == 1


def test_campo_espelho_continua_recusado_mesmo_depois_de_rolar():
    """`left:-9999px` nao volta da rolagem: pagina nao rola para coordenada
    negativa. Esta e a razao de medir de novo em vez de confiar na rolagem."""
    from justica_mcp.portal import na_tela_ou_rolar

    espelho = _ElementoQueRola(_caixa(-9999, 200), _caixa(-9999, 200))
    assert na_tela_ou_rolar(espelho, 1280, 720) is False
    assert espelho.rolagens == 1


def test_quem_ja_esta_na_tela_nao_e_rolado():
    """Rolar sem precisar mexe a tela debaixo de uma leitura que pode estar em
    curso, e a corrida inteira depende de ler o que esta ali."""
    from justica_mcp.portal import na_tela_ou_rolar

    botao = _ElementoQueRola(_caixa(300, 400), _caixa(0, 0))
    assert na_tela_ou_rolar(botao, 1280, 720) is True
    assert botao.rolagens == 0


def test_elemento_que_recusa_rolagem_fica_recusado():
    from justica_mcp.portal import na_tela_ou_rolar

    botao = _ElementoQueRola(_caixa(300, 1340), _caixa(300, 620), erro_ao_rolar=True)
    assert na_tela_ou_rolar(botao, 1280, 720) is False


def test_elemento_sem_caixa_nenhuma_nao_rola_para_dentro():
    """`display:none` nao produz caixa, e rolar nao cria uma."""
    from justica_mcp.portal import na_tela_ou_rolar

    oculto = _ElementoQueRola(None, None)
    assert na_tela_ou_rolar(oculto, 1280, 720) is False


class _BotaoAbaixoDaDobra(_AlvoComTexto):
    def __init__(self, texto):
        super().__init__(texto)
        self._caixa = {"x": 300, "y": 1340, "width": 90, "height": 36}
        self.rolagens = 0

    def bounding_box(self):
        return self._caixa

    def scroll_into_view_if_needed(self, timeout=None):
        self.rolagens += 1
        self._caixa = {"x": 300, "y": 620, "width": 90, "height": 36}


def test_pesquisar_abaixo_da_dobra_e_encontrado_pelo_texto():
    """O caso do campo: o alvo existe, esta visivel, e so nao cabia na janela."""
    from justica_mcp.portal import elemento_visivel

    tela = _TelaDeTextos([])
    tela.alvos = [_BotaoAbaixoDaDobra("Pesquisar")]
    achado = elemento_visivel(tela, "texto=Pesquisar")
    assert achado is tela.alvos[0]
    assert achado.rolagens == 1


def test_os_tres_caminhos_de_clique_rolam_antes_de_recusar():
    """Guarda de fonte: achar por texto, achar por rotulo acessivel e achar por
    seletor sao os tres caminhos que terminam em clique. Se um deles voltar a
    recusar por posicao sem rolar, o defeito de 09/10/2026 volta por ali."""
    import inspect
    from justica_mcp import portal

    for funcao in (portal._por_texto_exato, portal.elemento_por_rotulo,
                   portal.elemento_visivel):
        fonte = inspect.getsource(funcao)
        assert "os_que_cabem_na_janela(" in fonte, funcao.__name__
        assert "_na_tela(" not in fonte, funcao.__name__
    assert "na_tela_ou_rolar(" in inspect.getsource(portal.os_que_cabem_na_janela)


# ==========================================================================
# O relato precisa dizer ONDE o elemento esta, e nao mentir na contagem
#
# A corrida de 09/10/2026 imprimiu "BOTOES NO QUADRO (20 de 61)" com ZERO
# botoes na janela: a linha reaproveitava o tamanho da lista impressa, e a
# lista impressa era a de reserva, limitada a vinte itens. O numero que
# importava sumiu atras do teto da reserva.
# ==========================================================================

def test_descrever_caixa_diz_onde_o_elemento_esta():
    from justica_mcp.portal import descrever_caixa

    assert descrever_caixa(None) == "sem caixa"
    texto = descrever_caixa(_caixa(300, 1340, 90, 36))
    assert "x=300" in texto and "y=1340" in texto


def test_caixa_na_tela_decide_pela_medida_ja_lida():
    from justica_mcp.portal import caixa_na_tela

    assert caixa_na_tela(_caixa(10, 200), 1280, 720) is True
    assert caixa_na_tela(_caixa(10, 5000), 1280, 720) is False
    assert caixa_na_tela(None, 1280, 720) is False


def test_linha_do_botao_diz_se_esta_na_tela_e_onde():
    from justica_mcp.portal import linhas_de_botoes

    fora = _botao_de_tela("Pesquisar", identificador="btnPesquisar")
    fora.na_tela = False
    fora.caixa = "x=300 y=1340 largura=90 altura=36"
    dentro = _botao_de_tela("Voltar", identificador="btnVoltar")
    linhas = "\n".join(linhas_de_botoes([fora, dentro]))
    assert "FORA DA TELA (x=300 y=1340" in linhas
    assert "na tela" in linhas


def test_grupo_grande_de_botoes_diz_quantos_estao_na_tela():
    """Oito `Pesquisar` dos quais nenhum na janela e um relato; oito dos quais
    um esta na janela e outro completamente diferente."""
    from justica_mcp.portal import linhas_de_botoes

    grupo = []
    for i in range(8):
        botao = _botao_de_tela("Pesquisar", identificador=f"btn{i}")
        botao.na_tela = False
        grupo.append(botao)
    linha = linhas_de_botoes(grupo)[0]
    assert "x8" in linha and "0 na tela" in linha

    grupo[3].na_tela = True
    assert "1 na tela" in linhas_de_botoes(grupo)[0]


class _TelaComQuadro(_TelaDeGeracao):
    def __init__(self, url, url_do_quadro):
        super().__init__([], url=url)
        self.quadro = _TelaDeGeracao([], url=url_do_quadro)
        self.frames = [_TelaDeGeracao([], url=url), self.quadro]


def test_contagem_do_quadro_e_a_dos_que_estao_na_tela(monkeypatch, capsys):
    """Com a lista de reserva no ar, a contagem tem de continuar sendo a dos
    que estao na janela. Era aqui que "(20 de 61)" escondia o zero."""
    from justica_mcp.portal import _relatar_tela

    tela = _TelaComQuadro(
        "https://www3.tjrj.jus.br/portalservicos/#/consproc",
        "https://www3.tjrj.jus.br/consultaprocessual/#/consultaportal")
    acoes = []
    for i in range(25):
        botao = _botao_de_tela(f"Acao {i}", identificador=f"btn{i}")
        botao.na_tela = False
        acoes.append(botao)
    monkeypatch.setattr(
        "justica_mcp.portal._coletar",
        lambda p: ([], acoes) if p is tela.quadro else ([], []))
    _relatar_tela(tela, "TELA")
    saida = capsys.readouterr().out
    assert "BOTOES NO QUADRO (0 de 25 na tela)" in saida
    assert "(20 de 25" not in saida


def test_relato_diz_com_que_janela_mediu(monkeypatch, capsys):
    """Sem a medida, "na tela" e um veredicto sem criterio a vista, e foi
    exatamente a janela medida que estava errada em 08/10/2026."""
    from justica_mcp.portal import _relatar_tela

    pagina = _TelaDeGeracao([])
    monkeypatch.setattr("justica_mcp.portal._coletar", lambda p: ([], []))
    _relatar_tela(pagina, "TELA")
    assert "JANELA MEDIDA:" in capsys.readouterr().out


def test_quem_ja_aparece_vence_quem_precisa_de_rolagem():
    """O eproc monta duas barras superiores com os MESMOS identificadores, e o
    criterio que separa a util da inutil e estar na janela. Se a rolagem
    entrasse na primeira passagem, a escolha passaria a depender da ordem do
    documento, que e a ordem errada."""
    from justica_mcp.portal import os_que_cabem_na_janela

    fora = _ElementoQueRola(_caixa(300, 1340), _caixa(300, 620))
    dentro = _ElementoQueRola(_caixa(300, 400), _caixa(0, 0))
    assert os_que_cabem_na_janela([fora, dentro], 1280, 720) == [dentro]
    assert fora.rolagens == 0, "nao se rola a tela tendo alvo a vista"


def test_sem_ninguem_a_vista_a_rolagem_entra():
    from justica_mcp.portal import os_que_cabem_na_janela

    primeiro = _ElementoQueRola(_caixa(300, 1340), _caixa(300, 620))
    segundo = _ElementoQueRola(_caixa(300, 2600), _caixa(300, 640))
    cabem = os_que_cabem_na_janela([primeiro, segundo], 1280, 720)
    assert cabem[0] is primeiro


def test_nenhum_candidato_nao_devolve_ninguem():
    from justica_mcp.portal import os_que_cabem_na_janela

    assert os_que_cabem_na_janela([], 1280, 720) == []


# ==========================================================================
# Adiante da borda nao e campo espelho
#
# Em 16/10/2026 a recusa carregou a medida: na consulta do Portal de Servicos
# do Tribunal de Justica do Rio de Janeiro havia 8 elementos com o texto
# 'Pesquisar', 1 visivel, 0 dentro da janela de 1522x744, e o visivel media
# x=1921. O botao 'Voltar' do mesmo formulario media x=2062. Os campos, mais a
# esquerda, estavam dentro. O desenho passa dos 2140 e a janela nao cresce:
# a tela do operador acaba antes.
#
# Coordenada positiva adiante da borda e conteudo legitimo. Coordenada negativa
# e campo espelho. Tratar os dois como uma coisa so foi o que parou a corrida.
# ==========================================================================

def test_adiante_da_borda_direita_e_conteudo_e_nao_espelho():
    from justica_mcp.portal import passou_da_borda

    assert passou_da_borda(_caixa(1921, 404, 90, 36), 1522, 744) is True
    assert passou_da_borda(_caixa(2062, 244, 78, 31), 1522, 744) is True


def test_coordenada_negativa_nunca_passa_pela_terceira_passagem():
    """E isto que mantem de pe a protecao contra campo espelho."""
    from justica_mcp.portal import passou_da_borda

    assert passou_da_borda(_caixa(-9999, 200), 1522, 744) is False
    assert passou_da_borda(_caixa(10, -500), 1522, 744) is False
    assert passou_da_borda(None, 1522, 744) is False


def test_quem_esta_dentro_nao_e_contado_como_adiante():
    from justica_mcp.portal import passou_da_borda

    assert passou_da_borda(_caixa(300, 400), 1522, 744) is False


class _ElementoPresoAdiante:
    """Elemento adiante da borda que a rolagem NAO traz, porque o desenho esta
    cortado e nao ha para onde rolar."""

    def __init__(self, caixa):
        self._caixa = caixa
        self.rolagens = 0

    def bounding_box(self):
        return self._caixa

    def scroll_into_view_if_needed(self, timeout=None):
        self.rolagens += 1


def test_botao_preso_adiante_da_borda_ainda_e_devolvido():
    from justica_mcp.portal import os_que_cabem_na_janela

    botao = _ElementoPresoAdiante(_caixa(1921, 404, 90, 36))
    assert os_que_cabem_na_janela([botao], 1522, 744) == [botao]
    assert botao.rolagens == 1, "a rolagem e tentada antes de aceitar assim"


def test_campo_espelho_nao_sobe_pela_terceira_passagem():
    """A terceira passagem nao pode virar porta dos fundos do espelho."""
    from justica_mcp.portal import os_que_cabem_na_janela

    espelho = _ElementoPresoAdiante(_caixa(-9999, 200))
    assert os_que_cabem_na_janela([espelho], 1522, 744) == []


def test_a_ordem_das_tres_passagens_e_dentro_rolado_adiante():
    from justica_mcp.portal import os_que_cabem_na_janela

    adiante = _ElementoPresoAdiante(_caixa(1921, 404))
    rolavel = _ElementoQueRola(_caixa(300, 1340), _caixa(300, 620))
    dentro = _ElementoQueRola(_caixa(300, 400), _caixa(0, 0))

    assert os_que_cabem_na_janela([adiante, rolavel, dentro], 1522, 744) == [dentro]
    assert os_que_cabem_na_janela([adiante, rolavel], 1522, 744) == [rolavel]
    assert os_que_cabem_na_janela([adiante], 1522, 744) == [adiante]


# ==========================================================================
# O desenho da tela, medido contra a janela
# ==========================================================================

class _PaginaComMedida:
    def __init__(self, medida):
        self._medida = medida

    def evaluate(self, js):
        return self._medida


def test_a_medida_diz_quanto_o_desenho_passa_da_janela():
    from justica_mcp.portal import relatar_a_medida_do_conteudo

    linha = relatar_a_medida_do_conteudo(_PaginaComMedida({
        "desenhoL": 2140, "desenhoA": 1830, "visivelL": 1522,
        "visivelA": 744, "rolagemX": 0, "rolagemY": 0,
    }))
    assert "2140x1830" in linha
    assert "visivel 1522x744" in linha
    assert "passa 618 de largura" in linha


def test_a_medida_diz_quando_o_desenho_cabe():
    from justica_mcp.portal import relatar_a_medida_do_conteudo

    linha = relatar_a_medida_do_conteudo(_PaginaComMedida({
        "desenhoL": 1400, "desenhoA": 900, "visivelL": 1522,
        "visivelA": 744, "rolagemX": 0, "rolagemY": 120,
    }))
    assert "cabe na largura" in linha
    assert "rolagem em 0,120" in linha


def test_a_medida_nao_derruba_o_relato_quando_a_pagina_nao_responde():
    from justica_mcp.portal import relatar_a_medida_do_conteudo

    class _Muda:
        def evaluate(self, js):
            raise RuntimeError("pagina fechou")

    assert "nao foi possivel medir" in relatar_a_medida_do_conteudo(_Muda())


# ==========================================================================
# A escala da janela
# ==========================================================================

def test_a_escala_nao_entra_sozinha(monkeypatch):
    """Ela encolhia o desenho para caber uma tela larga numa janela estreitada
    pela escala do Windows. Com area imposta esse problema nao existe: a pagina
    mede o que o programa mandar, em qualquer maquina."""
    from justica_mcp.portal import bandeiras_do_navegador

    monkeypatch.delenv("JUSTICA_NAVEGADOR_ARGS", raising=False)
    monkeypatch.delenv("JUSTICA_ESCALA", raising=False)
    bandeiras = bandeiras_do_navegador()
    assert not any(b.startswith("--force-device-scale-factor") for b in bandeiras)
    assert "--window-size=1920,1080" in bandeiras


def test_a_escala_do_operador_vence_a_padrao(monkeypatch):
    from justica_mcp.portal import bandeiras_do_navegador

    monkeypatch.delenv("JUSTICA_NAVEGADOR_ARGS", raising=False)
    monkeypatch.setenv("JUSTICA_ESCALA", "1")
    assert "--force-device-scale-factor=1" in bandeiras_do_navegador()


def test_a_bandeira_escrita_a_mao_nao_e_duplicada(monkeypatch):
    """Quem passa a propria bandeira manda nela, como no tamanho da janela."""
    from justica_mcp.portal import bandeiras_do_navegador

    monkeypatch.setenv("JUSTICA_NAVEGADOR_ARGS",
                       "--force-device-scale-factor=0.5")
    monkeypatch.delenv("JUSTICA_ESCALA", raising=False)
    bandeiras = bandeiras_do_navegador()
    assert len([b for b in bandeiras
                if b.startswith("--force-device-scale-factor")]) == 1
    assert "--force-device-scale-factor=0.5" in bandeiras


def test_escala_invalida_cai_na_padrao_e_avisa(monkeypatch, capsys):
    from justica_mcp.portal import ESCALA_PADRAO, escala_da_janela

    monkeypatch.setenv("JUSTICA_ESCALA", "grande")
    assert escala_da_janela() == ESCALA_PADRAO
    assert "nao e um numero" in capsys.readouterr().err

    monkeypatch.setenv("JUSTICA_ESCALA", "9")
    assert escala_da_janela() == ESCALA_PADRAO
    assert "fora de 0,3 a 3" in capsys.readouterr().err


def test_escala_com_virgula_e_aceita(monkeypatch):
    """O operador escreve numero como se escreve em portugues."""
    from justica_mcp.portal import escala_da_janela

    monkeypatch.setenv("JUSTICA_ESCALA", "0,75")
    assert escala_da_janela() == "0.75"


# ==========================================================================
# `estrutura`: a forma da tela, sem o conteudo dela
#
# O arquivo da consulta tem dado de cliente e nao se cola em lugar nenhum. O
# bloco de estrutura, sim: ele foi feito para ser mostrado. O comando existe
# para nao gastar mais uma autenticacao do advogado so para descobrir o que a
# tela oferecia, que foi o custo recorrente deste projeto.
# ==========================================================================

def _arquivo_de_consulta(tmp_path, estrutura=None, leitura=None):
    import json

    dados = {
        "numero": "0000001-86.2013.8.19.0078",
        "principais": {"Processo": "0000001-86.2013.8.19.0078",
                       "Comarca": "Niteroi"},
        "partes": [{"tipo": "Autor", "nome": "Fulano de Tal"},
                   {"tipo": "Reu", "nome": "Banco Exemplo S/A"}],
        "movimentacoes": [{"data": "10/02/2014", "hora": "",
                           "descricao": "Juntada de peticao", "origem": ""}],
        "totais": {"principais": 2, "partes": 2, "mandados": 0,
                               "movimentacoes": 1},
        "leitura": leitura if leitura is not None else {
            "tela_do_processo_confirmada": False,
            "endereco_do_quadro": "https://exemplo/#/consultaportal",
            "todos_os_movimentos": "nao pedido",
            "paginas_de_movimentacao": "nao percorridas",
        },
        "estrutura": estrutura if estrutura is not None else {
            "tabelas": [{"id": "tabelaResultado", "classe": "p-datatable-table",
                         "linhas": 2, "colunas": 6,
                         "cabecalhos": ["Processo", "Comarca"],
                         "linhas_com_data_por_coluna": {}}],
            "familias": {"botao": 30, "campo": 12},
            "rotulos_candidatos": ["Numero do processo:"],
            "secoes": [{"nivel": "h2", "titulo": "Resultado da pesquisa"}],
            "botoes": [{"texto": "", "quantas": 4,
                        "rotulos": ["Visualizar autos"]}],
            "rotulos_lidos": ["Processo", "Comarca"],
            "diagnostico_dos_blocos": {"blocos_formados": 0},
            "caixas_de_movimentacao": [],
            "componentes_de_movimento": 0,
        },
    }
    alvo = tmp_path / "consulta.json"
    alvo.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return alvo


def test_estrutura_mostra_a_forma_da_tela(tmp_path, capsys):
    from justica_mcp.portal import mostrar_estrutura

    assert mostrar_estrutura(str(_arquivo_de_consulta(tmp_path))) == 0
    saida = capsys.readouterr().out
    assert "tela do processo confirmada: nao" in saida
    assert "tabelaResultado" in saida
    assert "Visualizar autos" in saida
    assert "Resultado da pesquisa" in saida
    assert "botao x30" in saida


def test_estrutura_nao_imprime_dado_de_cliente(tmp_path, capsys):
    """A razao de ser do comando: a saida existe para ser colada numa conversa.
    Nome de parte, valor de campo e numero de processo nao podem aparecer."""
    from justica_mcp.portal import mostrar_estrutura

    mostrar_estrutura(str(_arquivo_de_consulta(tmp_path)))
    saida = capsys.readouterr().out
    for proibido in ("Fulano", "Banco Exemplo", "Niteroi", "0000001",
                     "8.19.0078", "Juntada de peticao", "10/02/2014"):
        assert proibido not in saida, proibido


def test_estrutura_mascara_numero_que_veio_dentro_do_proprio_bloco(tmp_path, capsys):
    """Segunda rede: se um titulo de secao ou rotulo de botao trouxer numero de
    processo, ele ainda e mascarado na saida."""
    from justica_mcp.portal import mostrar_estrutura

    alvo = _arquivo_de_consulta(tmp_path, estrutura={
        "tabelas": [],
        "familias": {},
        "rotulos_candidatos": [],
        "secoes": [{"nivel": "h1", "titulo": "Processo 0000001-86.2013.8.19.0078"}],
        "botoes": [{"texto": "Abrir", "quantas": 1,
                    "rotulos": ["Autos de 0000001-86.2013.8.19.0078"]}],
        "rotulos_lidos": [],
        "diagnostico_dos_blocos": {},
        "caixas_de_movimentacao": [],
        "componentes_de_movimento": 0,
    })
    mostrar_estrutura(str(alvo))
    saida = capsys.readouterr().out
    assert "0000001" not in saida
    assert "<numero de processo>" in saida


def test_estrutura_reclama_de_arquivo_que_nao_existe(tmp_path, capsys):
    from justica_mcp.portal import mostrar_estrutura

    assert mostrar_estrutura(str(tmp_path / "nao-existe.json")) == 1
    assert "nao encontrado" in capsys.readouterr().err


def test_estrutura_reclama_de_json_quebrado(tmp_path, capsys):
    from justica_mcp.portal import mostrar_estrutura

    alvo = tmp_path / "quebrado.json"
    alvo.write_text("{isto nao e json", encoding="utf-8")
    assert mostrar_estrutura(str(alvo)) == 1
    assert "nao e JSON valido" in capsys.readouterr().err


def test_estrutura_reclama_de_arquivo_sem_o_bloco(tmp_path, capsys):
    import json

    from justica_mcp.portal import mostrar_estrutura

    alvo = tmp_path / "sem-bloco.json"
    alvo.write_text(json.dumps({"numero": "x"}), encoding="utf-8")
    assert mostrar_estrutura(str(alvo)) == 1
    assert "nao tem bloco de estrutura" in capsys.readouterr().err


def test_estrutura_nao_abre_navegador_nem_exige_tribunal():
    """Guarda de fonte: o comando le um arquivo. Passar por `_do_ambiente`
    quebraria por falta de `--tribunal`, e abrir navegador seria absurdo."""
    import inspect

    from justica_mcp import portal

    import re

    from justica_mcp import cli

    fonte = inspect.getsource(cli.main)
    assert '"estrutura")' in fonte or '"estrutura",' in fonte
    corpo = inspect.getsource(portal.mostrar_estrutura)
    for proibido in ("sync_playwright", "abrir_navegador", "config_portal"):
        assert proibido not in corpo, proibido
    # Do arquivo so saem tres chaves de primeiro nivel. `principais`, `partes`
    # e `movimentacoes` guardam VALOR de campo e nao podem ser lidos aqui; as
    # contagens vem de `totais`, que e numero.
    lidas = set(re.findall(r'bruto\.get\("([a-z_]+)"\)', corpo))
    assert lidas == {"estrutura", "leitura", "totais"}, lidas


def test_a_lista_do_relato_corta_no_teto_e_diz_quanto_sobrou():
    from justica_mcp.portal import _linha_de_lista

    linhas = _linha_de_lista("ROTULOS", [f"r{i}" for i in range(50)], teto=10)
    assert "ROTULOS (50):" in linhas[0]
    assert "(+40)" in linhas[0]
    assert len(linhas) == 11
    assert _linha_de_lista("VAZIO", [])[0].endswith("(0): (nenhum)")


# ==========================================================================
# A largura entra por TELA, e nao de uma vez
#
# Historico, porque este e o defeito mais caro deste projeto e ele voltou:
#
#   13/10 22:52  a consulta funcionava, com area imposta de 1280x720 pelo
#                proprio Playwright, e a leitura saiu com 207 movimentacoes
#                em 21 paginas.
#   15/10 16:41  troquei a area imposta por `no_viewport`, para a gaveta do
#                indice do Visualizador deixar de nascer em modo `over`.
#   16/10        a mesma consulta para na tela de resultado, com as seis
#                tabelas de "Resultado da Pesquisa" com UMA linha cada, que e
#                so o cabecalho.
#
# A gaveta precisa de largura e a consulta nao gostou dela. Alargar tudo e
# estreitar tudo sao as duas maneiras de quebrar uma das duas telas. O que
# resolve e impor a area e TROCA-LA quando a janela do Visualizador abre.
# ==========================================================================

def test_a_area_da_consulta_e_a_do_dia_em_que_funcionou():
    from justica_mcp.portal import AREA_DA_CONSULTA

    assert AREA_DA_CONSULTA == {"width": 1280, "height": 720}


def test_a_area_do_visualizador_e_larga():
    """Em tela estreita a gaveta do Angular Material vira modo `over` e o
    conteudo dela nao e desenhado."""
    from justica_mcp.portal import AREA_DA_CONSULTA, AREA_DO_VISUALIZADOR

    assert AREA_DO_VISUALIZADOR["width"] > AREA_DA_CONSULTA["width"]


class _PaginaQueAceitaArea:
    def __init__(self):
        self.areas = []

    def set_viewport_size(self, area):
        self.areas.append(dict(area))


def test_alargar_a_area_impoe_a_medida_pedida():
    from justica_mcp.portal import AREA_DO_VISUALIZADOR, alargar_a_area

    pagina = _PaginaQueAceitaArea()
    assert alargar_a_area(pagina) is True
    assert pagina.areas == [dict(AREA_DO_VISUALIZADOR)]


def test_alargar_a_area_nao_derruba_nada_quando_o_navegador_recusa():
    """Com area nao imposta o Playwright recusa. Falhar aqui nao pode derrubar
    a corrida: a tela so continua do tamanho em que estava."""
    from justica_mcp.portal import alargar_a_area

    class _PaginaQueRecusa:
        def set_viewport_size(self, area):
            raise RuntimeError("viewport nao imposto neste contexto")

    assert alargar_a_area(_PaginaQueRecusa()) is False


def test_so_a_janela_do_visualizador_e_alargada():
    """Guarda de fonte: a consulta NAO alarga. Foi alargar tudo que a quebrou
    em 15/10/2026, e o conserto seria perdido no dia em que alguem chamasse
    `alargar_a_area` no caminho da busca para 'padronizar'."""
    import inspect

    from justica_mcp import dcp, portal

    def _codigo(funcao) -> str:
        """A fonte SEM comentario: comentario explica, nao alarga nada."""
        return "\n".join(
            linha for linha in inspect.getsource(funcao).splitlines()
            if not linha.strip().startswith("#"))

    assert "alargar_a_area(" in _codigo(dcp._assentar_a_janela)
    for funcao in (dcp.buscar, dcp.conferir_forma_do_formulario,
                   dcp.abrir_consulta_pelo_menu, dcp.entrar_no_portal_de_servicos,
                   portal.abrir_navegador):
        assert "alargar_a_area(" not in _codigo(funcao), funcao.__name__


def test_a_trava_barrando_a_busca_nao_sobe_como_traceback():
    """Guarda de fonte: em 16/10/2026 a trava barrou o clique na linha do
    resultado e o advogado recebeu vinte linhas de traceback. A trava barrando
    o proprio programa e defeito deste lado, e o operador nao tem o que fazer
    com um rastro de pilha."""
    import inspect

    from justica_mcp import portal

    import ast
    import textwrap

    # PELA ARVORE, e nao recortando o texto entre duas grafias. Ate 04/11/2026
    # este teste cortava o fonte depois da chamada da busca e antes da linha
    # seguinte; a busca repetida apos a escolha tardia do perfil mudou onde o
    # corte caia, e o teste perdeu de vista um tratamento que continuava la.
    arvore = ast.parse(textwrap.dedent(inspect.getsource(portal._consultar_dcp)))
    protecoes = [no for no in ast.walk(arvore)
                 if isinstance(no, ast.Try)
                 and any("buscar_dcp" in ast.unparse(x) for x in no.body)]
    assert protecoes, "a busca do DCP deixou de ser protegida"

    tratadas = set()
    for protecao in protecoes:
        for h in protecao.handlers:
            tratadas.update(ast.unparse(h.type or "").replace(
                "(", " ").replace(")", " ").replace(",", " ").split())
            # E nenhum deles pode devolver o erro cru ao operador.
            assert not [r for r in ast.walk(h)
                        if isinstance(r, ast.Raise) and r.exc is None], (
                "a trava barrando o proprio programa nao pode subir como "
                "traceback")
    for esperada in ("ConsultaIndisponivel", "NavegacaoBloqueada"):
        assert esperada in tratadas, (
            f"a busca do DCP deixou de tratar {esperada}")

    # E TODO tratamento avisa o operador em vez de calar.
    for protecao in protecoes:
        for h in protecao.handlers:
            assert "[PAROU]" in ast.unparse(h), (
                "tratamento que nao diz ao operador que parou: "
                + ast.unparse(h.type or "")) 


# ==========================================================================
# Nome de parametro que vira variavel local da funcao aninhada
#
# 19/10/2026: `--linha` foi ligado a um parametro chamado `linha`, lido dentro
# de `depois`, que e a funcao aninhada que roda depois da autenticacao. Dentro
# dela ja havia `for linha in guarda.relato()`. Python entao trata o nome como
# LOCAL de `depois`, a leitura antes do laco vira `UnboundLocalError`, e a
# corrida cai DEPOIS da autenticacao, com a credencial ja gasta.
#
# Nenhum teste pegou porque nenhum deles executa aquele trecho, e a guarda de
# fonte que eu tinha escrito conferia o texto da chamada, que estava certo.
# Texto certo e nome ligado ao lugar errado sao coisas diferentes.
# ==========================================================================

def _codigo_aninhado(funcao, nome):
    for constante in funcao.__code__.co_consts:
        if getattr(constante, "co_name", None) == nome:
            return constante
    raise AssertionError(f"funcao aninhada {nome!r} nao encontrada")


def test_nenhum_parametro_da_consulta_vira_local_da_funcao_aninhada():
    from justica_mcp import portal

    externa = portal.consultar_processo.__code__
    parametros = set(externa.co_varnames[:externa.co_argcount
                                         + externa.co_kwonlyargcount])
    depois = _codigo_aninhado(portal.consultar_processo, "depois")
    colididos = parametros & set(depois.co_varnames)
    assert not colididos, (
        "estes parametros viraram variaveis locais de `depois` e serao lidos "
        f"como UnboundLocalError: {sorted(colididos)}")


def test_a_escolha_da_linha_chega_por_fechamento_e_nao_por_acaso():
    from justica_mcp import portal

    # A escolha chega por fechamento, agora pela funcao que despacha UM
    # processo: `depois` virou o laco e chama aquela.
    um = _codigo_aninhado(portal.consultar_processo, "um_processo")
    depois = _codigo_aninhado(portal.consultar_processo, "depois")
    assert "linha_do_resultado" in um.co_freevars
    assert "linha_do_resultado" not in um.co_varnames
    assert "linha_do_resultado" not in depois.co_varnames


def test_o_comando_oferece_o_download_um_a_um():
    """Guarda de fonte: a opcao tem de existir no comando e estar ligada ao
    percurso, com o jeito de REABRIR o Visualizador, que e o que o percurso
    nao tem como descobrir sozinho."""
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    assert '"um-a-um"' in fonte
    assert "baixar_um_a_um(" in fonte
    assert "reabrir_o_visualizador" in fonte
    # A janela devolvida pelo percurso substitui a antiga: a que entrou morreu.
    assert 'janela = resposta["janela"]' in fonte

    from justica_mcp import cli

    ajuda = inspect.getsource(cli.main)
    assert "um-a-um" in ajuda


# ==========================================================================
# A PASTA DE DESCARGAS mudou de endereco em 22/10/2026
#
# Os tres testes que cobriam a medida e a limpeza foram para
# `tests/test_navegador.py`, junto com o codigo. Eles trocavam
# `portal.pasta_de_descargas` por um duble, e depois da separacao esse duble
# nao alcanca mais quem chama a funcao de dentro de `navegador.py`: dois deles
# falharam na hora, e o terceiro passou pelo motivo errado, porque o caminho de
# pasta inexistente devolve (0, 0) de qualquer jeito.
#
# Fica aqui so a guarda de fonte, que e de `consultar_processo` e nao mudou.
# ==========================================================================


def test_a_consulta_limpa_e_relata_o_cache_antes_de_baixar():
    """Guarda de fonte: sem a limpeza a pasta cresce para sempre, e sem o
    relato ninguem ve que ela cresceu."""
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    assert "limpar_descargas(" in fonte
    assert "medida_das_descargas()" in fonte
    assert "Cache do navegador" in fonte
    assert fonte.index("limpar_descargas(") < fonte.index("escolha.startswith")


# ==========================================================================
# A LINHA DE COMANDO mora em `cli.py`
#
# Separada de `portal.py` em 22/10/2026. O arquivo tinha 7.394 linhas e fazia
# tres trabalhos ao mesmo tempo: a linha de comando, as primitivas
# compartilhadas de navegador e a orquestracao dos cinco portais.
#
# A mistura ja custou dinheiro: em 15/10/2026 uma troca de area da janela,
# feita para consertar a gaveta do Visualizador do Rio de Janeiro, quebrou a
# consulta que funcionava desde 13/10 em todos os portais.
# ==========================================================================


def test_o_ponto_de_entrada_instalado_continua_valendo():
    """`justica-portal = justica_mcp.portal:main` esta no pyproject e em toda
    instalacao ja feita. Mudar isso obrigaria a reinstalar, sem ganho."""
    from justica_mcp import portal

    assert callable(portal.main)


def test_a_linha_de_comando_chama_o_MODULO_e_nao_os_nomes():
    """`from .portal import reconhecer` congela a referencia: trocar
    `portal.reconhecer` depois disso nao chegaria mais a linha de comando. Foi
    o que quebrou dois testes na primeira tentativa desta separacao."""
    import inspect

    from justica_mcp import cli

    codigo = "\n".join(
        linha for linha in inspect.getsource(cli).splitlines()
        if not linha.strip().startswith("#"))
    assert "from . import portal" in codigo
    assert "from .portal import" not in codigo


def test_a_troca_de_uma_funcao_do_portal_chega_na_linha_de_comando(monkeypatch):
    """A prova de comportamento da guarda acima, e nao so da forma dela."""
    from justica_mcp import cli
    from justica_mcp import portal as portal_mod

    chamou = []
    monkeypatch.setattr(portal_mod, "reconhecer",
                        lambda *a, **k: chamou.append(1) or 0)
    assert cli.main(["reconhecer", "--url", "https://exemplo.invalido/"]) == 0
    assert chamou == [1]


def test_portal_nao_importa_a_linha_de_comando_no_topo():
    """`cli.py` importa `portal.py` no topo dele. Importar de volta no topo de
    `portal.py` fecharia o circulo."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal)
    cabeca = fonte.split("def ")[0]
    assert "from .cli import" not in cabeca
    assert "import cli" not in cabeca


# ==========================================================================
# DADO PESSOAL NO REPOSITORIO PUBLICO
# ==========================================================================


def test_nenhuma_inscricao_real_da_ordem_no_repositorio():
    """Guarda de fonte: inscricao na Ordem e dado pessoal, e este repositorio
    e publico.

    Em 22/10/2026 uma inscricao de seccional do Rio de Janeiro, pareada com
    "ADVOGADO", estava em onze lugares: ajuda da linha de comando, dois
    exemplos do README, o `.env.example` e fixtures de teste. Havia uma
    segunda, de Sao Paulo, em tres fixtures. A ironia estava no proprio
    `.env.example`, que quatro linhas abaixo explica que numero de processo nao
    vai para codigo versionado porque "nao se apaga do historico". A inscricao
    foi, pela mesma porta.

    Os numeros nao sao reproduzidos aqui, e essa omissao nao e estilo: esta
    guarda pegou a primeira versao deste proprio texto, em que eu os tinha
    escrito por extenso para explicar o que proibia.

    Os ficticios ficaram com os digitos 000111 e 000222, que nenhuma seccional
    emite, e sao distinguiveis entre si de proposito: `000000` nos dois casaria
    com os dois perfis e faria o teste do "trecho basta" passar por
    ambiguidade, provando outra coisa que nao a escrita nele.

    Esta guarda nao apaga o historico do git, e nada apaga: ela so impede a
    proxima vez."""
    import pathlib
    import re

    raiz = pathlib.Path(__file__).resolve().parent.parent
    # Forma de inscricao na Ordem: duas letras de unidade da federacao seguidas
    # de cinco ou seis digitos. Os ficticios deste repositorio sao a excecao.
    padrao = re.compile(r"\b([A-Z]{2})(\d{5,6})\b")
    # Os ficticios ja em uso. Digito repetido ou sequencia de zeros, que
    # nenhuma seccional emite. Acrescentar aqui exige olhar o numero primeiro.
    permitidos = {"000000", "000111", "000222", "999999"}
    achados = []
    arquivos = (list(raiz.glob("src/**/*.py")) + list(raiz.glob("tests/**/*.py"))
                + list(raiz.glob("docs/**/*.md"))
                + [raiz / ".env.example", raiz / "README.md"])
    for arquivo in arquivos:
        if not arquivo.exists():
            continue
        for numero_da_linha, linha in enumerate(
                arquivo.read_text(encoding="utf-8").splitlines(), 1):
            for sigla, digitos in padrao.findall(linha):
                if digitos in permitidos:
                    continue
                achados.append(f"{arquivo.name}:{numero_da_linha} {sigla}{digitos}")
    assert achados == [], achados


# ==========================================================================
# REPOR A CONFIGURACAO
#
# Em 22/10/2026 o guia de instalacao mandava conferir `Test-Path .env` e, SE o
# arquivo existisse, NAO rodar a linha seguinte. A protecao era o leitor ler um
# aviso e decidir nao executar um comando que estava ali, pronto, na linha de
# baixo. O advogado rodou as duas, e `copy .env.example .env` apagou sete
# portais, perfis e pasta de copias.
#
# A copia do dia existia e a reposicao funcionou, mas custou seis comandos e
# uma data substituida na mao. Isto e o que faltava.
# ==========================================================================


def _config_de_teste(tmp_path, monkeypatch, copias, atual=None):
    """Monta a pasta de estado com copias (nome -> conteudo) e, talvez, um .env."""
    from justica_mcp.core import config as config_mod

    raiz = tmp_path / "pacote"
    raiz.mkdir()
    pasta = tmp_path / "estado" / "config-copias"
    pasta.mkdir(parents=True)
    for nome, conteudo in copias.items():
        (pasta / nome).write_text(conteudo, encoding="utf-8")
    if atual is not None:
        (raiz / ".env").write_text(atual, encoding="utf-8")
    monkeypatch.setattr(config_mod, "raiz_do_pacote", lambda: raiz)
    monkeypatch.setattr(config_mod, "pasta_das_copias_do_env", lambda: pasta)
    return raiz / ".env", pasta


def test_o_ensaio_nao_toca_em_nada(tmp_path, monkeypatch, capsys):
    """Sem --confirmar nao se altera arquivo: quem acabou de perder a
    configuracao nao pode descobrir a copia errada DEPOIS de aplica-la."""
    from justica_mcp import portal

    env, _ = _config_de_teste(
        tmp_path, monkeypatch,
        {"env-20261021.txt": "VELHA=1\n", "env-20261022.txt": "NOVA=1\n"},
        atual="DESTRUIDA=1\n")
    assert portal.repor_config() == 0
    assert env.read_text(encoding="utf-8") == "DESTRUIDA=1\n"
    saida = capsys.readouterr().out
    assert "env-20261022.txt" in saida
    assert "ENSAIO" in saida


def test_repoe_a_mais_recente_e_guarda_a_que_estava(tmp_path, monkeypatch):
    """O .env atual pode ter algo escrito DEPOIS da ultima copia. Substituir
    sem guardar trocaria uma perda por outra."""
    from justica_mcp import portal

    env, _ = _config_de_teste(
        tmp_path, monkeypatch,
        {"env-20261021.txt": "VELHA=1\n", "env-20261022.txt": "NOVA=1\n"},
        atual="DESTRUIDA=1\n")
    assert portal.repor_config(confirmar=True) == 0
    assert env.read_text(encoding="utf-8") == "NOVA=1\n"
    guardados = list(env.parent.glob(".env.substituido-*"))
    assert len(guardados) == 1, guardados
    assert guardados[0].read_text(encoding="utf-8") == "DESTRUIDA=1\n"


def test_repoe_uma_copia_escolhida_pelo_nome(tmp_path, monkeypatch):
    from justica_mcp import portal

    env, _ = _config_de_teste(
        tmp_path, monkeypatch,
        {"env-20261021.txt": "VELHA=1\n", "env-20261022.txt": "NOVA=1\n"})
    assert portal.repor_config(confirmar=True, copia="env-20261021.txt") == 0
    assert env.read_text(encoding="utf-8") == "VELHA=1\n"


def test_copia_inexistente_lista_as_que_existem(tmp_path, monkeypatch, capsys):
    """Recusar sem dizer o que ha serviria para errar de novo. O proprio erro
    deste comando, no dia em que ele nasceu, foi uma data digitada errado."""
    from justica_mcp import portal

    _config_de_teste(tmp_path, monkeypatch,
                     {"env-20261022.txt": "NOVA=1\n"})
    assert portal.repor_config(confirmar=True, copia="env-AAAAMMDD.txt") == 1
    saida = capsys.readouterr().out
    assert "env-20261022.txt" in saida


def test_sem_copia_nenhuma_diz_por_que(tmp_path, monkeypatch, capsys):
    from justica_mcp import portal

    _config_de_teste(tmp_path, monkeypatch, {})
    assert portal.repor_config(confirmar=True) == 1
    assert "nunca leu uma configuracao" in capsys.readouterr().out


def test_repor_config_nao_abre_navegador_nem_resolve_portal():
    """Guarda de fonte: quem perdeu o .env NAO tem portal configurado, entao
    passar por `_do_ambiente` faria a reposicao falhar justamente no caso em
    que ela e necessaria."""
    import inspect

    from justica_mcp import cli

    fonte = inspect.getsource(cli.main)
    isentos = fonte.split("args.comando not in (")[1].split("):")[0]
    assert '"repor-config"' in isentos


def test_o_servidor_nao_despeja_pilha_no_ctrl_c():
    """Guarda de fonte: um Ctrl+C num servidor parado esperando o protocolo nao
    e defeito, e ate 22/10/2026 parecia um. Sessenta linhas de pilha, com
    `WouldBlock` e `CancelledError` no meio, em cima de quem so queria
    encerrar a conferencia da instalacao."""
    import inspect

    from justica_mcp import server

    fonte = inspect.getsource(server.main)
    assert "KeyboardInterrupt" in fonte
    assert "Servidor encerrado" in fonte


def test_avisa_quando_o_env_e_mais_novo_que_a_copia(tmp_path, monkeypatch, capsys):
    """Visto na primeira corrida em campo deste comando, 22/10/2026: a copia do
    dia era das 10:14, o arquivo tinha sido editado as 12:43 com uma chave
    nova, e o comando ofereceu a copia sem dizer nada. Repor teria jogado fora
    a edicao. O comando sabia dos dois horarios."""
    import os
    import time

    from justica_mcp import portal

    env, pasta = _config_de_teste(
        tmp_path, monkeypatch,
        {"env-20261022.txt": "DA_COPIA=1\n"},
        atual="EDITADO_DEPOIS=1\n")
    agora = time.time()
    os.utime(pasta / "env-20261022.txt", (agora - 9000, agora - 9000))
    os.utime(env, (agora, agora))

    assert portal.repor_config() == 0
    saida = capsys.readouterr().out
    assert "MAIS NOVO" in saida
    assert "NAO esta nela" in saida


def test_nao_avisa_quando_a_copia_e_mais_nova(tmp_path, monkeypatch, capsys):
    """O aviso so vale onde ha o que perder. Fora disso seria ruido, e ruido
    em aviso de perda e como ele deixa de ser lido."""
    import os
    import time

    from justica_mcp import portal

    env, pasta = _config_de_teste(
        tmp_path, monkeypatch,
        {"env-20261022.txt": "DA_COPIA=1\n"},
        atual="DESTRUIDO=1\n")
    agora = time.time()
    os.utime(env, (agora - 9000, agora - 9000))
    os.utime(pasta / "env-20261022.txt", (agora, agora))

    assert portal.repor_config() == 0
    assert "MAIS NOVO" not in capsys.readouterr().out


def test_nao_avisa_quando_nao_ha_env(tmp_path, monkeypatch, capsys):
    from justica_mcp import portal

    _config_de_teste(tmp_path, monkeypatch, {"env-20261022.txt": "DA_COPIA=1\n"})
    assert portal.repor_config() == 0
    assert "MAIS NOVO" not in capsys.readouterr().out


# ==========================================================================
# O RELATO DE AMBIENTE ESCONDIA UMA CHAVE
#
# Em 22/10/2026 o advogado acrescentou `DATAJUD_API_KEY` ao .env, o arquivo
# cresceu 71 bytes, ele rodou `ambiente` e viu as MESMAS 14 chaves de antes,
# como se nada tivesse sido escrito. Concluimos os dois que a chave nao estava
# sendo lida. Estava: o relato filtrava a lista por `JUSTICA_*`, e a credencial
# da base nacional nao carrega esse prefixo.
#
# Um comando que existe para responder "por que o programa nao enxerga o que eu
# escrevi" nao pode ter filtro escondido na lista.
# ==========================================================================


def _ambiente_com(tmp_path, monkeypatch, conteudo):
    from justica_mcp.core import config as config_mod

    raiz = tmp_path / "pacote"
    raiz.mkdir()
    (raiz / ".env").write_text(conteudo, encoding="utf-8")
    copias = tmp_path / "copias"
    copias.mkdir()
    monkeypatch.setattr(config_mod, "raiz_do_pacote", lambda: raiz)
    monkeypatch.setattr(config_mod, "pasta_das_copias_do_env", lambda: copias)
    for chave in ("DATAJUD_API_KEY", "JUSTICA_PORTAL_XX_YY_URL", "SOLTA"):
        monkeypatch.delenv(chave, raising=False)
    return raiz / ".env"


def test_o_ambiente_mostra_chave_sem_o_prefixo_justica(tmp_path, monkeypatch, capsys):
    from justica_mcp import portal

    _ambiente_com(tmp_path, monkeypatch,
                  "JUSTICA_PORTAL_XX_YY_URL=https://exemplo\n"
                  "DATAJUD_API_KEY=umvalorqualquer\n")
    portal.mostrar_ambiente()
    saida = capsys.readouterr().out
    assert "DATAJUD_API_KEY" in saida
    assert "CHAVES LIDAS DO ARQUIVO (2)" in saida


def test_o_ambiente_nao_imprime_valor_nenhum(tmp_path, monkeypatch, capsys):
    """A regra que torna este relato colavel numa conversa."""
    from justica_mcp import portal

    _ambiente_com(tmp_path, monkeypatch,
                  "DATAJUD_API_KEY=valor-secreto-que-nao-pode-sair\n")
    portal.mostrar_ambiente()
    saida = capsys.readouterr().out
    assert "valor-secreto-que-nao-pode-sair" not in saida


def test_o_ambiente_relata_a_linha_que_nao_virou_chave(tmp_path, monkeypatch, capsys):
    """Era o outro lado do mesmo silencio: arquivo cresce, nada e lido, e o
    relato nao diz por que."""
    from justica_mcp import portal

    _ambiente_com(tmp_path, monkeypatch,
                  "JUSTICA_PORTAL_XX_YY_URL=https://exemplo\n"
                  "DATAJUD_API_KEY=\n"
                  "linha sem igual\n")
    portal.mostrar_ambiente()
    saida = capsys.readouterr().out
    assert "LINHAS QUE NAO VIRARAM CHAVE (2)" in saida
    assert "valor vazio" in saida
    assert "nao tem '='" in saida


def test_comentario_e_linha_em_branco_nao_sao_descarte(tmp_path, monkeypatch):
    """Sao proposito. Lista-los como problema faria o relato gritar em todo
    arquivo normal, e aviso que grita sempre deixa de ser lido."""
    from justica_mcp.core.config import linhas_descartadas

    env = _ambiente_com(tmp_path, monkeypatch,
                        "# um comentario\n\nJUSTICA_PORTAL_XX_YY_URL=https://exemplo\n")
    assert linhas_descartadas(env) == []


def test_o_descarte_nunca_devolve_valor(tmp_path, monkeypatch):
    from justica_mcp.core.config import linhas_descartadas

    env = _ambiente_com(tmp_path, monkeypatch, "= valor orfao sem nome\n")
    descartadas = linhas_descartadas(env)
    assert len(descartadas) == 1
    assert "orfao" not in repr(descartadas)


def test_o_descarte_aponta_o_caractere_invisivel_no_nome(tmp_path, monkeypatch):
    """A chave e lida, com o nome corrigido, mas o arquivo esta errado e quem o
    olha na tela nao ve a diferenca. Foi assim que `TJRJ / pje` aparecia na
    listagem e nao era encontrado na busca, em 22/09/2026."""
    from justica_mcp.core.config import linhas_descartadas

    env = _ambiente_com(tmp_path, monkeypatch,
                        "JUSTICA​PORTAL_XX_YY_URL=https://exemplo\n")
    descartadas = linhas_descartadas(env)
    assert len(descartadas) == 1
    assert "invisivel" in descartadas[0][2]


# ==========================================================================
# MARCADOR DE TEXTO EM LINHA DE COMANDO
#
# O mesmo erro aconteceu TRES vezes com o mesmo advogado, e as tres foram
# minhas: a instrucao trazia um marcador para ele substituir
# (`C:\caminho\para`, depois `AAAAMMDD`, depois `<nome>`) e ele colou o
# marcador. Na terceira o Windows respondeu "Operador '<' reservado para uso
# futuro", que nao tem relacao visivel com o que ele estava fazendo.
#
# Marcador em linha de comando e erro a espera: a linha PARECE pronta. A
# correcao nao e escrever o aviso maior; e o comando saber se virar.
# ==========================================================================


def test_a_tela_mais_recente_se_pede_por_ultima(tmp_path, monkeypatch):
    from justica_mcp import telas as telas_mod

    pasta = tmp_path / "telas"
    pasta.mkdir()
    for nome in ("20261022T100000Z-a.json", "20261023T030000Z-b.json"):
        (pasta / nome).write_text("{}", encoding="utf-8")
    monkeypatch.setattr(telas_mod, "pasta_das_telas", lambda: pasta)
    assert telas_mod.resolver_a_tela("ultima").name == "20261023T030000Z-b.json"
    assert telas_mod.resolver_a_tela("  ULTIMA  ").name == "20261023T030000Z-b.json"


def test_o_nome_solto_e_procurado_na_pasta_das_telas(tmp_path, monkeypatch):
    from justica_mcp import telas as telas_mod

    pasta = tmp_path / "telas"
    pasta.mkdir()
    (pasta / "20261023T030000Z-autos.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(telas_mod, "pasta_das_telas", lambda: pasta)
    achado = telas_mod.resolver_a_tela("20261023T030000Z-autos.json")
    assert achado.is_file()
    assert achado.parent == pasta


def test_o_caminho_inteiro_continua_valendo(tmp_path, monkeypatch):
    from justica_mcp import telas as telas_mod

    pasta = tmp_path / "outra"
    pasta.mkdir()
    arquivo = pasta / "tela.json"
    arquivo.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(telas_mod, "pasta_das_telas", lambda: tmp_path / "telas")
    assert telas_mod.resolver_a_tela(str(arquivo)) == arquivo


def test_aspas_coladas_junto_do_caminho_nao_quebram(tmp_path, monkeypatch):
    """Copiar de uma listagem traz aspas junto com frequencia."""
    from justica_mcp import telas as telas_mod

    pasta = tmp_path / "telas"
    pasta.mkdir()
    (pasta / "tela.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(telas_mod, "pasta_das_telas", lambda: pasta)
    assert telas_mod.resolver_a_tela('"tela.json"').is_file()


def test_sem_tela_gravada_ultima_nao_levanta(tmp_path, monkeypatch):
    """Recusar com recado e o certo; levantar aqui seria rastro de pilha em
    cima de quem so queria olhar uma tela."""
    from justica_mcp import telas as telas_mod

    pasta = tmp_path / "telas"
    pasta.mkdir()
    monkeypatch.setattr(telas_mod, "pasta_das_telas", lambda: pasta)
    assert not telas_mod.resolver_a_tela("ultima").is_file()


def test_quadro_de_outro_servidor_do_MESMO_tribunal_entra():
    """Corrida de 23/10/2026: a Area de Download do PJe do Rio poe o conteudo
    num quadro servido por `pje-frontend-docs.tjrj.jus.br`, enquanto a pagina
    vem de `tjrj.pje.jus.br`. A igualdade exata de servidor descartava o
    quadro, e o relato saia descrevendo so a moldura: 84 elementos, nenhum do
    que importava."""
    from justica_mcp.portal import quadros_do_mesmo_portal

    pagina = _PaginaComQuadrosEmbutidos(
        "https://tjrj.pje.jus.br/1g/AreaDeDownload/listView.seam",
        [_QuadroEmbutido("https://pje-frontend-docs.tjrj.jus.br/#/area-download/")])
    assert len(quadros_do_mesmo_portal(pagina)) == 1


def test_o_dominio_registravel_nao_resolveria_este_caso():
    """Guarda do raciocinio, para a regra nao ser "simplificada" depois:
    `tjrj.pje.jus.br` da `pje.jus.br` e `pje-frontend-docs.tjrj.jus.br` da
    `tjrj.jus.br`. Sao dominios diferentes de verdade, do sistema nacional e
    do tribunal, e ambos legitimos. O que os une e o `.jus.br`."""
    from justica_mcp.portal import do_mesmo_tribunal

    assert do_mesmo_tribunal("https://tjrj.pje.jus.br/x",
                             "https://pje-frontend-docs.tjrj.jus.br/y")
    assert ".".join("tjrj.pje.jus.br".split(".")[-3:]) != ".".join(
        "pje-frontend-docs.tjrj.jus.br".split(".")[-3:])


def test_terceiro_continua_de_fora_mesmo_com_a_regra_mais_larga():
    from justica_mcp.portal import do_mesmo_tribunal

    assert not do_mesmo_tribunal("https://www.tjrj.jus.br/",
                                 "https://www.youtube.com/embed/x")
    assert not do_mesmo_tribunal("https://tjrj.pje.jus.br/x",
                                 "https://cdn.exemplo.com.br/y")
    assert not do_mesmo_tribunal("https://tjrj.pje.jus.br/x",
                                 "https://maljus.br.exemplo.com/y")


def test_pagina_fora_da_justica_volta_a_exigir_o_mesmo_servidor():
    """A regra larga vale entre dois enderecos da Justica. Se a pagina nao for
    `.jus.br`, nada de terceiro entra por tabela."""
    from justica_mcp.portal import do_mesmo_tribunal

    assert do_mesmo_tribunal("https://exemplo.com.br/a", "https://exemplo.com.br/b")
    assert not do_mesmo_tribunal("https://exemplo.com.br/a",
                                 "https://qualquer.jus.br/b")


# ==========================================================================
# QUADRO QUE DESENHA DEPOIS DE CARREGAR
#
# A Area de Download do PJe e um aplicativo Angular dentro de um quadro. Na
# primeira corrida em que o quadro foi enxergado, 23/10/2026, o relato saiu com
# UM botao e nenhum campo: a tela ainda nao tinha sido desenhada.
# ==========================================================================


class _QuadroQueDemora:
    def __init__(self, url, levas):
        self.url = url
        self.levas = list(levas)
        self.consultas = 0

    def query_selector_all(self, _seletor):
        quantos = self.levas[min(self.consultas, len(self.levas) - 1)]
        self.consultas += 1
        return [object()] * quantos


class _PaginaDeQuadroQueDemora:
    def __init__(self, quadro):
        self.url = "https://tjrj.pje.jus.br/1g/AreaDeDownload/listView.seam"
        self.frames = [_QuadroEmbutido(self.url), quadro]
        self.esperas = 0

    def wait_for_timeout(self, _ms):
        self.esperas += 1


def test_espera_o_quadro_desenhar_antes_de_relatar():
    from justica_mcp.portal import esperar_o_quadro_montar

    quadro = _QuadroQueDemora(
        "https://pje-frontend-docs.tjrj.jus.br/#/area-download", [1, 1, 40])
    pagina = _PaginaDeQuadroQueDemora(quadro)
    assert esperar_o_quadro_montar(pagina, segundos=10) is True
    assert pagina.esperas >= 1


def test_quadro_que_continua_vazio_devolve_falso_e_nao_levanta():
    """Tela vazia TAMBEM e informacao: quem chama relata do mesmo jeito."""
    from justica_mcp.portal import esperar_o_quadro_montar

    quadro = _QuadroQueDemora(
        "https://pje-frontend-docs.tjrj.jus.br/#/area-download", [1])
    assert esperar_o_quadro_montar(_PaginaDeQuadroQueDemora(quadro),
                                   segundos=2) is False


def test_a_area_de_download_espera_antes_de_relatar():
    """Guarda de fonte: relatar sem esperar foi o que trouxe '1 botao, 0
    campos' na corrida de 23/10/2026."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._relatar_area_de_download)
    assert fonte.index("esperar_o_quadro_montar") < fonte.index(
        '_relatar_tela(aba, "AREA DE DOWNLOAD DO PJE")')


def test_quadro_vazio_e_DITO_e_nao_escondido():
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._relatar_area_de_download)
    assert "continuou sem conteudo" in fonte


# --------------------------------------------------------------------------
# Campo de senha que devolve marcador no lugar do texto
# --------------------------------------------------------------------------


def test_marcador_repetido_do_tamanho_certo_conta_como_escrito():
    """O eproc da Justica Federal da 2a Regiao declara a senha como campo de
    TEXTO e troca o digitado por marcador, mantendo o comprimento. Em
    23/10/2026 o campo ficou com catorze caracteres, exatamente os catorze
    esperados, e a conferencia exata recusou."""
    from justica_mcp.portal import conferiu_a_escrita

    assert conferiu_a_escrita("•" * 14, "senha_de_14_ca")
    assert conferiu_a_escrita("*" * 8, "12345678")


def test_marcador_de_tamanho_errado_continua_sendo_falha():
    from justica_mcp.portal import conferiu_a_escrita

    assert not conferiu_a_escrita("•" * 9, "senha_de_14_ca")
    assert not conferiu_a_escrita("", "senha_de_14_ca")


def test_campo_cheio_de_espaco_nao_passa_por_mascara():
    """Aceitar espaco seria enviar senha em branco achando que escreveu."""
    from justica_mcp.portal import conferiu_a_escrita, parece_mascarado

    assert not parece_mascarado("   ")
    assert not conferiu_a_escrita(" " * 14, "senha_de_14_ca")


def test_letra_ou_digito_repetido_nao_e_mascara():
    from justica_mcp.portal import parece_mascarado

    assert not parece_mascarado("aaaa")
    assert not parece_mascarado("0000")


def test_conteudo_diferente_e_variado_continua_recusado():
    """Mascara e UM caractere repetido. Texto variado e outra coisa no campo."""
    from justica_mcp.portal import conferiu_a_escrita

    assert not conferiu_a_escrita("outra_coisa_14", "senha_de_14_ca")


def test_a_senha_certa_continua_passando_pela_igualdade_exata():
    from justica_mcp.portal import conferiu_a_escrita

    assert conferiu_a_escrita("senha_de_14_ca", "senha_de_14_ca")
    assert not conferiu_a_escrita("senha_de_14_cb", "senha_de_14_ca")


def test_a_conferencia_e_usada_nas_duas_tentativas_de_escrita():
    """Guarda de fonte: conferir so depois da digitacao faria o `fill`, que
    funciona, cair sempre na digitacao tecla a tecla."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.preencher_conferindo)
    assert fonte.count("conferiu_a_escrita(") == 2
    assert "mesmo_conteudo(" not in fonte


# --------------------------------------------------------------------------
# O grau e o destino, ditos ANTES de gastar a credencial
# --------------------------------------------------------------------------


def test_anfitriao_de_devolve_so_o_servidor():
    from justica_mcp.portal import anfitriao_de

    assert anfitriao_de(
        "https://eproc.trf2.jus.br/eproc/index.php?x=1") == "eproc.trf2.jus.br"
    assert anfitriao_de("") == "(endereco sem servidor)"


def test_a_consulta_diz_o_grau_e_o_destino_antes_de_autenticar():
    """Guarda de fonte: os dois ja eram sabidos e nenhum era dito.

    Em 23/10/2026 um processo de segunda instancia da Justica Federal da 2a
    Regiao foi consultado no portal da PRIMEIRA, porque a chave do `.env`
    chamava-se TRF2 e guardava o endereco da secao judiciaria. A autenticacao
    foi gasta antes de alguem notar.
    """
    import inspect

    from justica_mcp import portal

    fonte = fonte_da_consulta()
    assert "numero.grau_nome" in fonte
    assert "anfitriao_de(url)" in fonte
    # E tem de vir antes do bloco que roda ja dentro do navegador.
    assert fonte.index("anfitriao_de(url)") < fonte.index(
        "def depois(pagina, guarda, estado_local, identidade):")


def test_o_grau_sai_da_origem_do_numero():
    from justica_mcp.core.cnj import parse_numero

    segunda = parse_numero("5000001-91.2026.4.02.0000")
    assert segunda.grau == 2
    assert segunda.grau_nome == "segunda instancia"
    primeira = parse_numero("0809090-88.2023.8.19.0001")
    assert primeira.grau == 1
    assert primeira.grau_nome == "primeira instancia"


# --------------------------------------------------------------------------
# O botao de Download Completo tem mais de um identificador
# --------------------------------------------------------------------------


class _PaginaComBotoes:
    """Pagina de mentira que so conhece os seletores que lhe foram dados."""

    def __init__(self, visiveis):
        self.visiveis = dict(visiveis)
        self.viewport_size = {"width": 1280, "height": 720}
        self.url = "https://eproc.trf2.jus.br/eproc/controlador.php"

    def query_selector_all(self, seletor):
        achado = self.visiveis.get(seletor)
        return [achado] if achado is not None else []


def test_o_botao_da_integra_e_achado_pelo_sufixo_de_cada_instalacao():
    """Cada instalacao do eproc carrega o sufixo do tribunal que a originou.

    `RS` foi lido no eproc do Rio de Janeiro em 05/10/2026; `TRF4` no eproc de
    segunda instancia do Tribunal Regional Federal da 2a Regiao em 23/10/2026.
    Supor que o segundo seria igual ao primeiro fez a consulta terminar sem
    arquivo, com o botao desenhado na tela.
    """
    from justica_mcp.portal import achar_botao_da_integra

    alvo = _El(True, _caixa(10, 200), "download-completo")
    seletor, botao = achar_botao_da_integra(
        _PaginaComBotoes({"#btnDownloadCompletoTRF4": alvo}))
    assert seletor == "#btnDownloadCompletoTRF4"
    assert botao is alvo

    seletor, botao = achar_botao_da_integra(
        _PaginaComBotoes({"#btnDownloadCompletoRS": alvo}))
    assert seletor == "#btnDownloadCompletoRS"


def test_sem_nenhum_dos_botoes_a_busca_devolve_vazio():
    from justica_mcp.portal import achar_botao_da_integra

    assert achar_botao_da_integra(_PaginaComBotoes({})) == (None, None)


def test_a_trava_autoriza_o_seletor_que_sera_clicado():
    """Guarda de fonte: autorizar um seletor e clicar em outro e autorizacao
    de mentira. O seletor volta junto da busca por isso."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._fluxo_do_botao_de_copia)
    assert "seletores_clicaveis=(seletor,)" in fonte
    assert "pode_executar(Acao.CLICAR, seletor" in fonte
    assert "BOTAO_INTEGRA" not in fonte


def test_todos_os_seletores_da_integra_foram_lidos_de_tela_real():
    """Guarda: a lista nao cresce por deducao de sigla de tribunal."""
    from justica_mcp.portal import BOTOES_DA_INTEGRA

    assert BOTOES_DA_INTEGRA == (
        "#btnDownloadCompletoRS",
        "#btnDownloadCompletoTRF4",
    )


# --------------------------------------------------------------------------
# "Consulta nao concluida (codigo 1)" nao diz nada a ninguem.
#
# `autenticar` explica por escrito cada recusa ANTES do login: credencial
# ausente, sem semente e sem janela, teto atingido, sistema sem seletor. Todas
# essas explicacoes vao para o ERRO PADRAO. A consulta estruturada capturava
# so a saida padrao, entao elas se perdiam. Em 26/10/2026 o texto inutil
# apareceu tres vezes no mesmo dia.

def test_a_explicacao_do_erro_padrao_vira_a_mensagem():
    from justica_mcp.portal import _porque_parou

    erro = ("\n  [PARADO] Sem semente e sem janela, nao ha a quem perguntar.\n"
            "  Rode pela linha de comando, sem --oculto.\n")
    texto = _porque_parou(erro, "", 1)
    assert "Sem semente" in texto
    assert "A consulta parou" in texto


def test_a_explicacao_da_saida_padrao_tambem_vira_mensagem():
    """O defeito de 27/10/2026.

    A consulta devolveu "o programa nao explicou por que" sobre uma recusa
    que ESTAVA explicada, na saida padrao, que era capturada e descartada.
    `autenticar` escreve ora num canal, ora no outro, sem convencao.
    """
    from justica_mcp.portal import _porque_parou

    saida = ("AUTENTICACAO COMPLETA\n"
             "Endereco: https://exemplo\n"
             "Credencial: TJRJ/dcp (lida do cofre, nunca impressa)\n"
             "  [PARADO] A tela de entrada do sistema nunca foi lida.\n")
    texto = _porque_parou("", saida, 1)
    assert "[PARADO]" in texto
    assert "nunca foi lida" in texto
    # O banner e o endereco nao entram: sao progresso, nao explicacao.
    assert "AUTENTICACAO COMPLETA" not in texto


def test_sem_marca_as_ultimas_linhas_sao_a_aposta():
    """A explicacao vem imediatamente antes de o programa desistir."""
    from justica_mcp.portal import _porque_parou

    texto = _porque_parou("", "primeira\nsegunda\nterceira\nquarta\nquinta", 1)
    assert texto.endswith("terceira quarta quinta")
    assert "primeira" not in texto


def test_sem_nada_escrito_o_texto_admite_que_nao_sabe():
    from justica_mcp.portal import _porque_parou

    texto = _porque_parou("", "", 1)
    assert "nao escreveu nada" in texto
    assert "codigo 1" in texto


def test_o_erro_padrao_tem_precedencia_sobre_a_saida():
    from justica_mcp.portal import _porque_parou

    texto = _porque_parou("  [PARADO] motivo do erro padrao\n",
                          "  [PARADO] motivo da saida\n", 1)
    assert "erro padrao" in texto
    assert "da saida" not in texto


def test_so_as_primeiras_linhas_entram():
    # O resto costuma ser instrucao de linha de comando, que nao ajuda quem
    # pediu pelo Claude.
    from justica_mcp.portal import _porque_parou

    erro = "\n".join(f"linha {i}" for i in range(1, 9))
    texto = _porque_parou(erro, "", 1)
    assert "linha 3" in texto
    assert "linha 4" not in texto


# --------------------------------------------------------------------------
# O solicitante precisa chegar na auditoria da consulta autenticada.
#
# Com credencial compartilhada, o portal do tribunal nao distingue quem
# consultou: a unica resposta possivel a "quem fez este acesso" esta no
# registro local. Em 26/10/2026 o campo saia em branco justamente na
# ferramenta que toca o tribunal, enquanto as demais ja o gravavam.

def test_a_consulta_estruturada_aceita_e_repassa_o_solicitante():
    import inspect

    from justica_mcp.portal import consultar_processo_estruturado

    assinatura = inspect.signature(consultar_processo_estruturado)
    assert "solicitante" in assinatura.parameters

    fonte = inspect.getsource(consultar_processo_estruturado)
    assert "solicitante=solicitante" in fonte, (
        "o solicitante precisa chegar ao registro de auditoria, e nao so "
        "existir na assinatura"
    )


def test_toda_ferramenta_que_toca_o_tribunal_grava_o_solicitante():
    """Guarda de fonte contra a reincidencia.

    Vale para as ferramentas que AUTENTICAM ou pedem download: sao elas que
    deixam rastro no tribunal e sobre as quais alguem pode perguntar, um dia,
    quem fez o acesso.
    """
    import re
    from pathlib import Path

    fonte = (Path(__file__).resolve().parent.parent
             / "src" / "justica_mcp" / "tools.py").read_text(encoding="utf-8")
    acoes = ("consulta_processo_autenticada", "baixar_autos", "sondar_sistemas")
    for trecho in re.findall(r"_estado\.registrar\((.*?)\)\n", fonte, re.DOTALL):
        achado = re.search(r'acao="([^"]+)"', trecho)
        if achado and achado.group(1) in acoes:
            assert "solicitante" in trecho, (
                f"a acao {achado.group(1)} grava sem solicitante")


# --------------------------------------------------------------------------
# O seletor de login vem do SISTEMA, e nao do eproc.
#
# Causa-raiz da consulta autenticada que falhou o dia inteiro em 26 e
# 27/10/2026 com "campo de usuario nao encontrado". `autenticar` nascia com
# os seletores do eproc como padrao. A linha de comando nao sentia, porque
# `completar_seletores` preenche pelo sistema antes de chamar; a ferramenta
# do servidor chamava direto e procurava `#txtUsuario` no Portal de
# Servicos, cuja tela usa `#usuario`.
#
# O download funcionava na mesma hora, no mesmo portal, com a mesma
# credencial: ele passa pela linha de comando. Foi esse contraste, visto na
# auditoria, que apontou o defeito.

def test_autenticar_nao_tem_mais_seletor_de_eproc_como_padrao():
    import inspect

    from justica_mcp.portal import autenticar

    from justica_mcp.portal import ensaiar_login

    parametros = list(inspect.signature(autenticar).parameters.items())
    parametros += list(inspect.signature(ensaiar_login).parameters.items())
    for nome, p in parametros:
        if nome.startswith(("campo_", "botao_")):
            assert p.default is None, (
                f"{nome} voltou a ter padrao fixo: qualquer valor aqui vale "
                "para TODOS os sistemas, e foi assim que o eproc virou padrao "
                "do Portal de Servicos")


def test_cada_sistema_tem_o_proprio_campo_de_usuario():
    from justica_mcp.portal import SELETORES_POR_SISTEMA, seletores_do_sistema

    usuarios = {s: seletores_do_sistema(s)["campo_usuario"]
                for s in SELETORES_POR_SISTEMA}
    # Se todos fossem iguais, o defeito nao teria como aparecer, e este teste
    # nao estaria guardando nada.
    assert len(set(usuarios.values())) > 1, usuarios
    assert usuarios["dcp"] != usuarios["eproc"]


def test_a_consulta_do_servidor_nao_passa_seletor_e_por_isso_depende_da_tabela():
    """Guarda do contrato entre os dois.

    A consulta estruturada chama `autenticar` sem seletor nenhum. Isso so e
    correto enquanto `autenticar` resolver pela tabela do sistema. Mudando um
    dos dois sem o outro, volta o defeito.
    """
    import inspect

    from justica_mcp.portal import autenticar, consultar_processo_estruturado

    chamada = inspect.getsource(consultar_processo_estruturado)
    assert "campo_usuario" not in chamada
    assert "seletores_do_sistema" in inspect.getsource(autenticar)


# --------------------------------------------------------------------------
# A consulta do servidor grava a tela.
#
# Em 27/10/2026 a leitura do registro de segundo grau devolveu "1 rotulo, 0
# movimentacoes" e nao deixou nada no disco. Uma autenticacao paga, um leitor
# que nao reconheceu a pagina, e nenhuma prova do que havia nela: a pergunta
# seguinte custaria outra autenticacao. A varredura de sistemas ja ligava a
# gravacao por conta propria; aqui faltava.

def test_a_consulta_do_servidor_liga_a_gravacao_da_tela():
    import inspect

    from justica_mcp.portal import consultar_processo_estruturado

    fonte = inspect.getsource(consultar_processo_estruturado)
    assert "ligar_gravacao()" in fonte, (
        "sem gravar a tela, um leitor que nao reconhece a pagina nao deixa "
        "prova nenhuma, e investigar custa outra autenticacao")
    # E tem de ligar ANTES de autenticar, senao a tela do login e a da busca
    # ja se perderam quando a leitura falha.
    assert fonte.index("ligar_gravacao()") < fonte.index("codigo = autenticar(")


# --------------------------------------------------------------------------
# A consulta gravada e alcancavel sem autenticar de novo.
#
# Em 27/10/2026 uma consulta autenticada foi paga, executou, leu a tela e
# gravou o resultado, e mesmo assim ninguem o viu: a entrega passou de
# sessenta segundos e a chamada foi encerrada antes. O dado estava no disco o
# tempo todo, e nao havia como alcanca-lo sem pagar outra autenticacao.

def test_consultas_gravadas_vem_da_mais_nova_para_a_mais_velha(tmp_path, monkeypatch):
    import time

    from justica_mcp.core import estado as mod_estado
    from justica_mcp.portal import consultas_gravadas

    monkeypatch.setattr(mod_estado, "diretorio_estado", lambda: tmp_path)
    pasta = tmp_path / "consultas"
    pasta.mkdir()
    for nome in ("00000018620138190078-20261026T000000Z.json",
                 "00000018620138190078-20261027T000000Z.json"):
        (pasta / nome).write_text("{}", encoding="utf-8")
        time.sleep(0.01)

    achados = consultas_gravadas("00000018620138190078")
    assert len(achados) == 2
    assert achados[0].name.endswith("20261027T000000Z.json")


def test_processo_sem_consulta_devolve_lista_vazia(tmp_path, monkeypatch):
    from justica_mcp.core import estado as mod_estado
    from justica_mcp.portal import consultas_gravadas

    monkeypatch.setattr(mod_estado, "diretorio_estado", lambda: tmp_path)
    assert consultas_gravadas("00000000000000000000") == []


def test_o_numero_de_um_processo_nao_traz_o_de_outro(tmp_path, monkeypatch):
    from justica_mcp.core import estado as mod_estado
    from justica_mcp.portal import consultas_gravadas

    monkeypatch.setattr(mod_estado, "diretorio_estado", lambda: tmp_path)
    pasta = tmp_path / "consultas"
    pasta.mkdir()
    (pasta / "00111111120158190001-20261027T000000Z.json").write_text(
        "{}", encoding="utf-8")
    assert consultas_gravadas("00222222220168190002") == []


# ---------------------------------------------------------------------------
# O grau no Portal de Servicos esta na LINHA, nao no numero
#
# Medido na consulta de 27/10/2026: um unico numero devolveu cinco linhas, e
# cada uma e o processo numa instancia diferente, com historico proprio. O
# operador pediu `--grau 2`, recebeu a linha 1, que e de primeiro grau, e a
# autenticacao foi gasta sem tocar no segundo grau.
# ---------------------------------------------------------------------------

class _ConfigSemSegundoGrau:
    rotulo = "TJRJ / dcp"
    url = "https://exemplo/"
    perfil = None
    processo_teste = "0000001-02.2020.8.19.0001"
    processo_teste_2g = None


class _ArgsDeTeste:
    def __init__(self, grau):
        self.tribunal = "tjrj"
        self.sistema = "dcp"
        self.url = ""
        self.perfil = None
        self.processo = []
        self.grau = grau


def _completar(monkeypatch, grau):
    from justica_mcp import portal

    monkeypatch.setattr(portal, "config_portal",
                        lambda *_a, **_k: _ConfigSemSegundoGrau())
    args = _ArgsDeTeste(grau)
    portal._do_ambiente(args)
    return args


def test_a_recaida_para_o_primeiro_grau_e_dita(monkeypatch, capsys):
    """As duas frases vinham do mesmo programa, na mesma execucao, e se
    contradiziam: 'Processo vindo do .env (2º grau)' e, tres linhas abaixo,
    'Processo de primeira instancia'."""
    _completar(monkeypatch, grau=2)
    saida = capsys.readouterr().out
    assert "(2º grau)" not in saida
    assert "(1º grau)" in saida
    assert "NAO ha processo de teste de segundo grau" in saida


def test_sem_recaida_o_rotulo_nao_avisa_nada(monkeypatch, capsys):
    _completar(monkeypatch, grau=1)
    saida = capsys.readouterr().out
    assert "(1º grau)" in saida
    assert "ATENCAO" not in saida


def test_o_processo_entra_mesmo_com_a_recaida(monkeypatch):
    """Avisar nao e recusar: a consulta segue, so que dizendo o que usou."""
    args = _completar(monkeypatch, grau=2)
    assert args.processo == ["0000001-02.2020.8.19.0001"]


# ---------------------------------------------------------------------------
# O relatorio de estrutura mostra a tabela de documentos
#
# Em 27/10/2026 a leitura da tabela de documentos do segundo grau passou a
# funcionar e este relatorio nao a mostrava: o dado era gravado no arquivo e
# nao chegava a quem precisava dele. Mesmo defeito de familia que o projeto
# vinha consertando no mesmo dia.
# ---------------------------------------------------------------------------

def _consulta_gravada(tmp_path, documentos):
    import json

    arquivo = tmp_path / "consulta.json"
    arquivo.write_text(json.dumps({
        "totais": {"principais": 30, "partes": 4, "mandados": 0,
                   "movimentacoes": 12, "documentos_listados": 8},
        "leitura": {"tela_do_processo_confirmada": True,
                    "endereco_do_quadro": "/ejud/ConsultaProcesso.aspx",
                    "todos_os_movimentos": "o botao nao existe nesta tela",
                    "paginas_de_movimentacao": "a tela nao tem paginacao",
                    "conferido": {}},
        "estrutura": {
            "tabelas": [], "familias": {}, "rotulos_candidatos": [],
            "secoes": [], "botoes": [], "rotulos_lidos": [],
            "diagnostico_dos_blocos": {}, "caixas_de_movimentacao": [],
            "componentes_de_movimento": 0,
            "colunas_dos_documentos": documentos,
            "fora_da_tabela_de_documentos": 4,
        },
    }), encoding="utf-8")
    return str(arquivo)


def test_a_estrutura_mostra_de_onde_veio_a_data(tmp_path, capsys):
    from justica_mcp.portal import mostrar_estrutura

    caminho = _consulta_gravada(tmp_path, [{
        "id": "", "classe": "", "linhas_lidas": 8, "documentos": 8,
        "linhas_sem_documento": 0,
        "de_onde_veio_a_data": {"antes": 8, "depois": 0, "celula_irma": 0,
                                "nao_achada": 0},
        "cabecalhos": [], "forma_por_coluna": {"0": {"documento": 1}},
    }])
    assert mostrar_estrutura(caminho) == 0
    saida = capsys.readouterr().out
    assert "TABELA DE DOCUMENTOS (1)" in saida
    assert "documentos=8" in saida
    assert "antes=8" in saida
    assert "ANDAMENTOS FORA DA TABELA DE DOCUMENTOS: 4" in saida
    assert "documentos_listados=8" in saida


def test_sem_data_nenhuma_o_relatorio_diz_isso(tmp_path, capsys):
    """O caso que importa diagnosticar: os documentos foram achados e as
    datas nao. Sem esta linha, 'oito documentos' pareceria sucesso."""
    from justica_mcp.portal import mostrar_estrutura

    caminho = _consulta_gravada(tmp_path, [{
        "id": "", "classe": "", "linhas_lidas": 8, "documentos": 8,
        "linhas_sem_documento": 0,
        "de_onde_veio_a_data": {"antes": 0, "depois": 0, "celula_irma": 0,
                                "nao_achada": 8},
        "cabecalhos": [], "forma_por_coluna": {},
    }])
    assert mostrar_estrutura(caminho) == 0
    saida = capsys.readouterr().out
    assert "nao_achada=8" in saida


def test_tela_sem_tabela_de_documentos_diz_que_nao_tem(tmp_path, capsys):
    from justica_mcp.portal import mostrar_estrutura

    assert mostrar_estrutura(_consulta_gravada(tmp_path, [])) == 0
    saida = capsys.readouterr().out
    assert "TABELA DE DOCUMENTOS (0)" in saida
    assert "esta tela nao tem ancora de documento" in saida


def test_a_estrutura_conta_as_movimentacoes_por_origem(tmp_path, capsys):
    """A origem e o unico jeito de saber se os andamentos que vieram de fora
    da tabela de documentos sao andamento mesmo ou campo da capa lido como
    tal: na tela do segundo grau a capa tem 'Data do Movimento:', 'Data da
    Sessao:' e 'Data da Publicacao:', e linha de duas celulas com data numa
    delas e exatamente o que a segunda passada generica procura."""
    import json

    from justica_mcp.portal import mostrar_estrutura

    arquivo = tmp_path / "consulta.json"
    arquivo.write_text(json.dumps({
        "totais": {"movimentacoes": 3},
        "leitura": {"conferido": {}},
        "estrutura": {"tabelas": [], "familias": {}, "colunas_dos_documentos": [],
                      "fora_da_tabela_de_documentos": 1,
                      "movimentacoes_por_origem": {
                          "tabela de documentos do segundo grau, data depois": 2,
                          "celula de data na tabela sem id": 1}},
        # O conteudo esta no arquivo e o relatorio NAO pode toca-lo: e isso
        # que a guarda `test_estrutura_nao_abre_navegador_nem_exige_tribunal`
        # exige, e e por le-lo que ela me barrou em 27/10/2026.
        "movimentacoes": [
            {"data": "19/09/2026", "descricao": "Acordao",
             "origem": "tabela de documentos do segundo grau, data depois"},
            {"data": "12/09/2026", "descricao": "Despacho",
             "origem": "tabela de documentos do segundo grau, data depois"},
            {"data": "01/08/2026", "descricao": "alguma coisa",
             "origem": "celula de data na tabela sem id"},
        ],
    }), encoding="utf-8")
    assert mostrar_estrutura(str(arquivo)) == 0
    saida = capsys.readouterr().out
    assert "MOVIMENTACOES POR ORIGEM (2)" in saida
    assert "x2" in saida
    assert "celula de data na tabela sem id" in saida
    # A descricao e dado de cliente e NAO entra neste relatorio.
    assert "Acordao" not in saida
    assert "alguma coisa" not in saida


# ---------------------------------------------------------------------------
# A ressalva da capa nao pode sumir quando a capa passa
#
# Em 28/10/2026, assim que o veredicto da capa passou a olhar para o que foi
# lido e a capa foi reconhecida, a ressalva desapareceu do relatorio: ele
# passou a dizer "conferido contra a tela real: ... principais" e nada mais.
# Isso se le como "os valores foram conferidos", que e afirmacao maior do que
# a que se pode fazer. Para quem decide prazo, "os rotulos batem" e "os
# valores foram conferidos" nao sao a mesma frase.
# ---------------------------------------------------------------------------

def _consulta_com_capa(tmp_path, reconhecida):
    import json

    from justica_mcp.dcp import veredicto_da_capa

    principais = ({"Classe": "x", "Assunto": "y", "Relator": "z"}
                  if reconhecida else {"Destinatario": "x"})
    arquivo = tmp_path / "consulta.json"
    arquivo.write_text(json.dumps({
        "totais": {"movimentacoes": 8},
        "leitura": {
            "conferido": {"partes": True, "mandados": True,
                          "movimentacoes": True,
                          "principais": veredicto_da_capa(principais)[0]},
            "o_que_nao_foi_conferido": veredicto_da_capa(principais)[1],
        },
        "estrutura": {"tabelas": [], "familias": {}},
    }), encoding="utf-8")
    return str(arquivo)


def test_a_ressalva_da_capa_sai_mesmo_quando_ela_e_reconhecida(tmp_path, capsys):
    from justica_mcp.portal import mostrar_estrutura

    assert mostrar_estrutura(_consulta_com_capa(tmp_path, True)) == 0
    saida = capsys.readouterr().out
    assert "principais" in saida
    assert "ROTULOS foram reconhecidos" in saida
    assert "VALORES continuam vindo da leitura" in saida


def test_a_bandeira_diz_que_e_a_regra_e_nao_o_valor(tmp_path, capsys):
    from justica_mcp.portal import mostrar_estrutura

    assert mostrar_estrutura(_consulta_com_capa(tmp_path, True)) == 0
    saida = capsys.readouterr().out
    assert "regra de leitura conferida contra a tela real" in saida
    assert "nao os valores" in saida
    # O rotulo antigo afirmava mais do que se podia afirmar.
    assert "  conferido contra a tela real:" not in saida


def test_a_recusa_da_capa_continua_saindo(tmp_path, capsys):
    from justica_mcp.portal import mostrar_estrutura

    assert mostrar_estrutura(_consulta_com_capa(tmp_path, False)) == 0
    saida = capsys.readouterr().out
    assert "REGRA NAO CONFERIDA: principais" in saida
    assert "Nao use `principais` como capa" in saida


# ---------------------------------------------------------------------------
# `estrutura --arquivo ultima`
#
# O comando `tela` aceita `ultima` desde 23/10/2026; `estrutura` nao aceitava.
# Em 28/10/2026 a diferenca cobrou: a instrucao trazia um marcador de texto
# para ser substituido, `<o arquivo que a consulta imprimir>`, e ele foi
# colado como estava. Terceira vez neste projeto, sempre do mesmo jeito.
# ---------------------------------------------------------------------------

def _consultas_em(tmp_path, monkeypatch, nomes):
    import json

    from justica_mcp import portal

    pasta = tmp_path / "consultas"
    pasta.mkdir(parents=True)
    import os
    import time

    for i, nome in enumerate(nomes):
        arquivo = pasta / nome
        arquivo.write_text(json.dumps({
            "totais": {}, "leitura": {"conferido": {}},
            "estrutura": {"tabelas": [], "familias": {}},
        }), encoding="utf-8")
        # Datas de arquivo distintas, para `ultima` ter o que ordenar.
        os.utime(arquivo, (time.time() + i, time.time() + i))
    monkeypatch.setattr(portal, "diretorio_estado", lambda: tmp_path,
                        raising=False)
    import justica_mcp.core.estado as estado

    monkeypatch.setattr(estado, "diretorio_estado", lambda: tmp_path)
    return pasta


def test_ultima_escolhe_a_consulta_mais_recente(tmp_path, monkeypatch):
    from justica_mcp.portal import resolver_a_consulta

    pasta = _consultas_em(tmp_path, monkeypatch,
                          ["a-20261027T000000Z.json", "b-20261028T000000Z.json"])
    assert resolver_a_consulta("ultima") == pasta / "b-20261028T000000Z.json"


def test_o_nome_solto_e_procurado_na_pasta(tmp_path, monkeypatch):
    from justica_mcp.portal import resolver_a_consulta

    pasta = _consultas_em(tmp_path, monkeypatch, ["a-20261027T000000Z.json"])
    assert (resolver_a_consulta("a-20261027T000000Z.json")
            == pasta / "a-20261027T000000Z.json")


def test_o_marcador_colado_nao_derruba_o_comando(tmp_path, monkeypatch, capsys):
    """Marcador em linha de comando e erro a espera: a linha PARECE pronta."""
    from justica_mcp.portal import mostrar_estrutura

    _consultas_em(tmp_path, monkeypatch, ["a-20261027T000000Z.json"])
    assert mostrar_estrutura("<o arquivo que a consulta imprimir>") == 1
    assert "Confira o caminho" in capsys.readouterr().err


def test_sem_consulta_nenhuma_ultima_nao_estoura(tmp_path, monkeypatch):
    from justica_mcp.portal import resolver_a_consulta

    _consultas_em(tmp_path, monkeypatch, [])
    assert resolver_a_consulta("ultima").name == "nenhuma-consulta-gravada.json"


def test_a_estrutura_mostra_os_blocos_de_fase(tmp_path, capsys):
    """Terceira vez nesta semana que um dado e gravado e nao chega a quem
    precisa dele. Sem esta linha nao da para saber quantos movimentos
    trouxeram data de publicacao, que e a data que conta para prazo."""
    import json

    from justica_mcp.portal import mostrar_estrutura

    arquivo = tmp_path / "consulta.json"
    arquivo.write_text(json.dumps({
        "totais": {"movimentacoes": 53},
        "leitura": {"conferido": {}},
        "estrutura": {
            "tabelas": [], "familias": {},
            "fases_da_capa": {"blocos": 54, "nome_da_fase": 53,
                              "descricao_depois": 0,
                              "com_data_de_publicacao": 8,
                              "sem_nome_descartados": 1, "sem_data": 0},
        },
    }), encoding="utf-8")
    assert mostrar_estrutura(str(arquivo)) == 0
    saida = capsys.readouterr().out
    assert "BLOCOS DE FASE:" in saida
    assert "com_data_de_publicacao: 8" in saida
    assert "sem_nome_descartados: 1" in saida


def test_sem_blocos_de_fase_a_secao_nao_aparece(tmp_path, capsys):
    import json

    from justica_mcp.portal import mostrar_estrutura

    arquivo = tmp_path / "consulta.json"
    arquivo.write_text(json.dumps({
        "totais": {}, "leitura": {"conferido": {}},
        "estrutura": {"tabelas": [], "familias": {}},
    }), encoding="utf-8")
    assert mostrar_estrutura(str(arquivo)) == 0
    assert "BLOCOS DE FASE:" not in capsys.readouterr().out


def test_o_relato_diz_de_que_lista_os_numeros_falam(tmp_path, capsys):
    """`com_data_de_publicacao: 0` com `blocos: 4` numa consulta de 53 falava
    so da ultima pagina, e dava a entender que o conserto do rotulo nao tinha
    funcionado."""
    import json

    from justica_mcp.portal import mostrar_estrutura

    arquivo = tmp_path / "consulta.json"
    arquivo.write_text(json.dumps({
        "totais": {}, "leitura": {"conferido": {}},
        "estrutura": {"tabelas": [], "familias": {},
                      "fases_da_capa": {"blocos": 4,
                                        "com_data_de_publicacao": 0}},
    }), encoding="utf-8")
    assert mostrar_estrutura(str(arquivo)) == 0
    assert "ULTIMA tela lida" in capsys.readouterr().out

    arquivo.write_text(json.dumps({
        "totais": {}, "leitura": {"conferido": {}},
        "estrutura": {"tabelas": [], "familias": {},
                      "fases_da_capa": {"blocos": 53,
                                        "com_data_de_publicacao": 8,
                                        "contado_na_lista_inteira": True}},
    }), encoding="utf-8")
    assert mostrar_estrutura(str(arquivo)) == 0
    saida = capsys.readouterr().out
    assert "contados na lista inteira" in saida
    assert "com_data_de_publicacao: 8" in saida


# ==========================================================================
# A ressalva de leitura nomeia os blocos, e nao a tela inteira
#
# Ate 29/10/2026 a observacao da consulta autenticada dizia "a capa E AS
# MOVIMENTACOES foram lidas pela estrutura da pagina", enquanto o dado que ela
# acompanha registra `leitura.conferido.movimentacoes: True`. As movimentacoes
# do Portal de Servicos sao lidas por cabecalho e rotulo conferidos na tela
# real desde 13/10/2026, e `tools.py` nunca lia esse detalhamento: o texto
# contradizia o dado ao lado.
#
# Duvida a mais nao e cautela a mais. O advogado que desconfia de tudo confere
# tudo de novo na mao, e o conector deixa de servir para o que foi feito.
# ==========================================================================

def test_a_ressalva_nomeia_so_o_bloco_nao_conferido():
    from justica_mcp.tools import ressalva_da_leitura

    texto = ressalva_da_leitura({"conferido": {
        "principais": False, "partes": True,
        "mandados": True, "movimentacoes": True,
    }})
    assert "capa" in texto
    assert "movimentacoes" not in texto, (
        "as movimentacoes SAO conferidas; dize-las nao conferidas lanca "
        "duvida sobre o bloco mais usado da resposta")
    assert "O restante da resposta foi conferido" in texto


def test_a_ressalva_junta_varios_blocos_sem_quebrar_a_frase():
    from justica_mcp.tools import ressalva_da_leitura

    texto = ressalva_da_leitura({"conferido": {
        "principais": False, "partes": False,
        "mandados": True, "movimentacoes": True,
    }})
    assert "capa e partes" in texto


def test_sem_detalhamento_a_ressalva_volta_a_ser_da_tela_inteira():
    """Nomear exige saber. Sem `conferido`, a leitura honesta de 'nao sei
    quais blocos' e avisar de tudo, e nao escolher um bloco ao acaso."""
    from justica_mcp.tools import ressalva_da_leitura

    for vazio in ({}, {"conferido": {}}, {"conferido": None}):
        texto = ressalva_da_leitura(vazio)
        assert "Trate como leitura nao conferida" in texto
        assert "O que NAO foi conferido" not in texto


def test_a_ressalva_sai_do_dado_que_o_dcp_realmente_monta():
    """O teste acima usa um `conferido` escrito a mao. Este amarra a regra ao
    dado de verdade: o molde do DCP marca partes, mandados e movimentacoes
    como conferidos, e so a capa como nao conferida.

    Se um dia isso mudar, a ressalva muda junto e este teste mostra onde."""
    from justica_mcp.dcp import _leitura_vazia
    from justica_mcp.tools import ressalva_da_leitura

    leitura = _leitura_vazia()["leitura"]
    assert leitura["conferido"] == {
        "partes": True, "mandados": True,
        "movimentacoes": True, "principais": False,
    }
    texto = ressalva_da_leitura(leitura)
    assert "capa" in texto
    assert "partes" not in texto
    assert "mandados" not in texto
    assert "movimentacoes" not in texto


# ==========================================================================
# O arquivo PRONTO vem antes de qualquer clique
#
# Relatado em campo em 30/10/2026, com oito processos do eproc parados. A tela
# ja mostrava os links "BAIXAR ARQUIVO", e mesmo assim nenhum arquivo vinha. O
# relato da extensao descrevia o que acontecia: ela clicava em "Download
# Completo" e desistia depois de oito segundos.
#
# A causa e de ORDEM, e nao de seletor. Em `_integra_pelo_acesso`:
#
#   1. achava o botao "Download Completo" na PAGINA DE CIMA  -> achava
#   2. clicava e esperava TETO_DO_DOWNLOAD_DIRETO (8s)
#   3. so entao procurava as partes prontas, e na PAGINA DE CIMA
#
# Os links prontos ficam na tela de geracao, que e `janela`: o quadro embutido
# ou a aba nova. A busca acontecia no documento errado, e depois de clicar.
#
# Duas razoes para procurar ANTES:
#
#   - olhar e de graca e instantaneo; clicar pode custar horas de fila;
#   - o proprio codigo se recusa a clicar em "forcar nova geracao" porque isso
#     DESCARTA o arquivo pronto. Se o botao de Download Completo fizer o mesmo,
#     cada tentativa estava jogando fora o trabalho do tribunal. Nao da para
#     verificar isso daqui, e a ordem certa torna a pergunta irrelevante.
# ==========================================================================

def test_o_arquivo_pronto_e_recolhido_antes_de_clicar_no_botao(tmp_path, monkeypatch):
    """O NUCLEO do defeito de 30/10/2026."""
    from justica_mcp import portal

    quadro = _TelaDePartes()                      # a tela de geracao, com as partes
    de_cima = _TelaDePartes(com_partes=False)     # a pagina de cima, sem elas

    cliques = []
    monkeypatch.setattr(portal, "achar_botao_da_integra",
                        lambda p: ("#btnDownloadCompletoRS", _BotaoQueAnota(cliques)))
    monkeypatch.setattr(portal, "quadro_da_integra", lambda p: quadro)
    monkeypatch.setattr(portal, "_assentar", lambda *a, **kw: None)
    monkeypatch.setattr(portal, "_mensagens_de_erro", lambda p: [])
    monkeypatch.setattr(portal, "_responder_segundo_fator",
                        lambda *a, **kw: True)

    gravados = portal._integra_pelo_acesso(
        de_cima, _guarda_que_baixa(), _AcessoFalso(), tmp_path, "123",
        _IdentidadeDoEproc(), 5)

    assert len(gravados) == 2, "as partes prontas nao foram recolhidas"
    assert cliques == [], (
        "o botao de Download Completo foi clicado com o arquivo ja pronto na "
        "tela; clicar pode descartar o arquivo e devolver o processo para a fila")


def test_sem_arquivo_pronto_o_botao_continua_sendo_usado(tmp_path, monkeypatch):
    """A inversao nao pode desligar o caminho normal: quando nao ha nada
    pronto, pedir a geracao continua sendo o que se faz."""
    from justica_mcp import portal

    vazia = _TelaDePartes(com_partes=False)
    cliques = []
    monkeypatch.setattr(portal, "achar_botao_da_integra",
                        lambda p: ("#btnDownloadCompletoRS", _BotaoQueAnota(cliques)))
    monkeypatch.setattr(portal, "quadro_da_integra", lambda p: vazia)
    monkeypatch.setattr(portal, "_assentar", lambda *a, **kw: None)
    monkeypatch.setattr(portal, "_mensagens_de_erro", lambda p: [])
    monkeypatch.setattr(portal, "_responder_segundo_fator", lambda *a, **kw: True)
    monkeypatch.setattr(portal, "_fluxo_do_botao_de_copia",
                        lambda *a, **kw: ["caminho-do-botao"])

    gravados = portal._integra_pelo_acesso(
        vazia, _guarda_que_baixa(), _AcessoFalso(), tmp_path, "123",
        _IdentidadeDoEproc(), 5)

    assert gravados == ["caminho-do-botao"]


def test_as_partes_sao_procuradas_tambem_na_pagina_de_cima(tmp_path, monkeypatch):
    """Nem sempre a tela de geracao e um quadro. Quando o portal resolve tudo
    na pagina de cima, procurar so no quadro perderia o arquivo pronto."""
    from justica_mcp import portal

    de_cima = _TelaDePartes()                 # as partes estao AQUI
    monkeypatch.setattr(portal, "achar_botao_da_integra", lambda p: (None, None))
    monkeypatch.setattr(portal, "quadro_da_integra", lambda p: None)
    monkeypatch.setattr(portal, "_assentar", lambda *a, **kw: None)
    monkeypatch.setattr(portal, "_mensagens_de_erro", lambda p: [])
    monkeypatch.setattr(portal, "_responder_segundo_fator", lambda *a, **kw: True)

    gravados = portal._integra_pelo_acesso(
        de_cima, _guarda_que_baixa(), _AcessoFalso(), tmp_path, "123",
        _IdentidadeDoEproc(), 5)
    assert len(gravados) == 2


class _BotaoQueAnota:
    def __init__(self, onde):
        self.onde = onde

    def click(self):
        self.onde.append("Download Completo")


class _AcessoFalso:
    def click(self):
        pass


class _IdentidadeDoEproc:
    """Nome proprio de proposito.

    A primeira versao desta classe se chamava `_IdentidadeFalsa`, que ja
    existia neste arquivo com `tribunal = "TJRJ"`. Definida depois, a minha
    sobrescreveu a original e quebrou um teste do DCP que nao tinha nada a ver
    com o eproc. Colisao de nome em arquivo de teste nao da erro: da resposta
    errada num teste alheio."""

    tribunal = "TRF2"
    sistema = "eproc"


def test_o_caminho_do_trf2_tambem_olha_antes_de_clicar(tmp_path, monkeypatch):
    """A mesma guarda nos dois caminhos que chegam ao botao.

    Metade consertada e como o defeito nasce: em 29/10/2026 tres dos quatro
    caminhos de consulta tratavam `--documentos nenhum` e o quarto nao, e foi
    o quarto que baixou autos contra o pedido do advogado."""
    from justica_mcp import portal

    tela = _TelaDePartes()     # ja tem o arquivo pronto
    cliques = []
    monkeypatch.setattr(portal, "achar_botao_da_integra",
                        lambda p: ("#btnDownloadCompletoRS", _BotaoQueAnota(cliques)))
    monkeypatch.setattr(portal, "_fluxo_do_botao_de_copia",
                        lambda *a, **kw: ["nao devia ter chegado aqui"])

    gravados = portal._baixar_integra(
        tela, _guarda_que_baixa(), tmp_path, "123", _IdentidadeDoEproc(), 5)

    assert len(gravados) == 2
    assert cliques == []


def test_erro_num_documento_nao_impede_a_procura_no_seguinte(tmp_path):
    """Quadro que o portal troca sob os pes e corriqueiro aqui. Desistir por
    causa dele seria desistir com o arquivo do lado."""
    from justica_mcp.portal import _partes_ja_prontas

    class _TelaQueExplode:
        url = "https://eproc.jfrj.jus.br/x"

        def query_selector_all(self, seletor):
            raise RuntimeError("quadro trocado no meio da leitura")

    gravados = _partes_ja_prontas(
        (_TelaQueExplode(), _TelaDePartes()), _guarda_que_baixa(),
        tmp_path, "123", 5)
    assert len(gravados) == 2


def test_sem_arquivo_em_lugar_nenhum_a_procura_devolve_vazio(tmp_path):
    from justica_mcp.portal import _partes_ja_prontas

    assert _partes_ja_prontas(
        (None, _TelaDePartes(com_partes=False)), _guarda_que_baixa(),
        tmp_path, "123", 5) == []


# ==========================================================================
# Arquivo grande nao pode passar inteiro pela memoria
#
# Item 8 da auditoria tecnica de 30/10/2026: falha de memoria no download
# integral de um processo de 33 MB, numa maquina que operava com 30 a 90 MB
# livres. A auditoria inferiu a causa, e a inferencia estava certa:
#
#     corpo = resposta.body()        <- o arquivo inteiro na memoria
#     arquivo.write_bytes(corpo)
#
# `body()` do Playwright nao transmite em blocos: ele materializa a resposta
# toda. Para um processo de 33 MB isso exige 33 MB de uma vez, e mais a copia
# que o proprio Playwright guarda enquanto monta o retorno.
#
# Gravar em blocos resolve de verdade, e nao por folga: nunca se segura mais
# que um pedaco por vez, entao o tamanho do processo deixa de importar.
# ==========================================================================

class _RespostaEmFluxo:
    """Dubla a resposta de httpx em modo de fluxo."""

    def __init__(self, pedacos, status=200, tipo="application/pdf"):
        self._pedacos = pedacos
        self.status_code = status
        self.headers = {"content-type": tipo}
        self.leu_tudo_de_uma_vez = False

    @property
    def content(self):
        self.leu_tudo_de_uma_vez = True
        return b"".join(self._pedacos)

    def read(self):
        self.leu_tudo_de_uma_vez = True
        return self.content

    def iter_bytes(self, chunk_size=None):
        yield from self._pedacos

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _ClienteEmFluxo:
    def __init__(self, resposta, erro=None):
        self.resposta, self.erro = resposta, erro
        self.pedidos = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def stream(self, metodo, endereco, **kw):
        self.pedidos.append(endereco)
        if self.erro:
            raise self.erro
        return self.resposta


def _contexto_com_biscoitos():
    class _Ctx:
        def cookies(self):
            return [{"name": "sessao", "value": "x", "domain": "eproc-down.jfrj.jus.br",
                     "path": "/"}]

        class request:
            @staticmethod
            def get(endereco, **kw):
                raise AssertionError(
                    "o caminho de fluxo nao devia cair na sessao do navegador")

    return _Ctx()


def test_o_arquivo_e_gravado_em_blocos_e_nao_de_uma_vez(tmp_path, monkeypatch):
    """O NUCLEO do item 8."""
    from justica_mcp import portal

    pedacos = [b"%PDF-1.4 cabecalho", b"miolo" * 1000, b"fim"]
    resposta = _RespostaEmFluxo(pedacos)
    cliente = _ClienteEmFluxo(resposta)
    monkeypatch.setattr(portal.httpx, "Client", lambda **kw: cliente)

    alvo = tmp_path / "parte1.pdf"
    portal._gravar_pela_sessao(_contexto_com_biscoitos(),
                               "https://eproc-down.jfrj.jus.br/x", alvo)

    assert alvo.read_bytes() == b"".join(pedacos)
    assert not resposta.leu_tudo_de_uma_vez, (
        "o conteudo inteiro foi materializado; era isso que estourava a memoria")


def test_pagina_de_erro_e_recusada_antes_de_gravar(tmp_path, monkeypatch):
    """A recusa tem de acontecer no PRIMEIRO pedaco. Deixar o arquivo crescer
    para so depois conferir gravaria lixo em disco e gastaria a memoria que se
    queria poupar.

    Aqui os DOIS caminhos veem pagina: o fluxo e, depois dele, a sessao do
    navegador. So entao a recusa e definitiva."""
    from justica_mcp import portal

    resposta = _RespostaEmFluxo([b"<!doctype html><html>erro</html>"],
                                tipo="text/html")
    monkeypatch.setattr(portal.httpx, "Client",
                        lambda **kw: _ClienteEmFluxo(resposta))

    class _CtxQueTambemVePagina:
        @staticmethod
        def cookies():
            return [{"name": "sessao", "value": "x"}]

        class request:
            @staticmethod
            def get(endereco, **kw):
                class _R:
                    ok = True
                    status = 200
                    headers = {"content-type": "text/html"}

                    @staticmethod
                    def body():
                        return b"<!doctype html><html>erro</html>"

                return _R()

    alvo = tmp_path / "parte1.pdf"
    with pytest.raises(portal.ConteudoInesperado, match="nao e PDF"):
        portal._gravar_pela_sessao(_CtxQueTambemVePagina(),
                                   "https://eproc-down.jfrj.jus.br/x", alvo)
    assert not alvo.exists(), "nada pode ficar em disco quando o conteudo e recusado"


def test_pagina_no_fluxo_nao_condena_o_download(tmp_path, monkeypatch):
    """O DEFEITO DE DESENHO QUE EU QUASE ENVIEI, em 01/11/2026.

    A primeira versao tratava recusa de conteudo vinda do FLUXO como
    definitiva, sem cair para a sessao. Mas o fluxo e um atalho: leva os
    biscoitos do navegador e nao e o navegador. Se a sessao nao viajar
    inteira, o portal devolve tela de login, que e HTML, e aquilo
    transformaria um download que funciona numa falha dura.

    Oito testes antigos cairam de uma vez e mostraram isso antes de chegar
    perto da maquina do advogado."""
    from justica_mcp import portal

    pagina = _RespostaEmFluxo([b"<!doctype html>login</html>"], tipo="text/html")
    monkeypatch.setattr(portal.httpx, "Client",
                        lambda **kw: _ClienteEmFluxo(pagina))

    class _CtxComSessaoBoa:
        @staticmethod
        def cookies():
            return [{"name": "sessao", "value": "x"}]

        class request:
            @staticmethod
            def get(endereco, **kw):
                class _R:
                    ok = True
                    status = 200
                    headers = {"content-type": "application/pdf"}

                    @staticmethod
                    def body():
                        return b"%PDF-1.4 os autos de verdade"

                return _R()

    alvo = tmp_path / "parte1.pdf"
    portal._gravar_pela_sessao(_CtxComSessaoBoa(),
                               "https://eproc-down.jfrj.jus.br/x", alvo)
    assert alvo.read_bytes() == b"%PDF-1.4 os autos de verdade"


def test_sem_biscoitos_o_fluxo_nem_e_tentado(tmp_path, monkeypatch):
    """Sem sessao o portal so devolveria tela de login: o pedido seria uma ida
    de rede gasta para nada, e em teste seria rede de verdade."""
    from justica_mcp import portal

    def _nao_devia_subir(**kw):
        raise AssertionError("o fluxo foi tentado sem biscoitos")

    monkeypatch.setattr(portal.httpx, "Client", _nao_devia_subir)

    class _CtxSemBiscoitos:
        @staticmethod
        def cookies():
            return []

        class request:
            @staticmethod
            def get(endereco, **kw):
                class _R:
                    ok = True
                    status = 200
                    headers = {"content-type": "application/pdf"}

                    @staticmethod
                    def body():
                        return b"%PDF-1.4 pela sessao"

                return _R()

    alvo = tmp_path / "parte1.pdf"
    portal._gravar_pela_sessao(_CtxSemBiscoitos(),
                               "https://eproc-down.jfrj.jus.br/x", alvo)
    assert alvo.read_bytes() == b"%PDF-1.4 pela sessao"


def test_sem_fluxo_o_caminho_antigo_ainda_grava(tmp_path, monkeypatch):
    """O fluxo e melhor, nao obrigatorio. Se ele nao puder correr, a sessao do
    navegador continua entregando o arquivo: pior em memoria, e muito melhor
    que nao entregar."""
    from justica_mcp import portal

    monkeypatch.setattr(
        portal.httpx, "Client",
        lambda **kw: _ClienteEmFluxo(None, erro=RuntimeError("sem rede direta")))

    class _Ctx:
        def cookies(self):
            return []

        class request:
            @staticmethod
            def get(endereco, **kw):
                class _R:
                    ok = True
                    status = 200
                    headers = {"content-type": "application/pdf"}

                    @staticmethod
                    def body():
                        return b"%PDF-1.4 pelo navegador"

                return _R()

    alvo = tmp_path / "parte1.pdf"
    portal._gravar_pela_sessao(_Ctx(), "https://eproc-down.jfrj.jus.br/x", alvo)
    assert alvo.read_bytes() == b"%PDF-1.4 pelo navegador"


# ==========================================================================
# Esperar o arquivo NA MESMA SESSAO, em vez de autenticar de novo
#
# Item 7 da auditoria de 30/10/2026: a primeira chamada do download integral
# do eproc so pede a montagem ("ACEITOU... montando"), e e preciso chamar de
# novo depois. A auditoria propos reagendar sozinho, com intervalo crescente.
#
# Reagendar re-autentica a cada tentativa, e a credencial do tribunal e UMA,
# do escritorio: dez tentativas sao dez autenticacoes somadas ao teto de todos.
# Com oito processos pendentes, oitenta.
#
# O operador confirmou em 03/11/2026 que a sessao do eproc dura bastante, e
# por isso a espera acontece DENTRO da sessao ja paga: custa zero autenticacao
# a mais, por mais voltas que de.
#
# Tres coisas que a espera precisa fazer, e todas vem de defeitos ja vistos
# neste projeto:
#
#   1. conferir que a sessao AINDA vale, por prova positiva, antes de concluir
#      que o arquivo nao veio. Sessao caida parece arquivo que nao fica pronto;
#   2. parar por tempo, e nao so por numero de voltas, porque o navegador
#      aberto custa memoria numa maquina que opera com 30 a 90 MB livres;
#   3. dizer por que parou. Silencio aqui vira "nao baixou" sem causa.
# ==========================================================================

def _relogio_falso(monkeypatch, tela=None):
    """Relogio e sono andam JUNTOS.

    A primeira versao destes testes trocava `time.sleep` por um duble e
    deixava `time.monotonic` real: o laco girava sem o tempo andar, e o teste
    rodou ate ser interrompido. Quem controla o sono tem de controlar o
    relogio, senao mede outra coisa.
    """
    from justica_mcp import portal

    relogio = {"agora": 0.0, "dormidas": []}

    def _dormir(quanto):
        relogio["dormidas"].append(quanto)
        relogio["agora"] += quanto
        if tela is not None:
            tela.voltas += 1

    monkeypatch.setattr(portal.time, "monotonic", lambda: relogio["agora"])
    monkeypatch.setattr(portal.time, "sleep", _dormir)
    return relogio


class _TelaQueFicaPronta:
    """A tela de geracao: vazia nas primeiras voltas, com as partes depois."""

    viewport_size = {"width": 1280, "height": 720}

    def __init__(self, pronta_na_volta=2, sessao_cai_na_volta=None):
        self.url = "https://eproc.jfrj.jus.br/eproc/controlador.php"
        self.voltas = 0
        self.pronta_na_volta = pronta_na_volta
        self.sessao_cai_na_volta = sessao_cai_na_volta
        self.cliques = []
        self.context = _ContextoDoNavegador(self)

    @property
    def links(self):
        if self.voltas >= self.pronta_na_volta:
            return _TelaDePartes().links
        return []

    def query_selector_all(self, seletor):
        return list(self.links) if seletor == "a[href]" else []


def test_a_espera_recolhe_o_arquivo_quando_ele_fica_pronto(tmp_path, monkeypatch):
    from justica_mcp import portal

    tela = _TelaQueFicaPronta(pronta_na_volta=2)
    relogio = _relogio_falso(monkeypatch, tela)
    monkeypatch.setattr(portal, "_sessao_ja_aberta", lambda p, s: True)

    partes = portal.esperar_a_integra_do_eproc(
        tela, _guarda_que_baixa(), tmp_path, "123", minutos=60, segundos=5)

    assert len(partes) == 2
    assert relogio["dormidas"], "a espera precisa dormir entre as voltas"


def test_a_espera_para_quando_a_sessao_cai(tmp_path, monkeypatch):
    """Sessao caida PARECE arquivo que nao fica pronto. Confundir as duas
    faria a espera consumir o prazo inteiro contra uma tela morta, e terminar
    dizendo que o portal demorou."""
    from justica_mcp import portal

    tela = _TelaQueFicaPronta(pronta_na_volta=99)
    _relogio_falso(monkeypatch, tela)
    monkeypatch.setattr(portal, "_sessao_ja_aberta",
                        lambda p, s: tela.voltas < 2)

    partes = portal.esperar_a_integra_do_eproc(
        tela, _guarda_que_baixa(), tmp_path, "123", minutos=600, segundos=5)

    assert partes == []
    assert tela.voltas < 10, "parou cedo, e nao no fim do prazo"


def test_a_espera_respeita_o_teto_de_tempo(tmp_path, monkeypatch):
    """Navegador aberto custa memoria, e a maquina do escritorio opera com 30
    a 90 MB livres."""
    from justica_mcp import portal

    tela = _TelaQueFicaPronta(pronta_na_volta=99)
    relogio = _relogio_falso(monkeypatch)
    monkeypatch.setattr(portal, "_sessao_ja_aberta", lambda p, s: True)

    portal.esperar_a_integra_do_eproc(
        tela, _guarda_que_baixa(), tmp_path, "123", minutos=30, segundos=5)

    assert relogio["agora"] <= 30 * 60 + portal.ESPERA_MAXIMA_ENTRE_VOLTAS


def test_o_intervalo_cresce_em_vez_de_martelar(tmp_path, monkeypatch):
    """Montagem leva horas. Perguntar a cada minuto gasta volta a toa."""
    from justica_mcp import portal

    tela = _TelaQueFicaPronta(pronta_na_volta=99)
    relogio = _relogio_falso(monkeypatch)
    monkeypatch.setattr(portal, "_sessao_ja_aberta", lambda p, s: True)

    portal.esperar_a_integra_do_eproc(
        tela, _guarda_que_baixa(), tmp_path, "123", minutos=120, segundos=5)

    dormidas = relogio["dormidas"]
    assert dormidas == sorted(dormidas), "o intervalo nao pode encolher"
    assert dormidas[-1] <= portal.ESPERA_MAXIMA_ENTRE_VOLTAS
    assert len(set(dormidas)) > 1, "o intervalo precisa crescer de fato"


def test_sem_pedido_de_espera_nada_espera(tmp_path, monkeypatch):
    """A espera e PEDIDA, nunca automatica: segurar o navegador por horas e
    decisao do operador, e nao efeito colateral de um download."""
    from justica_mcp import portal

    tela = _TelaQueFicaPronta(pronta_na_volta=1)
    monkeypatch.setattr(portal.time, "sleep",
                        lambda s: pytest.fail("dormiu sem a espera ter sido pedida"))

    assert portal.esperar_a_integra_do_eproc(
        tela, _guarda_que_baixa(), tmp_path, "123", minutos=0, segundos=5) == []


# ==========================================================================
# Arquivo completo em UMA parte: o rotulo e outro
#
# Auditoria de 29/10 a 01/11/2026, secao 1. Oito processos do eproc do Rio
# terminavam com "Copia integral nao concluida (TimeoutError ... waiting for
# event download)", e a tela mostrava, o tempo todo:
#
#     'BAIXAR ARQUIVO'  ->  .../controlador.php?acao=download_completo_download
#
# `_links_das_partes` so aceitava texto contendo "baixar arquivo parte". No
# Tribunal Regional Federal da 2a Regiao, e nos processos do Tribunal estadual
# cujo arquivo vem PARTIDO, o rotulo e "BAIXAR ARQUIVO PARTE 1". Quando o
# arquivo vem em UMA parte so, o rotulo e apenas "BAIXAR ARQUIVO". A funcao
# devolvia lista vazia, e o fluxo seguia clicando em gerar.
#
# A prova esta nos processos que davam certo: eram justamente os de duas partes.
#
# POR QUE ISTO NAO FOI RESOLVIDO PELO CONSERTO DE 30/10 (f1ff1453). Aquele
# mudou a ORDEM: procurar o arquivo pronto antes de clicar. Mas quem procura e
# esta funcao, e ela nao reconhecia o link. Olhar primeiro nao adianta quando
# se olha com a marca errada: os dois consertos sao necessarios, e um sozinho
# nao entrega arquivo nenhum.
#
# ESTA CORRECAO JA EXISTIU DUAS VEZES e foi destruida duas vezes, em 03/11, por
# `git reset --hard` sobre alteracoes nunca confirmadas. Por isso ela entra
# aqui com teste: codigo que vive so no disco de uma maquina morre na proxima
# atualizacao.
# ==========================================================================

class _TelaDeArquivoUnico:
    """A tela do eproc quando o arquivo completo vem em UMA parte."""

    viewport_size = {"width": 1280, "height": 720}

    def __init__(self, repetido=False):
        self.url = "https://eproc.exemplo/eproc/controlador.php"
        self.cliques = []
        alvo = ("https://eproc1g-download.exemplo/eproc/controlador.php"
                "?acao=download_completo_download")
        self.links = [
            _LinkDeParte(self, "Arrecadação Integrada na Web",
                         "controlador.php?acao=custas@consultar"),
            _LinkDeParte(self, "BAIXAR ARQUIVO", alvo),
            _LinkDeParte(self, "forçar nova geração de download completo",
                         "controlador.php?acao=selecionar_processos_agendar"),
        ]
        if repetido:
            self.links.insert(2, _LinkDeParte(self, "BAIXAR ARQUIVO", alvo))
        self.context = _ContextoDoNavegador(self)

    def query_selector_all(self, seletor):
        return list(self.links) if seletor == "a[href]" else []


def test_arquivo_em_uma_parte_so_e_reconhecido():
    """O NUCLEO: oito processos parados por causa deste rotulo."""
    from justica_mcp.portal import _links_das_partes

    achados = _links_das_partes(_TelaDeArquivoUnico())
    assert len(achados) == 1, [l.texto for l in achados]
    assert achados[0].texto == "BAIXAR ARQUIVO"


def test_o_mesmo_endereco_nao_entra_duas_vezes():
    """Auditoria, secao 1: a tela trazia dois links para o MESMO endereco, e a
    parte unica foi gravada duas vezes, com 49.570.614 bytes cada. O
    `indice.json` daquelas pastas conta folhas em dobro ate hoje."""
    from justica_mcp.portal import _links_das_partes

    assert len(_links_das_partes(_TelaDeArquivoUnico(repetido=True))) == 1


def test_forcar_nova_geracao_continua_fora_mesmo_com_a_marca_nova():
    """A marca nova e mais larga que a antiga, e por isso a exclusao do link
    de nova geracao tem de vir ANTES dela. Clicar ali descarta o arquivo
    pronto e devolve o processo para a fila."""
    from justica_mcp.portal import _links_das_partes

    from justica_mcp.portal import sem_acento

    for tela in (_TelaDeArquivoUnico(), _TelaDeArquivoUnico(repetido=True),
                 _TelaDePartes()):
        for link in _links_das_partes(tela):
            assert "geracao" not in sem_acento(link.texto.lower())


def test_as_duas_partes_continuam_funcionando():
    """A marca nova nao pode atrapalhar o caso que ja ia bem."""
    from justica_mcp.portal import _links_das_partes

    achados = _links_das_partes(_TelaDePartes())
    assert [l.texto for l in achados] == [
        "BAIXAR ARQUIVO PARTE 1", "BAIXAR ARQUIVO PARTE 2"]


def test_link_de_custas_nao_e_confundido_com_arquivo():
    """'Arrecadação Integrada na Web' aparece na mesma tela, entre as
    "ligacoes com termo de copia" do relato. Ela nao e o arquivo."""
    from justica_mcp.portal import _links_das_partes

    from justica_mcp.portal import sem_acento

    for link in _links_das_partes(_TelaDeArquivoUnico()):
        assert "arrecada" not in sem_acento(link.texto.lower())


# ==========================================================================
# Lote: o segundo processo caia na pagina publica do tribunal
#
# Auditoria de 29/10 a 01/11/2026, secao 7.1. Depois do primeiro processo de um
# lote, os seguintes falhavam em cerca de dois minutos cada, com:
#
#     [PAROU] A tela de selecao de sistemas nao tem #sistema.
#     Endereco atual: https://www.tjrj.jus.br/
#
# Treze dos catorze processos do lote morreram assim.
#
# Diagnostico da auditoria: `um_processo` recebe sempre a aba de ORIGEM, que
# voltou para a pagina publica, enquanto a aba do Portal de Servicos do
# processo anterior ja nao existia. `entrar_no_portal_de_servicos` so sabe
# comecar da lista de sistemas ou de uma aba do portal viva, e nao havia
# nenhuma das duas.
#
# A saida NAO e autenticar de novo: a sessao do IdServerJus continua valendo, e
# o que falta e voltar ao endereco de entrada. Reabrir custa uma navegacao;
# autenticar custaria uma tentativa da conta compartilhada do escritorio.
#
# Se a sessao TIVER caido, a tela de login aparece, a lista continua ausente, e
# o processo para como antes. Nenhuma credencial e digitada aqui.
# ==========================================================================

def test_lote_reabre_a_entrada_quando_a_lista_de_sistemas_sumiu(monkeypatch):
    """O NUCLEO da secao 7.1."""
    from justica_mcp import dcp, portal

    tentativas = {"n": 0}
    navegou = []

    def _entrar(pagina, guarda, segundos):
        tentativas["n"] += 1
        if tentativas["n"] == 1:
            raise dcp.ConsultaIndisponivel(
                "A tela de selecao de sistemas nao tem #sistema.")
        return pagina

    monkeypatch.setattr(portal, "_reabrir_a_entrada_do_portal",
                        lambda p, g, u, s: (navegou.append(u), p)[1])

    recomecou = portal.entrar_com_segunda_chance(
        _entrar, object(), object(),
        "https://sistemas.exemplo/login?sgSist=PORTALSERVICOS", 5)

    assert recomecou is not None, "a segunda chance nao foi dada"
    assert tentativas["n"] == 2, "a entrada precisa ser tentada de novo"
    assert navegou == ["https://sistemas.exemplo/login?sgSist=PORTALSERVICOS"]


def test_a_segunda_chance_e_dada_uma_vez_so(monkeypatch):
    """Insistir contra uma sessao caida gastaria minutos por processo, e o
    lote inteiro tem catorze."""
    from justica_mcp import dcp, portal

    tentativas = {"n": 0}

    def _entrar(pagina, guarda, segundos):
        tentativas["n"] += 1
        raise dcp.ConsultaIndisponivel("a lista continua ausente")

    monkeypatch.setattr(portal, "_reabrir_a_entrada_do_portal",
                        lambda p, g, u, s: p)

    with pytest.raises(dcp.ConsultaIndisponivel):
        portal.entrar_com_segunda_chance(
            _entrar, object(), object(), "https://sistemas.exemplo/login", 5)
    assert tentativas["n"] == 2


def test_sem_endereco_de_entrada_nao_ha_segunda_chance(monkeypatch):
    """Sem para onde voltar, reabrir seria navegar as cegas."""
    from justica_mcp import dcp, portal

    def _entrar(pagina, guarda, segundos):
        raise dcp.ConsultaIndisponivel("a lista nao esta la")

    monkeypatch.setattr(
        portal, "_reabrir_a_entrada_do_portal",
        lambda p, g, u, s: pytest.fail("reabriu sem endereco"))

    with pytest.raises(dcp.ConsultaIndisponivel):
        portal.entrar_com_segunda_chance(_entrar, object(), object(), "", 5)


def test_a_primeira_entrada_que_da_certo_nao_reabre_nada(monkeypatch):
    """O caso comum, que e o primeiro processo do lote, nao pode pagar nada
    pela correcao."""
    from justica_mcp import portal

    monkeypatch.setattr(
        portal, "_reabrir_a_entrada_do_portal",
        lambda p, g, u, s: pytest.fail("reabriu sem precisar"))

    alvo = object()
    assert portal.entrar_com_segunda_chance(
        lambda p, g, s: alvo, object(), object(),
        "https://sistemas.exemplo/login", 5) is alvo


# ==========================================================================
# Lote insistindo depois de o navegador cair
#
# Auditoria de 29/10 a 01/11/2026, secao 7.3. Com o navegador morto, os
# processos seguintes do lote falhavam um a um em segundos
# (`TargetClosedError: Page.query_selector_all`), e o resumo dizia "FALHOU"
# para todos, como se tivessem sido tentados. Nenhum foi.
#
# Processo que ninguem tentou contado como falha e pior que silencio: o
# advogado le "FALHOU" ao lado do numero e conclui que o portal recusou aquele
# processo, quando o portal nunca foi perguntado.
#
# O que decide NAO e o nome da excecao. `TargetClosedError` sozinho nao
# distingue aba morta de navegador morto, e isso ja custou uma corrida em
# 21/10/2026, do outro lado do programa. A lista de abas vivas distingue.
# ==========================================================================

# Numeros ficticios, declarados em tests/test_seguranca.py.
_LOTE_DE_TRES = ("0000002-98.2019.8.19.0001",
                 "0000004-94.2021.8.19.0002",
                 "0000001-86.2013.8.19.0078")


class _AbaDoLote:
    def __init__(self, viva=True):
        self.viva = viva

    def is_closed(self):
        return not self.viva


class _ContextoDoLote:
    def __init__(self, abas):
        self.pages = abas


class _NavegadorDoLote:
    """Pagina cujo navegador morre depois de um numero de processos."""

    def __init__(self, morre_depois_de=None):
        self.context = _ContextoDoLote([_AbaDoLote()])
        self.morre_depois_de = morre_depois_de
        self.corridos = []

    def correu(self, numero):
        self.corridos.append(numero.formatado)
        if (self.morre_depois_de is not None
                and len(self.corridos) >= self.morre_depois_de):
            self.context.pages = []


class _EstadoDoLote:
    def registrar(self, **_k):
        return None


def _correr_o_lote(monkeypatch, navegador, codigos=None):
    """Chama o laco `depois` de `consultar_processo` com fakes.

    `autenticar` e trocado so para APANHAR o laco: quem o executa e o teste,
    sem navegador nenhum e sem credencial nenhuma.
    """
    import types

    from justica_mcp import portal

    apanhado = {}

    def _autenticar(url, tribunal, sistema, **k):
        apanhado["depois"] = k["apos_autenticar"]
        return 0

    def _eproc(_pagina, _guarda, _estado, _identidade, *, numero, **_k):
        navegador.correu(numero)
        return (codigos or {}).get(numero.formatado, 0)

    monkeypatch.setattr(portal, "autenticar", _autenticar)
    monkeypatch.setattr(portal, "_consultar_eproc", _eproc)

    portal.consultar_processo(
        "https://portal.exemplo.jus.br/", "TJRJ", "eproc", _LOTE_DE_TRES[0],
        processos_adicionais=_LOTE_DE_TRES[1:], confirmado=True)

    identidade = types.SimpleNamespace(sistema="eproc", tribunal="TJRJ")
    return apanhado["depois"](navegador, object(), _EstadoDoLote(), identidade)


def test_o_lote_para_quando_nao_resta_aba_viva(monkeypatch, capsys):
    """O NUCLEO da secao 7.3."""
    navegador = _NavegadorDoLote(morre_depois_de=1)
    codigo = _correr_o_lote(monkeypatch, navegador)
    saida = capsys.readouterr().out

    assert navegador.corridos == [_LOTE_DE_TRES[0]], (
        "o lote seguiu contra um navegador que ja nao existia")
    assert "NAO TENTADO" in saida
    for formatado in _LOTE_DE_TRES[1:]:
        assert f"NAO TENTADO: {formatado}" in saida
        assert f"FALHOU: {formatado}" not in saida, (
            "processo que ninguem tentou nao e processo que falhou")
    assert codigo == 1, "o lote incompleto precisa aparecer no codigo de saida"


def test_navegador_vivo_nao_interrompe_o_lote(monkeypatch, capsys):
    """O caso comum nao pode pagar nada pela correcao, e a regra antiga
    continua de pe: falha num processo NAO derruba os seguintes."""
    navegador = _NavegadorDoLote(morre_depois_de=None)
    codigo = _correr_o_lote(
        monkeypatch, navegador, codigos={_LOTE_DE_TRES[1]: 1})
    saida = capsys.readouterr().out

    assert navegador.corridos == list(_LOTE_DE_TRES)
    assert f"FALHOU: {_LOTE_DE_TRES[1]}" in saida
    assert "NAO TENTADO" not in saida
    assert codigo == 1


def test_a_conferencia_vem_depois_do_processo_que_deu_certo(monkeypatch):
    """O navegador cai ao GERAR o arquivo, e o processo que o pediu pode
    terminar bem logo antes de a janela morrer. Conferir so depois de falha
    deixaria o lote seguir contra um navegador que ja nao existe."""
    navegador = _NavegadorDoLote(morre_depois_de=2)
    _correr_o_lote(monkeypatch, navegador)
    assert navegador.corridos == list(_LOTE_DE_TRES[:2])


def test_navegador_sem_aba_viva_le_as_abas_e_nao_o_nome_do_erro():
    from justica_mcp.portal import navegador_sem_aba_viva

    class _SemContexto:
        @property
        def context(self):
            raise RuntimeError("TargetClosedError")

    assert navegador_sem_aba_viva(_NavegadorDoLote()) is False
    assert navegador_sem_aba_viva(_SemContexto()) is True

    so_fechadas = _NavegadorDoLote()
    so_fechadas.context.pages = [_AbaDoLote(viva=False)]
    assert navegador_sem_aba_viva(so_fechadas) is True

    vazio = _NavegadorDoLote()
    vazio.context.pages = []
    assert navegador_sem_aba_viva(vazio) is True


# ==========================================================================
# A escada do Portal de Servicos
#
# Pedida pelo advogado em 08/10/2026 ("a integra primeiro, e os lotes por
# conta propria quando ela nao vem") e de novo em 04/11/2026. O pedido de
# outubro foi recusado por medicao: em 20/10 a integra e o lote de 300 nao
# entregaram nada em 900s cada.
#
# O que mudou e o ORCAMENTO DE TEMPO: 5 minutos na integra e 3 em cada lote,
# contra 900s de espera cega. A escada inteira custa no maximo 11 minutos
# antes de chegar ao caminho que entrega, e e isso que torna o pedido viavel.
# ==========================================================================


def _minutos_de_teste(degrau):
    return {"integra": 5, "lote-300": 3, "lote-100": 3}.get(degrau)


def test_a_escada_para_no_primeiro_degrau_que_entrega():
    from justica_mcp.portal import subir_a_escada

    tentados = []

    def _tentar(degrau, _minutos):
        tentados.append(degrau)
        return ["arquivo.pdf"] if degrau == "lote-300" else []

    fim = subir_a_escada(("integra", "lote-300", "lote-100", "um-a-um"),
                         _tentar, _minutos_de_teste)
    assert fim["degrau_que_entregou"] == "lote-300"
    assert tentados == ["integra", "lote-300"], (
        "a escada nao pode continuar depois de alguem entregar")


def test_o_que_ja_veio_nao_se_perde_ao_descer_de_degrau():
    """REGRA DO OPERADOR, aprovada em 04/11/2026: um lote que entregou oito de
    dez blocos mantem os oito."""
    from justica_mcp.portal import subir_a_escada

    def _tentar(degrau, _minutos):
        if degrau == "lote-300":
            return []            # nada veio neste
        if degrau == "lote-100":
            return ["a.pdf", "b.pdf"]
        return []

    fim = subir_a_escada(("lote-300", "lote-100", "um-a-um"),
                         _tentar, _minutos_de_teste)
    assert fim["arquivos"] == ["a.pdf", "b.pdf"]


def test_degrau_que_quebra_nao_derruba_a_escada():
    """Parar na primeira queda deixaria de tentar justamente o caminho que
    funciona, que e sempre o ultimo."""
    from justica_mcp.portal import subir_a_escada

    def _tentar(degrau, _minutos):
        if degrau != "um-a-um":
            raise RuntimeError("o portal nao respondeu")
        return ["c.pdf"]

    fim = subir_a_escada(("integra", "lote-300", "um-a-um"),
                         _tentar, _minutos_de_teste)
    assert fim["degrau_que_entregou"] == "um-a-um"
    assert fim["arquivos"] == ["c.pdf"]
    quebrados = [r for r in fim["relato"] if r["erro"]]
    assert len(quebrados) == 2
    assert "o portal nao respondeu" in quebrados[0]["erro"]


def test_o_orcamento_chega_a_quem_tenta():
    """O orcamento e o UNICO sinal de falha nos dois primeiros degraus: o
    portal nao entrega a integra e tambem NAO RECUSA."""
    from justica_mcp.portal import subir_a_escada

    recebidos = {}

    def _tentar(degrau, minutos):
        recebidos[degrau] = minutos
        return [] if degrau != "um-a-um" else ["d.pdf"]

    subir_a_escada(("integra", "lote-300", "um-a-um"), _tentar,
                   _minutos_de_teste)
    assert recebidos == {"integra": 5, "lote-300": 3, "um-a-um": None}


def test_escada_sem_nenhum_degrau_entregando_nao_mente():
    from justica_mcp.portal import subir_a_escada

    fim = subir_a_escada(("integra", "um-a-um"), lambda *_a: [],
                         _minutos_de_teste)
    assert fim["degrau_que_entregou"] is None
    assert fim["arquivos"] == []


def test_a_cascata_e_opcao_e_o_padrao_nao_foi_tocado():
    """O padrao vai direto ao documento a documento desde 20/10/2026, por
    medicao. A escada nao pode te-lo substituido."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal._consultar_dcp)
    assert 'escolha in ("cascata", "escada")' in fonte
    # O padrao continua anunciando um download por documento.
    assert "Padrao: um download por documento" in fonte


# --------------------------------------------------------------------------
# A consulta do servidor escolhe o ENDERECO pelo grau do numero.
#
# Ate 24/11/2026 ela autenticava sempre em `config.url`, o endereco de
# PRIMEIRO grau, ainda que o de segundo estivesse configurado no .env:
# processo de segunda instancia era procurado na instalacao de primeira e
# voltava "nao encontrado", desfecho que se confunde com processo inexistente.
# A varredura de sistemas ja decidia pelo grau desde 26/10/2026; a consulta
# do servidor, nao.
#
# Numeros sinteticos, com sequencial 1 e digito calculado: nao sao processo de
# cliente, e o repositorio e compartilhado.

PRIMEIRO_GRAU_RJ = "0000001-69.2026.8.19.0001"
SEGUNDO_GRAU_RJ = "0000001-72.2026.8.19.0000"


@pytest.fixture
def consulta_sem_navegador(monkeypatch):
    """Anota o endereco e o perfil com que a consulta autenticaria.

    O autenticador devolve 0 sem rodar `apos_autenticar`, entao nada e lido e
    a funcao levanta por falta de dados. O que se mede aqui e a DECISAO
    anterior ao login, que e onde estava o defeito.
    """
    from justica_mcp.telas import VARIAVEL_DA_GRAVACAO

    monkeypatch.setenv("JUSTICA_ACESSO_AUTENTICADO", "1")
    # `ligar_gravacao` escreve direto no ambiente; tocar a chave aqui faz o
    # monkeypatch devolve-la ao que era no fim do teste.
    monkeypatch.setenv(VARIAVEL_DA_GRAVACAO, "")
    registro: dict = {}

    def autenticar(url, tribunal, sistema, *, perfil=None, **resto):
        registro["url"] = url
        registro["perfil"] = perfil
        return 0

    monkeypatch.setattr("justica_mcp.portal.autenticar", autenticar)
    return registro


def _portal_configurado(monkeypatch, **campos):
    from justica_mcp.core.acesso import ConfigPortal

    config = ConfigPortal(**campos)
    monkeypatch.setattr("justica_mcp.core.acesso.config_portal",
                        lambda tribunal, sistema: config)
    return config


def test_processo_de_segundo_grau_autentica_no_endereco_de_segundo_grau(
        monkeypatch, consulta_sem_navegador):
    from justica_mcp.portal import consultar_processo_estruturado

    _portal_configurado(
        monkeypatch, tribunal="TJRJ", sistema="eproc",
        url="https://eproc1g.exemplo/eproc/", perfil="RJ1",
        url_2g="https://eproc2g.exemplo/eproc/", perfil_2g="RJ2")

    with pytest.raises(RuntimeError):
        consultar_processo_estruturado("TJRJ", "eproc", SEGUNDO_GRAU_RJ)

    assert consulta_sem_navegador["url"] == "https://eproc2g.exemplo/eproc/"
    assert consulta_sem_navegador["perfil"] == "RJ2"


def test_processo_de_primeiro_grau_continua_no_endereco_de_primeiro(
        monkeypatch, consulta_sem_navegador):
    from justica_mcp.portal import consultar_processo_estruturado

    _portal_configurado(
        monkeypatch, tribunal="TJRJ", sistema="eproc",
        url="https://eproc1g.exemplo/eproc/", perfil="RJ1",
        url_2g="https://eproc2g.exemplo/eproc/", perfil_2g="RJ2")

    with pytest.raises(RuntimeError):
        consultar_processo_estruturado("TJRJ", "eproc", PRIMEIRO_GRAU_RJ)

    assert consulta_sem_navegador["url"] == "https://eproc1g.exemplo/eproc/"
    assert consulta_sem_navegador["perfil"] == "RJ1"


def test_sem_perfil_proprio_o_segundo_grau_reaproveita_o_do_primeiro(
        monkeypatch, consulta_sem_navegador):
    from justica_mcp.portal import consultar_processo_estruturado

    _portal_configurado(
        monkeypatch, tribunal="TJRJ", sistema="eproc",
        url="https://eproc1g.exemplo/eproc/", perfil="RJ1",
        url_2g="https://eproc2g.exemplo/eproc/")

    with pytest.raises(RuntimeError):
        consultar_processo_estruturado("TJRJ", "eproc", SEGUNDO_GRAU_RJ)

    # O endereco entra na afirmacao de proposito. Sem ele, a consulta presa ao
    # primeiro grau passaria neste teste: o perfil seria "RJ1" nos dois casos,
    # pelo motivo errado.
    assert consulta_sem_navegador["url"] == "https://eproc2g.exemplo/eproc/"
    assert consulta_sem_navegador["perfil"] == "RJ1"


def test_segundo_grau_nao_configurado_recusa_antes_de_gastar_tentativa(
        monkeypatch, consulta_sem_navegador):
    """A recusa nomeia a chave e NAO cai no endereco de primeiro grau.

    Cair no primeiro grau devolveria "nao encontrado" sobre processo que esta
    no segundo, gastando uma tentativa da credencial unica da banca para
    produzir uma resposta errada.
    """
    from justica_mcp.portal import consultar_processo_estruturado

    _portal_configurado(
        monkeypatch, tribunal="TJRJ", sistema="eproc",
        url="https://eproc1g.exemplo/eproc/", perfil="RJ1")

    with pytest.raises(RuntimeError) as erro:
        consultar_processo_estruturado("TJRJ", "eproc", SEGUNDO_GRAU_RJ)

    assert "JUSTICA_PORTAL_TJRJ_EPROC_2G_URL" in str(erro.value)
    assert "url" not in consulta_sem_navegador, (
        "autenticou mesmo sem endereco de segundo grau")


def test_sem_segundo_grau_com_motivo_registrado_diz_o_motivo(
        monkeypatch, consulta_sem_navegador):
    """Sugerir a chave seria pedir que alguem configure endereco inexistente.

    O Portal de Servicos nem chega aqui, porque tem ramo proprio; o PJe do
    Tribunal de Justica do Rio de Janeiro chega, e dele o operador informou em
    26/10/2026 que nao ha segundo grau.
    """
    from justica_mcp.portal import consultar_processo_estruturado

    _portal_configurado(
        monkeypatch, tribunal="TJRJ", sistema="pje",
        url="https://pje1g.exemplo/pje/", perfil=None)

    with pytest.raises(RuntimeError) as erro:
        consultar_processo_estruturado("TJRJ", "pje", SEGUNDO_GRAU_RJ)

    texto = str(erro.value)
    assert "nao tem segundo grau" in texto
    assert "JUSTICA_PORTAL_TJRJ_PJE_2G_URL" not in texto


def test_no_portal_de_servicos_o_grau_do_numero_nao_escolhe_endereco(
        monkeypatch, consulta_sem_navegador):
    """La o endereco e o MESMO nos dois graus, e quem diz o grau e a LINHA.

    Deduzir o grau do numero aqui mandaria a consulta para um endereco de
    segundo grau que nao existe, ou faria a funcao recusar um processo que o
    portal atende.
    """
    from justica_mcp.portal import consultar_processo_estruturado

    _portal_configurado(
        monkeypatch, tribunal="TJRJ", sistema="dcp",
        url="https://portal.exemplo/portal/", perfil="ADV")

    with pytest.raises(RuntimeError):
        consultar_processo_estruturado("TJRJ", "dcp", SEGUNDO_GRAU_RJ)

    assert consulta_sem_navegador["url"] == "https://portal.exemplo/portal/"
    assert consulta_sem_navegador["perfil"] == "ADV"


# --------------------------------------------------------------------------
# Tres listas para o mesmo servico, e quem tinha a resposta nao era quem imprimia.
#
# Em 24/11/2026 o eproc de Sao Paulo recusou a credencial escrevendo "Nome de
# usuario ou senha invalida." em `.text-danger`. O gravador de telas conhecia
# essa classe e a guardou no arquivo; nenhuma lista do relato AO VIVO a
# conhecia. O operador leu "AVISO NA TELA" com a barra de acessibilidade,
# apanhada por `.modal-body`, e a frase que respondia a pergunta so apareceu
# depois, lendo o arquivo gravado. Duas autenticacoes foram gastas sem que o
# motivo chegasse a quem podia agir sobre ele.
#
# A guarda e de SUBCONJUNTO, e numa direcao so: tudo que o gravador sabe ver,
# o relato ao vivo precisa saber imprimir. O contrario nao vale, porque o
# relato ao vivo conhece telas que o gravador nunca encontrou.

def _seletores_do_gravador() -> list:
    """Lê a lista do gravador do PROPRIO texto dele, que e JavaScript.

    Ler o texto, e nao reescrever a lista aqui, e o que faz a guarda valer:
    acrescentar um seletor la e esquecer daqui quebra este teste.
    """
    import re
    from pathlib import Path

    fonte = (Path(__file__).resolve().parent.parent
             / "src" / "justica_mcp" / "telas.py").read_text(encoding="utf-8")
    bloco = re.search(r"const SELETORES_DE_MENSAGEM = \[(.*?)\];", fonte, re.DOTALL)
    assert bloco, "a lista de seletores do gravador mudou de forma"
    achados = re.findall(r"'([^']+)'", bloco.group(1))
    assert len(achados) >= 8, achados
    return achados


def test_todo_seletor_de_recado_do_gravador_tambem_e_lido_ao_vivo():
    import inspect

    from justica_mcp.portal import MARCAS_DE_AVISO, _mensagens_de_erro

    fonte_do_leitor = inspect.getsource(_mensagens_de_erro)
    for seletor in _seletores_do_gravador():
        assert seletor in MARCAS_DE_AVISO, (
            f"{seletor!r} e lido pelo gravador e NAO por `avisos_na_tela`: o "
            "recado iria para o arquivo e nao para a tela do operador")
        assert f'"{seletor}"' in fonte_do_leitor, (
            f"{seletor!r} e lido pelo gravador e NAO por `_mensagens_de_erro`")


def test_a_classe_que_o_eproc_paulista_usou_esta_nas_duas_listas():
    """O caso concreto de 24/11/2026, nomeado para nao se perder no conjunto."""
    import inspect

    from justica_mcp.portal import MARCAS_DE_AVISO, _mensagens_de_erro

    assert ".text-danger" in MARCAS_DE_AVISO
    assert '".text-danger"' in inspect.getsource(_mensagens_de_erro)


# --------------------------------------------------------------------------
# O mesmo recado, uma vez so.
#
# Alargar a lista de seletores em 24/11/2026 fez o MESMO elemento casar por
# mais de um seletor, e o relato do eproc paulista saiu com "Codigo
# autenticador invalido." duas vezes na mesma tela, parecendo dois envios onde
# houve um. Num relato que o operador usa para decidir se repete a chamada,
# parecer dois envios nao e detalhe de estilo.

class _TelaComRecadoRepetido:
    """Um elemento so, alcancado por dois seletores da lista."""

    def __init__(self, texto="Codigo autenticador invalido.", quantos=2):
        self.texto, self.quantos = texto, quantos

    def query_selector_all(self, seletor):
        from justica_mcp.portal import MARCAS_DE_AVISO

        if seletor not in MARCAS_DE_AVISO:
            return []
        pai = self

        class _Elemento:
            def is_visible(self):
                return True

            def inner_text(self):
                return pai.texto

        return [_Elemento()]


def test_o_mesmo_recado_nao_sai_duas_vezes(monkeypatch):
    from justica_mcp.portal import _mensagens_de_erro

    recados = _mensagens_de_erro(_TelaComRecadoRepetido())
    assert recados == ["Codigo autenticador invalido."], recados


def test_recados_diferentes_continuam_todos():
    """Tirar repeticao nao pode virar tirar recado."""
    from justica_mcp.portal import _mensagens_de_erro

    class _Tela:
        def __init__(self):
            self.vez = 0

        def query_selector_all(self, seletor):
            from justica_mcp.portal import MARCAS_DE_AVISO

            if seletor not in MARCAS_DE_AVISO:
                return []
            self.vez += 1
            texto = f"recado {self.vez}"

            class _Elemento:
                def is_visible(self):
                    return True

                def inner_text(self):
                    return texto

            return [_Elemento()]

    recados = _mensagens_de_erro(_Tela())
    assert len(recados) == len(set(recados)) > 1, recados


# --------------------------------------------------------------------------
# A porta de entrada da leitura de peca sem baixar.
#
# PROVENIENCIA, informada pelo advogado em 29/11/2026: no portal a copia
# integral so aparece DEPOIS do preparo da copia, que e assincrono, mas CADA
# DOCUMENTO pode ser selecionado nos andamentos. E por isso que ler uma peca
# nao precisa esperar o preparo.

@pytest.fixture
def leitura_sem_navegador(monkeypatch):
    """Anota com que endereco e perfil a leitura autenticaria."""
    from justica_mcp.telas import VARIAVEL_DA_GRAVACAO

    monkeypatch.setenv("JUSTICA_ACESSO_AUTENTICADO", "1")
    monkeypatch.setenv(VARIAVEL_DA_GRAVACAO, "")
    registro: dict = {}

    def autenticar(url, tribunal, sistema, *, perfil=None, **resto):
        registro["url"] = url
        registro["perfil"] = perfil
        registro["apos"] = resto.get("apos_autenticar")
        return 0

    monkeypatch.setattr("justica_mcp.portal.autenticar", autenticar)
    return registro


def test_a_leitura_de_peca_recusa_portal_sem_adaptador(monkeypatch,
                                                       leitura_sem_navegador):
    """Portal sem adaptador recusa, e recusa ANTES de autenticar.

    O exemplo ja foi `dcp` e depois `eproc`: os dois ganharam adaptador em
    30/11/2026 e esta guarda acusou nas duas vezes, com razao. A propriedade
    nao mudou, so o portal que serve de exemplo. Hoje e a Central do Processo
    Eletronico, `cpe`, que nao tem leitura de peca.

    Se um dia ela tambem tiver, esta guarda vai acusar de novo, e sera de
    novo um acerto: trocar o exemplo custa um minuto, e afrouxar a guarda
    custaria a propriedade.

    O que importa aqui nao e QUAL portal falta, e que a recusa venha antes da
    rede: autenticar para so entao descobrir que nao ha caminho gastaria uma
    tentativa da conta do escritorio por nada.
    """
    from justica_mcp.portal import ler_peca_estruturada

    _portal_configurado(monkeypatch, tribunal="STJ", sistema="cpe",
                        url="https://portal.exemplo/", perfil="ADV")

    with pytest.raises(NotImplementedError) as erro:
        ler_peca_estruturada("STJ", "cpe", PRIMEIRO_GRAU_RJ)
    recusa = str(erro.value)
    # A recusa NOMEIA os que existem, em vez de so negar: sem isso o
    # advogado adivinha, e adivinhar custa outra tentativa.
    for existente in ("'pje'", "'esaj'", "'dcp'", "'eproc'"):
        assert existente in recusa, recusa
    assert "url" not in leitura_sem_navegador, "autenticou sem adaptador"


def test_a_leitura_de_peca_exige_acesso_autenticado_ligado(monkeypatch):
    from justica_mcp.portal import ler_peca_estruturada

    monkeypatch.delenv("JUSTICA_ACESSO_AUTENTICADO", raising=False)
    with pytest.raises(PermissionError):
        ler_peca_estruturada("TJRJ", "pje", PRIMEIRO_GRAU_RJ)


def test_a_leitura_de_peca_escolhe_o_endereco_pelo_grau(monkeypatch,
                                                        leitura_sem_navegador):
    """Mesma regra da consulta: o grau sai do numero."""
    from justica_mcp.portal import ler_peca_estruturada

    _portal_configurado(monkeypatch, tribunal="TJRJ", sistema="pje",
                        url="https://pje1g.exemplo/", perfil="RJ1",
                        url_2g="https://pje2g.exemplo/", perfil_2g="RJ2")

    with pytest.raises(RuntimeError):
        ler_peca_estruturada("TJRJ", "pje", SEGUNDO_GRAU_RJ)
    assert leitura_sem_navegador["url"] == "https://pje2g.exemplo/"
    assert leitura_sem_navegador["perfil"] == "RJ2"


def test_sem_segundo_grau_a_leitura_recusa_antes_de_autenticar(
        monkeypatch, leitura_sem_navegador):
    from justica_mcp.portal import ler_peca_estruturada

    _portal_configurado(monkeypatch, tribunal="TJRJ", sistema="pje",
                        url="https://pje1g.exemplo/", perfil="RJ1")

    with pytest.raises(RuntimeError) as erro:
        ler_peca_estruturada("TJRJ", "pje", SEGUNDO_GRAU_RJ)
    assert "JUSTICA_PORTAL_TJRJ_PJE_2G_URL" in str(erro.value)
    assert "url" not in leitura_sem_navegador, (
        "autenticou mesmo sem endereco de segundo grau")


def test_a_leitura_grava_a_tela_antes_de_autenticar():
    """Autenticacao paga sem prova do que havia na tela faz a pergunta
    seguinte custar outra."""
    import inspect

    from justica_mcp.portal import ler_peca_estruturada

    fonte = inspect.getsource(ler_peca_estruturada)
    assert "ligar_gravacao()" in fonte
    assert fonte.index("ligar_gravacao()") < fonte.index("codigo = autenticar(")


def test_a_leitura_nao_aceita_o_termo_por_conta_propria():
    """O aceite do aviso de responsabilidade e ato do advogado."""
    import inspect

    from justica_mcp.portal import ler_peca_estruturada

    assinatura = inspect.signature(ler_peca_estruturada)
    assert assinatura.parameters["aceitar_termo"].default is False
    fonte = inspect.getsource(ler_peca_estruturada)
    assert "aceitar_termo=aceitar_termo" in fonte, (
        "o aceite precisa vir de quem chamou, e nao ser decidido aqui")


class _TelaDeCodigoComRelogio(_TelaDeCodigo):
    """A tela do acesso integra, respondendo a pergunta da hora."""

    def __init__(self, presentes, local_ms):
        super().__init__(presentes)
        self.local_ms = local_ms

    def evaluate(self, script):
        return {"data": "Tue, 01 Dec 2026 17:02:13 GMT", "local": self.local_ms}


_SERVIDOR_MS = 1796144533000  # 01/12/2026 17:02:13 UTC


def test_relogio_fora_de_hora_para_antes_de_digitar_o_codigo(monkeypatch):
    """Lote 1 da pesquisa de videos (01/12/2026): relogio errado gera codigo
    recusado. No acesso integra a recusa gastaria tentativa."""
    from justica_mcp import portal

    monkeypatch.setattr(portal, "Cofre", lambda: _CofreFalso())
    tela = _TelaDeCodigoComRelogio(["#otp", "#kc-login"], _SERVIDOR_MS + 120_000)
    with pytest.raises(portal.ConteudoInesperado, match="relogio"):
        portal._responder_segundo_fator(tela, _guarda_simples(), _Identidade(), 5)
    assert tela.digitado == {}
    assert tela.cliques == []


def test_relogio_certo_deixa_o_codigo_seguir(monkeypatch):
    from justica_mcp import portal

    monkeypatch.setattr(portal, "Cofre", lambda: _CofreFalso())
    tela = _TelaDeCodigoComRelogio(["#otp", "#kc-login"], _SERVIDOR_MS + 1_000)
    assert portal._responder_segundo_fator(tela, _guarda_simples(), _Identidade(), 5)
    assert tela.digitado == {"#otp": "123456"}


# --------------------------------------------------------------------------
# `--reconhecer-apos inicio` (01/12/2026): o painel do eproc da 2a Regiao
# leva parametro de sessao no endereco, e a autenticacao desemboca em
# "Alterar Cadastro". O link de inicio da propria tela leva ao painel.
# --------------------------------------------------------------------------

class _LinkDeInicio:
    def __init__(self, href):
        self.href = href

    def get_attribute(self, nome):
        return self.href if nome == "href" else None


class _TelaComInicio:
    url = "https://eproc.jfrj.jus.br/eproc/controlador.php?acao=pessoa_alterar&hash=abc"

    def __init__(self, href):
        self.href = href

    def query_selector(self, seletor):
        if seletor == "a#btn-home" and self.href is not None:
            return _LinkDeInicio(self.href)
        return None


def test_inicio_segue_o_link_da_propria_tela(capsys):
    from justica_mcp.portal import destino_resolvido

    tela = _TelaComInicio("controlador.php?acao=principal&hash=xyz")
    assert destino_resolvido(tela, "inicio") == (
        "https://eproc.jfrj.jus.br/eproc/controlador.php?acao=principal&hash=xyz")
    assert "a#btn-home" in capsys.readouterr().out


def test_inicio_sem_link_nao_le_nada(capsys):
    from justica_mcp.portal import destino_resolvido

    for href in (None, "#", "javascript:void(0)"):
        assert destino_resolvido(_TelaComInicio(href), "INICIO") is None
    assert "Nada foi lido" in capsys.readouterr().out


def test_destino_comum_passa_intacto():
    from justica_mcp.portal import destino_resolvido

    url = "https://eproc.jfrj.jus.br/eproc/controlador.php?acao=x"
    assert destino_resolvido(_TelaComInicio(None), url) == url


def test_o_login_usa_o_destino_resolvido():
    """A costura no laco do login: sem ela, 'inicio' iria para a trava como
    endereco literal e nada seria lido."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.autenticar)
    assert "destino = destino_resolvido(pagina, destino)" in fonte
