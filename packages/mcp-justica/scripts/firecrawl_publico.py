"""Leitura de paginas PUBLICAS dos tribunais pelo Firecrawl, com as regras do
escritorio cumpridas por codigo.

Nasceu em 02/12/2026, a pedido do advogado, com tres requisitos dele:

  1. nunca acessar tela que peca senha;
  2. nunca acessar processo em segredo de justica ou com documento em sigilo;
  3. o resto e publico por lei.

E com duas linhas que este programa mantem por conta propria:

  - NUMERO DE PROCESSO NAO SAI DAQUI. O Firecrawl processa nos Estados Unidos.
    Mesmo processo publico, o fato de o escritorio consultar aquele processo e
    informacao do escritorio. Endereco com numero de processo e recusado antes
    de qualquer pedido. Liberar isso e decisao a parte, do advogado.
  - SO O ACESSO BASICO, PELO BRASIL. Nunca o modo "stealth" nem o "enhanced",
    que existem para passar por protecao antirrobo, e nunca o "auto", que pode
    escalar sozinho para o "enhanced". Pagina que volta com verificacao humana
    e descartada: quem responde verificacao humana e uma pessoa.

O que e aceito: https, servidor da Justica (.jus.br), do governo (.gov.br) ou
da Ordem dos Advogados (oab.org.br e as seccionais oabXX.org.br). O que volta
com campo de senha, verificacao humana, ou endereco final fora dessas regras
(redirecionamento para login, por exemplo) e descartado SEM ser gravado.

A chave vem da variavel de ambiente FIRECRAWL_API_KEY e nunca e impressa.
Cada pagina gasta credito do Firecrawl: acima de 10 enderecos o comando pede
--confirmo-lote. Com --simular, so confere os enderecos, sem pedido nenhum.

Uso, na pasta packages\\mcp-justica:

    .venv\\Scripts\\python.exe scripts\\firecrawl_publico.py --simular --lista docs\\pesquisa\\manuais-tribunais.md --numeros 1,3,10-16
    .venv\\Scripts\\python.exe scripts\\firecrawl_publico.py --lista docs\\pesquisa\\manuais-tribunais.md --numeros 1,3,10-16

O texto de cada pagina vai para docs\\pesquisa\\firecrawl\\, que o git ignora.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

import baixar_manuais  # noqa: E402

ENDPOINT = "https://api.firecrawl.dev/v2/scrape"
PAUSA_ENTRE_PEDIDOS = 2.0
LIMITE_SEM_CONFIRMACAO = 10

# Os unicos modos de acesso que este programa aceita mandar.
PROXY_PERMITIDO = "basic"
PROXIES_PROIBIDOS = ("stealth", "enhanced", "auto")

_EXTENSOES_DE_DOCUMENTO = (".pdf", ".doc", ".docx", ".odt", ".ppt", ".pptx",
                           ".xls", ".xlsx", ".ods", ".txt", ".rtf")

# Palavra inteira (separada por / . - _ ? = &) que indica tela de entrada.
_PALAVRAS_DE_LOGIN = {
    "login", "logon", "signin", "auth", "oauth", "oauth2", "openid", "sso",
    "keycloak", "cas", "autenticacao", "autenticar", "senha", "password",
    "entrar", "restrito", "restrita", "logout",
}
# Trechos que valem mesmo colados a outra palavra (login.seam, userLogin).
_TRECHOS_DE_LOGIN = ("login", "logon", "signin", "externo_controlador",
                     "openid-connect", "protocol/openid")

_TERMOS_DE_SIGILO = ("segredo", "sigilo", "sigiloso", "sigilosa")

# Numero de processo: o padrao do Conselho Nacional de Justica, com ou sem
# pontuacao, e o formato antigo dos tribunais estaduais (2000.001.000001-0).
_NUMERO_CNJ = re.compile(r"\d{7}-?\d{2}\.?\d{4}\.?\d\.?\d{2}\.?\d{4}")
_NUMERO_ANTIGO = re.compile(r"\d{4}\.\d{3}\.\d{6}-?\d")
_SEQUENCIA_LONGA = re.compile(r"\d{15,}")

_CAMPO_DE_SENHA = re.compile(r"<input\b[^>]*\btype\s*=\s*[\"']?password", re.I)
_SINAIS_DE_VERIFICACAO = (
    "challenges.cloudflare.com", "cf-turnstile", "cf-chl", "cf_chl",
    "g-recaptcha", "recaptcha/api", "h-captcha", "hcaptcha.com",
    "confirme que e humano", "verify you are human", "just a moment",
    "checking your browser", "attention required",
)


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def _host_oficial(host: str) -> bool:
    host = host.lower().rstrip(".")
    if host.endswith(".jus.br") or host.endswith(".gov.br"):
        return True
    if host == "oab.org.br" or host.endswith(".oab.org.br"):
        return True
    # Seccionais: oabrj.org.br, www.oabsp.org.br.
    return re.search(r"(^|\.)oab[a-z]{2}\.org\.br$", host) is not None


def tem_numero_de_processo(texto: str) -> bool:
    return bool(_NUMERO_CNJ.search(texto) or _NUMERO_ANTIGO.search(texto)
                or _SEQUENCIA_LONGA.search(texto))


def endereco_recusado(url: str) -> str:
    """Motivo para nao pedir este endereco ao Firecrawl, ou vazio."""
    try:
        partes = urlsplit(url.strip())
        porta = partes.port
    except ValueError:
        return "endereco invalido"
    if partes.scheme != "https":
        return "so https"
    if partes.username or partes.password:
        return "endereco com usuario ou senha embutidos"
    if not partes.hostname:
        return "endereco sem servidor"
    if porta not in (None, 443):
        return "porta fora do padrao"
    if not _host_oficial(partes.hostname):
        return "servidor fora da lista (Justica, governo, Ordem dos Advogados)"

    caminho = _sem_acento(partes.path).lower()
    consulta = _sem_acento(partes.query).lower()
    fragmento = _sem_acento(partes.fragment).lower()
    tudo = f"{caminho}?{consulta}#{fragmento}"

    if tem_numero_de_processo(tudo):
        return "endereco com numero de processo"
    parametros = parse_qsl(partes.query, keep_blank_values=True)
    for chave, _ in parametros:
        if "processo" in _sem_acento(chave).lower():
            return "endereco com numero de processo"
    # Tela de processo que identifica o caso por codigo interno
    # (detalhe-processo?id=123): o codigo identifica o processo tanto quanto o
    # numero.
    if "process" in caminho and any(re.search(r"\d", v) for _, v in parametros):
        return "endereco com numero de processo"
    if any(t in tudo for t in _TERMOS_DE_SIGILO):
        return "endereco que fala em segredo ou sigilo"

    # O nome de um ARQUIVO (manual-de-autenticacao.pdf) nao e uma tela: as
    # palavras de login so contam nas pastas, na consulta e no fragmento.
    pastas = caminho
    ultimo = caminho.rsplit("/", 1)[-1]
    if ultimo.endswith(_EXTENSOES_DE_DOCUMENTO):
        pastas = caminho[: len(caminho) - len(ultimo)]
    onde_procurar = f"{pastas}?{consulta}#{fragmento}"
    palavras = set(re.split(r"[^a-z0-9]+", onde_procurar))
    if palavras & _PALAVRAS_DE_LOGIN or any(
            t in onde_procurar for t in _TRECHOS_DE_LOGIN):
        return "endereco com cara de tela de login"
    return ""


def corpo_do_pedido(url: str) -> dict:
    """O pedido ao Firecrawl. O modo de acesso e fixo; nada aqui e configuravel."""
    corpo = {
        "url": url,
        "formats": ["markdown", "rawHtml"],
        "proxy": PROXY_PERMITIDO,
        "location": {"country": "BR", "languages": ["pt-BR"]},
        "timeout": 60000,
        "onlyMainContent": False,
        # Pede que a pagina nao fique guardada no cache deles. O efeito exato
        # nao foi medido [Nao verificado].
        "storeInCache": False,
    }
    assert corpo["proxy"] not in PROXIES_PROIBIDOS
    return corpo


def avaliar_resposta(resposta: dict, url_pedida: str) -> dict:
    """Decide se o que voltou pode ser gravado.

    Os nomes data.metadata.url e data.metadata.statusCode vieram de um resumo
    da documentacao, e nao do texto literal [Nao verificado]: na falta deles,
    as outras conferencias continuam valendo.
    """
    if not isinstance(resposta, dict) or not resposta.get("success"):
        erro = resposta.get("error") if isinstance(resposta, dict) else None
        codigo = resposta.get("code") if isinstance(resposta, dict) else None
        motivo = " ".join(str(x) for x in (codigo, erro) if x) or "sem detalhe"
        return {"situacao": "erro", "motivo": f"o Firecrawl recusou: {motivo}"}
    dados = resposta.get("data") or {}
    markdown = dados.get("markdown") or ""
    bruto = dados.get("rawHtml") or ""
    meta = dados.get("metadata") or {}

    final = meta.get("url") or meta.get("sourceURL") or ""
    if final and final != url_pedida:
        motivo = endereco_recusado(final)
        if motivo:
            return {"situacao": "descartado",
                    "motivo": f"a pagina foi parar em outro endereco: {motivo}"}
    status = meta.get("statusCode")
    if isinstance(status, int) and status != 200:
        return {"situacao": "erro", "motivo": f"o tribunal respondeu {status}"}
    if _CAMPO_DE_SENHA.search(bruto):
        return {"situacao": "descartado", "motivo": "a pagina tem campo de senha"}
    baixo = _sem_acento(bruto + "\n" + markdown[:3000]).lower()
    if any(s in baixo for s in _SINAIS_DE_VERIFICACAO):
        return {"situacao": "descartado",
                "motivo": "a pagina tem verificacao humana"}
    texto = _sem_acento(markdown).lower()
    numeros = [n for n in _NUMERO_CNJ.findall(markdown)
               if set(re.sub(r"\D", "", n)) != {"0"}]
    if numeros and any(t in texto for t in ("segredo de justica", *_TERMOS_DE_SIGILO)):
        return {"situacao": "descartado",
                "motivo": "a pagina mostra processo e fala em segredo ou sigilo"}
    if not markdown.strip():
        return {"situacao": "erro", "motivo": "a pagina voltou vazia"}
    return {"situacao": "ok", "markdown": markdown}


def pedir(url: str, chave: str, *, cliente=None) -> dict:
    import httpx

    dono = cliente is None
    cliente = cliente or httpx.Client(timeout=90)
    try:
        r = cliente.post(ENDPOINT, json=corpo_do_pedido(url), headers={
            "Authorization": f"Bearer {chave}",
            "Content-Type": "application/json"})
        try:
            return r.json()
        except ValueError:
            return {"success": False, "error": f"resposta {r.status_code} sem JSON"}
    except httpx.HTTPError as erro:
        return {"success": False, "error": type(erro).__name__}
    finally:
        if dono:
            cliente.close()


def ler_argumentos(args: list) -> dict:
    opcoes = {"urls": [], "lista": None, "numeros": [], "saida": None,
              "simular": False, "confirmo": False}
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--lista":
            opcoes["lista"] = Path(args[i + 1])
            i += 2
        elif a == "--numeros":
            opcoes["numeros"] = baixar_manuais.ler_numeros(args[i + 1])
            i += 2
        elif a == "--saida":
            opcoes["saida"] = Path(args[i + 1])
            i += 2
        elif a == "--simular":
            opcoes["simular"] = True
            i += 1
        elif a == "--confirmo-lote":
            opcoes["confirmo"] = True
            i += 1
        else:
            opcoes["urls"].append(a)
            i += 1
    return opcoes


def itens_de(opcoes: dict) -> list:
    itens = [{"n": n, "tribunal": None, "titulo": None, "url": u}
             for n, u in enumerate(opcoes["urls"], 1)]
    if opcoes["lista"] is not None:
        da_lista = baixar_manuais.ler_lista(
            opcoes["lista"].read_text(encoding="utf-8-sig"))
        if opcoes["numeros"]:
            da_lista = [i for i in da_lista if i["n"] in opcoes["numeros"]]
        itens.extend(da_lista)
    return itens


def main(argv=None, *, cliente=None, dormir=time.sleep) -> int:
    opcoes = ler_argumentos(list(argv if argv is not None else sys.argv[1:]))
    if opcoes["lista"] is not None and not opcoes["lista"].is_file():
        print(f"  Nao achei o arquivo {opcoes['lista']}.")
        return 2
    itens = itens_de(opcoes)
    if not itens:
        print("  Informe enderecos ou --lista arquivo [--numeros 1,3,10-16].")
        return 2

    aceitos = []
    for item in itens:
        motivo = endereco_recusado(item["url"])
        if motivo:
            print(f"  {item['n']:03d} RECUSADO antes do pedido: {motivo}")
        else:
            aceitos.append(item)
    print(f"\n  {len(aceitos)} de {len(itens)} endereco(s) dentro das regras.")
    if opcoes["simular"]:
        for item in aceitos:
            print(f"  {item['n']:03d} seria pedido: {item['url']}")
        print("  Simulacao: nenhum pedido feito, nenhum credito gasto.")
        return 0
    if not aceitos:
        return 1
    if len(aceitos) > LIMITE_SEM_CONFIRMACAO and not opcoes["confirmo"]:
        print(f"  Sao {len(aceitos)} paginas, e cada uma gasta credito do Firecrawl.")
        print("  Para seguir, repita o comando com --confirmo-lote.")
        return 2
    chave = os.environ.get("FIRECRAWL_API_KEY", "").strip()
    if not chave:
        print("  Falta a chave do Firecrawl na variavel FIRECRAWL_API_KEY.")
        print("  Ela nunca deve ser colada na conversa com o Claude.")
        return 2

    saida = opcoes["saida"] or (Path(__file__).resolve().parents[1]
                                / "docs" / "pesquisa" / "firecrawl")
    saida.mkdir(parents=True, exist_ok=True)
    registro = []
    for k, item in enumerate(aceitos):
        if k:
            dormir(PAUSA_ENTRE_PEDIDOS)
        avaliacao = avaliar_resposta(pedir(item["url"], chave, cliente=cliente),
                                     item["url"])
        linha = {k2: item.get(k2) for k2 in ("n", "tribunal", "titulo", "url")}
        linha["situacao"] = avaliacao["situacao"]
        linha["motivo"] = avaliacao.get("motivo", "")
        if avaliacao["situacao"] == "ok":
            nome = f"{item['n']:03d}.md"
            (saida / nome).write_text(
                f"<!-- {item['url']} -->\n\n{avaliacao['markdown']}",
                encoding="utf-8")
            linha["arquivo"] = nome
            print(f"  {item['n']:03d} ok  {nome}")
        else:
            print(f"  {item['n']:03d} {avaliacao['situacao']}: {avaliacao['motivo']}")
        registro.append(linha)
    (saida / "registro.json").write_text(
        json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(1 for r in registro if r["situacao"] == "ok")
    print(f"\n  Gravadas: {ok} de {len(registro)}, em {saida}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
