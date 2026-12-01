"""Conferencia dos arquivos ANTES do protocolo, no computador, sem portal.

Nasceu em 01/12/2026, item 4 da ordem combinada com o advogado: a extensao
prepara o protocolo e o advogado confere e assina. Antes de qualquer tela, da
para conferir os arquivos: o portal recusa arquivo grande demais, formato
errado ou nome com caractere proibido, e descobrir isso no meio do protocolo
custa tempo e, as vezes, prazo.

NADA AQUI ABRE PORTAL NEM GASTA TENTATIVA. Le o arquivo do disco: tamanho, os
primeiros bytes (para saber o formato de verdade, e nao pelo nome) e, no PDF,
quantidade de paginas, protecao por senha e a DECLARACAO de PDF/A. Nao devolve
conteudo do documento.

DE ONDE VEM CADA REGRA: dos manuais e videos oficiais lidos e conferidos em
01/12/2026 (secoes 4-C a 4-G de `habilidades/PESQUISA-ACESSO-TRIBUNAIS.md`).
Cada regra carrega a fonte e se e oficial. Regra que nao foi medida pela
extensao na tela do tribunal e dita assim ao advogado: a conferencia avisa,
quem decide e ele. Tribunal sem regra conhecida recebe so a conferencia geral,
e a resposta diz que faltam as regras daquele tribunal.

PDF/A: o que se confere e se o arquivo SE DECLARA PDF/A nos metadados. Isso
nao prova conformidade; prova so a declaracao, e a resposta diz exatamente
isso.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

MB = 1024 * 1024
KB = 1024

# Caracteres de nome que algum tribunal proibe, por categoria.
CATEGORIAS_DE_NOME = {
    "hifen": "hífen",
    "sublinhado": "sublinhado",
    "espaco": "espaço",
    "acento": "acento",
    "cedilha": "cedilha",
}


@dataclass(frozen=True)
class Regra:
    """O que um tribunal e sistema aceitam, com a fonte de cada limite."""

    tribunal: str
    sistema: str
    fonte: str
    oficial: bool
    formatos: tuple = ()
    mb_por_arquivo: Optional[float] = None  # documento: PDF e imagem
    mb_midia: Optional[float] = None        # audio e video; sem valor, nao confere
    mb_total: Optional[float] = None
    kb_por_pagina: Optional[float] = None
    max_arquivos: Optional[int] = None
    nome_proibe: tuple = ()
    pdfa_obrigatorio: bool = False
    observacoes: tuple = ()


REGRAS: dict = {
    ("TRF2", "eproc"): Regra(
        "TRF2", "eproc",
        fonte="vídeo oficial da Justiça Federal da 2ª Região, texto de tela "
              "(lote 1 da pesquisa de vídeos)",
        oficial=True,
        formatos=("pdf", "jpg"),
        mb_por_arquivo=10,
        nome_proibe=("hifen", "sublinhado", "espaco"),
        observacoes=(
            "Áudio e vídeo não são juntados pelo advogado no processo comum: "
            "só pelo tribunal. Na sustentação oral, o pedido aceita MP3 até "
            "10 MB e MP4 até 200 MB (manual de pedido de preferência e "
            "sustentação oral, 2025).",
        ),
    ),
    ("TJRJ", "eproc"): Regra(
        "TJRJ", "eproc",
        fonte="aula da Mentoria da seccional do Rio de Janeiro da Ordem "
              "(lote 1 da pesquisa de vídeos); não medido na tela",
        oficial=False,
        formatos=("pdf", "mp3", "mp4"),
        mb_por_arquivo=11,
        mb_midia=70,
    ),
    ("TJMG", "eproc"): Regra(
        "TJMG", "eproc",
        fonte="manual do advogado do Tribunal de Justiça de Minas Gerais, "
              "novembro de 2026",
        oficial=True,
        mb_por_arquivo=100,
        mb_midia=100,
    ),
    ("TJAC", "esaj"): Regra(
        "TJAC", "esaj",
        fonte="página de peticionamento eletrônico do Tribunal de Justiça do "
              "Acre",
        oficial=True,
        formatos=("pdf",),
        mb_por_arquivo=3,
        mb_total=20,
        kb_por_pagina=250,
        nome_proibe=("acento", "hifen", "cedilha"),
    ),
    ("TRF1", "pje"): Regra(
        "TRF1", "pje",
        fonte="manual de protocolo do Processo Judicial Eletrônico da 1ª "
              "Região (Portaria Presi nº. 467)",
        oficial=True,
        max_arquivos=41,
        observacoes=(
            "Até 40 anexos além da petição. Os tipos e tamanhos estão numa "
            "tabela da Portaria Presi nº. 467 que não foi lida.",
        ),
    ),
    ("TRT", "pje"): Regra(
        "TRT", "pje",
        fonte="vídeo oficial do Tribunal Superior do Trabalho, versão 2.6, "
              "2021; pode ter mudado",
        oficial=False,
        formatos=("pdf", "mp3", "mp4"),
        mb_por_arquivo=3,
        observacoes=(
            "Áudio e vídeo: na 2ª Região do Trabalho, até 200 MB, MP3 ou MP4, "
            "um arquivo por vez (vídeo oficial, 2023).",
        ),
    ),
    ("*", "jusbr"): Regra(
        "*", "jusbr",
        fonte="vídeo oficial do Conselho Nacional de Justiça sobre o Jus.br",
        oficial=True,
        pdfa_obrigatorio=True,
        observacoes=("A exigência de PDF/A é para o arquivo principal.",),
    ),
}

# Formato pela assinatura dos primeiros bytes, e nao pelo nome do arquivo.
def formato_real(cabeca: bytes) -> Optional[str]:
    if cabeca.startswith(b"%PDF"):
        return "pdf"
    if cabeca.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if cabeca.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if cabeca.startswith(b"ID3") or cabeca[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "mp3"
    if len(cabeca) >= 12 and cabeca[4:8] == b"ftyp":
        return "mp4"
    return None


def tamanho_legivel(bytes_: int) -> str:
    """MB a partir de 1 MB; abaixo disso, KB. "0.0 MB" para um arquivo pequeno
    foi o que a primeira execucao no escritorio mostrou, em 01/12/2026."""
    if bytes_ >= MB:
        return f"{bytes_ / MB:.2f} MB"
    return f"{max(1, round(bytes_ / KB))} KB"


def regra_para(tribunal: str, sistema: str) -> Optional[Regra]:
    """A regra do par, com a Justica do Trabalho reunida sob TRT."""
    t = (tribunal or "").strip().upper()
    s = (sistema or "").strip().lower()
    if (t, s) in REGRAS:
        return REGRAS[(t, s)]
    if t.startswith("TRT") and (("TRT", s) in REGRAS):
        return REGRAS[("TRT", s)]
    if ("*", s) in REGRAS:
        return REGRAS[("*", s)]
    return None


def problemas_do_nome(nome: str, proibidos: tuple) -> list:
    base = Path(nome).stem
    achados = []
    if "hifen" in proibidos and "-" in base:
        achados.append("hifen")
    if "sublinhado" in proibidos and "_" in base:
        achados.append("sublinhado")
    if "espaco" in proibidos and " " in base:
        achados.append("espaco")
    if "cedilha" in proibidos and any(c in base for c in "çÇ"):
        achados.append("cedilha")
    if "acento" in proibidos:
        decomposto = unicodedata.normalize("NFKD", base.replace("ç", "c").replace("Ç", "C"))
        if any(unicodedata.combining(c) for c in decomposto):
            achados.append("acento")
    return achados


def _ler_pdf(caminho: Path) -> dict:
    from pypdf import PdfReader

    try:
        leitor = PdfReader(str(caminho))
    except Exception as exc:
        return {"legivel": False, "erro": type(exc).__name__}
    protegido = bool(leitor.is_encrypted)
    info = {"legivel": True, "protegido": protegido, "paginas": None,
            "declara_pdfa": None}
    if protegido:
        return info
    try:
        info["paginas"] = len(leitor.pages)
    except Exception:
        pass
    try:
        xmp = leitor.xmp_metadata
        parte = xmp.pdfaid_part if xmp is not None else None
        info["declara_pdfa"] = bool(parte)
        if parte:
            info["pdfa"] = f"{parte}{(xmp.pdfaid_conformance or '').upper()}"
    except Exception:
        info["declara_pdfa"] = False
    return info


@dataclass
class Conferencia:
    arquivo: str
    tamanho_mb: float = 0.0
    tamanho: str = ""
    formato: Optional[str] = None
    pdf: dict = field(default_factory=dict)
    bloqueios: list = field(default_factory=list)
    alertas: list = field(default_factory=list)

    @property
    def passa(self) -> bool:
        return not self.bloqueios


def conferir_arquivo(caminho: Path, regra: Optional[Regra],
                     principal: bool = False) -> Conferencia:
    c = Conferencia(arquivo=caminho.name)
    if not caminho.is_file():
        c.bloqueios.append("arquivo não encontrado")
        return c
    tamanho = caminho.stat().st_size
    c.tamanho_mb = round(tamanho / MB, 2)
    c.tamanho = tamanho_legivel(tamanho)
    if tamanho == 0:
        c.bloqueios.append("arquivo vazio")
        return c
    with caminho.open("rb") as f:
        cabeca = f.read(16)
    c.formato = formato_real(cabeca)
    extensao = caminho.suffix.lower().lstrip(".").replace("jpeg", "jpg")
    if c.formato is None:
        c.alertas.append("formato não reconhecido pelo conteúdo")
    elif extensao and extensao != c.formato:
        c.alertas.append(
            f"o nome diz .{extensao}, mas o conteúdo é {c.formato.upper()}")

    if c.formato == "pdf":
        c.pdf = _ler_pdf(caminho)
        if not c.pdf.get("legivel"):
            c.bloqueios.append("PDF ilegível ou corrompido")
        elif c.pdf.get("protegido"):
            c.alertas.append(
                "PDF protegido por senha: o portal pode não conseguir abri-lo "
                "[Inferência]; confira antes de protocolar")

    if regra is None:
        return c
    # Regra de fonte oficial bloqueia; de fonte nao oficial ou possivelmente
    # velha, so avisa, com a fonte. "NAO PASSA" apoiado numa aula particular
    # mandaria o advogado refazer arquivo que o tribunal talvez aceite.
    violacoes = []
    if regra.formatos and c.formato and c.formato not in regra.formatos:
        violacoes.append(
            f"formato {c.formato.upper()} não está entre os aceitos "
            f"({', '.join(f.upper() for f in regra.formatos)})")
    midia = c.formato in ("mp3", "mp4")
    limite = regra.mb_midia if midia else regra.mb_por_arquivo
    if limite is not None and tamanho > limite * MB:
        violacoes.append(
            f"{c.tamanho_mb} MB, acima do limite de {limite:g} MB por arquivo"
            + (" de áudio ou vídeo" if midia else ""))
    paginas = c.pdf.get("paginas")
    if regra.kb_por_pagina is not None and paginas:
        media = tamanho / paginas / KB
        if media > regra.kb_por_pagina:
            violacoes.append(
                f"{media:.0f} KB por página em média, acima de "
                f"{regra.kb_por_pagina:g} KB")
    nome = problemas_do_nome(caminho.name, regra.nome_proibe)
    if nome:
        violacoes.append(
            "nome com " + ", ".join(CATEGORIAS_DE_NOME[n] for n in nome))
    if regra.pdfa_obrigatorio and principal and c.formato == "pdf":
        if c.pdf.get("declara_pdfa") is False:
            violacoes.append("o arquivo principal não se declara PDF/A")
        elif c.pdf.get("declara_pdfa"):
            c.alertas.append(
                f"declara PDF/A-{c.pdf.get('pdfa')}: a declaração não prova "
                "conformidade")
    if regra.oficial:
        c.bloqueios.extend(violacoes)
    else:
        c.alertas.extend(f"{v} (pela fonte não oficial: {regra.fonte})"
                         for v in violacoes)
    return c


def conferir(tribunal: str, sistema: str, arquivos: list) -> dict:
    """Confere a lista. O primeiro arquivo e tratado como o principal."""
    regra = regra_para(tribunal, sistema)
    caminhos = [Path(a) for a in arquivos]
    itens = [conferir_arquivo(p, regra, principal=(i == 0))
             for i, p in enumerate(caminhos)]
    gerais = []
    if regra is not None and regra.oficial:
        total = sum(p.stat().st_size for p in caminhos if p.is_file())
        if regra.mb_total is not None and total > regra.mb_total * MB:
            gerais.append(
                f"{total / MB:.2f} MB no total, acima de {regra.mb_total:g} MB")
        if regra.max_arquivos is not None and len(caminhos) > regra.max_arquivos:
            gerais.append(
                f"{len(caminhos)} arquivos, acima de {regra.max_arquivos}")
    return {
        "tribunal": (tribunal or "").upper(),
        "sistema": (sistema or "").lower(),
        "regra": None if regra is None else {
            "fonte": regra.fonte,
            "oficial": regra.oficial,
            "observacoes": list(regra.observacoes),
        },
        "aviso": (
            "Sem regra medida para este tribunal e sistema: só a conferência "
            "geral (arquivo existe, não está vazio, formato real, PDF legível "
            "e sem senha)." if regra is None else (
                "Regras de fonte oficial, mas não medidas pela extensão na tela "
                "do tribunal." if regra.oficial else
                "Regras de fonte NÃO oficial ou possivelmente desatualizada: "
                "confira no tribunal antes de confiar.")),
        "bloqueios_gerais": gerais,
        "arquivos": [
            {"arquivo": i.arquivo, "tamanho_mb": i.tamanho_mb,
             "tamanho": i.tamanho,
             "formato": i.formato, "paginas": i.pdf.get("paginas"),
             "passa": i.passa, "bloqueios": i.bloqueios, "alertas": i.alertas}
            for i in itens],
        "passa": not gerais and all(i.passa for i in itens),
    }


def conferir_do_terminal(tribunal: str, sistema: str, arquivos: list) -> int:
    r = conferir(tribunal, sistema, arquivos)
    print("=" * 72)
    print("CONFERENCIA DOS ARQUIVOS ANTES DO PROTOCOLO".center(72))
    print("=" * 72)
    print(f"{r['tribunal']} / {r['sistema']}. Nenhum portal aberto, nenhuma "
          "tentativa gasta.")
    if r["regra"]:
        print(f"Fonte das regras: {r['regra']['fonte']}.")
        for obs in r["regra"]["observacoes"]:
            print(f"  Observação: {obs}")
    print(f"  {r['aviso']}\n")
    for a in r["arquivos"]:
        estado = "PASSA" if a["passa"] else "NAO PASSA"
        print(f"  [{estado}] {a['arquivo']}  {a['tamanho']}  "
              f"{(a['formato'] or '?').upper()}"
              + (f"  {a['paginas']} página(s)" if a["paginas"] else ""))
        for b in a["bloqueios"]:
            print(f"      bloqueia: {b}")
        for al in a["alertas"]:
            print(f"      atenção: {al}")
    for g in r["bloqueios_gerais"]:
        print(f"  [NAO PASSA] conjunto: {g}")
    print("\n  Resultado: " + ("tudo dentro das regras conhecidas." if r["passa"]
                               else "há arquivo fora das regras."))
    return 0 if r["passa"] else 1
