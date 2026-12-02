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

    caminho = PASTA / "eproc-codigo-da-integra" / "SKILL.md"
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


# ==========================================================================
# O plugin inteiro, 01/12/2026: habilidade nao cita o que nao existe.
#
# As habilidades novas ensinam COMANDOS e FERRAMENTAS. Comando que nao existe,
# ensinado com toda a confianca de um texto bem escrito, manda o advogado
# digitar coisa que o terminal recusa, e foi exatamente o que aconteceu neste
# mesmo dia com o prefixo `.venv\Scripts\` que faltava. A guarda le o texto e
# pergunta ao proprio programa.
# ==========================================================================

import contextlib
import io
import re
import sys as _sys


def _ajuda(modulo: str, argv: list) -> str:
    """O texto de ajuda que o programa imprime, pedido a ele mesmo."""
    import importlib

    m = importlib.import_module(modulo)
    buf = io.StringIO()
    antes = _sys.argv
    try:
        _sys.argv = ["x"] + argv
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try:
                if modulo.endswith("diagnostico"):
                    m.main()
                else:
                    m.main(argv)
            except SystemExit:
                pass
    finally:
        _sys.argv = antes
    return buf.getvalue()


PROGRAMAS = {
    "justica-portal": "justica_mcp.portal",
    "justica-credenciais": "justica_mcp.credenciais",
}


def _subcomandos(programa: str) -> set:
    texto = _ajuda(PROGRAMAS[programa], ["--help"])
    m = re.search(r"\{([a-z,\-]+)\}", texto)
    assert m, texto[:300]
    return set(m.group(1).split(","))


def _trechos_de_codigo(texto: str) -> list:
    return re.findall(r"`([^`\n]+)`", texto)


def _todas_as_opcoes_conhecidas() -> str:
    """Toda ajuda de todo subcomando, mais o fonte dos scripts da pesquisa."""
    partes = [_ajuda("justica_mcp.diagnostico", ["--help"])]
    for programa, modulo in PROGRAMAS.items():
        for sub in _subcomandos(programa):
            partes.append(_ajuda(modulo, [sub, "--help"]))
    for script in (RAIZ / "scripts").glob("*.py"):
        partes.append(script.read_text(encoding="utf-8"))
    return "\n".join(partes)


def test_todo_comando_citado_existe():
    """Subcomando e opcao citados JUNTO de um programa tem de existir naquele
    subcomando, conferido pela ajuda do proprio programa."""
    for caminho in _habilidades():
        for trecho in _trechos_de_codigo(caminho.read_text(encoding="utf-8")):
            for programa, modulo in PROGRAMAS.items():
                if programa not in trecho:
                    continue
                resto = trecho.split(programa, 1)[1].split()
                if not resto or resto[0].startswith("-"):
                    continue
                sub = resto[0]
                assert sub in _subcomandos(programa), (
                    f"{caminho.parent.name} cita `{programa} {sub}`, que nao existe")
                ajuda = _ajuda(modulo, [sub, "--help"])
                for opcao in [t for t in resto[1:] if t.startswith("--")]:
                    assert opcao in ajuda, (
                        f"{caminho.parent.name} cita `{programa} {sub} {opcao}`, "
                        "opcao que o subcomando nao tem")


def test_toda_opcao_citada_existe_em_algum_lugar():
    """Opcao citada sozinha (`--janela`, `--confirmo-varredura`) tem de
    existir em algum comando da extensao ou script da pesquisa."""
    conhecidas = _todas_as_opcoes_conhecidas()
    for caminho in _habilidades():
        for trecho in _trechos_de_codigo(caminho.read_text(encoding="utf-8")):
            if trecho.startswith("git "):
                continue  # opcao do git, e nao da extensao
            for opcao in re.findall(r"(?<![\w-])(--[a-z][a-z0-9-]+)", trecho):
                assert opcao in conhecidas, (
                    f"{caminho.parent.name} cita a opcao {opcao}, que nenhum "
                    "comando da extensao tem")


def test_toda_ferramenta_citada_existe_no_conector():
    import json

    manifesto = json.loads((RAIZ / "conector" / "manifest.json").read_text(encoding="utf-8"))
    nomes = {t["name"] for t in manifesto["tools"]}
    for caminho in _habilidades():
        for nome in re.findall(r"`(justica_[a-z_]+)`", caminho.read_text(encoding="utf-8")):
            assert nome in nomes, f"{caminho.parent.name} cita `{nome}`, que o conector nao tem"


def test_toda_habilidade_citada_existe():
    """`extensao-justica` e instalada a parte; todas as outras sao deste plugin."""
    externas = {"extensao-justica"}
    existentes = {c.parent.name for c in _habilidades()}
    padrao = re.compile(r"habilidades?\s+((?:`[a-z0-9-]+`(?:,\s*|\s+e\s+)?)+)")
    for caminho in _habilidades() + [PLUGIN / "README.md"]:
        texto = caminho.read_text(encoding="utf-8")
        citadas = set()
        for grupo in padrao.findall(texto):
            citadas.update(re.findall(r"`([a-z0-9-]+)`", grupo))
        if caminho.parent.name == "guia-rapido-da-extensao" or caminho.name == "README.md":
            for linha in texto.splitlines():
                if linha.startswith("|"):
                    citadas.update(n for n in re.findall(r"`([a-z0-9-]+)`", linha)
                                   if "-" in n)
        for nome in citadas - externas:
            assert nome in existentes, f"{caminho} cita a habilidade `{nome}`, que nao existe"


def _botoes_da_secao(texto: str, titulo: str) -> list:
    secao = texto.split(titulo, 1)[1].split("\n## ", 1)[0]
    return re.findall(r"\"([^\"]+)\"", secao)


def test_o_que_a_habilidade_de_ciencia_diz_que_a_trava_barra_ela_barra():
    """Afirmar que a trava barra um botao que ela deixa passar e pior que
    nao dizer nada: o leitor relaxa."""
    from justica_mcp.core.guarda_navegacao import GuardaNavegacao

    texto = (PASTA / "ciencia-e-prazos" / "SKILL.md").read_text(encoding="utf-8")
    botoes = _botoes_da_secao(texto, "## O que a trava da extensão barra")
    assert len(botoes) >= 5, botoes
    for botao in botoes:
        assert GuardaNavegacao._termo_de_risco(f"text={botao}"), botao


def test_os_botoes_que_o_segundo_fator_manda_nunca_tocar_estao_barrados():
    from justica_mcp.core.guarda_navegacao import GuardaNavegacao

    texto = (PASTA / "segundo-fator" / "SKILL.md").read_text(encoding="utf-8")
    assert "A trava da extensão já barra os dois" in texto
    for botao in ("Desativar 2FA", "Cancelar Dispositivos Liberados"):
        assert botao in texto
        assert GuardaNavegacao._termo_de_risco(f"text={botao}"), botao


def test_o_limite_do_relogio_dito_nas_habilidades_e_o_do_codigo():
    from justica_mcp.core import relogio

    for pasta in ("segundo-fator", "acesso-eproc"):
        texto = (PASTA / pasta / "SKILL.md").read_text(encoding="utf-8")
        assert f"chegar a {relogio.LIMITE_PARA_RECUSAR} segundos" in texto, pasta


def test_o_alerta_do_stj_acompanha_o_codigo():
    """No dia em que o campo do codigo da Central for configurado, este teste
    falha de proposito: a habilidade precisa deixar de dizer que nao e."""
    from justica_mcp import portal

    texto = (PASTA / "acesso-stj" / "SKILL.md").read_text(encoding="utf-8")
    assert "ainda não tem o campo do código configurado" in texto
    assert portal.SELETORES_POR_SISTEMA["cpe"]["campo_codigo"] == "", (
        "a extensao passou a preencher o codigo da Central; atualize acesso-stj")


def test_os_rotulos_do_mapa_sao_os_que_a_varredura_imprime():
    from justica_mcp import mapa_nacional as mn

    reais = {mn.SEM_RESPOSTA, mn.RESPOSTA_DE_ERRO, mn.NAO_IDENTIFICADO,
             mn.BLOQUEIO_DO_PORTAL, mn.RECUSA_POR_PAIS}
    texto = (PASTA / "mapa-de-tribunais" / "SKILL.md").read_text(encoding="utf-8")
    citados = {r.lower() for r in re.findall(r"`\[([A-Z-]+)\]`", texto)}
    assert citados == reais, (citados, reais)


def test_o_guia_rapido_classifica_o_custo_como_o_conector_declara():
    """Gratuito tem de ser `somente_leitura` no conector; o que gasta
    tentativa, nao."""
    fonte = (RAIZ / "src" / "justica_mcp" / "tools.py").read_text(encoding="utf-8")

    def somente_leitura(nome):
        i = fonte.index(f'name="{nome}"')
        return "somente_leitura(" in fonte[i:i + 200]

    texto = (PASTA / "guia-rapido-da-extensao" / "SKILL.md").read_text(encoding="utf-8")
    gratis = texto.split("**Gratuito**", 1)[1].split("**Gasta tentativa**", 1)[0]
    gasta = texto.split("**Gasta tentativa**", 1)[1].split("\n\n", 1)[0]
    gasta = gasta.split("Antes de qualquer uma", 1)[0]
    gratis_nomes = re.findall(r"`(justica_[a-z_]+)`", gratis)
    gasta_nomes = re.findall(r"`(justica_[a-z_]+)`", gasta)
    assert len(gratis_nomes) >= 10 and len(gasta_nomes) >= 3
    for nome in gratis_nomes:
        assert somente_leitura(nome), f"{nome} esta como gratuito no guia"
    for nome in gasta_nomes:
        assert not somente_leitura(nome), f"{nome} esta como gasta-tentativa no guia"


def test_o_guia_rapido_lista_os_tribunais_que_a_extensao_conhece():
    from justica_mcp.core.tribunais import TRIBUNAIS

    texto = (PASTA / "guia-rapido-da-extensao" / "SKILL.md").read_text(encoding="utf-8")
    secao = texto.split("## Tribunais que a extensão conhece", 1)[1].split("\n## ", 1)[0]
    assert len(TRIBUNAIS) == 5, "tribunal novo na extensao: atualize o guia rapido"
    for nome in ("Superior Tribunal de Justiça", "2ª Região", "1ª Região",
                 "Tribunal de Justiça do Rio de Janeiro", "Tribunal de Justiça de São Paulo"):
        assert nome in secao, nome


@pytest.mark.parametrize("caminho", _habilidades(), ids=lambda c: c.parent.name)
def test_o_cabecalho_e_yaml_valido(caminho):
    """Visto em 01/12/2026, no Claude Code do escritorio: a descricao de
    `cofre-de-credenciais` tinha "(justica-credenciais): ver", e dois-pontos
    seguido de espaco no meio de um valor sem aspas e YAML invalido. O Claude
    Code nao leu a descricao (custo fixo abaixo de 20 tokens, contra 70 a 130
    das outras), e a habilidade deixaria de ser oferecida sozinha. O teste de
    cabecalho de entao so procurava as palavras "name:" e "description:", e
    passou. Este le o cabecalho de verdade."""
    cabecalho = caminho.read_text(encoding="utf-8").split("---", 2)[1]
    for linha in cabecalho.strip().splitlines():
        chave, _, valor = linha.partition(": ")
        assert ": " not in valor or valor[:1] in "\"'", (
            f"{caminho.parent.name}: '{chave}' tem dois-pontos e espaco no meio do "
            "valor sem aspas; o YAML quebra")
    try:
        import yaml
    except ImportError:
        return
    dados = yaml.safe_load(cabecalho)
    assert dados["name"] == caminho.parent.name
    assert len(dados["description"]) > 100, caminho.parent.name


def test_a_tabela_de_limites_da_habilidade_bate_com_as_regras_do_codigo():
    """A habilidade e a conferencia automatica dizem os mesmos limites. Limite
    novo no codigo sem linha na habilidade, ou o contrario, divergem calados."""
    from justica_mcp.conferencia import REGRAS

    texto = (PASTA / "conferencia-antes-do-protocolo" / "SKILL.md").read_text(encoding="utf-8")
    tabela = texto.split("## Limites de arquivo encontrados", 1)[1].split("\n## ", 1)[0]
    for (tribunal, sistema), regra in REGRAS.items():
        for valor in (regra.mb_por_arquivo, regra.mb_midia, regra.mb_total):
            if valor is not None:
                assert f"{valor:g} MB" in tabela, (tribunal, sistema, valor)
        if regra.max_arquivos is not None:
            assert f"{regra.max_arquivos - 1} anexos" in tabela, (tribunal, sistema)
        if regra.pdfa_obrigatorio:
            assert "PDF/A" in tabela


# Habilidades que a organizacao ja instala por conta propria, vistas na lista
# do escritorio em 01/12/2026. Nome igual no plugin faz as duas disputarem o
# mesmo assunto: foi o caso da `eproc-acesso-integra`, renomeada em 02/12/2026.
HABILIDADES_DA_ORGANIZACAO = {
    "extensao-justica", "eproc-acesso-integra", "analise-processual",
    "dossie-processual", "monitoramento-processual", "calculadora-prazos",
    "kemmer-visual-law", "calculos-juridicos", "jurimetria",
}


def test_nenhuma_habilidade_do_plugin_repete_nome_da_organizacao():
    do_plugin = {c.parent.name for c in _habilidades()}
    assert not (do_plugin & HABILIDADES_DA_ORGANIZACAO), do_plugin & HABILIDADES_DA_ORGANIZACAO
