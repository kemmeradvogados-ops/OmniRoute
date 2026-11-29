"""Portal que demora deve dizer isso, e nao despejar um rastreamento.

Em 29/11/2026, em campo, a consulta publica do Tribunal de Justica do Rio de
Janeiro estourou o teto de 30 segundos e o comando terminou com trinta linhas
de rastreamento do Playwright. Medido na sequencia, do lado de fora: a pagina
final daquele portal levou 55 segundos para responder. Nao era endereco
errado, nao era configuracao, nao era defeito de codigo: o portal e lento.

O defeito era a MENSAGEM. Quem le um rastreamento de `Page.goto: Timeout
30000ms exceeded` nao tem como deduzir que a resposta e aumentar os segundos,
e e justamente quem usa a ferramenta sem ler codigo que precisa dessa frase.

O conserto fica em `buscar_publico`, e nao no comando de linha: assim vale
para todo mundo que chama, e nao so para quem passa pelo terminal. Dois
caminhos para o mesmo recado divergem, e esta semana cobrou isso tres vezes.
"""

import pytest


class _PaginaQueDemora:
    """Dublê que estoura o teto na navegacao, como o portal lento faz."""

    url = "https://exemplo.invalido/1g/ConsultaPublica/listView.seam"

    def goto(self, *_a, **_k):
        from playwright.sync_api import TimeoutError as TempoEsgotado

        raise TempoEsgotado(
            'Page.goto: Timeout 30000ms exceeded.\n'
            'Call log:\n  - navigating to "https://exemplo.invalido/..."')


class _GuardaQueLibera:
    permissoes: list = []

    def pode_executar(self, *_a, **_k):
        return True


class _Numero:
    formatado = "0000001-11.2020.8.19.0001"


def test_portal_lento_vira_recusa_explicada_e_nao_rastreamento():
    from justica_mcp.pje import ConsultaPJeIndisponivel, buscar_publico

    with pytest.raises(ConsultaPJeIndisponivel) as erro:
        buscar_publico(_PaginaQueDemora(), _GuardaQueLibera(), _Numero(),
                       "https://exemplo.invalido/1g/login.seam", segundos=30)

    texto = str(erro.value)
    # Os tres fatos que quem le precisa para agir, e que o rastreamento nao da.
    assert "30" in texto, "nao diz quantos segundos esperou"
    assert "--segundos" in texto, "nao diz como dar mais tempo ao portal"
    assert "pesquisado" in texto.lower(), (
        "nao deixa claro que nada chegou a ser consultado")


def test_a_recusa_por_demora_nao_e_confundida_com_processo_inexistente():
    """Sao conclusoes opostas. "O portal nao respondeu" nunca pode ser lido
    como "o processo nao existe": no segundo caso o advogado para de
    procurar."""
    from justica_mcp.pje import ConsultaPJeIndisponivel, buscar_publico

    with pytest.raises(ConsultaPJeIndisponivel) as erro:
        buscar_publico(_PaginaQueDemora(), _GuardaQueLibera(), _Numero(),
                       "https://exemplo.invalido/1g/login.seam", segundos=30)

    baixo = str(erro.value).lower()
    # Proibir a palavra seria grosseiro: a mensagem PRECISA dizer "isto nao
    # diz que o processo nao existe", e essa frase contem "nao existe". O que
    # se exige e a negacao explicita, que e o oposto de sugerir ausencia.
    assert "nao diz que o processo nao existe" in baixo, (
        "falta a negacao explicita, e sem ela a demora pode ser lida como "
        "ausencia do processo")
    for proibida in ("nao encontrado", "sem resultado"):
        assert proibida not in baixo, (
            f"a recusa por demora sugere ausencia do processo: {proibida!r}")


# ==========================================================================
# A BUSCA AUTENTICADA TEM O MESMO DEFEITO, E PIOR.
#
# `buscar_publico` e `buscar_autenticado` abriam a tela com a mesma linha, sem
# tratar a demora. Na autenticada o estrago e maior: a tentativa JA FOI PAGA
# quando o tempo estoura, e quem le um rastreamento nao sabe se pode repetir.
# Repetir custa outra tentativa da conta do escritorio, e e assim que a conta
# se bloqueia.
#
# Por isso o conserto e UM, compartilhado. Dois trechos iguais nao ficam
# iguais: ficam divergentes, e esta semana cobrou isso tres vezes.

def test_a_busca_autenticada_tambem_explica_a_demora():
    from justica_mcp.pje import ConsultaPJeIndisponivel, buscar_autenticado

    with pytest.raises(ConsultaPJeIndisponivel) as erro:
        buscar_autenticado(_PaginaQueDemora(), _GuardaQueLibera(), _Numero(),
                           "https://exemplo.invalido/1g/login.seam",
                           segundos=30)
    assert "--segundos" in str(erro.value)


def test_a_demora_depois_de_autenticar_avisa_que_a_tentativa_foi_gasta():
    """Sem isso, o advogado repete o comando achando que nada aconteceu."""
    from justica_mcp.pje import ConsultaPJeIndisponivel, buscar_autenticado

    with pytest.raises(ConsultaPJeIndisponivel) as erro:
        buscar_autenticado(_PaginaQueDemora(), _GuardaQueLibera(), _Numero(),
                           "https://exemplo.invalido/1g/login.seam",
                           segundos=30)
    baixo = str(erro.value).lower()
    # Procurar so a palavra "tentativa" seria inutil: a mensagem da busca
    # publica tambem a contem, em "nao custou tentativa nenhuma", que e o
    # SENTIDO OPOSTO. Conferido reintroduzindo o defeito: a guarda passava
    # pela palavra e deixava passar a mensagem errada.
    assert "ja foi consumida" in baixo, (
        "nao avisa que a tentativa da conta do escritorio ja foi consumida")
    assert "nao custou tentativa" not in baixo, (
        "diz que nao custou tentativa, depois de autenticar")


def test_o_tratamento_da_demora_e_um_so_e_nao_dois_trechos_iguais():
    """Guarda contra a volta do copiar e colar: as duas buscas chamam o mesmo
    ajudante, entao nao ha como uma melhorar e a outra ficar para tras."""
    import inspect

    from justica_mcp import pje

    for funcao in (pje.buscar_publico, pje.buscar_autenticado):
        fonte = inspect.getsource(funcao)
        assert "pagina.goto(" not in fonte, (
            f"{funcao.__name__} abre a tela direto, fora do ajudante comum")
        assert "abrir_a_tela(" in fonte, (
            f"{funcao.__name__} nao usa o ajudante comum")
