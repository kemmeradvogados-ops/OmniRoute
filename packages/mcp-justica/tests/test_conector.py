"""O pacote `.mcpb`: o conector que se instala arrastando para o Claude.

Nasceu em 22/10/2026, depois de uma instalacao inteira feita pelo caminho
errado. O guia mandava registrar o servidor escrevendo
`%APPDATA%\\Claude\\claude_desktop_config.json` na mao. Tudo foi conferido e
tudo passou: o arquivo gravado, o caminho existente, o servidor subindo e
respondendo ao protocolo. E nao apareceu conector nenhum.

A causa so ficou clara ao listar a pasta: `%APPDATA%\\Claude` continha APENAS
o arquivo que nos tinhamos acabado de criar, enquanto o aplicativo guardava os
dados dele em `%LOCALAPPDATA%\\Claude-Data`, mexido no mesmo dia. Editamos um
arquivo que aquela versao do Claude nao le. A documentacao atual descreve um
caminho so para conector local, e e este: um `.mcpb` arrastado para
Configuracoes > Extensoes.
"""

from __future__ import annotations

import json
import pathlib

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
CONECTOR = RAIZ / "conector"


def _manifesto() -> dict:
    return json.loads((CONECTOR / "manifest.json").read_text(encoding="utf-8"))


def test_o_manifesto_existe_e_e_json_valido():
    assert (CONECTOR / "manifest.json").is_file()
    assert _manifesto()["name"] == "justica-mcp"


def test_o_manifesto_anuncia_exatamente_as_ferramentas_que_existem():
    """Nome a mais no manifesto e ferramenta anunciada que nao existe, e o
    modelo so descobre isso tentando usar."""
    from justica_mcp import tools

    import inspect

    fonte = inspect.getsource(tools.registrar)
    do_servidor = set()
    for pedaco in fonte.split('@mcp.tool(')[1:]:
        trecho = pedaco.split(")")[0]
        if 'name="' in trecho:
            do_servidor.add(trecho.split('name="')[1].split('"')[0])
        else:
            # Forma com `name=` na linha seguinte.
            do_servidor.add(pedaco.split('name="')[1].split('"')[0])
    do_manifesto = {f["name"] for f in _manifesto()["tools"]}
    assert do_manifesto == do_servidor, {
        "so no manifesto": do_manifesto - do_servidor,
        "so no servidor": do_servidor - do_manifesto,
    }


def test_o_lancador_e_node_porque_o_claude_traz_node():
    """`command: "python"` dependeria de o Python estar no caminho do sistema;
    o aplicativo do Claude traz o Node consigo."""
    servidor = _manifesto()["server"]
    assert servidor["type"] == "node"
    assert servidor["mcp_config"]["command"] == "node"
    assert "${__dirname}" in servidor["mcp_config"]["args"][0]


def test_o_pacote_nao_promete_trazer_as_dependencias():
    """A especificacao manda um servidor `python` trazer tudo dentro do
    pacote. As daqui incluem codigo compilado por plataforma e o Chromium do
    Playwright. Por isso o pacote APONTA para o ambiente virtual ja instalado,
    e pergunta onde ele esta."""
    config = _manifesto()["user_config"]
    assert config["python_do_ambiente"]["type"] == "file"
    assert config["python_do_ambiente"]["required"] is True
    assert config["pasta_do_projeto"]["type"] == "directory"
    assert config["pasta_do_projeto"]["required"] is True


def test_a_chave_do_datajud_e_opcional_e_protegida():
    """Opcional porque ela pode ja estar no .env; protegida porque e
    credencial, ainda que publica."""
    chave = _manifesto()["user_config"]["chave_do_datajud"]
    assert chave["sensitive"] is True
    assert chave.get("required", False) is False


def test_o_lancador_retira_variavel_vazia_do_ambiente():
    """Guarda de fonte, e ela protege um defeito real: o campo da chave e
    opcional, e um valor vazio vindo dele entraria no ambiente como "", que TEM
    precedencia sobre o .env. O efeito seria DESLIGAR uma chave que ja
    funcionava, por causa de um campo em branco."""
    fonte = (CONECTOR / "server" / "lancador.mjs").read_text(encoding="utf-8")
    sem_comentario = "\n".join(
        linha for linha in fonte.splitlines()
        if not linha.strip().startswith(("*", "/*", "//")))
    assert "delete ambiente[chave]" in sem_comentario
    assert "DATAJUD_API_KEY" in sem_comentario


def test_o_lancador_passa_a_entrada_e_a_saida_direto():
    """`stdio: "inherit"`. O lancador NAO fala o protocolo: se ele
    intermediasse, seria mais um lugar onde uma mensagem pode se perder."""
    fonte = (CONECTOR / "server" / "lancador.mjs").read_text(encoding="utf-8")
    assert '"inherit"' in fonte


def test_o_icone_e_um_png_de_512():
    import struct

    dados = (CONECTOR / "icon.png").read_bytes()
    assert dados[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", dados[16:24]) == (512, 512)


@pytest.mark.parametrize("campo", ["manifest_version", "name", "version",
                                   "description", "author", "server"])
def test_os_campos_exigidos_pela_especificacao_estao_presentes(campo):
    assert campo in _manifesto()


# --------------------------------------------------------------------------
# O manual e o instalador nao podem prometer o que o programa nao faz
# --------------------------------------------------------------------------

from pathlib import Path as _Caminho

_RAIZ = _Caminho(__file__).resolve().parent.parent
_MANUAL = _RAIZ / "docs" / "MANUAL-DA-EQUIPE.md"
_INSTALADOR = _RAIZ / "scripts" / "instalar.ps1"


def test_o_manual_existe_e_fala_da_equipe():
    assert _MANUAL.is_file()
    texto = _MANUAL.read_text(encoding="utf-8")
    assert "Configurações → Extensões" in texto


def test_o_instalador_existe():
    assert _INSTALADOR.is_file()


def test_todo_comando_do_manual_existe_de_verdade():
    """Guarda: manual que ensina subcomando inexistente queima o tempo de quem
    esta instalando, e ele nao tem como saber que o errado e o manual.

    A primeira versao mandava `credenciais guardar` sem `--tribunal` e sem
    `--sistema`, que sao obrigatorios, dizendo que o programa perguntaria.
    """
    import re

    from justica_mcp import credenciais

    texto = _MANUAL.read_text(encoding="utf-8")
    comandos = set(re.findall(r"-m justica_mcp\.(\w+)(?:\s+([a-z-]+))?", texto))
    modulos = {m for m, _ in comandos}
    assert modulos <= {"server", "credenciais", "portal"}, modulos

    # Cada subcomando citado para o cofre tem de ter a funcao que o executa.
    do_cofre = {sub for mod, sub in comandos if mod == "credenciais" and sub}
    assert do_cofre, "o manual precisa mostrar pelo menos um subcomando do cofre"
    for sub in do_cofre:
        nome = f"cmd_{sub.replace('-', '_')}"
        assert hasattr(credenciais, nome), f"{sub}: falta {nome} em credenciais.py"

    # E a linha do cofre precisa trazer os dois argumentos obrigatorios.
    for linha in texto.splitlines():
        if "justica_mcp.credenciais guardar" in linha:
            assert "--tribunal" in linha and "--sistema" in linha, linha


def test_o_manual_diz_as_duas_condicoes_do_download():
    """O download existe no conector desde 23/10/2026, mas nao e magico.

    Duas condicoes precisam estar escritas, porque sem elas o advogado pede e
    nao entende por que parou: o desafio do eproc exige uma pessoa na frente
    da tela, e o aviso de responsabilidade do PJe e aceite do advogado.
    """
    texto = _MANUAL.read_text(encoding="utf-8")
    assert "Baixar os autos" in texto
    assert "uma pessoa na frente da tela" in texto
    assert "aceite é ato do advogado" in texto
    assert "resolução nº. 121" in texto


def test_o_manual_diz_que_esaj_e_pje_sao_recusados_pela_ferramenta():
    texto = _MANUAL.read_text(encoding="utf-8")
    assert "e-SAJ" in texto and "PJe" in texto
    assert "recusa" in texto


def test_o_instalador_protege_o_env_existente():
    """Guarda de fonte: sobrescrever `.env` ja destruiu a configuracao do
    operador uma vez, em 22/10/2026."""
    texto = _INSTALADOR.read_text(encoding="utf-8")
    assert '/XF ".env"' in texto
    assert "JA EXISTE um .env" in texto


def test_o_instalador_nao_cria_ambiente_virtual_no_drive():
    """Ambiente virtual guarda caminhos absolutos da maquina que o criou."""
    texto = _INSTALADOR.read_text(encoding="utf-8")
    assert "$env:LOCALAPPDATA" in texto
    assert "POR QUE LOCAL" in texto


# --------------------------------------------------------------------------
# O repasse dos canais entre o aplicativo e o Python
# --------------------------------------------------------------------------

_LANCADOR = _RAIZ / "conector" / "server" / "lancador.mjs"


def test_o_lancador_liga_os_canos_em_vez_de_herdar():
    """Guarda de fonte: `stdio: "inherit"` fazia o servidor sumir em silencio.

    Com `inherit`, o filho recebe os MESMOS descritores do pai, e quem le a
    entrada padrao vira disputa. No Windows, em 23/10/2026, o Python subia,
    nao recebia o `initialize` que o aplicativo tinha escrito, via a entrada
    acabar e encerrava com codigo zero. O log registrava apenas "process
    exiting early", sem erro nenhum, porque erro nao houve.
    """
    texto = _LANCADOR.read_text(encoding="utf-8")
    assert 'stdio: ["pipe", "pipe", "inherit"]' in texto
    # A entrada deixou de ser `pipe` direto em 27/10/2026, quando o lancador
    # passou a OLHAR cada mensagem para responder a sonda de era. O que esta
    # guarda protege continua valendo: a entrada do aplicativo chega ao filho
    # por cano explicito, e nao por descritor herdado.
    assert "filho.stdin.write(linha)" in texto
    assert "filho.stdout.pipe(process.stdout)" in texto


def test_o_erro_padrao_continua_herdado():
    """E por ele que um rastro de pilha do Python chega ao log do aplicativo."""
    texto = _LANCADOR.read_text(encoding="utf-8")
    assert '"inherit"]' in texto


def test_o_lancador_diz_no_log_quando_o_servidor_encerra():
    """Antes o servidor sumia sem deixar linha nenhuma."""
    texto = _LANCADOR.read_text(encoding="utf-8")
    assert "o servidor encerrou (codigo" in texto
    assert "process.stderr.write" in texto


def test_o_cano_quebrado_nao_derruba_o_lancador():
    """O cano quebra quando o outro lado morre primeiro, e isso e a ordem de
    encerramento, nao defeito. Sem o ouvinte, o Node cai com EPIPE."""
    texto = _LANCADOR.read_text(encoding="utf-8")
    assert 'canal.on("error"' in texto


def test_o_lancador_nao_abre_janela_de_console_no_windows():
    """`python.exe` e aplicacao de console, e o Windows cria uma janela preta
    para ela quando quem a chamou nao tem console. Ela ficava aberta enquanto
    o conector vivesse, atras da janela do Claude."""
    texto = _LANCADOR.read_text(encoding="utf-8")
    assert "windowsHide: true" in texto


# --------------------------------------------------------------------------
# As duas formas de ler os autos: guardando e sem guardar
# --------------------------------------------------------------------------


def test_a_pasta_de_leituras_nao_e_a_do_acervo():
    """Uma e do escritorio, no Google Drive, indexada. A outra e local, de
    quem leu, e pode ser apagada sem perder nada."""
    import os

    from justica_mcp.core.acervo import (
        VARIAVEL_PASTA, pasta_de_copias, pasta_de_leituras,
    )

    antes = os.environ.get(VARIAVEL_PASTA)
    os.environ[VARIAVEL_PASTA] = "/tmp/acervo-de-mentira"
    try:
        assert str(pasta_de_copias()) == "/tmp/acervo-de-mentira"
        assert pasta_de_leituras() != pasta_de_copias()
        assert pasta_de_leituras().name == "leituras"
    finally:
        if antes is None:
            os.environ.pop(VARIAVEL_PASTA, None)
        else:
            os.environ[VARIAVEL_PASTA] = antes


def test_a_troca_de_pasta_e_desfeita_sempre():
    """A variavel e do processo inteiro: deixa-la trocada faria a proxima
    chamada ler a pasta errada sem avisar."""
    import os

    from justica_mcp.core.acervo import VARIAVEL_PASTA, pasta_de_leituras
    from justica_mcp.tools import _na_pasta

    antes = os.environ.get(VARIAVEL_PASTA)
    os.environ[VARIAVEL_PASTA] = "/tmp/acervo-de-mentira"
    try:
        with _na_pasta("leitura"):
            assert os.environ[VARIAVEL_PASTA] == str(pasta_de_leituras())
        assert os.environ[VARIAVEL_PASTA] == "/tmp/acervo-de-mentira"

        # E tambem quando o bloco levanta.
        try:
            with _na_pasta("leitura"):
                raise RuntimeError("alguma coisa")
        except RuntimeError:
            pass
        assert os.environ[VARIAVEL_PASTA] == "/tmp/acervo-de-mentira"
    finally:
        if antes is None:
            os.environ.pop(VARIAVEL_PASTA, None)
        else:
            os.environ[VARIAVEL_PASTA] = antes


def test_a_troca_de_pasta_devolve_a_ausencia_da_variavel():
    """Sem a variavel definida antes, ela nao pode sobrar definida depois."""
    import os

    from justica_mcp.core.acervo import VARIAVEL_PASTA
    from justica_mcp.tools import _na_pasta

    antes = os.environ.pop(VARIAVEL_PASTA, None)
    try:
        with _na_pasta("leitura"):
            assert VARIAVEL_PASTA in os.environ
        assert VARIAVEL_PASTA not in os.environ
    finally:
        if antes is not None:
            os.environ[VARIAVEL_PASTA] = antes


def test_ler_no_acervo_nao_troca_nada():
    import os

    from justica_mcp.core.acervo import VARIAVEL_PASTA
    from justica_mcp.tools import _na_pasta

    antes = os.environ.get(VARIAVEL_PASTA)
    os.environ[VARIAVEL_PASTA] = "/tmp/acervo-de-mentira"
    try:
        with _na_pasta("acervo"):
            assert os.environ[VARIAVEL_PASTA] == "/tmp/acervo-de-mentira"
    finally:
        if antes is None:
            os.environ.pop(VARIAVEL_PASTA, None)
        else:
            os.environ[VARIAVEL_PASTA] = antes


def test_o_download_sem_guardar_manda_a_opcao_ao_comando():
    """Guarda de fonte: sem a opcao, o arquivo iria para o Google Drive."""
    import inspect

    from justica_mcp import tools

    fonte = inspect.getsource(tools.registrar)
    assert '"--sem-guardar"' in fonte
    assert "if not params.guardar:" in fonte


def test_a_linha_de_comando_troca_a_pasta_antes_de_consultar():
    """Guarda de fonte: a consulta cria a pasta do processo no inicio, e nao
    no instante de gravar o primeiro arquivo. Trocar depois nao adiantaria."""
    import inspect

    from justica_mcp import cli

    fonte = inspect.getsource(cli.main)
    assert "sem_guardar" in fonte
    assert fonte.index("pasta_de_leituras") < fonte.index(
        "return portal.consultar_processo(")


# --------------------------------------------------------------------------
# Molde nao substituido no ambiente do servidor.
#
# Conferido em campo em 26/10/2026: com o campo da chave do DataJud VAZIO na
# extensao, o aplicativo nao mandou vazio, mandou o texto do proprio molde.
# O valor nao fica em branco, entao o descarte nao o pegava; ele vencia o
# `.env` por precedencia de ambiente e seguia como credencial, e o servico
# respondia 401 como se a chave gravada estivesse errada.

def test_o_lancador_descarta_molde_nao_substituido():
    fonte = (CONECTOR / "server" / "lancador.mjs").read_text(encoding="utf-8")
    assert "moldeNaoSubstituido" in fonte, (
        "o lancador precisa descartar `${user_config.<campo>}` que chegou "
        "literal, e nao apenas valor vazio"
    )


@pytest.mark.parametrize(
    "valor, descartado",
    [
        ("${user_config.chave_do_datajud}", True),
        ("${qualquer}", True),
        ("", True),
        ("   ", True),
        ("uma-chave-de-verdade", False),
        # Nao e molde inteiro: nao se descarta um valor que apenas CONTEM
        # chaves, porque isso poderia ser parte legitima de um caminho.
        ("abc${y}", False),
    ],
)
def test_a_regra_do_molde_bate_com_a_do_python(valor, descartado):
    """A mesma decisao existe nos dois lados, e precisa concordar.

    O lancador decide em JavaScript o que descartar; o diagnostico do 401
    decide em Python o que avisar. Divergindo, o programa descartaria um valor
    que o diagnostico nao reconhece, ou o contrario, e o operador leria um
    aviso que nao corresponde ao que aconteceu.
    """
    from justica_mcp.core.config import parece_molde_nao_substituido

    vazio = not valor.strip()
    assert (vazio or parece_molde_nao_substituido(valor)) is descartado


# --------------------------------------------------------------------------
# O lancador responde a sonda de era, e isso precisa de guarda.
#
# O aplicativo concede quatro segundos. O servidor Python responde certo, mas
# na maquina do escritorio levava 8,55s do nascimento ate a primeira resposta,
# e 91% desse custo e carregar a biblioteca, que precisa estar carregada para
# responder. O lancador ja esta de pe e responde em 0,04s.
#
# O preco: ele afirma, em nome de um servidor que ainda nao subiu, o que esse
# servidor vai dizer. Mudando a biblioteca de revisao sem mudar as constantes
# do lancador, ele mentiria. Estes testes existem para isso nao passar em
# silencio.

def _constante_do_lancador(nome: str):
    """Le um literal do lancador e o converte para objeto Python.

    Sem depender de `node` instalado: os dois literais sao simples, e a
    conversao so precisa pos aspas nas chaves soltas do JavaScript.
    """
    import re

    fonte = (CONECTOR / "server" / "lancador.mjs").read_text(encoding="utf-8")
    achado = re.search(rf"const {nome} = (.+?);\n", fonte, re.DOTALL)
    assert achado, f"constante {nome} nao encontrada no lancador"
    bruto = achado.group(1)
    bruto = re.sub(r"(\w+):", r'"\1":', bruto)          # chaves sem aspas
    bruto = re.sub(r",(\s*[}\]])", r"\1", bruto)         # virgula sobrando
    return json.loads(bruto)


def _descritor_do_servidor_de_verdade() -> dict:
    """Sobe o servidor Python num processo novo e faz a mesma pergunta."""
    import os
    import subprocess
    import sys
    import threading

    pedido = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "server/discover",
        "params": {"_meta": {
            "io.modelcontextprotocol/protocolVersion": "2026-07-28",
            "io.modelcontextprotocol/clientCapabilities": {},
        }},
    })
    filho = subprocess.Popen(
        [sys.executable, "-m", "justica_mcp.server"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        cwd=str(RAIZ), text=True, bufsize=1,
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
    )
    recebido: list = []

    def ler() -> None:
        linha = filho.stdout.readline() if filho.stdout else ""
        if linha:
            recebido.append(linha)

    leitor = threading.Thread(target=ler, daemon=True)
    leitor.start()
    try:
        filho.stdin.write(pedido + "\n")
        filho.stdin.flush()
        leitor.join(timeout=30)
    finally:
        filho.kill()
    assert recebido, "o servidor Python nao respondeu a `server/discover`"
    return json.loads(recebido[0])["result"]


def test_o_descritor_do_lancador_bate_com_o_servidor_de_verdade():
    """A guarda da mentira possivel.

    O lancador responde pelo servidor antes de ele subir. Se o que ele afirma
    deixar de ser verdade, este teste cai.
    """
    real = _descritor_do_servidor_de_verdade()
    assert _constante_do_lancador("REVISOES_SERVIDAS") == real["supportedVersions"]
    assert _constante_do_lancador("CAPACIDADES") == real["capabilities"]


def test_a_sonda_so_e_respondida_antes_de_o_python_falar():
    """Depois da primeira resposta do servidor, tudo passa direto.

    Sem essa condicao o lancador continuaria respondendo por ele a cada nova
    sondagem, inclusive depois de o servidor ter mudado de estado.
    """
    fonte = (CONECTOR / "server" / "lancador.mjs").read_text(encoding="utf-8")
    assert "filhoJaFalou" in fonte
    assert "!filhoJaFalou && ehSondaDeEra(linha)" in fonte


def test_o_lancador_le_por_linha_e_guarda_o_resto():
    """Pedaco que chega pode conter meia linha. Repassar meia mensagem
    quebraria o protocolo de um jeito dificil de diagnosticar."""
    fonte = (CONECTOR / "server" / "lancador.mjs").read_text(encoding="utf-8")
    assert "let resto" in fonte
    assert "process.stdin.pipe" not in fonte, (
        "a leitura por linha substituiu o `pipe`: deixar os dois faria cada "
        "mensagem chegar duas vezes ao servidor"
    )


# --------------------------------------------------------------------------
# O Node, que inicia o conector
#
# Em 05/11/2026 uma maquina da equipe ficou uma tarde com o conector listado,
# ativo e com as vinte ferramentas, sem nunca subir: faltava Node, e nada no
# instalador nem no manual mencionava isso. O manifesto declara
# `command: node`, entao a dependencia sempre existiu; o que faltava era
# alguem dizer.
#
# As guardas abaixo protegem a REGRA, e nao a frase do dia: a numeracao dos
# passos e conferida por sequencia, e o texto do manual por comparacao com
# espacos normalizados, para que uma quebra de linha nova nao derrube o teste
# sem que nada de fato tenha mudado.
# --------------------------------------------------------------------------


def _sem_quebras(texto: str) -> str:
    import re

    return re.sub(r"\s+", " ", texto)


def test_os_passos_do_instalador_sao_sequenciais():
    """Renumerar passos a mao pula ou repete numero, e ninguem percebe lendo."""
    import re

    numeros = [int(n) for n in re.findall(
        r"^Passo (\d+) ", _INSTALADOR.read_text(encoding="utf-8"), re.M)]
    assert numeros, "o instalador precisa ter passos numerados"
    assert numeros == list(range(1, len(numeros) + 1)), numeros


def test_o_instalador_confere_o_node_e_nao_para_por_falta_dele():
    """Faltar Node nao pode abortar: o lado do Python fica valido do mesmo
    jeito, e abortar deixaria a maquina pior do que antes."""
    import re

    texto = _INSTALADOR.read_text(encoding="utf-8")
    assert "Get-Command node" in texto, "o instalador precisa conferir o Node"

    inicio = texto.index('Passo 1 "')
    fim = texto.index('Passo 2 "')
    trecho = texto[inicio:fim]
    assert "Get-Command node" in trecho, "a conferencia precisa ser o passo 1"
    assert "Parar" not in trecho, "falta de Node nao pode abortar a instalacao"

    # E o aviso do fim precisa ensinar a resolver, nao so constatar.
    assert "winget install OpenJS.NodeJS.LTS" in texto


def test_o_manual_diz_que_o_node_e_requisito_e_como_resolver():
    texto = _sem_quebras(_MANUAL.read_text(encoding="utf-8"))
    assert "Node, versão 18 ou mais nova" in texto
    assert "winget install OpenJS.NodeJS.LTS" in texto
    assert "encerre a sessão do Windows e entre de novo" in texto


def test_o_manual_diz_que_ha_dois_interruptores():
    """A causa real da primeira instalacao da banca: conector ativo nas
    Configuracoes e desligado NA CONVERSA."""
    texto = _sem_quebras(_MANUAL.read_text(encoding="utf-8"))
    assert "Há dois interruptores" in texto
    assert "campo de extensões ao lado da caixa de mensagem" in texto


# --------------------------------------------------------------------------
# Baixar SO UMA PARTE, e nao olhar o historico para isso
#
# Em 05/11/2026 o advogado observou duas coisas no Portal de Servicos: que
# nao ha necessidade de ler todos os andamentos antes de abrir o
# Visualizador quando o pedido e uma copia, e que faltava poder baixar so
# parte dos documentos.
#
# A segunda ja existia na linha de comando desde antes, com `peca:N`,
# `lote:K`, `lotes[:N]` e `ultimos:N`. O que nao existia era a FERRAMENTA
# saber disso: a descricao do campo citava tres valores de dez, e o valor e
# repassado tal e qual para o comando. O Claude nunca escolheria uma opcao
# que ninguem lhe contou que existe.
# --------------------------------------------------------------------------


def _selecoes_que_o_percurso_entende() -> set:
    """Os valores de `--documentos` que o codigo do DCP de fato reconhece.

    Lido da arvore sintatica, e nao do texto: comparacao com `escolha`, por
    igualdade ou por `startswith`. Assim, opcao nova criada no codigo aparece
    aqui sozinha, e o teste cobra que ela seja documentada.
    """
    import ast

    from justica_mcp import portal

    arvore = ast.parse(_Caminho(portal.__file__).read_text(encoding="utf-8"))
    achados = set()
    for no in ast.walk(arvore):
        if (isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute)
                and no.func.attr == "startswith"
                and isinstance(no.func.value, ast.Name)
                and no.func.value.id == "escolha"
                and no.args and isinstance(no.args[0], ast.Constant)):
            achados.add(str(no.args[0].value).rstrip(":"))
        if (isinstance(no, ast.Compare) and isinstance(no.left, ast.Name)
                and no.left.id == "escolha"):
            for comparado in no.comparators:
                alvos = (comparado.elts if isinstance(comparado, ast.Tuple)
                         else [comparado])
                for item in alvos:
                    if isinstance(item, ast.Constant):
                        achados.add(str(item.value).rstrip(":"))
    return achados


# Tolerancias de digitacao e nome antigo, que existem para quem escreve o
# valor a mao e NAO precisam entrar na descricao da ferramenta: documentar
# sinonimo so aumenta a chance de o modelo escolher o apelido em vez do nome.
_APELIDOS = {"cada", "um a um", "umaum", "escada"}


def test_toda_selecao_que_o_codigo_entende_esta_descrita_na_ferramenta():
    from justica_mcp.tools import BaixarAutosInput

    descricao = BaixarAutosInput.model_fields["documentos"].description

    # Procurar a palavra solta NAO serve: `peca` tambem aparece na frase
    # "quando o advogado pediu uma peca", e a guarda passaria com a opcao
    # `peca:N` apagada da lista. O que precisa estar la e a opcao CITADA como
    # opcao, entre aspas simples, com ou sem o sufixo de argumento.
    faltando = sorted(
        s for s in _selecoes_que_o_percurso_entende() - _APELIDOS
        if f"'{s}'" not in descricao and f"'{s}:" not in descricao
    )
    assert not faltando, (
        f"o campo `documentos` nao cita: {faltando}. O valor e repassado tal "
        "e qual para o comando, entao opcao nao descrita existe e nunca e "
        "escolhida."
    )


def test_o_download_nao_le_o_historico_por_padrao():
    from justica_mcp.tools import BaixarAutosInput

    campo = BaixarAutosInput.model_fields["ler_andamentos"]
    assert campo.default is False, (
        "ler o historico antes de abrir o Visualizador percorre todas as "
        "paginas dele, e quem pede copia nao precisa disso"
    )
    assert "pular" in BaixarAutosInput.model_fields


def test_o_download_passa_sem_movimentacoes_quando_nao_quer_historico():
    """Guarda estrutural: o campo existir nao basta, ele tem de chegar ao
    comando. Lido da arvore, e nao do texto."""
    import ast

    from justica_mcp import tools

    arvore = ast.parse(_Caminho(tools.__file__).read_text(encoding="utf-8"))
    achou = False
    for no in ast.walk(arvore):
        if not isinstance(no, ast.If):
            continue
        teste = no.test
        if not (isinstance(teste, ast.UnaryOp) and isinstance(teste.op, ast.Not)):
            continue
        alvo = teste.operand
        if not (isinstance(alvo, ast.Attribute) and alvo.attr == "ler_andamentos"):
            continue
        if "--sem-movimentacoes" in ast.dump(no):
            achou = True
    assert achou, (
        "sem isto o campo `ler_andamentos` seria decorativo: o comando "
        "continuaria lendo o historico inteiro"
    )


def test_pular_o_historico_nao_estraga_a_base_de_comparacao():
    """A tela do processo mostra UM movimento; o historico esta atras do
    botao. Gravar esse unico item por cima do snapshot trocaria uma base
    completa por uma de um item so, e a proxima leitura inteira devolveria o
    historico todo como novidade."""
    import ast

    from justica_mcp import portal

    arvore = ast.parse(_Caminho(portal.__file__).read_text(encoding="utf-8"))
    funcao = next(
        (n for n in ast.walk(arvore)
         if isinstance(n, ast.FunctionDef) and n.name == "_ler_a_tela_do_dcp"),
        None,
    )
    assert funcao is not None, "a funcao de leitura da tela do DCP sumiu"

    protegidas = 0
    soltas = 0
    for no in ast.walk(funcao):
        if isinstance(no, ast.If):
            dentro = ast.dump(ast.Module(body=no.body, type_ignores=[]))
            if "gravar_snapshot" in dentro:
                guarda = ast.dump(no.test)
                assert "com_movimentacoes" in guarda, (
                    f"gravar_snapshot guardado pela condicao errada: {guarda}")
                protegidas += 1
    for no in ast.walk(funcao):
        if (isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute)
                and no.func.attr == "gravar_snapshot"):
            soltas += 1
    assert soltas >= 1, "a leitura precisa continuar alimentando a comparacao"
    assert protegidas >= 1, (
        "gravar_snapshot precisa estar dentro de `if com_movimentacoes`")


# --------------------------------------------------------------------------
# A ferramenta que le peca na tela, e a que ficou mentirosa por causa dela.
#
# O manifesto dizia que `justica_ler_peca` era "a unica ferramenta que devolve
# conteudo dos autos". Com a leitura na tela isso deixou de ser verdade, e
# manifesto que mente e pior que manifesto incompleto: o modelo acredita.

def test_o_manifesto_nao_diz_mais_que_so_uma_ferramenta_devolve_conteudo():
    descricoes = " ".join(f["description"] for f in _manifesto()["tools"])
    assert "única ferramenta que devolve conteúdo" not in descricoes


def test_a_leitura_na_tela_avisa_que_nao_grava_e_que_custa_tentativa():
    """As duas coisas que mudam a decisao de quem vai chamar."""
    anunciada = {f["name"]: f["description"] for f in _manifesto()["tools"]}
    texto = anunciada["justica_ler_peca_no_portal"].lower()
    assert "sem baixar" in texto and "sem gravar" in texto
    assert "tentativa" in texto


def test_as_duas_leituras_de_peca_se_distinguem_no_manifesto():
    """Uma e de graca e le do disco; a outra autentica. Confundi-las gasta
    tentativa a toa."""
    anunciada = {f["name"]: f["description"] for f in _manifesto()["tools"]}
    do_disco = anunciada["justica_ler_peca"].lower()
    do_portal = anunciada["justica_ler_peca_no_portal"].lower()
    assert "gravada" in do_disco and "de graça" in do_disco
    assert "portal" in do_portal and "autentica" in do_portal


# --------------------------------------------------------------------------
# O manual precisa falar da leitura de peca sem baixar.
#
# Quem le o manual decide por ele. Funcionalidade que existe e nao esta la e
# funcionalidade que ninguem usa; pior, o manual diz que o PJe nao tem caminho
# proprio pelo Claude, e isso deixou de ser verdade em 29/11/2026.

def _manual() -> str:
    from pathlib import Path

    caminho = (Path(__file__).resolve().parent.parent / "docs"
               / "MANUAL-DA-EQUIPE.md")
    return " ".join(caminho.read_text(encoding="utf-8").split())


def test_o_manual_ensina_a_ler_peca_sem_baixar():
    manual = _manual()
    assert "Ler uma peça sem baixar" in manual
    assert "Leia a petição inicial desse processo no portal" in manual


def test_o_manual_diz_que_a_leitura_na_tela_so_vale_no_pje_hoje():
    """Prometer o que nao existe faz a pessoa gastar tentativa para descobrir."""
    manual = _manual()
    assert "Hoje funciona só no PJe" in manual


def test_o_manual_diz_que_a_leitura_na_tela_custa_tentativa():
    assert "Custa uma tentativa" in _manual()
