"""Confere os arquivos da pesquisa de videos e os liga a medicao.

POR QUE ISTO EXISTE, escrito em 01/12/2026, enquanto a pesquisa rodava em
outra conversa a pedido do advogado:

A pesquisa entrega, por tribunal e por funcao, o que os videos tutoriais
mostram. E material de terceiros, produzido por outra sessao de inteligencia
artificial, e por isso NADA dele entra em habilidade sem passar pela tela do
portal. Este script faz a ponte, e so ela:

  1. confere se cada video veio com os campos pedidos, para que falta de campo
     nao passe por informacao;
  2. conta o que pesa na confianca: canal oficial ou nao, video anterior a
     2025 (quando a verificacao em duas etapas virou obrigatoria), transcricao
     disponivel ou nao;
  3. tira de cada video os enderecos de pagina que aparecem na tela e os
     transforma em argumentos prontos de `mapear-tribunais --endereco`, que e
     a medicao gratuita que roda da maquina do escritorio.

A REGRA QUE IMPORTA: quem diz de que tribunal e um endereco e o PROPRIO
ENDERECO, e nao o titulo da secao onde ele foi anotado. A busca de videos por
tribunal vazou entre estados em 01/12/2026: o mesmo video do eproc de Sao Paulo
apareceu para Tocantins e outros tres. Endereco cujo dominio nao bate com o
tribunal da secao e apontado como VAZAMENTO, e nao vira argumento de medicao
para o tribunal errado.

Uso:  python scripts/conferir_pesquisa_videos.py videos-tribunais-parte-1.md
"""

from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from justica_mcp import mapa_nacional  # noqa: E402

CAMPOS_EXIGIDOS = (
    "endereco",
    "canal",
    "data de publicacao",
    "sistema e grau",
    "verificacao em duas etapas",
    "passos",
    "botoes",
    "enderecos de pagina",
)

UF = {
    "acre": "ac", "alagoas": "al", "amapa": "ap", "amazonas": "am",
    "bahia": "ba", "ceara": "ce", "distrito federal": "dft",
    "espirito santo": "es", "goias": "go", "maranhao": "ma",
    "mato grosso do sul": "ms", "mato grosso": "mt", "minas gerais": "mg",
    "para": "pa", "paraiba": "pb", "parana": "pr", "pernambuco": "pe",
    "piaui": "pi", "rio de janeiro": "rj", "rio grande do norte": "rn",
    "rio grande do sul": "rs", "rondonia": "ro", "roraima": "rr",
    "santa catarina": "sc", "sao paulo": "sp", "sergipe": "se",
    "tocantins": "to",
}

_URL = re.compile(r"https?://[^\s)\]>\"'`|,]+")
_TITULO = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_CAMPO = re.compile(r"^\s*[-*]\s*([^:]{2,80}):\s*(.*)$")


def sem_acento(texto: str) -> str:
    base = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in base if not unicodedata.combining(c)).lower()


def sigla_do_titulo(titulo: str):
    """A sigla que o TITULO DA SECAO declara, quando da para saber. So serve
    para comparar com a do endereco; quem manda e o endereco."""
    t = sem_acento(titulo)
    m = re.search(r"tribunal regional federal da (\d)", t)
    if m:
        return f"trf{m.group(1)}"
    m = re.search(r"tribunal regional do trabalho da (\d{1,2})", t)
    if m:
        return f"trt{m.group(1)}"
    if "tribunal superior do trabalho" in t:
        return "tst"
    m = re.search(r"tribunal de justica (?:do|da|de|dos|das)\s+(.+)", t)
    if m:
        # O estado e o que vem LOGO DEPOIS de "Tribunal de Justica do". Procurar
        # o nome em qualquer lugar do titulo confundiria "Para", o estado, com
        # "para", a preposicao. Do mais comprido para o mais curto, para que
        # "mato grosso do sul" venha antes de "mato grosso".
        resto = m.group(1)
        for nome in sorted(UF, key=len, reverse=True):
            if re.match(re.escape(nome) + r"\b", resto):
                return "tjdft" if UF[nome] == "dft" else f"tj{UF[nome]}"
    return None


def sigla_do_endereco(url: str):
    """A sigla que o ENDERECO declara, pelo dominio. A mais comprida vence,
    para `jfrj` nao ser lida como algo menor que por acaso tambem caiba."""
    from urllib.parse import urlsplit

    host = (urlsplit(url).hostname or "").lower()
    conhecidas = {s for grupo in mapa_nacional.GRUPOS.values() for s in grupo}
    candidatas = [s for s in conhecidas
                  if host == f"{s}.jus.br" or host.endswith(f".{s}.jus.br")]
    return max(candidatas, key=len) if candidatas else None


def ler_videos(texto: str) -> list:
    """Cada video e um titulo seguido de campos, um deles "Endereco".

    O formato vem de outra sessao, e por isso a leitura e tolerante quanto ao
    nivel dos titulos: o tribunal e a funcao sao os dois titulos de nivel
    menor que envolvem o video, sejam eles quais forem.
    """
    pilha: list = []
    videos: list = []
    atual = None
    for linha in texto.splitlines():
        m = _TITULO.match(linha)
        if m:
            nivel, titulo = len(m.group(1)), m.group(2)
            while pilha and pilha[-1][0] >= nivel:
                pilha.pop()
            atual = {"titulo": titulo, "pais": [t for _n, t in pilha],
                     "campos": {}, "linhas": []}
            videos.append(atual)
            pilha.append((nivel, titulo))
            continue
        if atual is None:
            continue
        atual["linhas"].append(linha)
        c = _CAMPO.match(linha)
        if c:
            atual["campos"][sem_acento(c.group(1)).strip()] = c.group(2).strip()
    return [v for v in videos
            if any(k.startswith("endereco") and "pagina" not in k
                   for k in v["campos"])]


def campos_faltando(video: dict) -> list:
    """Confere pelo MIOLO do rotulo, e nao pelo comeco: o rotulo pedido e
    "Fala de verificacao em duas etapas? Como?", e conferir pelo comeco dava
    esse campo como faltando em todo video, inclusive nos completos. Aviso que
    dispara sempre ensina a nao ler aviso."""
    chaves = list(video["campos"])
    return [c for c in CAMPOS_EXIGIDOS if not any(c in k for k in chaves)]


def enderecos_na_tela(video: dict) -> list:
    """Enderecos que NAO sao do proprio video: os que aparecem na tela."""
    achados = []
    for url in _URL.findall("\n".join(video["linhas"])):
        url = url.rstrip(".;")
        if "youtube.com" in url or "youtu.be" in url:
            continue
        if url not in achados:
            achados.append(url)
    return achados


def conferir(texto: str) -> dict:
    videos = ler_videos(texto)
    relatorio = {"videos": len(videos), "incompletos": [], "oficiais": 0,
                 "antigos": 0, "sem_transcricao": 0, "medir": [],
                 "vazamentos": [], "recusados": [], "fora_do_mapa": []}
    for v in videos:
        faltam = campos_faltando(v)
        if faltam:
            relatorio["incompletos"].append((v["titulo"], faltam))
        canal = next((val for k, val in v["campos"].items()
                      if k.startswith("canal")), "")
        if re.search(r"\bsim\b", sem_acento(canal)):
            relatorio["oficiais"] += 1
        data = next((val for k, val in v["campos"].items()
                     if k.startswith("data")), "")
        # O MENOR ano citado e o da publicacao. O formato pede para avisar
        # "anterior a 2025", e esse aviso traz 2025 escrito: com o maior, todo
        # video antigo e bem anotado passaria por recente.
        anos = [int(a) for a in re.findall(r"\b(20\d\d)\b", data)]
        if anos and min(anos) < 2025:
            relatorio["antigos"] += 1
        if "transcricao indisponivel" in sem_acento("\n".join(v["linhas"])):
            relatorio["sem_transcricao"] += 1

        declarada = next((sigla_do_titulo(p) for p in reversed(v["pais"])
                          if sigla_do_titulo(p)), None)
        for url in enderecos_na_tela(v):
            sigla = sigla_do_endereco(url)
            if sigla is None:
                relatorio["fora_do_mapa"].append(url)
                continue
            if declarada and sigla != declarada:
                relatorio["vazamentos"].append((declarada, sigla, url))
                continue
            motivo = mapa_nacional.endereco_recusado(sigla, url)
            if motivo:
                relatorio["recusados"].append((url, motivo))
            else:
                par = f"{sigla}={url}"
                if par not in relatorio["medir"]:
                    relatorio["medir"].append(par)
    return relatorio


def imprimir(nome: str, r: dict) -> None:
    print(f"\n=== {nome}")
    print(f"  Videos: {r['videos']}  oficiais: {r['oficiais']}  "
          f"anteriores a 2025: {r['antigos']}  "
          f"sem transcricao: {r['sem_transcricao']}")
    for titulo, faltam in r["incompletos"]:
        print(f"  [INCOMPLETO] {titulo[:60]}: falta {', '.join(faltam)}")
    for declarada, real, url in r["vazamentos"]:
        print(f"  [VAZAMENTO] anotado em {declarada.upper()}, mas o endereco e "
              f"de {real.upper()}: {url}")
    for url, motivo in r["recusados"]:
        print(f"  [RECUSADO] {url}: {motivo}")
    for url in r["fora_do_mapa"]:
        print(f"  [FORA DO MAPA] {url}")
    if r["medir"]:
        print("\n  Para medir da maquina do escritorio, sem gastar tentativa:")
        print("  justica-portal mapear-tribunais --oculto "
              + " ".join(f"--endereco {p}" for p in r["medir"]))


def main(argv=None) -> int:
    arquivos = list(argv if argv is not None else sys.argv[1:])
    if not arquivos:
        print("  Informe ao menos um arquivo da pesquisa.")
        return 2
    for nome in arquivos:
        imprimir(nome, conferir(Path(nome).read_text(encoding="utf-8")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
