"""As habilidades que a extensao distribui, e a amarra com o codigo.

A extensao passou a carregar habilidades em 30/11/2026, a pedido do
advogado. Uma habilidade e INSTRUCAO que toda sessao de IA executa como
autoridade, e por isso ela tem as mesmas exigencias que o resto: nao pode
contradizer o codigo, e nao pode envelhecer em silencio.

A guarda abaixo e a mesma ideia que ja pegou o manifesto tres vezes em dois
dias. Texto e codigo que repetem a mesma verdade divergem; o que impede e um
teste que le os dois.

DESENHO, escrito no dia em que as quatro habilidades de portal nasceram:

  - regra de operacao e o que o advogado le ficam na HABILIDADE;
  - seletor, endereco e formato de tela ficam no CODIGO, com teste.

O motivo e o dia inteiro de 30/11/2026: toda vez que uma tela mudou, quem
pegou foi um teste, e nunca um texto. Habilidade que carrega seletor envelhece
calada, porque ninguem roda texto.
"""

import pathlib

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
PLUGIN = RAIZ / "habilidades"
PASTA = PLUGIN / "skills"


def _habilidades():
    return sorted(PASTA.glob("*/SKILL.md"))


# Portal -> pasta da habilidade, e o que ela AFIRMA sobre a segunda etapa.
#
# Esta tabela e o contrato entre os dois lados. Portal novo no codigo sem
# habilidade nova quebra `test_todo_portal_que_a_extensao_le_tem_habilidade`.
PORTAIS = {
    "pje": ("acesso-pje", True),
    "esaj": ("acesso-esaj", True),
    "dcp": ("acesso-portal-de-servicos", False),
    "eproc": ("acesso-eproc", True),
}

AFIRMA_QUE_HA = "**Há segunda etapa"
AFIRMA_QUE_NAO_HA = "**Não há segunda etapa"


def test_ha_pelo_menos_uma_habilidade_distribuida():
    assert _habilidades(), f"nenhuma habilidade em {PASTA}"


def test_o_plugin_tem_manifesto_e_o_mercado_aponta_para_ele():
    """Sem manifesto o aplicativo instala a pasta como um amontoado sem nome,
    e o advogado nao consegue citar nem desinstalar o conjunto."""
    import json

    manifesto = json.loads(
        (PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert manifesto["name"] == manifesto["name"].lower()
    assert " " not in manifesto["name"]

    mercado = json.loads(
        (PLUGIN / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    nomes = [p["name"] for p in mercado["plugins"]]
    assert manifesto["name"] in nomes, (
        "o mercado anuncia um plugin com outro nome; instalar traz pasta "
        "vazia", nomes, manifesto["name"])


@pytest.mark.parametrize("caminho", _habilidades(), ids=lambda c: c.parent.name)
def test_a_habilidade_tem_cabecalho_com_nome_e_descricao(caminho):
    """Sem os dois, o aplicativo nao sabe quando oferecer a habilidade."""
    texto = caminho.read_text(encoding="utf-8")
    assert texto.startswith("---\n"), caminho
    cabecalho = texto.split("---", 2)[1]
    assert "name:" in cabecalho, caminho
    assert "description:" in cabecalho, caminho


@pytest.mark.parametrize("caminho", _habilidades(), ids=lambda c: c.parent.name)
def test_o_nome_declarado_bate_com_a_pasta(caminho):
    """Pasta e nome divergentes fazem a habilidade ser instalada com um nome
    e citada com outro."""
    cabecalho = caminho.read_text(encoding="utf-8").split("---", 2)[1]
    declarado = [l.split(":", 1)[1].strip() for l in cabecalho.splitlines()
                 if l.startswith("name:")][0]
    assert declarado == caminho.parent.name, (declarado, caminho.parent.name)


@pytest.mark.parametrize("caminho", _habilidades(), ids=lambda c: c.parent.name)
def test_a_habilidade_segue_o_estilo_da_banca(caminho):
    """Travessao nao entra em texto da banca, e a habilidade e texto da
    banca como qualquer peca."""
    texto = caminho.read_text(encoding="utf-8")
    assert "—" not in texto, "travessao em " + str(caminho)


def test_todo_portal_que_a_extensao_le_tem_habilidade():
    """Portal novo sem habilidade e portal que o advogado opera no escuro."""
    from justica_mcp import portal

    for sistema in portal.ADAPTADORES_DE_LEITURA:
        assert sistema in PORTAIS, (
            f"a extensao le peca no portal {sistema!r} e nao ha habilidade "
            "declarada para ele")
        pasta, _ = PORTAIS[sistema]
        assert (PASTA / pasta / "SKILL.md").exists(), (sistema, pasta)


@pytest.mark.parametrize("sistema", sorted(PORTAIS))
def test_o_que_a_habilidade_afirma_sobre_a_segunda_etapa_e_verdade(sistema):
    """A GUARDA QUE IMPORTA, lado da entrada.

    Cada habilidade diz ao advogado se aquele portal pede codigo depois da
    senha. Errar isso custa caro das duas formas: dizer que ha quando nao ha
    faz o advogado procurar um codigo que ninguem vai pedir; dizer que nao ha
    quando ha faz a corrida parar na tela do codigo com a tentativa da
    credencial unica ja gasta.
    """
    from justica_mcp import portal

    pasta, afirma_que_ha = PORTAIS[sistema]
    texto = (PASTA / pasta / "SKILL.md").read_text(encoding="utf-8")
    campo = portal.SELETORES_POR_SISTEMA[sistema]["campo_codigo"]
    no_codigo_ha = bool(campo) and campo != portal.SEM_SEGUNDO_FATOR

    # O texto diz o que a tabela acima registra? (pega habilidade reescrita)
    if afirma_que_ha:
        assert AFIRMA_QUE_HA in texto, (pasta, "nao afirma a segunda etapa")
        assert AFIRMA_QUE_NAO_HA not in texto, (pasta, "afirma as duas coisas")
    else:
        assert AFIRMA_QUE_NAO_HA in texto, (pasta, "nao nega a segunda etapa")

    # E o codigo concorda? (pega portal que mudou)
    assert no_codigo_ha == afirma_que_ha, (
        f"a habilidade {pasta} e o codigo discordam sobre a segunda etapa do "
        f"portal {sistema!r}: habilidade diz {afirma_que_ha}, codigo registra "
        f"{campo!r}")


def test_so_o_eproc_e_anunciado_sem_consulta_gratuita():
    """A GUARDA QUE IMPORTA, lado do custo.

    E a afirmacao mais cara das habilidades: ela decide se o advogado gasta
    ou nao a tentativa da conta unica. A habilidade do eproc manda avisar que
    ali TODA consulta e paga; as outras tres mandam tentar a gratuita antes.
    """
    from justica_mcp import portal

    gratuitos = set(portal.SISTEMAS_COM_CONSULTA_PUBLICA)
    assert gratuitos == {"pje", "esaj", "dcp"}, (
        "mudou quais portais tem consulta gratuita; as habilidades precisam "
        "mudar junto", gratuitos)

    eproc = (PASTA / "acesso-eproc" / "SKILL.md").read_text(encoding="utf-8")
    assert "não está escrita na extensão, e não será enquanto houver verificação humana" in eproc, (
        "a habilidade do eproc deixou de avisar que ali nao ha caminho "
        "gratuito")
    assert "Cloudflare" in eproc, (
        "a habilidade do eproc deixou de dizer POR QUE nao ha consulta "
        "gratuita, e sem o motivo alguem tenta escrever uma")


def test_a_habilidade_do_eproc_proibe_contornar_a_verificacao_humana():
    """Regra permanente da banca, e nao preferencia tecnica."""
    eproc = (PASTA / "acesso-eproc" / "SKILL.md").read_text(encoding="utf-8")
    baixo = eproc.lower()
    assert "contorne ou disfarce" in baixo, baixo[-400:]


def test_o_que_a_habilidade_do_eproc_afirma_sobre_o_codigo_e_verdade():
    """A habilidade afirma que, nas corridas de download do eproc, a propria
    extensao clica em "Acesso integra do processo". Se um dia o codigo deixar
    de fazer isso, a habilidade passa a mandar o advogado confiar num
    automatismo que nao existe, e ninguem perceberia.
    """
    import inspect

    from justica_mcp import portal

    caminho = PASTA / "eproc-acesso-integra" / "SKILL.md"
    if not caminho.exists():
        pytest.skip("habilidade do eproc nao distribuida")

    texto = caminho.read_text(encoding="utf-8").lower()
    assert "acesso integra do processo" in texto or "acesso íntegra do processo" in texto

    # O codigo cumpre o que ela afirma?
    assert hasattr(portal, "_acesso_a_integra"), (
        "a habilidade afirma que a extensao clica em Acesso integra do "
        "processo, e a funcao que faz isso sumiu")
    fonte = inspect.getsource(portal._baixar_integra)
    assert "_acesso_a_integra(" in fonte, (
        "a habilidade afirma que o download do eproc tenta o acesso a "
        "integra, e o caminho do download deixou de tentar")


def test_a_leitura_de_peca_tambem_conhece_a_integra():
    """A dica corrigiu uma falha real do caminho escrito hoje: a leitura
    dizia "nao achei" onde a resposta certa e "os documentos ainda nao foram
    liberados"."""
    import inspect

    from justica_mcp import documentos

    fonte = inspect.getsource(documentos.escolher_documento_do_evento)
    assert "integra" in fonte.lower(), (
        "a leitura de peca do eproc nao menciona o acesso a integra")


def test_o_que_a_habilidade_de_avisos_afirma_e_verdade(capsys):
    """A habilidade manda usar uma ferramenta, diz quanto vale cada fonte e
    diz o que ainda nao esta coberto. As tres afirmacoes sao conferidas
    contra o codigo, e a ultima EXECUTANDO: tribunal sem leitor tem de ser
    recusado, e nao respondido com lista vazia."""
    import json

    from justica_mcp import avisos

    texto = (PASTA / "avisos-e-prazos" / "SKILL.md").read_text(encoding="utf-8")

    assert "justica_avisos_do_tribunal" in texto
    manifesto = json.loads(
        (RAIZ / "conector" / "manifest.json").read_text(encoding="utf-8"))
    assert "justica_avisos_do_tribunal" in {t["name"] for t in manifesto["tools"]}, (
        "a habilidade manda usar uma ferramenta que o conector nao anuncia")

    assert "São Paulo é fonte oficial" in texto
    assert "Rio de Janeiro é fonte informativa" in texto
    assert avisos.FONTE_OFICIAL == "oficial" and avisos.FONTE_INFORMATIVA == "informativa"

    assert "Lista vazia **não** prova" in texto
    assert "NAO prova" in avisos.AVISO_LISTA_NAO_PROVA

    assert "os demais tribunais" in texto
    assert avisos.avisos_do_terminal("tjmg") == 2, (
        "a habilidade diz que os demais tribunais nao estao cobertos, e o "
        "codigo passou a responder por um deles")
    capsys.readouterr()


def test_a_habilidade_do_eproc_nao_volta_a_dizer_que_a_autenticacao_escapa_do_desafio():
    """Erro meu, corrigido no mesmo dia em que foi escrito.

    Escrevi que a verificacao humana "fica na consulta publica" e que o acesso
    autenticado "nao passa por ela". O proprio historico do codigo desmentia:
    o commit do perfil persistente, de 21/09/2026, registra que o desafio
    reaparecia a cada execucao e custava uma tentativa da credencial. Dizer o
    contrario ao advogado o faria achar que o perfil persistente e detalhe.
    """
    from justica_mcp import portal

    eproc = (PASTA / "acesso-eproc" / "SKILL.md").read_text(encoding="utf-8")
    assert "não passa por ela" not in eproc
    assert "Ela não fica só na consulta pública" in eproc
    # A medicao que sustenta a afirmacao continua no codigo.
    assert any("cloudflare" in m for m in portal.MARCAS_DESAFIO)
    # E a habilidade diz ONDE mediu, em vez de falar do eproc em geral.
    assert "eproc da 2ª Região em 21 de setembro de 2026" in eproc


def test_a_habilidade_do_eproc_separa_o_cadastro_de_cada_tribunal_e_cita_o_relogio():
    """Confirmado pelo advogado em 01/12/2026: o eproc estadual do Rio tem
    cadastro proprio. E a extensao passou a parar por relogio fora de hora; a
    habilidade precisa dizer que o remedio e o relogio, e nao a semente."""
    texto = (PASTA / "acesso-eproc" / "SKILL.md").read_text(encoding="utf-8")
    assert "Cada tribunal com eproc tem o seu cadastro" in texto
    assert "não é motivo para tentar ali o login da 2ª Região" in texto
    assert "e não regravar a semente" in texto


def test_a_habilidade_do_eproc_alerta_contra_apagar_as_contas_dos_outros_tribunais():
    """Parte 2 da pesquisa (01/12/2026): o video oficial do Tocantins manda
    excluir do aplicativo "todas as contas do eproc"."""
    texto = (PASTA / "acesso-eproc" / "SKILL.md").read_text(encoding="utf-8")
    assert "a semente do cofre deixa de valer" in texto
    assert "são outras contas e não devem ser apagadas" in texto
