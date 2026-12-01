"""Leitura do painel do advogado: nome da fila e quantidade, e nada alem.

POR QUE ESTE ARQUIVO EXISTE

A pergunta "quanta coisa ha para fazer" so tinha resposta abrindo a lista de
intimacoes, e abrir intimacao DA CIENCIA e inicia prazo. A pergunta barata
estava custando caro.

O painel responde a ela sem abrir nada. Mas a saida do terminal e colada em
conversa, e o painel fica ao lado de numero de processo e nome de parte. Entao
a leitura tem duas obrigacoes, e os testes daqui guardam as duas:

1. CASAR rotulo com quantidade sem supor a coluna. A medicao de 01/12/2026 no
   eproc da 2a Regiao achou tabelas de quatro colunas e de duas na mesma tela,
   e um relato de estrutura nao diz em qual coluna mora o numero. Supor a
   coluna custaria outra autenticacao para descobrir que a suposicao errou.
2. NUNCA deixar passar dado de cliente. Numero de processo, inscricao na Ordem
   e nome de parte nao podem sair daqui, nem por acidente de layout.

Nenhum numero deste arquivo tem forma de processo, de proposito: o guarda de
`test_seguranca.py` conta numero com forma de processo na arvore inteira.
"""

from __future__ import annotations

import pytest

from justica_mcp.portal import (
    GrupoDoPainel,
    Localizador,
    _celulas_da_linha,
    ler_painel,
    localizadores_da_linha,
    quantidade_de_localizador,
    relatar_painel,
    rotulo_de_localizador,
)


# --------------------------------------------------------------------------
# Tela falsa, montada a partir da ESTRUTURA medida em 01/12/2026. Sem dado de
# ninguem: so os nomes de fila e os identificadores que o proprio portal gera.
# --------------------------------------------------------------------------

class _Ancora:
    def __init__(self, texto):
        self._texto = texto

    def inner_text(self):
        return self._texto

    def get_attribute(self, _nome):
        return None


class _Celula:
    def __init__(self, texto="", ident="", ancoras=()):
        self._texto = texto
        self._ident = ident
        self._ancoras = list(ancoras)

    def inner_text(self):
        de_dentro = " ".join(a.inner_text() for a in self._ancoras)
        return f"{self._texto} {de_dentro}".strip()

    def get_attribute(self, nome):
        return self._ident if nome == "id" else None

    def query_selector_all(self, seletor):
        return list(self._ancoras) if seletor == "a" else []


class _Linha:
    def __init__(self, *celulas):
        self._celulas = list(celulas)

    def query_selector_all(self, seletor):
        return list(self._celulas) if seletor == "td, th" else []


class _Legenda:
    def __init__(self, texto):
        self._texto = texto

    def inner_text(self):
        return self._texto


class _Bloco:
    """Um `fieldset`, que e como o painel medido agrupa as filas."""

    def __init__(self, legenda=None, ident="", linhas=(), aninhado=None):
        self._legenda = _Legenda(legenda) if legenda is not None else None
        self._ident = ident
        self._linhas = list(linhas)
        self._aninhado = aninhado

    def query_selector(self, seletor):
        if seletor == "legend":
            return self._legenda
        if seletor == "fieldset":
            return self._aninhado
        return None

    def query_selector_all(self, seletor):
        return list(self._linhas) if seletor == "tr" else []

    def get_attribute(self, nome):
        return self._ident if nome == "id" else None


class _Pagina:
    def __init__(self, *blocos):
        self._blocos = list(blocos)

    def query_selector_all(self, seletor):
        return list(self._blocos) if seletor == "fieldset" else []


def _fila(rotulo, ident, quantidade):
    """Uma linha na forma medida: a celula do rotulo leva o identificador, e a
    contagem e uma LIGACAO dentro da celula ao lado."""
    return _Linha(
        _Celula(texto=rotulo, ident=ident),
        _Celula(ancoras=[_Ancora(str(quantidade))]),
    )


def _secao_de_citacoes(secao, prazo_aberto, urgentes):
    """Um bloco de "Citacoes/Intimacoes", como os tres medidos (uma secao por
    tribunal) no painel do eproc da 2a Regiao."""
    return _Bloco(
        legenda=f"Citações/Intimações {secao}",
        ident=f"fldCitacaoIntimacao{secao}",
        linhas=[
            _fila("Processos com prazo em aberto",
                  "processoscomprazoemaberto", prazo_aberto),
            _fila("Processos com prazo em aberto - urgentes",
                  "processoscomprazoemaberto-urgente", urgentes),
        ],
    )


# --------------------------------------------------------------------------
# O rotulo: o que pode ser publicado e o que nao pode
# --------------------------------------------------------------------------

@pytest.mark.parametrize("texto", [
    "Processos com prazo em aberto",
    "Processos pendentes de citação/intimação",
    "Processos pendentes de citação - art 334 CPC",
    "Decursos de prazo nos últimos 30 dias",
    "Audiências futuras",
])
def test_rotulo_de_fila_passa(texto):
    """Rotulo de verdade chega a tres digitos e tem de passar inteiro."""
    assert rotulo_de_localizador(texto) == texto


@pytest.mark.parametrize("texto", [
    "0000001-16.2019.8.19.0001",          # numero de processo, com pontuacao
    "00000019920268190001",               # numero de processo, so digitos
    "RJ000111",                           # inscricao na Ordem
    "1234",                               # corrida de quatro digitos
    "7",                                  # so digito: isso e quantidade
    "",
    None,
])
def test_rotulo_que_pode_ser_dado_de_alguem_e_recusado(texto):
    """A saida vai para conversa. Perder um rotulo custa pouco; deixar sair um
    numero de processo de cliente nao se desfaz."""
    assert rotulo_de_localizador(texto) is None


def test_rotulo_comprido_demais_e_recusado():
    assert rotulo_de_localizador("x" * 200) is None


def test_rotulo_perde_o_espaco_sobrando():
    assert rotulo_de_localizador("  Audiências\n  futuras ") == "Audiências futuras"


# --------------------------------------------------------------------------
# A quantidade
# --------------------------------------------------------------------------

@pytest.mark.parametrize("texto,esperado", [("0", 0), ("1", 1), ("12345", 12345)])
def test_contagem_de_fila_e_lida(texto, esperado):
    assert quantidade_de_localizador(texto) == esperado


@pytest.mark.parametrize("texto", [
    "123456",        # seis digitos: fila de banca nao tem esse tamanho
    "0000001",       # sequencial de processo tem sete
    "1.234",
    "três",
    "",
    None,
])
def test_o_que_nao_e_contagem_de_fila_e_recusado(texto):
    assert quantidade_de_localizador(texto) is None


# --------------------------------------------------------------------------
# O casamento por ORDEM, que e o que dispensa supor a coluna
# --------------------------------------------------------------------------

def test_casa_o_rotulo_com_a_quantidade_seguinte():
    achados, orfaos = localizadores_da_linha(
        [("Processos com prazo em aberto", "x"), ("3", "")])
    assert achados == [Localizador("Processos com prazo em aberto", 3)]
    assert orfaos == []


def test_casa_dois_pares_na_mesma_linha():
    """Tabela de quatro colunas pode ser rotulo, numero, rotulo, numero."""
    achados, orfaos = localizadores_da_linha(
        [("Audiências futuras", ""), ("2", ""),
         ("Perícias futuras", ""), ("0", "")])
    assert achados == [Localizador("Audiências futuras", 2),
                       Localizador("Perícias futuras", 0)]
    assert orfaos == []


def test_coluna_vazia_no_meio_nao_desfaz_o_par():
    """A coluna do numero nao e sempre a seguinte: no painel medido havia
    celula de separacao."""
    achados, _ = localizadores_da_linha(
        [("Audiências futuras", ""), ("", ""), ("  ", ""), ("4", "")])
    assert achados == [Localizador("Audiências futuras", 4)]


def test_rotulo_sem_numero_vira_orfao_e_nao_some():
    """Sumir com ele faria a leitura parecer completa justamente quando a tela
    mudou de forma."""
    achados, orfaos = localizadores_da_linha([("Audiências futuras", "")])
    assert achados == []
    assert orfaos == ["Audiências futuras"]


def test_numero_antes_de_qualquer_rotulo_e_descartado():
    achados, orfaos = localizadores_da_linha([("9", ""), ("Perícias futuras", "")])
    assert achados == []
    assert orfaos == ["Perícias futuras"]


def test_o_identificador_serve_de_rotulo_quando_o_texto_nao_serve():
    """A celula do painel nem sempre traz o texto; o identificador que o portal
    gera a partir do rotulo e estrutura, nao dado de ninguem."""
    achados, _ = localizadores_da_linha(
        [("", "processoscomprazoemaberto"), ("1", "")])
    assert achados == [Localizador("processoscomprazoemaberto", 1)]


def test_identificador_com_cara_de_dado_tambem_e_recusado():
    """O identificador passa pelo MESMO guarda do texto."""
    achados, orfaos = localizadores_da_linha([("", "RJ000111"), ("1", "")])
    assert achados == []
    assert orfaos == []


# --------------------------------------------------------------------------
# A celula que guarda rotulo e numero juntos
# --------------------------------------------------------------------------

def test_separa_a_ligacao_da_contagem_do_texto_da_celula():
    """No painel medido a contagem e um link. Sem separar, o texto da celula
    sairia como "Processos com prazo em aberto 1" e nao casaria com nada."""
    linha = _Linha(_Celula(texto="Processos com prazo em aberto",
                           ident="processoscomprazoemaberto",
                           ancoras=[_Ancora("1")]))
    achados, orfaos = localizadores_da_linha(_celulas_da_linha(linha))
    assert achados == [Localizador("Processos com prazo em aberto", 1)]
    assert orfaos == []


def test_ligacao_que_nao_e_contagem_nao_separa_nada():
    linha = _Linha(_Celula(texto="Audiências", ancoras=[_Ancora("ver lista")]),
                   _Celula(texto="6"))
    achados, _ = localizadores_da_linha(_celulas_da_linha(linha))
    assert achados == [Localizador("Audiências ver lista", 6)]


def test_celula_ilegivel_nao_derruba_a_linha():
    class Explode:
        def inner_text(self):
            raise RuntimeError("elemento solto")

        def get_attribute(self, _nome):
            raise RuntimeError("elemento solto")

        def query_selector_all(self, _seletor):
            raise RuntimeError("elemento solto")

    linha = _Linha(Explode(), _Celula(texto="Perícias futuras"), _Celula(texto="2"))
    achados, _ = localizadores_da_linha(_celulas_da_linha(linha))
    assert achados == [Localizador("Perícias futuras", 2)]


# --------------------------------------------------------------------------
# O painel inteiro
# --------------------------------------------------------------------------

def test_le_os_blocos_do_painel_medido():
    pagina = _Pagina(
        _secao_de_citacoes("RJ", 1, 0),
        _secao_de_citacoes("TRF2", 3, 0),
        _Bloco(legenda="Audiências", ident="fldAudiencia",
               linhas=[_fila("Audiências futuras",
                             "painelAdvogadoAudienciaFutura", 5)]),
    )
    grupos, orfaos = ler_painel(pagina)
    assert orfaos == []
    assert grupos == [
        GrupoDoPainel("Citações/Intimações RJ", (
            Localizador("Processos com prazo em aberto", 1),
            Localizador("Processos com prazo em aberto - urgentes", 0))),
        GrupoDoPainel("Citações/Intimações TRF2", (
            Localizador("Processos com prazo em aberto", 3),
            Localizador("Processos com prazo em aberto - urgentes", 0))),
        GrupoDoPainel("Audiências", (Localizador("Audiências futuras", 5),)),
    ]


def test_o_mesmo_nome_de_fila_em_secoes_diferentes_nao_se_mistura():
    """"Processos com prazo em aberto" aparece uma vez por secao, com o MESMO
    identificador. Sem separar por bloco, as tres viravam uma so."""
    pagina = _Pagina(_secao_de_citacoes("RJ", 1, 0),
                     _secao_de_citacoes("ES", 7, 2))
    grupos, _ = ler_painel(pagina)
    assert [g.nome for g in grupos] == ["Citações/Intimações RJ",
                                        "Citações/Intimações ES"]
    assert grupos[0].localizadores[0].quantidade == 1
    assert grupos[1].localizadores[0].quantidade == 7


def test_bloco_que_envolve_outro_bloco_nao_e_contado_de_novo():
    """Contar o de fora junto com o de dentro faria cada fila aparecer duas
    vezes, com nomes de grupo diferentes, que e pior do que nao contar."""
    dentro = _secao_de_citacoes("RJ", 1, 0)
    fora = _Bloco(legenda="Citações e Intimações", ident="fldInfDinamica",
                  linhas=dentro._linhas, aninhado=dentro)
    grupos, _ = ler_painel(_Pagina(fora, dentro))
    assert [g.nome for g in grupos] == ["Citações/Intimações RJ"]


def test_bloco_sem_legenda_se_chama_pelo_identificador():
    pagina = _Pagina(_Bloco(ident="fldPericia",
                            linhas=[_fila("Perícias futuras", "x", 0)]))
    grupos, _ = ler_painel(pagina)
    assert grupos[0].nome == "fldPericia"


def test_painel_ilegivel_nao_derruba_a_execucao(capsys):
    class Explode:
        def query_selector_all(self, _seletor):
            raise RuntimeError("pagina fechada")

    assert ler_painel(Explode()) == ([], [])
    assert "Painel ilegivel" in capsys.readouterr().out


def test_numero_de_processo_na_tela_nao_chega_ao_painel():
    """O guarda do fim: mesmo que o portal ponha um numero de processo numa
    celula, ele nao vira rotulo nem quantidade."""
    linha = _Linha(_Celula(texto="0000001-16.2019.8.19.0001"),
                   _Celula(texto="Fulano de Tal 00000019920268190001"),
                   _Celula(texto="2"))
    achados, orfaos = localizadores_da_linha(_celulas_da_linha(linha))
    assert achados == []
    assert orfaos == []


# --------------------------------------------------------------------------
# O relato
# --------------------------------------------------------------------------

def test_relato_traz_nome_quantidade_e_a_promessa_de_nao_dar_ciencia(capsys):
    grupos = [GrupoDoPainel("Citações/Intimações RJ", (
        Localizador("Processos com prazo em aberto", 1),))]
    relatar_painel(grupos, [])
    saida = capsys.readouterr().out
    assert "Citações/Intimações RJ" in saida
    assert "Processos com prazo em aberto" in saida
    assert "ninguem recebeu ciencia" in saida
    assert "1 bloco(s), 1 localizador(es), 1 processo(s) somado(s)" in saida


def test_relato_avisa_dos_orfaos(capsys):
    relatar_painel([GrupoDoPainel("Audiências", (Localizador("Futuras", 0),))],
                   ["Audiências: Conciliações futuras"])
    saida = capsys.readouterr().out
    assert "SEM QUANTIDADE AO LADO (1)" in saida
    assert "Conciliações futuras" in saida
    assert "Nao conclua ausencia de prazo" in saida


def test_painel_vazio_nao_e_anunciado_como_ausencia_de_prazo(capsys):
    """Dizer "nada pendente" por nao ter reconhecido a tela seria o pior erro
    que este comando pode cometer: o advogado perde prazo confiando nele."""
    relatar_painel([], [])
    saida = capsys.readouterr().out
    assert "NENHUM LOCALIZADOR RECONHECIDO" in saida
    assert "NAO quer dizer que nao ha prazo" in saida


# --------------------------------------------------------------------------
# A costura com a autenticacao
# --------------------------------------------------------------------------

def test_o_comando_navega_e_nunca_clica():
    """Clicar num localizador abre a lista de intimacoes, e abrir intimacao da
    ciencia. A autorizacao usada aqui e a de leitura, que nao libera clique."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.painel_do_advogado)
    assert "_abrir_dentro_da_sessao" in fonte
    assert ".click()" not in fonte
    assert "destino_resolvido(pagina, DESTINO_INICIO)" in fonte


def test_a_permissao_da_tela_interna_nao_libera_clique_nem_preenchimento():
    from justica_mcp.core.guarda_navegacao import GuardaNavegacao, Modo
    from justica_mcp.portal import _abrir_dentro_da_sessao

    class _Pagina:
        url = "https://portal.exemplo/inicio"

        def goto(self, destino, **_kw):
            self.url = destino

        def wait_for_load_state(self, *_a, **_kw):
            pass

        def wait_for_selector(self, *_a, **_kw):
            pass

        def query_selector_all(self, _seletor):
            return []

        def inner_text(self, _seletor):
            return ""

        @property
        def frames(self):
            return []

    guarda = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[])
    assert _abrir_dentro_da_sessao(
        _Pagina(), guarda, "https://portal.exemplo/painel", 10,
        "leitura do painel, somente leitura")
    for permissao in guarda.permissoes:
        assert not permissao.seletores_clicaveis
        assert not permissao.seletores_preenchiveis


def test_o_comando_recusa_destino_de_outro_portal(capsys):
    from justica_mcp.core.guarda_navegacao import GuardaNavegacao, Modo
    from justica_mcp.portal import _abrir_dentro_da_sessao

    class _Pagina:
        url = "https://portal.exemplo/inicio"
        navegou = False

        def goto(self, *_a, **_kw):
            self.navegou = True

    pagina = _Pagina()
    guarda = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[])
    assert not _abrir_dentro_da_sessao(
        pagina, guarda, "https://outro.exemplo/painel", 10, "leitura do painel")
    assert pagina.navegou is False
    assert "TRAVA" in capsys.readouterr().out
