"""Avisos dos tribunais que mexem em prazo: indisponibilidade e suspensao.

Primeiro item da ordem combinada com o advogado em 01/12/2026: portarias,
avisos, suspensao de prazos e indisponibilidade, comecando por Rio de Janeiro e
Sao Paulo. Leitura publica, sem login, sem tentativa gasta.

TUDO AQUI SAIU DE MEDICAO NAQUELE DIA, e o desenho e consequencia dela:

SAO PAULO publica uma LISTA de comunicados de indisponibilidade em
`/Indisponibilidade/Comunicados`. Cada um tem data, titulo com o sistema
afetado e um paragrafo que comeca "Para os fins do artigo 8o da Resolucao...".
E aviso OFICIAL, com a base normativa escrita nele. Abre com requisicao
simples, sem navegador.

RIO DE JANEIRO publica PDFs: um calendario por ano para a Capital e a segunda
instancia, outro para primeira e segunda instancia, e um por Nucleo Regional.
Tres fatos medidos mandam no leitor:

  1. A pagina e o proprio PDF dizem que o conteudo e "meramente informativo,
     nao substitui em hipotese alguma, a publicacao Oficial". Entao a fonte do
     Rio e ALERTA, e a data fatal se confere no Diario. O leitor diz isso em
     toda resposta, e nao so quando lembrar.
  2. O calendario do 2o Nucleo Regional estava "Atualizado em 13/10/2022", e
     ainda trazia regra excepcional de 2020. Calendario vencido repassado como
     atual erraria feriado. O leitor SEMPRE informa a data de atualizacao, e
     avisa quando ela e de ano anterior.
  3. O servidor do Rio envia o certificado sem o intermediario que o liga a
     raiz. Navegador resolve sozinho; requisicao simples recusa. Desligar a
     verificacao esta fora de questao, entao o Rio se le pelo navegador, e o
     PDF e pedido DE DENTRO da pagina do tribunal: aberto direto, o Chromium o
     mostra no visualizador e devolve so a casca, 601 bytes de HTML. E a mesma
     licao da leitura de pecas do Portal de Servicos.

O QUE ESTE MODULO NUNCA FAZ: concluir que nao houve indisponibilidade ou
suspensao. Lista vazia pode ser pagina que mudou de forma. Quem conclui e a
`calculadora-prazos`, com a publicacao oficial na mao.
"""

from __future__ import annotations

import datetime as _dt
import html as _html
import re
from typing import Any, Optional

ENDERECO_INDISPONIBILIDADE_TJSP = "https://www.tjsp.jus.br/Indisponibilidade/Comunicados"
RAIZ_TJSP = "https://www.tjsp.jus.br"
ENDERECO_SUSPENSAO_TJRJ = ("https://www.tjrj.jus.br/web/portal-conhecimento/"
                           "feriados-locais-e-suspensao-de-prazos")

FONTE_OFICIAL = "oficial"
FONTE_INFORMATIVA = "informativa"

MESES = ("JANEIRO", "FEVEREIRO", "MARCO", "ABRIL", "MAIO", "JUNHO", "JULHO",
         "AGOSTO", "SETEMBRO", "OUTUBRO", "NOVEMBRO", "DEZEMBRO")


class AvisoIlegivel(RuntimeError):
    """A fonte respondeu, mas nao na forma conhecida. NAO quer dizer que nao
    haja aviso: quer dizer que nao deu para ler."""


# ------------------------------------------------------------- Sao Paulo

_ITEM_TJSP = re.compile(
    r"<time>\s*(?P<data>.*?)\s*</time>.*?"
    r'<a\s[^>]*href="(?P<href>[^"]*codigoComunicado=(?P<codigo>\d+)[^"]*)"[^>]*>'
    r"\s*(?P<titulo>.*?)\s*</a>.*?"
    r"<p>\s*(?P<resumo>.*?)\s*</p>",
    re.S)


def _limpo(texto: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", texto or ""))).strip()


def comunicados_de_indisponibilidade(html: str) -> list:
    """Os comunicados da lista de Sao Paulo, na ordem em que vieram."""
    vistos, saida = set(), []
    for m in _ITEM_TJSP.finditer(html or ""):
        codigo = m.group("codigo")
        if codigo in vistos:
            continue
        vistos.add(codigo)
        titulo = _limpo(m.group("titulo"))
        expressao, assunto = separar_data_do_titulo(titulo)
        saida.append({
            "codigo": codigo,
            "publicado": _limpo(m.group("data")),
            "titulo": titulo,
            "assunto": assunto,
            "expressao_de_data": expressao,
            "datas": datas_do_aviso(expressao),
            "resumo": _limpo(m.group("resumo"))[:400],
            "url": RAIZ_TJSP + _html.unescape(m.group("href"))
                   if m.group("href").startswith("/") else _html.unescape(m.group("href")),
            "fonte": FONTE_OFICIAL,
        })
    return saida


def separar_data_do_titulo(titulo: str) -> tuple:
    """`27/11/2026 – INDISPONIBILIDADE...` em ("27/11/2026", "INDISPONIBILIDADE...").

    O traco pode ser o longo ou o curto, com ou sem espaco antes: as duas formas
    estao na lista real de 01/12/2026 ("21/10/2026– INDISPONIBILIDADE").
    """
    m = re.match(r"^\s*(.+?\d{4})\s*[–-]\s*(.+)$", titulo or "")
    if not m:
        return "", (titulo or "").strip()
    return m.group(1).strip(), m.group(2).strip()


def _dia_mes(parte: str, ano: int, mes_padrao: Optional[int]):
    pedacos = [p for p in parte.strip().split("/") if p]
    try:
        if len(pedacos) == 1 and mes_padrao:
            return _dt.date(ano, mes_padrao, int(pedacos[0]))
        if len(pedacos) >= 2:
            return _dt.date(ano, int(pedacos[1]), int(pedacos[0]))
    except ValueError:
        return None
    return None


def datas_do_aviso(expressao: str) -> list:
    """Os dias que a expressao do titulo cobre, ou lista vazia.

    Formas medidas na lista real de 01/12/2026:
        27/11/2026            um dia
        12 E 13/11/2026       dias soltos do mesmo mes
        27/10 A 04/11/2026    intervalo que cruza o mes
        25 E 26/08/2026       dias soltos

    Forma que nao se reconhece devolve lista VAZIA, e quem chama mostra a
    expressao como veio. Inventar o dia seria pior que nao saber.
    """
    e = (expressao or "").upper().strip()
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})\s*$", e)
    if not m:
        return []
    ano, mes_final = int(m.group(3)), int(m.group(2))
    fim = _dia_mes(f"{m.group(1)}/{m.group(2)}", ano, None)
    if fim is None:
        return []
    antes = e[:m.start()].strip()
    if not antes:
        return [fim]
    if re.search(r"\bA\b", antes):
        esquerda = re.split(r"\bA\b", antes)[0].strip()
        inicio = _dia_mes(esquerda, ano, mes_final)
        if inicio and inicio > fim:
            # Intervalo que vira o ano: 28/12 A 03/01/2027.
            inicio = _dia_mes(esquerda, ano - 1, mes_final)
        if not inicio or inicio > fim:
            return []
        dias = (fim - inicio).days
        return [inicio + _dt.timedelta(days=i) for i in range(dias + 1)]
    if re.search(r"\bE\b|,", antes):
        saida = []
        for parte in re.split(r"\bE\b|,", antes):
            if parte.strip():
                d = _dia_mes(parte, ano, mes_final)
                if d is None:
                    return []
                saida.append(d)
        return sorted(set(saida + [fim]))
    return []


def comunicados_que_tocam(comunicados: list, inicio: _dt.date, fim: _dt.date) -> list:
    """Os comunicados com algum dia dentro do periodo. Comunicado cuja data nao
    se reconheceu ENTRA, marcado, porque deixa-lo de fora seria concluir sobre
    o que nao se leu."""
    saida = []
    for c in comunicados:
        if not c["datas"]:
            saida.append(dict(c, data_reconhecida=False))
        elif any(inicio <= d <= fim for d in c["datas"]):
            saida.append(dict(c, data_reconhecida=True))
    return saida


def ler_indisponibilidades_tjsp(*, segundos: int = 25, buscar=None) -> list:
    """A lista de Sao Paulo, por requisicao simples."""
    if buscar is None:
        import httpx

        def buscar(url, s):
            return httpx.get(url, timeout=s, follow_redirects=True).text

    html = buscar(ENDERECO_INDISPONIBILIDADE_TJSP, segundos)
    comunicados = comunicados_de_indisponibilidade(html)
    if not comunicados:
        raise AvisoIlegivel(
            "A pagina de indisponibilidade de Sao Paulo respondeu, mas nenhum "
            "comunicado foi reconhecido nela. Isto NAO quer dizer que nao houve "
            "indisponibilidade: a forma da pagina pode ter mudado. Confira em "
            + ENDERECO_INDISPONIBILIDADE_TJSP)
    return comunicados


# -------------------------------------------------------- Rio de Janeiro

def fontes_de_suspensao_tjrj(links: list) -> list:
    """Classifica os links da pagina do Rio pelo que o ENDERECO diz.

    Nomes medidos em 01/12/2026:
        suspensao-prazos-comarca-capital-e-2a-inst_2026_seesc
        suspensao-prazos-1a-e-2a-instancia_2026_seesc
        calend_2_nurc.pdf ... calend_11_nurc.pdf
    """
    saida, vistos = [], set()
    for _texto, href in links or []:
        h = (href or "").lower()
        ano = re.search(r"_(\d{4})_", h)
        if "suspensao-prazos-comarca-capital" in h:
            tipo = "capital e segunda instancia"
        elif "suspensao-prazos-1a-e-2a-instancia" in h:
            tipo = "primeira e segunda instancia"
        elif re.search(r"calend_(\d+)_nurc", h):
            tipo = "nucleo regional"
        else:
            continue
        if href in vistos:
            continue
        vistos.add(href)
        nucleo = re.search(r"calend_(\d+)_nurc", h)
        saida.append({"tipo": tipo, "url": href,
                      "ano": int(ano.group(1)) if ano else None,
                      "nucleo": int(nucleo.group(1)) if nucleo else None,
                      "fonte": FONTE_INFORMATIVA})
    return saida


def atualizacao_do_calendario(texto: str) -> Optional[_dt.date]:
    """A data de atualizacao que o proprio PDF declara. As duas formas medidas:
    "Data da atualizacao: 16/11/2026" e "Atualizado em 13/10/2022."."""
    # Barra OU ponto: o calendario de primeira e segunda instancia de 2026
    # traz "Data da atualizacao: 24.11.2026". So com barra, ele sairia como
    # "sem data", e portanto marcado desatualizado, sendo atual.
    m = re.search(r"(?:data\s+da\s+atualiza\w+|atualizad[oa]\s+em)\s*:?\s*"
                  r"(\d{1,2})[./](\d{1,2})[./](\d{4})", texto or "", re.I)
    if not m:
        return None
    try:
        return _dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def calendario_desatualizado(atualizacao: Optional[_dt.date], hoje: _dt.date) -> bool:
    """Sem data, ou de ano anterior, e desatualizado ATE PROVA EM CONTRARIO."""
    return atualizacao is None or atualizacao.year < hoje.year


def declara_se_informativo(texto: str) -> bool:
    return "meramente informativo" in (texto or "").lower()


def _sem_acento(texto: str) -> str:
    import unicodedata

    base = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in base if not unicodedata.combining(c))


def bloco_do_mes(texto: str, mes: int) -> str:
    """O trecho do calendario entre o titulo do mes e o do mes seguinte.

    Tira as marcas de quebra de folha e a repeticao do aviso de "meramente
    informativo", que a extracao poe no meio do mes. NAO corrige palavra
    partida pela extracao ("Executiv o"): o texto e citado como veio.
    """
    if not 1 <= int(mes) <= 12:
        return ""
    linhas = (texto or "").splitlines()
    alvo = MESES[mes - 1]
    inicio = fim = None
    for i, linha in enumerate(linhas):
        s = _sem_acento(linha).strip().upper()
        if inicio is None:
            if s == alvo:
                inicio = i + 1
            continue
        # O mes acaba no PROXIMO titulo de mes, QUALQUER que seja, ou na linha
        # "Indice". Procurar o mes seguinte do calendario estava errado: o de
        # primeira e segunda instancia de 2026 vem de Dezembro para Janeiro, e
        # "Junho ate Julho" corria ate o fim do arquivo, comarcas inclusive.
        if s in MESES or s.startswith("INDICE"):
            fim = i
            break
    if inicio is None:
        return ""
    corpo = []
    for linha in linhas[inicio:fim]:
        if re.match(r"^\s*-+\s*folha\s+\d+\s*-+\s*$", linha, re.I):
            continue
        if "meramente informativo" in linha.lower():
            continue
        corpo.append(linha.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(corpo)).strip()


_PEDIR_O_PDF = """async (u) => { const r = await fetch(u, {credentials: 'same-origin'});
  const b = new Uint8Array(await r.arrayBuffer()); let s = '';
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000));
  return {status: r.status, b64: btoa(s)}; }"""


def ler_suspensoes_tjrj(mes: int, ano: int, *, oculto: bool = True,
                        segundos: int = 40, hoje: Optional[_dt.date] = None) -> dict:
    """O mes pedido nos calendarios do Rio, com a data de atualizacao de cada um."""
    import base64
    import os

    from playwright.sync_api import sync_playwright

    from .fonte import PecaEmMemoria
    from .navegador import abrir_navegador
    from .pecas import texto_das_folhas

    hoje = hoje or _dt.date.today()
    with sync_playwright() as p:
        navegador, pagina = abrir_navegador(
            p, oculto, os.environ.get("JUSTICA_CHROMIUM") or None)
        try:
            pagina.goto(ENDERECO_SUSPENSAO_TJRJ, timeout=segundos * 1000,
                        wait_until="domcontentloaded")
            pagina.wait_for_timeout(2500)
            links = pagina.eval_on_selector_all(
                "a[href]", "els => els.map(e => [e.innerText, e.href])")
            fontes = fontes_de_suspensao_tjrj(links)
            do_ano = [f for f in fontes
                      if f["tipo"] != "nucleo regional" and f["ano"] == ano]
            if not do_ano:
                raise AvisoIlegivel(
                    f"A pagina do Rio nao trouxe calendario de {ano} reconhecivel. "
                    "Isto NAO quer dizer que nao houve suspensao. Confira em "
                    + ENDERECO_SUSPENSAO_TJRJ)
            lidos = []
            for f in do_ano:
                r = pagina.evaluate(_PEDIR_O_PDF, f["url"])
                dados = base64.b64decode(r["b64"])
                if dados[:4] != b"%PDF":
                    lidos.append(dict(f, erro="o tribunal nao devolveu PDF"))
                    continue
                texto = texto_das_folhas(PecaEmMemoria(dados, f["tipo"]), 1, None,
                                         ocr=False).get("texto", "")
                atualizado = atualizacao_do_calendario(texto)
                lidos.append(dict(
                    f, atualizado=atualizado,
                    desatualizado=calendario_desatualizado(atualizado, hoje),
                    informativo=declara_se_informativo(texto),
                    trecho=bloco_do_mes(texto, mes)))
        finally:
            navegador.close()
    nucleos = [f for f in fontes if f["tipo"] == "nucleo regional"]
    return {"mes": mes, "ano": ano, "calendarios": lidos, "nucleos": nucleos}


# ------------------------------------------------------------- relatorio

AVISO_FONTE_OFICIAL = ("Fonte OFICIAL: comunicados do proprio tribunal, com a base "
                       "normativa citada em cada um.")
AVISO_FONTE_INFORMATIVA = ("Fonte INFORMATIVA: o proprio tribunal declara que este "
                           "conteudo nao substitui a publicacao oficial. Confira a "
                           "data fatal no Diario.")
AVISO_LISTA_NAO_PROVA = ("Ausencia de aviso aqui NAO prova que nao houve "
                         "indisponibilidade ou suspensao.")


def _data(d: Optional[_dt.date]) -> str:
    return d.strftime("%d/%m/%Y") if d else "sem data declarada"


def relatar_indisponibilidades(comunicados: list) -> list:
    linhas = [AVISO_FONTE_OFICIAL, ""]
    for c in comunicados:
        marca = "" if c.get("data_reconhecida", bool(c["datas"])) else \
            "  [data nao reconhecida; leia o comunicado]"
        linhas.append(f"{(c['expressao_de_data'] or c['publicado']):20s} "
                      f"{c['assunto']}{marca}")
        linhas.append(f"{'':20s} {c['url']}")
    linhas += ["", f"{len(comunicados)} comunicado(s). {AVISO_LISTA_NAO_PROVA}"]
    return linhas


def relatar_suspensoes(dados: dict) -> list:
    linhas = [AVISO_FONTE_INFORMATIVA, ""]
    for c in dados["calendarios"]:
        if c.get("erro"):
            linhas.append(f"Calendario {c['tipo']} de {c['ano']}: {c['erro']}.")
            continue
        linhas.append(f"Calendario {c['tipo']} de {c['ano']}, atualizado em "
                      f"{_data(c.get('atualizado'))}.")
        if c.get("desatualizado"):
            linhas.append("  ATENCAO: atualizacao de ano anterior, ou sem data. "
                          "Pode nao valer para o ano pedido.")
        linhas.append(f"--- {MESES[dados['mes'] - 1]} ---")
        linhas.append(c.get("trecho") or "  [o mes nao foi encontrado neste calendario]")
        linhas.append("")
    if dados.get("nucleos"):
        linhas.append(f"Nucleos Regionais: {len(dados['nucleos'])} calendario(s) "
                      "por municipio, NAO lidos aqui. Ha calendario de nucleo "
                      "parado desde 2022: para comarca fora da Capital, confira a "
                      "data de atualizacao do nucleo antes de usar.")
    linhas += ["", AVISO_LISTA_NAO_PROVA]
    return linhas


def _data_do_terminal(texto: Optional[str]) -> Optional[_dt.date]:
    if not texto:
        return None
    d, m, a = (int(x) for x in texto.strip().split("/"))
    return _dt.date(a, m, d)


def avisos_do_terminal(tribunal: str, *, de: Optional[str] = None,
                       ate: Optional[str] = None, mes: Optional[int] = None,
                       ano: Optional[int] = None, oculto: bool = True) -> int:
    """O comando `avisos`. Imprime e devolve o codigo de saida."""
    t = (tribunal or "").lower().strip()
    try:
        if t == "tjsp":
            comunicados = ler_indisponibilidades_tjsp()
            if de or ate:
                inicio = _data_do_terminal(de) or _dt.date.min
                fim = _data_do_terminal(ate) or _dt.date.max
                comunicados = comunicados_que_tocam(comunicados, inicio, fim)
            linhas = relatar_indisponibilidades(comunicados)
        elif t == "tjrj":
            hoje = _dt.date.today()
            linhas = relatar_suspensoes(ler_suspensoes_tjrj(
                mes or hoje.month, ano or hoje.year, oculto=oculto))
        else:
            print("  Avisos escritos por enquanto para tjsp (indisponibilidade) e "
                  "tjrj (suspensao de prazos).")
            return 2
    except AvisoIlegivel as erro:
        print(f"  {erro}")
        return 1
    for bloco in linhas:
        for linha in (bloco or "").splitlines() or [""]:
            print(f"  {linha}" if linha else "")
    return 0
