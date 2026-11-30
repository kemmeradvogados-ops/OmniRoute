"""Consulta publica do Portal de Servicos do Rio de Janeiro.

Ate 30/11/2026 a consulta publica existia so para o PJe, e o Portal de
Servicos era o portal MAIS usado pela banca. Toda consulta nele gastava uma
autenticacao da conta do escritorio, mesmo quando a tela publica bastava.

TUDO AQUI SAIU DE MEDICAO, em 30/11/2026, com navegador de verdade contra o
portal de verdade, sem login e sem gastar tentativa. Nada foi deduzido:

  - navegar ate `/portalservicos/#/consproc/consultaportal` sem sessao faz o
    portal mandar o visitante para a pagina publica, que e o que o comentario
    de `buscar` ja dizia ter conferido em campo;
  - a tela publica tem o formulario em `form#form.form-consulta`, com
    `div#numeracaoUnica` visivel e `div#numeracaoAntiga` oculto;
  - MAS o formulario nao precisa ser preenchido: enviado, ele leva a
    `/consultaprocessual/#/conspublica?numProcessoCNJ=<numero>`, e esse
    endereco responde sozinho, por navegacao direta;
  - resolvido o processo, o portal redireciona para
    `#/consultapublicap?tipoProcesso=<1|2>&codigoProcesso=<codigo interno>`;
  - numero com digito verificador errado volta "Numero do processo invalido",
    que NAO e "nao encontrado". Confundir os dois faria o advogado concluir
    que o processo nao existe quando o que falhou foi a transcricao.

Buscar pelo endereco, e nao pelo clique, e o padrao do projeto desde a Fase
2: nao clica, nao navega duas vezes e nao muda a pagina.
"""

import pytest

from justica_mcp.core.cnj import parse_numero

# Numeros ja declarados em `test_seguranca.py`, com digito verificador valido.
# NUNCA construir um numero aqui: em 30/11/2026, medindo, eu calculei um
# digito valido para um sequencial baixo e cai num processo REAL de
# terceiros. Digito valido nao quer dizer inventado; quer dizer so que pode
# estar atribuido.
PRIMEIRO_GRAU = parse_numero("0000001-16.2019.8.19.0001")
SEGUNDO_GRAU = parse_numero("0000001-72.2026.8.19.0000")
DE_SAO_PAULO = parse_numero("0000001-78.2020.8.26.0100")

LOGIN = "https://www3.exemplo.invalido/portalservicos/#/login"


# ------------------------------------------------------------- o endereco

def test_o_endereco_publico_sai_do_servidor_configurado():
    """Endereco fixo apontaria para um servidor para sempre. O do portal vem
    do `.env`, igual ao resto do projeto."""
    from justica_mcp.dcp import endereco_da_consulta_publica

    alvo = endereco_da_consulta_publica(LOGIN, PRIMEIRO_GRAU)
    assert alvo.startswith("https://www3.exemplo.invalido/")
    assert "/consultaprocessual/#/conspublica" in alvo
    assert "numProcessoCNJ=0000001-16.2019.8.19.0001" in alvo


def test_sem_endereco_configurado_recusa_em_vez_de_montar_qualquer_coisa():
    from justica_mcp.dcp import ConsultaIndisponivel, endereco_da_consulta_publica

    for vazio in ("", None, "sem-esquema"):
        with pytest.raises(ConsultaIndisponivel):
            endereco_da_consulta_publica(vazio, PRIMEIRO_GRAU)


def test_numero_de_outro_tribunal_e_recusado_antes_de_tocar_o_portal():
    """A tela do Rio tem '.8.19.' fixo. Mandar numero de Sao Paulo montaria,
    em silencio, o numero de UM PROCESSO QUE NAO E O PEDIDO. A mesma regra
    que `conferir_tribunal` ja aplica na busca autenticada."""
    from justica_mcp.dcp import ConsultaIndisponivel, endereco_da_consulta_publica

    with pytest.raises(ConsultaIndisponivel):
        endereco_da_consulta_publica(LOGIN, DE_SAO_PAULO)


# ------------------------------------------------------- chegou onde devia

def test_a_ficha_resolvida_e_reconhecida_pelo_endereco():
    from justica_mcp.dcp import ficha_resolvida

    assert ficha_resolvida(
        "https://www3.x.invalido/consultaprocessual/#/consultapublicap"
        "?tipoProcesso=1&codigoProcesso=2019.001.220152-1")


def test_ficar_na_tela_de_busca_nao_conta_como_ficha():
    """Medido: quando o numero nao resolve, o portal NAO redireciona, fica na
    propria tela de busca. Tratar isso como ficha faria a leitura devolver a
    tela de pesquisa como se fosse o processo."""
    from justica_mcp.dcp import ficha_resolvida

    assert not ficha_resolvida(
        "https://www3.x.invalido/consultaprocessual/#/conspublica"
        "?numProcessoCNJ=0000001-16.2019.8.19.0001")


# ------------------------------------------- o numero que voltou e o pedido

def test_ficha_de_outro_processo_e_recusada():
    """A GUARDA QUE MAIS IMPORTA. O portal resolve o numero para um codigo
    interno proprio e redireciona. Se ele trouxer outra ficha, ler sem
    conferir entregaria o processo errado ao advogado, com a cara do certo."""
    from justica_mcp.dcp import ConsultaIndisponivel, conferir_a_ficha

    with pytest.raises(ConsultaIndisponivel) as erro:
        conferir_a_ficha("Processo Nº 0000002-98.2019.8.19.0001\nArquivado",
                         PRIMEIRO_GRAU)
    assert "0000001-16.2019.8.19.0001" in str(erro.value)


def test_ficha_do_processo_pedido_passa():
    from justica_mcp.dcp import conferir_a_ficha

    conferir_a_ficha("Processo Nº 0000001-16.2019.8.19.0001\nArquivado",
                     PRIMEIRO_GRAU)


def test_tela_sem_numero_nenhum_nao_passa_por_ficha_certa():
    """Ausencia do numero nao e prova de que a ficha e a certa."""
    from justica_mcp.dcp import ConsultaIndisponivel, conferir_a_ficha

    with pytest.raises(ConsultaIndisponivel):
        conferir_a_ficha("Consultas Processuais\nPesquisar", PRIMEIRO_GRAU)


# ----------------------------------------- invalido nao e nao encontrado

def test_numero_invalido_e_dito_como_invalido_e_nao_como_inexistente():
    """Medido no portal: digito errado volta "Numero do processo invalido".
    Lido como ausencia, o advogado para de procurar um processo que existe."""
    from justica_mcp.dcp import recado_da_tela_publica

    recado = recado_da_tela_publica(
        "Tipo de numeração\nNúmero do processo inválido.0000001-11.2020.8.19.0001")
    assert recado
    assert "invalido" in recado.lower() or "inválido" in recado.lower()
    assert "nao encontrado" not in recado.lower()
    assert "nao existe" not in recado.lower()


def test_tela_sem_recado_nao_inventa_recado():
    from justica_mcp.dcp import recado_da_tela_publica

    assert recado_da_tela_publica("Processo Nº 0000001-16.2019.8.19.0001") == ""


# ------------------------------------------------------------- o grau

def test_o_grau_do_numero_escolhe_a_origem_da_tela():
    """Medido: `#selOrigem` tem 1 para Juizado e primeira instancia e 2 para
    o Tribunal de Justica, segunda instancia. O numero ja diz qual e."""
    from justica_mcp.dcp import origem_da_tela_publica

    assert origem_da_tela_publica(PRIMEIRO_GRAU) == "1"
    assert origem_da_tela_publica(SEGUNDO_GRAU) == "2"


# ============================================== a cortesia do tempo esgotado

def test_o_portal_de_servicos_tambem_explica_a_demora():
    """Ontem o conserto nasceu em `pje.py`, porque foi la que a demora
    apareceu. Copiar aquele trecho para ca criaria o quarto caso de
    informacao duplicada da semana, e duplicata nao fica igual: fica
    divergente. A funcao e UMA, e cada portal diz qual recusa levantar."""
    from playwright.sync_api import TimeoutError as TempoEsgotado

    from justica_mcp.dcp import ConsultaIndisponivel, abrir_a_tela_publica

    class _Demora:
        url = "https://www3.exemplo.invalido/consultaprocessual/"

        def goto(self, *_a, **_k):
            raise TempoEsgotado("Page.goto: Timeout 30000ms exceeded.")

    with pytest.raises(ConsultaIndisponivel) as erro:
        abrir_a_tela_publica(_Demora(), "https://www3.exemplo.invalido/x", 30)

    texto = str(erro.value)
    assert "--segundos" in texto, "nao diz como dar mais tempo"
    assert "nao diz que o processo nao existe" in texto.lower(), (
        "falta a negacao: demora do portal nao e ausencia do processo")


def test_a_cortesia_do_tempo_e_uma_funcao_so_para_os_dois_portais():
    """Guarda contra o copiar e colar: PJe e Portal de Servicos chamam o
    MESMO ajudante, entao nao ha como um melhorar e o outro ficar para tras."""
    import inspect

    from justica_mcp import dcp, pje, portal

    comum = portal.abrir_a_tela
    assert inspect.getsource(pje.abrir_a_tela).count("def ") >= 1
    for funcao in (pje.abrir_a_tela, dcp.abrir_a_tela_publica):
        fonte = inspect.getsource(funcao)
        assert "pagina.goto(" not in fonte, (
            f"{funcao.__qualname__} abre a tela por fora do ajudante comum")
        assert comum.__name__ in fonte, (
            f"{funcao.__qualname__} nao delega ao ajudante comum")


# ========================================================= a porta do comando

def test_a_consulta_publica_deixou_de_recusar_o_portal_de_servicos(capsys):
    """Ate 30/11/2026 o comando respondia "[NAO IMPLEMENTADO] Consulta
    publica escrita so para o PJe".

    Este teste RODA o comando. A primeira versao lia a fonte e procurava
    "dcp" nela, e passava com o defeito de volta, porque a palavra continuava
    aparecendo em outro ponto da funcao. Guarda que passa com o defeito de
    volta nao e guarda, e e o segundo caso identico em dois dias."""
    from justica_mcp import cli

    # Endereco invalido de proposito: o que se afere e que o comando ACEITA o
    # sistema e segue, e nao que ele consulte de verdade.
    cli.main(["consulta-publica", "--tribunal", "TJRJ", "--sistema", "dcp",
              "--url", "https://exemplo.invalido/portalservicos/",
              "--processo", "0000001-16.2019.8.19.0001", "--segundos", "1"])
    saida = capsys.readouterr()
    assert "NAO IMPLEMENTADO" not in (saida.err + saida.out), (
        "o comando ainda recusa o Portal de Servicos")


def test_a_recusa_restante_nomeia_os_sistemas_que_existem():
    """Recusa muda manda o advogado adivinhar, e adivinhar gasta tempo dele."""
    import inspect

    from justica_mcp import portal

    fonte = inspect.getsource(portal.consulta_publica)
    linha = [l for l in fonte.splitlines() if "NAO IMPLEMENTADO" in l]
    assert linha, "sumiu a recusa para sistema sem consulta publica"


def test_um_sistema_sem_consulta_publica_continua_recusando(capsys):
    """RODA o comando, em vez de ler a fonte. Aceitar em silencio um sistema
    sem consulta publica abriria um navegador para nada.

    O exemplo era `esaj` ate 30/11/2026, quando a medicao mostrou que as
    telas dele sao publicas e a consulta foi escrita. Esta guarda acusou, com
    razao, e o exemplo passou a ser `eproc`. Se um dia ele tambem tiver,
    acusar sera de novo um acerto."""
    from justica_mcp import cli

    # `--url` porque o comando resolve o endereco do portal ANTES de chegar
    # a recusa, e sem `.env` ele pararia na resolucao, que e outra coisa. O
    # endereco e invalido de proposito: a recusa tem de vir antes de qualquer
    # rede.
    codigo = cli.main(["consulta-publica", "--tribunal", "TJRJ",
                       "--sistema", "eproc",
                       "--url", "https://exemplo.invalido/eproc/",
                       "--processo", "0000001-16.2019.8.19.0001"])
    assert codigo == 1
    saida = capsys.readouterr()
    assert "NAO IMPLEMENTADO" in (saida.err + saida.out)
