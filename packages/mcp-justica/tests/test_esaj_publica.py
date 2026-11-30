"""Consulta publica do e-SAJ, sem login.

Medido em 30/11/2026, com navegador de verdade e sem autenticar: a tela
`cposg/open.do?servico=190201` abre o formulario de consulta de SEGUNDO GRAU
sem pedir senha, com os campos exatamente como `esaj.py` ja os conhece desde
setembro. O mesmo vale para `cpopg` no primeiro grau.

Ou seja, a consulta do e-SAJ nunca precisou de login, e a parte dificil ja
estava escrita: `buscar` abre a tela do grau certo, confere o que entrou no
campo mascarado e consulta. A consulta publica REAPROVEITA essa funcao
inteira, em vez de ter a sua copia, que divergiria.

A unica diferenca e o comeco: `buscar` ancora a permissao em `pagina.url`, e
numa aba recem aberta isso e `about:blank`, que nao ancora nada.
"""

import pytest

from justica_mcp.core.cnj import parse_numero

PRIMEIRO = parse_numero("0000001-78.2020.8.26.0100")
SEGUNDO = parse_numero("2081722-17.2026.8.26.0000")


def test_a_tela_sai_do_grau_do_proprio_numero():
    """Ninguem informa o grau: ele esta no numero. Origem 0000 e segundo."""
    from justica_mcp.esaj import tela_para

    assert "cpopg" in tela_para(PRIMEIRO).url
    assert "cposg" in tela_para(SEGUNDO).url


def test_a_consulta_publica_nao_depende_de_endereco_do_env():
    """As telas sao fixas no codigo e publicas. Exigir chave do .env aqui
    faria a consulta gratuita precisar de configuracao que ela nao usa."""
    import inspect

    from justica_mcp import esaj

    fonte = inspect.getsource(esaj.buscar_publico)
    assert "tela_para" in fonte
    assert "url_de_login" not in fonte and "_2G_URL" not in fonte


def test_a_consulta_publica_reaproveita_a_busca_e_nao_copia():
    """Quinto caso de informacao duplicada evitado nesta semana."""
    import inspect

    from justica_mcp import esaj

    fonte = inspect.getsource(esaj.buscar_publico)
    assert "buscar(" in fonte, "a consulta publica tem a sua propria copia"
    assert "campo_numero" not in fonte, (
        "a consulta publica voltou a preencher o formulario por conta propria")


# ------------------------------------------- o processo que voltou e o pedido

class _Tela:
    def __init__(self, texto):
        self._texto = texto

    def inner_text(self):
        return self._texto


class _Pagina:
    url = "https://esaj.tjsp.jus.br/cposg/show.do"

    def __init__(self, numero_na_tela=None):
        self._numero = numero_na_tela

    def query_selector(self, seletor):
        if seletor == "#numeroProcesso" and self._numero is not None:
            return _Tela(self._numero)
        return None


def test_a_pagina_do_processo_pedido_passa():
    from justica_mcp.esaj import conferir_o_processo

    conferir_o_processo(_Pagina("2081722-17.2026.8.26.0000"), SEGUNDO)


def test_pagina_de_outro_processo_e_recusada():
    """O portal pode cair noutro feito. Ler sem conferir entregaria o
    processo errado com a cara do certo."""
    from justica_mcp.esaj import ConsultaESAJIndisponivel, conferir_o_processo

    with pytest.raises(ConsultaESAJIndisponivel) as erro:
        conferir_o_processo(_Pagina("0000001-78.2020.8.26.0100"), SEGUNDO)
    assert "2081722-17.2026.8.26.0000" in str(erro.value)


def test_tela_sem_numero_nao_passa_por_pagina_do_processo():
    """Ausencia do numero nao prova que a tela e a certa: pode ser a lista
    de resultado, um recado do portal ou a propria tela de busca."""
    from justica_mcp.esaj import ConsultaESAJIndisponivel, conferir_o_processo

    with pytest.raises(ConsultaESAJIndisponivel) as erro:
        conferir_o_processo(_Pagina(None), SEGUNDO)
    # A MENSAGEM CERTA. Sem a guarda, o texto sai vazio e a comparacao de
    # digitos recusa assim mesmo, mas dizendo "a pagina aberta nao e a de X:
    # a tela mostra (vazio)", que sugere outra pagina em vez de nenhuma.
    texto = str(erro.value).lower()
    assert "nao mostra #numeroprocesso" in texto, texto
    assert "lista de resultado" in texto, texto


def test_a_conferencia_ignora_pontuacao_e_nao_o_numero():
    """A tela pode exibir com ou sem separadores; o que importa sao os vinte
    digitos, e nao a pontuacao."""
    from justica_mcp.esaj import conferir_o_processo

    conferir_o_processo(_Pagina("20817221720268260000"), SEGUNDO)


# ================================================ o modal "SELECIONE O PROCESSO"
#
# Medido em 30/11/2026, sem login, no processo de referencia deste portal.
#
# No SEGUNDO GRAU a busca NAO cai na pagina do processo: cai num modal
# "SELECIONE O PROCESSO", com um radio `name=processoSelecionado` por opcao e
# o botao `#pbConsultar` para confirmar. Mesmo padrao do Portal de Servicos,
# onde a lista vem antes da tela.
#
# A tela trouxe TRES radios: um visivel, cujo cabecalho carrega o numero
# pedido, e dois ocultos, que sao incidentes do processo e so aparecem ao
# expandir `#btnExpand`. Os incidentes NAO trazem numero no item.
#
# Dai a regra: escolhe-se pelo NUMERO no cabecalho, e nao por posicao. O
# primeiro radio ser o principal foi o que esta tela mostrou, e nao uma lei
# do portal: amanha a ordem pode mudar, e posicao nao e identidade.

ENTRADAS = [
    {"valor": "RI009E46Y0000", "visivel": True,
     "numero_no_item": "2081722-17.2026.8.26.0000"},
    {"valor": "RI009E46Y12KW", "visivel": False, "numero_no_item": ""},
    {"valor": "RI009E46Y12KX", "visivel": False, "numero_no_item": ""},
]


def test_o_radio_e_escolhido_pelo_numero_do_cabecalho():
    from justica_mcp.esaj import radio_do_processo

    assert radio_do_processo(ENTRADAS, SEGUNDO) == "RI009E46Y0000"


def test_incidentes_sem_numero_no_item_nunca_sao_escolhidos():
    """Eles sao outros feitos. Abrir um no lugar do pedido entregaria o
    processo errado com a cara do certo."""
    from justica_mcp.esaj import ConsultaESAJIndisponivel, radio_do_processo

    so_incidentes = [e for e in ENTRADAS if not e["numero_no_item"]]
    with pytest.raises(ConsultaESAJIndisponivel):
        radio_do_processo(so_incidentes, SEGUNDO)


def test_a_escolha_nao_e_por_posicao():
    """Se a ordem mudar, a escolha tem de continuar certa."""
    from justica_mcp.esaj import radio_do_processo

    invertidas = list(reversed(ENTRADAS))
    assert radio_do_processo(invertidas, SEGUNDO) == "RI009E46Y0000"


def test_duas_opcoes_com_o_mesmo_numero_recusam():
    from justica_mcp.esaj import ConsultaESAJIndisponivel, radio_do_processo

    duplicado = ENTRADAS + [{"valor": "OUTRO", "visivel": True,
                             "numero_no_item": "2081722-17.2026.8.26.0000"}]
    with pytest.raises(ConsultaESAJIndisponivel) as erro:
        radio_do_processo(duplicado, SEGUNDO)
    # A MENSAGEM CERTA, e nao qualquer recusa. Sem a guarda, a execucao cai
    # na saida de baixo e diz "nenhuma opcao da lista e este numero", que e o
    # oposto do que houve: havia DUAS. A primeira versao deste teste procurava
    # o digito "2", presente nas duas mensagens, e passava com o defeito.
    texto = str(erro.value).lower()
    assert "2 opcoes" in texto, texto
    assert "nenhuma opcao" not in texto, texto


def test_nenhuma_opcao_com_o_numero_recusa_dizendo_o_que_ha():
    from justica_mcp.esaj import ConsultaESAJIndisponivel, radio_do_processo

    outro = [{"valor": "X", "visivel": True,
              "numero_no_item": "0000001-78.2020.8.26.0100"}]
    with pytest.raises(ConsultaESAJIndisponivel) as erro:
        radio_do_processo(outro, SEGUNDO)
    assert "0000001-78.2020.8.26.0100" in str(erro.value)


def test_a_conferencia_do_radio_ignora_pontuacao():
    from justica_mcp.esaj import radio_do_processo

    sem_pontos = [{"valor": "Z", "visivel": True,
                   "numero_no_item": "20817221720268260000"}]
    assert radio_do_processo(sem_pontos, SEGUNDO) == "Z"


def test_o_botao_da_lista_e_o_do_modal_e_nao_o_do_formulario():
    """A primeira medicao achou `#pbConsultar`, de texto "Consultar", e eu o
    tomei pelo botao da lista. A corrida de campo desmentiu na hora:
    "<div id=modalIncidentes> intercepts pointer events". Aquele botao e o do
    formulario de busca, que ficou ATRAS do modal."""
    from justica_mcp.esaj import BOTAO_DO_MODAL, SEGUNDO_GRAU

    assert BOTAO_DO_MODAL != SEGUNDO_GRAU.botao_consultar
    assert BOTAO_DO_MODAL == "#botaoEnviarIncidente"


def test_fechar_e_expandir_nunca_sao_clicados():
    """Fechar joga fora a busca ja feita; expandir revela incidentes, que
    sao outros feitos e nao o processo pedido."""
    from justica_mcp.esaj import NUNCA_CLICAR_NO_MODAL, escolher_no_modal
    import inspect

    fonte = inspect.getsource(escolher_no_modal)
    for proibido in NUNCA_CLICAR_NO_MODAL:
        assert proibido not in fonte, f"{proibido} entrou no caminho da escolha"
