"""O ensaio de login tem de perguntar a TELA qual familia esta nela.

Achado em campo em 30/11/2026, no eproc do Tribunal de Justica do Rio de
Janeiro. O comando `ensaiar-login` travou trinta segundos e terminou em
rastreamento cru do Playwright, tentando clicar num elemento invisivel.

A causa: o ensaio resolvia os seletores pelo NOME DO SISTEMA, e so por ele.
Naquele portal o sistema e `eproc`, mas a tela e um Keycloak, e os campos do
eproc existem no documento como restos OCULTOS. O ensaio achou `#txtUsuario`
pelo documento, tentou clicar, e ele nao estava na tela.

O caminho de login de verdade nao erra isso: ele pergunta a tela, por
`familia_da_tela`, cujo proprio comentario diz que "a escolha final dos
seletores nao pode sair so do nome do sistema; ela sai da TELA, quando a tela
desmente a configuracao". O ensaio ficou para tras.

Isto importa mais no ensaio do que em qualquer outro lugar: ele existe para
diagnosticar DE GRACA antes de gastar a tentativa da conta do escritorio. Um
ensaio que mente sobre os campos manda o operador procurar defeito onde nao
ha.
"""

import inspect

import pytest


def test_o_ensaio_pergunta_a_tela_qual_familia_esta_nela():
    from justica_mcp import portal

    fonte = inspect.getsource(portal.ensaiar_login)
    assert "familia_da_tela(" in fonte, (
        "o ensaio resolve os seletores so pelo nome do sistema, e a tela "
        "pode desmentir a configuracao")


def test_o_ensaio_so_preenche_campo_que_esta_na_tela():
    """`achar_opcional` acha no DOCUMENTO; `elemento_visivel` acha na TELA.

    Clicar no que esta no documento e nao na tela trava trinta segundos e
    termina em rastreamento, que foi exatamente o que aconteceu.
    """
    from justica_mcp import portal

    fonte = inspect.getsource(portal.ensaiar_login)
    trecho = fonte.split("for seletor, valor, rotulo in", 1)
    assert len(trecho) == 2, "mudou a forma do laco de preenchimento"
    corpo = trecho[1].split("print()", 1)[0]
    # O QUE IMPORTA E DE ONDE SAI O ELEMENTO QUE SE CLICA. A primeira versao
    # proibia qualquer uso de `achar_opcional` no laco, e isso era grosseiro:
    # ele e usado de proposito para distinguir campo AUSENTE de campo presente
    # e OCULTO, que pedem providencias diferentes.
    atribuicao = [l.strip() for l in corpo.splitlines()
                  if l.strip().startswith("elemento =")]
    assert atribuicao == ["elemento = elemento_visivel(pagina, seletor)"], atribuicao


def test_campo_fora_da_tela_vira_recusa_explicada():
    """Nao basta nao travar: a recusa tem de dizer o que houve, porque quem
    le o ensaio esta justamente tentando entender a tela."""
    from justica_mcp import portal

    fonte = inspect.getsource(portal.ensaiar_login)
    # A MENSAGEM, e nao o comentario. A primeira versao procurava "no
    # documento", frase que tambem aparece num comentario do proprio conserto,
    # entao ela passava com o defeito de volta.
    impressas = [l for l in fonte.splitlines()
                 if l.strip().startswith("print(") and "DOCUMENTO" in l]
    assert impressas, (
        "a recusa nao distingue campo ausente de campo presente e oculto")


from conftest import navegador_de_teste

semNavegador = pytest.mark.skipif(
    navegador_de_teste() is None, reason="sem Chromium instalado")


@semNavegador
def test_a_familia_do_keycloak_e_reconhecida_pelo_campo_visivel():
    """Guarda do mecanismo em que o conserto se apoia: a familia sai do campo
    de usuario VISIVEL, e nao da presenca no documento.

    NAVEGADOR DE VERDADE, porque `elemento_visivel` pergunta ao navegador o
    que esta na tela. Um duble fino nao responde isso, e eu ja errei assim
    hoje.
    """
    from playwright.sync_api import sync_playwright

    from justica_mcp.portal import familia_da_tela

    with sync_playwright() as p:
        nav = p.chromium.launch(executable_path=navegador_de_teste())
        pagina = nav.new_page()
        # A TELA DO EPROC DO RIO, como o relato de campo a mostrou: o campo do
        # Keycloak visivel, e o do eproc presente e oculto.
        pagina.set_content(
            '<!doctype html><title>Sign in to eproc</title>'
            '<input id="txtUsuario" type="hidden">'
            '<input id="pwdSenha" type="hidden">'
            '<input id="username" type="text">'
            '<input id="password" type="text">')
        achada = familia_da_tela(pagina)
        nav.close()

    assert achada is not None, "nenhuma familia reconhecida"
    assert achada["nome"] == "keycloak", achada["nome"]
