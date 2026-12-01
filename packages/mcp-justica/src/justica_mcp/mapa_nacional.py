"""Qual sistema esta na TELA PUBLICA de cada tribunal do pais.

Por que este modulo existe, escrito em 01/12/2026:

O advogado pediu para fechar o mapa dos tribunais do pais pelas telas publicas,
e nao por lista de terceiro. A varredura foi feita de uma maquina FORA DO
BRASIL, e isso estragou a leitura do resultado de um jeito que so apareceu
depois: a interface do Diario de Justica Eletronico Nacional respondeu 403
dizendo, com todas as letras, que bloqueia acesso a partir daquele pais.

A partir dali, "nao respondeu" deixou de ter uma causa so. Pode ser endereco
fora do formato padrao, pode ser recusa por pais de origem, e a varredura,
como estava, nao separava as duas. Conclusao que vale mais que o mapa: a
medicao precisa rodar na maquina do escritorio, no Brasil.

Entao a varredura virou COMANDO, em vez de script de uma sessao so. O que este
modulo faz e separar as causas e dizer qual e qual.

DUAS LICOES DE CAMPO ESTAO CODIFICADAS AQUI, e nao sao detalhe:

  1. O Tribunal de Justica de Santa Catarina BLOQUEOU a varredura, com a tela
     "Verificacao de seguranca do portal institucional", dizendo ter detectado
     muitas tentativas consecutivas em curto espaco de tempo. Foi a propria
     varredura que provocou isso, por tentar varios enderecos em paralelo.
     Entao aqui nao ha paralelismo, ha pausa entre aberturas, para-se no
     primeiro acerto, e tribunal que responde com tela de bloqueio e ABANDONADO
     na hora, sem mais nenhuma tentativa.

  2. Os formatos de endereco nao sao palpite. Cada um da lista respondeu, em
     algum tribunal, com formulario de busca ou com titulo que nomeia o
     sistema. O comentario de cada linha diz onde foi visto.
"""

from __future__ import annotations

import time
from typing import Any, Optional

# Formato de endereco -> tribunal onde ele foi CONFIRMADO em 30/11 ou
# 01/12/2026. A ordem e por quantas vezes respondeu, do mais comum ao menos.
FORMATOS_COMUNS = (
    ("https://pje.{d}/1g/ConsultaPublica/listView.seam", "Roraima"),
    ("https://esaj.{d}/cpopg/open.do", "Sao Paulo, Ceara, Acre"),
    ("https://eproc1g.{d}/eproc/externo_controlador.php"
     "?acao=processo_consulta_publica", "Bahia"),
    ("https://projudi.{d}/projudi/", "Maranhao"),
    ("https://pje.cloud.{d}/1g/ConsultaPublica/listView.seam", "Pernambuco"),
    ("https://pje-consultapublica.{d}/", "Distrito Federal e Territorios"),
    ("https://consultapublica.{d}/pje/ConsultaPublica/listView.seam", "Paraiba"),
    ("https://eproc.{d}/eproc/externo_controlador.php"
     "?acao=processo_consulta_publica", "Regiao Federal da 2a Regiao"),
    ("https://eproc-consulta.{d}/eproc/externo_controlador.php"
     "?acao=processo_consulta_publica", "Secao Judiciaria do Espirito Santo"),
    ("https://eproc-consulta-publica-1g.{d}/eproc/externo_controlador.php"
     "?acao=processo_consulta_publica", "Minas Gerais"),
    ("https://pje1g-consultapublica.{d}/consultapublica/ConsultaPublica/",
     "Regiao Federal da 1a Regiao"),
    ("https://consulta.{d}/projudi_consulta/processo/consultaPublica.do",
     "Parana"),
    ("https://consultaprocessual.{d}/consulta-home", "Mato Grosso"),
    ("https://pje.{d}/pje/ConsultaPublica/listView.seam", "Espirito Santo"),
)

# A Justica do Trabalho tem o seu, e ele vem primeiro para ela.
FORMATO_DO_TRABALHO = ("https://pje.{d}/consultaprocessual/",
                       "Regioes do Trabalho 11, 16, 18 e 24")

# Titulos que NOMEIAM o sistema. Titulo que nomeia vale tanto quanto
# formulario visivel: foi assim que a Justica do Trabalho entrou, porque la a
# tela monta o formulario depois e a contagem de campos sai baixa.
TITULOS_QUE_NOMEIAM = {
    "eproc": (":: eproc", "eproc - consulta"),
    "esaj": ("portal de servicos e-saj", "portal de serviços e-saj"),
    "pje": ("processo judicial eletroni", "processo judicial eletrôni",
            "consulta publica · processo", "consulta pública · processo",
            "consulta processual - trt", "portal de consultas"),
    "projudi": ("projudi", "processo virtual nacional"),
}

CAMPOS_DE_FORMULARIO = 3

# Recusas, que sao coisas diferentes e NAO podem sair com o mesmo nome.
BLOQUEIO_DO_PORTAL = "bloqueio-do-portal"
RECUSA_POR_PAIS = "recusa-por-pais"
SEM_RESPOSTA = "sem-resposta"
# Respondeu, mas com codigo de erro (403, 404, 500...). Separado de
# SEM_RESPOSTA em 01/12/2026: o Espirito Santo e Sergipe sairam como "nenhum
# endereco respondeu", e um servidor que recusa nao e um servidor calado.
# Confundir os dois manda procurar portal fora do ar onde ha recusa.
RESPOSTA_DE_ERRO = "resposta-de-erro"
NAO_IDENTIFICADO = "nao-identificado"

# As formas de bloqueio JA VISTAS, cada uma num tribunal real em 01/12/2026.
# "just a moment" e "attention required" sao as duas telas da Cloudflare, e
# aparecem em momentos diferentes do mesmo bloqueio: a primeira enquanto ela
# verifica, a segunda depois de ela decidir que nao passa.
MARCAS_DE_BLOQUEIO = (
    "verificacao de seguranca", "verificação de segurança",   # Santa Catarina
    "pagina bloqueada", "página bloqueada",                   # Rondonia
    "just a moment", "performing security verification",      # Paraiba
    "attention required", "you have been blocked",            # Paraiba
    "acesso foi bloqueado",
)
MARCAS_DE_PAIS = ("block access from your country",
                  "blocked from your country")


# Os grupos que o advogado pediu em 01/12/2026, para nao ter de digitar
# sigla por sigla. Sao as siglas de dominio, que e o que a varredura usa.
GRUPOS = {
    "tj": ("tjac", "tjal", "tjap", "tjam", "tjba", "tjce", "tjdft", "tjes",
           "tjgo", "tjma", "tjmt", "tjms", "tjmg", "tjpa", "tjpb", "tjpr",
           "tjpe", "tjpi", "tjrj", "tjrn", "tjrs", "tjro", "tjrr", "tjsc",
           "tjsp", "tjse", "tjto"),
    "trf": ("trf1", "trf2", "trf3", "trf4", "trf5", "trf6"),
    "jf": ("jfac", "jfal", "jfap", "jfam", "jfba", "jfce", "jfdf", "jfes",
           "jfgo", "jfma", "jfmt", "jfms", "jfmg", "jfpa", "jfpb", "jfpr",
           "jfpe", "jfpi", "jfrj", "jfrn", "jfrs", "jfro", "jfrr", "jfsc",
           "jfsp", "jfse", "jfto"),
    "trt": tuple(f"trt{n}" for n in range(1, 25)) + ("tst",),
}


def siglas_do_grupo(nome: str) -> list:
    """As siglas de um grupo, ou vazio quando o grupo nao existe."""
    return list(GRUPOS.get((nome or "").lower().strip(), ()))


class EnderecoRecusado(ValueError):
    """Endereco extra que a varredura nao abre, com o motivo por extenso."""


def endereco_recusado(sigla: str, url: str) -> Optional[str]:
    """Por que este endereco NAO pode ser aberto para esta sigla, ou None.

    Enderecos extras chegam da pesquisa de videos, que e material de
    terceiros. Duas regras, as duas com motivo medido:

    1. So `https` e so dominio do proprio Judiciario, `.jus.br`. O navegador
       que abre isto e o DO ESCRITORIO, com o perfil e a sessao dele; endereco
       copiado de video nao pode leva-lo a um site qualquer.

    2. O endereco tem de ser do DOMINIO DA PROPRIA SIGLA. Em 01/12/2026 a
       busca de videos por tribunal VAZOU entre estados: o mesmo video do eproc
       de Sao Paulo apareceu para Tocantins, Santa Catarina, Sergipe e Rio
       Grande do Sul. Sem esta regra, um endereco de Sao Paulo anotado como de
       Tocantins viraria "Tocantins usa eproc" no mapa. Todos os enderecos que
       se identificaram na varredura obedecem a ela, inclusive os de nome
       diferente, como `pje.cloud.tjpe.jus.br` e `eprocwebcon.tjsc.jus.br`.
    """
    from urllib.parse import urlsplit

    s = (sigla or "").lower().strip()
    try:
        partes = urlsplit((url or "").strip())
    except ValueError:
        return "endereco ilegivel"
    if partes.scheme != "https":
        return "so endereco https e aceito"
    host = (partes.hostname or "").lower()
    if not (host == "jus.br" or host.endswith(".jus.br")):
        return f"{host or 'sem dominio'} nao e dominio do Judiciario (.jus.br)"
    dominio = f"{s}.jus.br"
    if not (host == dominio or host.endswith("." + dominio)):
        return (f"{host} nao e do dominio de {s.upper()} ({dominio}); "
                "endereco de outro tribunal anotado no lugar errado")
    return None


def ler_enderecos_extras(pares: list) -> dict:
    """`SIGLA=ENDERECO`, repetivel, em {sigla: [enderecos]}.

    Recusa o lote inteiro no primeiro endereco ruim, dizendo qual e por que,
    em vez de varrer metade e deixar o resto calado.
    """
    extras: dict = {}
    for par in pares or []:
        if "=" not in (par or ""):
            raise EnderecoRecusado(
                f"{par!r}: use SIGLA=ENDERECO, por exemplo "
                "tjal=https://www2.tjal.jus.br/cpopg/open.do")
        sigla, url = par.split("=", 1)
        sigla, url = sigla.lower().strip(), url.strip()
        motivo = endereco_recusado(sigla, url)
        if motivo:
            raise EnderecoRecusado(f"{sigla.upper()}: {motivo}")
        extras.setdefault(sigla, [])
        if url not in extras[sigla]:
            extras[sigla].append(url)
    return extras


def enderecos_do_tribunal(sigla: str, extras=()) -> list:
    """Os enderecos a tentar, na ordem, para esta sigla.

    Os EXTRAS vem primeiro: sao evidencia especifica daquele tribunal, e os
    formatos padrao sao so o que costuma funcionar. Quem os valida e
    `ler_enderecos_extras`; aqui eles so entram na fila, sem duplicata.
    """
    d = f"{(sigla or '').lower().strip()}.jus.br"
    formatos = list(FORMATOS_COMUNS)
    if (sigla or "").lower().startswith(("trt", "tst")):
        formatos.insert(0, FORMATO_DO_TRABALHO)
    fila = []
    for url in list(extras or ()) + [f.format(d=d) for f, _onde in formatos]:
        if url not in fila:
            fila.append(url)
    return fila


def sistema_do_endereco(url: str) -> Optional[str]:
    """Qual sistema o ENDERECO sugere. Sugestao, e nao prova: quem prova e a
    tela, por `classificar`."""
    b = (url or "").lower()
    if "projudi" in b:
        return "projudi"
    if "eproc" in b or "externo_controlador" in b:
        return "eproc"
    if "cpopg" in b or "cposg" in b or "esaj" in b:
        return "esaj"
    if "consultapublica" in b or "consultaprocessual" in b or "pje" in b:
        return "pje"
    return None


def classificar(url: str, titulo: str, campos: int, *,
                status: Optional[int] = None, corpo: str = "") -> dict:
    """O que esta tela e: sistema identificado, ou qual recusa.

    A ORDEM IMPORTA, e e a licao do dia: bloqueio e recusa por pais sao
    conferidos ANTES de qualquer tentativa de identificar sistema. Uma tela de
    bloqueio servida no endereco do eproc continua sendo bloqueio, e chama-la
    de "eproc encontrado" seria o erro mais caro deste modulo.
    """
    t = (titulo or "").lower()
    c = (corpo or "").lower()
    if any(m in t or m in c for m in MARCAS_DE_PAIS):
        return {"recusa": RECUSA_POR_PAIS}
    if any(m in t or m in c for m in MARCAS_DE_BLOQUEIO):
        return {"recusa": BLOQUEIO_DO_PORTAL}
    if status is None:
        return {"recusa": SEM_RESPOSTA}
    if status != 200:
        return {"recusa": RESPOSTA_DE_ERRO, "status": status}
    sistema = sistema_do_endereco(url)
    if not sistema:
        return {"recusa": NAO_IDENTIFICADO}
    nomeia = any(m in t for m in TITULOS_QUE_NOMEIAM.get(sistema, ()))
    if nomeia or (campos or 0) >= CAMPOS_DE_FORMULARIO:
        return {"sistema": sistema, "firme": True,
                "por": "titulo" if nomeia else "formulario"}
    # Respondeu, mas nao se identificou. Indicio, e indicio nao entra no mapa.
    return {"sistema": sistema, "firme": False, "recusa": NAO_IDENTIFICADO}


def linha_do_relatorio(sigla: str, achado: dict) -> str:
    """Uma linha por tribunal, dizendo o que foi e nao o que se imagina."""
    if achado.get("firme"):
        return (f"  {sigla.upper():8s} {achado['sistema']:8s} "
                f"({achado['por']})  {achado.get('url', '')[:60]}")
    recusa = achado.get("recusa", SEM_RESPOSTA)
    explicacao = {
        BLOQUEIO_DO_PORTAL: "o portal bloqueou a varredura; nao se insiste",
        RECUSA_POR_PAIS: "o servico recusa o pais desta maquina",
        SEM_RESPOSTA: "nenhum endereco conhecido respondeu",
        RESPOSTA_DE_ERRO: "respondeu, mas com codigo de erro",
        NAO_IDENTIFICADO: "respondeu, mas a tela nao se identificou",
    }[recusa]
    linhas = [f"  {sigla.upper():8s} [{recusa.upper()}] {explicacao}"]
    # O que cada endereco respondeu. Sem isto, "nao identificado" e "sem
    # resposta" nao dizem ONDE olhar, e a proxima medicao repete a mesma.
    for url, resposta in achado.get("tentativas", ()):
        linhas.append(f"           {url[:70]}  ->  {resposta}")
    return "\n".join(linhas)


def _resposta_de(lido: dict) -> str:
    if lido.get("status") is not None:
        return str(lido["status"])
    falha = lido.get("falha")
    return f"sem resposta ({falha})" if falha else "sem resposta"


PAUSA_ENTRE_ABERTURAS = 2.5


def _medir_endereco(pagina: Any, url: str, segundos: int) -> dict:
    """Abre UM endereco e devolve o que a tela respondeu, sem interpretar."""
    try:
        resposta = pagina.goto(url, timeout=max(1, segundos) * 1000,
                               wait_until="domcontentloaded")
        pagina.wait_for_timeout(1400)
        try:
            corpo = (pagina.inner_text("body") or "")[:600]
        except Exception:
            corpo = ""
        return {"status": resposta.status if resposta else None,
                "final": pagina.url, "titulo": (pagina.title() or "")[:90],
                "campos": pagina.locator("input:visible").count(),
                "corpo": corpo}
    except Exception as erro:
        # Sem resposta NAO e o mesmo que recusa. Quem separa e `classificar`,
        # e por isso aqui so se anota o que houve.
        return {"status": None, "final": url, "titulo": "", "campos": 0,
                "corpo": "", "falha": type(erro).__name__}


def varrer_um_tribunal(pagina: Any, sigla: str, *, segundos: int = 25,
                       pausa: float = PAUSA_ENTRE_ABERTURAS,
                       dormir=time.sleep, extras=()) -> dict:
    """Tenta os enderecos conhecidos ate a TELA SE IDENTIFICAR.

    Para no primeiro acerto, e abandona o tribunal na hora em que ele responde
    com tela de bloqueio ou com recusa por pais. Insistir depois do bloqueio foi
    exatamente o que custou o Tribunal de Justica de Santa Catarina em
    01/12/2026.
    """
    ultima = {"recusa": SEM_RESPOSTA}
    tentativas = []
    for i, url in enumerate(enderecos_do_tribunal(sigla, extras)):
        if i:
            dormir(pausa)
        lido = _medir_endereco(pagina, url, segundos)
        tentativas.append((url, _resposta_de(lido)))
        achado = classificar(lido["final"], lido["titulo"], lido["campos"],
                             status=lido["status"], corpo=lido["corpo"])
        achado["url"] = lido["final"]
        if achado.get("firme"):
            return achado
        if achado.get("recusa") in (BLOQUEIO_DO_PORTAL, RECUSA_POR_PAIS):
            achado["tentativas"] = tentativas
            return achado
        # Quem respondeu algo vale mais que quem nao respondeu; entre os que
        # responderam, a tela que nao se identificou vale mais que o erro.
        if achado.get("recusa") == NAO_IDENTIFICADO or (
                achado.get("recusa") == RESPOSTA_DE_ERRO
                and ultima.get("recusa") == SEM_RESPOSTA):
            ultima = achado
    return {**ultima, "tentativas": tentativas}


# Acima deste tamanho, a varredura pede confirmacao. O numero nao e redondo
# por acaso: foi com uma varredura larga que DOIS tribunais bloquearam o
# endereco de onde ela saiu, em 01/12/2026.
class _SessaoDoNavegador:
    """Segura o navegador e o Playwright juntos, para que fechar feche os dois.

    Existe para que o laco da varredura possa ser exercitado nos testes sem
    abrir navegador nenhum: quem troca de lugar e `_abrir_para_varredura`.
    """

    def __init__(self, playwright, navegador):
        self._playwright = playwright
        self._navegador = navegador

    def close(self) -> None:
        try:
            self._navegador.close()
        finally:
            self._playwright.stop()


def _abrir_para_varredura(oculto: bool) -> tuple:
    import os

    from playwright.sync_api import sync_playwright

    from .navegador import abrir_navegador

    playwright = sync_playwright().start()
    executavel = os.environ.get("JUSTICA_CHROMIUM") or None
    navegador, pagina = abrir_navegador(playwright, oculto, executavel)
    return _SessaoDoNavegador(playwright, navegador), pagina


TRIBUNAIS_SEM_CONFIRMAR = 5


def mapear_tribunais(siglas: list, *, oculto: bool = True, segundos: int = 25,
                     pausa: float = PAUSA_ENTRE_ABERTURAS,
                     confirmado: bool = False, extras: Optional[dict] = None) -> int:
    """O comando. Varre sequencialmente e imprime uma linha por tribunal.

    POR QUE PEDE CONFIRMACAO, e por que isto NAO e uma ferramenta do conector:

    quem apanha do bloqueio nao e um endereco qualquer, e o DO ESCRITORIO, que
    e o mesmo de onde o advogado consulta processo todo dia. Em 01/12/2026 uma
    varredura larga fez Santa Catarina e Paraiba bloquearem a maquina que a
    rodou; a Paraiba respondia normalmente de manha. Perder um tribunal por
    varredura e prejuizo desproporcional ao que ela entrega.

    Entao a varredura larga e ato deliberado de quem sabe o que esta fazendo,
    e nao algo que uma sessao de inteligencia artificial dispara sozinha por
    achar util. E por isso que ela ficou no terminal.
    """
    extras = extras or {}
    alvos = []
    # Sigla que so veio por endereco extra tambem entra: passar o endereco ja
    # diz qual tribunal se quer medir.
    for s in list(siglas or []) + list(extras):
        s = (s or "").lower().strip()
        if s and s not in alvos:
            alvos.append(s)
    if not alvos:
        print("  Informe ao menos um tribunal, por exemplo --tribunal tjba.")
        return 2
    if len(alvos) > TRIBUNAIS_SEM_CONFIRMAR and not confirmado:
        print(f"  Sao {len(alvos)} tribunais, e varredura larga ja fez DOIS "
              "tribunais bloquearem")
        print("  o endereco de onde ela saiu. O endereco bloqueado seria o do "
              "escritorio,")
        print("  o mesmo de onde se consulta processo todo dia.")
        print("  Se e isso mesmo, repita com --confirmo-varredura.")
        return 2

    print(f"  Varrendo {len(alvos)} tribunal(is), um de cada vez, com pausa de "
          f"{pausa}s entre aberturas.")
    print("  Nenhuma autenticacao, nenhum processo consultado: so a tela "
          "publica.")
    achados = {}
    sessao, pagina = _abrir_para_varredura(oculto)
    try:
        for sigla in alvos:
            achados[sigla] = varrer_um_tribunal(
                pagina, sigla, segundos=segundos, pausa=pausa,
                extras=extras.get(sigla, ()))
            print(linha_do_relatorio(sigla, achados[sigla]))
    finally:
        sessao.close()

    firmes = [s for s, a in achados.items() if a.get("firme")]
    por_pais = [s for s, a in achados.items()
                if a.get("recusa") == RECUSA_POR_PAIS]
    print(f"\n  Identificados: {len(firmes)} de {len(alvos)}.")
    if por_pais:
        print(f"  ATENCAO: {len(por_pais)} tribunal(is) recusaram por pais de "
              "origem. Esta maquina provavelmente esta fora do Brasil, e o "
              "mapa NAO pode ser fechado daqui: os que nao responderam ficam "
              "sem causa unica. Rode este comando de uma maquina no Brasil.")
    return 0


# ---------------------------------------------------------------------------
# AS PORTAS NACIONAIS
#
# Perguntadas pelo advogado em 01/12/2026: o Jus.br e o Diario de Justica
# Eletronico Nacional tambem ajudam? Medido no mesmo dia, e as tres respostas
# sao diferentes entre si:
#
#   DataJud        401. Chegou e pediu chave. Ja esta dentro da extensao.
#   Jus.br         redireciona para o controle de acesso unico do Processo
#                  Judicial Eletronico e pede CPF ou CNPJ e senha. NAO e
#                  consulta gratuita; o valor dele e ser UMA porta para varios
#                  tribunais.
#   Diario Nacional  403 dizendo que bloqueia acesso a partir do pais daquela
#                  maquina. Nao deu para medir de la.
#
# Por isso isto virou comando: a resposta que importa e a da maquina do
# escritorio, no Brasil, e nao a de uma sessao em nuvem.

# `como` NAO e detalhe de implementacao, e medicao.
#
# Pedida sem navegador, a pagina do Jus.br responde 200 e parece aberta: o
# desvio para o controle de acesso so acontece quando os programas DELA rodam.
# Medir essa porta com requisicao simples diria ao escritorio que ela nao pede
# nada, quando ela pede CPF ou CNPJ e senha. Entao ela se mede com navegador, e
# a guarda deste arquivo nao deixa isso voltar atras.
PORTAS_NACIONAIS = (
    {"nome": "DataJud", "como": "requisicao",
     "url": "https://api-publica.datajud.cnj.jus.br/",
     "para_que": "dados do processo, de todos os tribunais, com chave publica"},
    {"nome": "Jus.br", "como": "navegador",
     "url": "https://www.jus.br/",
     "para_que": "uma porta autenticada para varios tribunais"},
    {"nome": "Diario de Justica Eletronico Nacional", "como": "requisicao",
     "url": "https://comunicaapi.pje.jus.br/api/v1/comunicacao",
     "para_que": "comunicacoes e intimacoes, de graca, em ambito nacional"},
)


def leitura_da_porta(nome: str, status: Optional[int], corpo: str,
                     final: str = "") -> dict:
    """O que esta porta respondeu, no mesmo vocabulario dos tribunais.

    `401` aqui NAO e recusa: e a porta dizendo que existe e quer chave. Trata-lo
    como falha mandaria o escritorio procurar defeito onde ha so credencial
    faltando.
    """
    c = (corpo or "").lower()
    if any(m in c for m in MARCAS_DE_PAIS):
        return {"nome": nome, "recusa": RECUSA_POR_PAIS}
    if status is None:
        return {"nome": nome, "recusa": SEM_RESPOSTA}
    if status == 401:
        return {"nome": nome, "aberta": True, "pede": "chave"}
    pista = ((final or "") + " " + (corpo or "")).lower()
    if ("openid-connect" in pista or "/sso" in pista or "sso." in pista
            or "voce esta se autenticando" in pista
            or "você está se autenticando" in pista):
        return {"nome": nome, "aberta": True, "pede": "autenticacao"}
    if status == 403:
        return {"nome": nome, "recusa": BLOQUEIO_DO_PORTAL}
    if 200 <= status < 400:
        return {"nome": nome, "aberta": True, "pede": "nada"}
    return {"nome": nome, "recusa": SEM_RESPOSTA}


def linha_da_porta(leitura: dict, para_que: str) -> str:
    if leitura.get("aberta"):
        pede = {"chave": "respondeu e pede chave",
                "autenticacao": "respondeu e pede autenticacao",
                "nada": "respondeu sem pedir nada"}[leitura["pede"]]
        return f"  {leitura['nome']:40s} {pede}  ({para_que})"
    explicacao = {
        RECUSA_POR_PAIS: "RECUSA O PAIS DESTA MAQUINA",
        BLOQUEIO_DO_PORTAL: "recusou o acesso",
        SEM_RESPOSTA: "nao respondeu",
    }[leitura["recusa"]]
    return f"  {leitura['nome']:40s} {explicacao}"


def _bater_na_porta(url: str, segundos: int) -> tuple:
    """Uma requisicao, sem credencial nenhuma. Devolve (status, corpo, final)."""
    import httpx

    try:
        with httpx.Client(follow_redirects=True, timeout=segundos) as cliente:
            resposta = cliente.get(url)
            return resposta.status_code, resposta.text[:600], str(resposta.url)
    except Exception:
        return None, "", url


def _bater_com_navegador(url: str, segundos: int) -> tuple:
    """Abre no navegador e deixa a pagina se decidir.

    E o unico jeito de ver o desvio do Jus.br para o controle de acesso: ele
    nao esta no cabecalho da resposta, esta no que a pagina faz depois.
    """
    import os

    from playwright.sync_api import sync_playwright

    from .navegador import abrir_navegador

    with sync_playwright() as p:
        executavel = os.environ.get("JUSTICA_CHROMIUM") or None
        navegador, pagina = abrir_navegador(p, True, executavel)
        try:
            resposta = pagina.goto(url, timeout=max(1, segundos) * 1000,
                                   wait_until="domcontentloaded")
            pagina.wait_for_timeout(3000)
            try:
                corpo = (pagina.inner_text("body") or "")[:600]
            except Exception:
                corpo = ""
            return (resposta.status if resposta else None), corpo, pagina.url
        except Exception:
            return None, "", url
        finally:
            navegador.close()


def medir_portas_nacionais(*, segundos: int = 20, bater=None,
                           bater_com_navegador=None) -> int:
    """O comando. Diz o que cada porta nacional responde DESTA maquina."""
    bater = bater or _bater_na_porta
    bater_com_navegador = bater_com_navegador or _bater_com_navegador
    print("  As portas nacionais, vistas desta maquina. Nenhuma credencial e")
    print("  enviada: so se pergunta se a porta responde e o que ela pede.\n")
    recusaram_pais = 0
    for porta in PORTAS_NACIONAIS:
        bate = bater_com_navegador if porta["como"] == "navegador" else bater
        status, corpo, final = bate(porta["url"], segundos)
        leitura = leitura_da_porta(porta["nome"], status, corpo, final)
        if leitura.get("recusa") == RECUSA_POR_PAIS:
            recusaram_pais += 1
        print(linha_da_porta(leitura, porta["para_que"]))
    if recusaram_pais:
        print(f"\n  ATENCAO: {recusaram_pais} porta(s) recusaram por pais de "
              "origem. Esta maquina esta fora do Brasil, e a medicao precisa "
              "ser refeita de uma maquina no pais.")
    return 0
