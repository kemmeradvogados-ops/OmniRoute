"""Baixa, da maquina do escritorio, os manuais da fase 6 da pesquisa.

Nasceu em 01/12/2026. A sessao que destrinchou os manuais roda fora do Brasil
e nao conseguiu 48 dos 145 enderecos: o site do Tribunal de Justica do Rio
manda o certificado sem a cadeia completa, e outros tribunais recusam o pais.
Na maquina do escritorio os dois problemas somem, e o caminho que funciona no
Rio e o mesmo que a extensao ja usa nos avisos: pedir o arquivo de dentro de
uma pagina aberta do proprio tribunal, pelo navegador.

O QUE ELE NAO FAZ: nao faz login, nao usa o perfil do navegador da extensao
(abre um navegador descartavel), nao segue link nenhum fora da lista e nao
abre endereco que nao seja https. Entre dois pedidos ao mesmo tribunal espera
alguns segundos: varredura em rajada ja fez tribunal bloquear quem a rodou.

Uso, na pasta packages\\mcp-justica:

    .venv\\Scripts\\python.exe scripts\\baixar_manuais.py docs\\pesquisa\\manuais-tribunais.md --numeros 1,3,10-16

Os arquivos vao para docs\\pesquisa\\manuais\\, que o git ignora, e no fim
tudo e juntado em docs\\pesquisa\\manuais.zip.
"""

from __future__ import annotations

import base64
import json
import os
import re
import sys
import time
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

PAUSA_POR_ORIGEM = 3.0

_PEDIR = """async (u) => {
  try {
    const r = await fetch(u, {credentials: 'same-origin'});
    const b = new Uint8Array(await r.arrayBuffer()); let s = '';
    for (let i = 0; i < b.length; i += 0x8000)
      s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000));
    return {status: r.status, b64: btoa(s)};
  } catch (e) { return {status: 0, erro: String(e)}; }
}"""


def ler_lista(texto: str) -> list:
    """Os enderecos do arquivo de manuais, numerados na ordem em que aparecem.

    A numeracao e a mesma da sessao que destrinchou os manuais: e ela que
    permite dizer "baixe o 83" sem repetir o endereco.
    """
    itens = []
    tribunal = sistema = titulo = None
    for linha in texto.splitlines():
        if linha.startswith("### "):
            tribunal = linha[4:].strip()
        elif linha.startswith("#### Sistema: "):
            sistema = linha[14:].strip()
        else:
            m = re.match(r"^- \*\*(.+)\*\*", linha)
            if m:
                titulo = m.group(1)
            elif "Endereço:" in linha:
                u = re.search(r"<(https?://[^>]+)>", linha) or re.search(
                    r"(https?://\S+)", linha)
                if u:
                    itens.append({"n": len(itens) + 1, "tribunal": tribunal,
                                  "sistema": sistema, "titulo": titulo,
                                  "url": u.group(1)})
    return itens


def ler_numeros(texto: str) -> list:
    """'1,3,10-12' vira [1, 3, 10, 11, 12]."""
    numeros = []
    for parte in (texto or "").split(","):
        parte = parte.strip()
        if not parte:
            continue
        if "-" in parte:
            a, b = (int(x) for x in parte.split("-", 1))
            numeros.extend(range(a, b + 1))
        else:
            numeros.append(int(parte))
    return sorted(set(numeros))


def endereco_recusado(url: str) -> str:
    """Motivo para nao abrir, ou vazio."""
    partes = urlsplit(url)
    if partes.scheme != "https":
        return "so https"
    if not partes.hostname:
        return "endereco sem servidor"
    return ""


def origem(url: str) -> str:
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


def baixar(itens: list, destino: Path, *, oculto: bool = True) -> list:
    from playwright.sync_api import sync_playwright

    destino.mkdir(parents=True, exist_ok=True)
    resultado = []
    ultimo: dict = {}
    abertas: set = set()
    with sync_playwright() as p:
        navegador = p.chromium.launch(
            headless=oculto,
            executable_path=os.environ.get("JUSTICA_CHROMIUM") or None)
        pagina = navegador.new_page()
        try:
            for item in itens:
                motivo = endereco_recusado(item["url"])
                if motivo:
                    resultado.append(dict(item, situacao=f"recusado: {motivo}"))
                    print(f"  {item['n']:03d} recusado: {motivo}")
                    continue
                o = origem(item["url"])
                espera = PAUSA_POR_ORIGEM - (time.time() - ultimo.get(o, 0))
                if espera > 0:
                    time.sleep(espera)
                try:
                    if o not in abertas:
                        # A pagina inicial do tribunal, para o pedido sair de
                        # dentro dela: e assim que o Rio entrega o arquivo.
                        pagina.goto(o + "/", timeout=60000,
                                    wait_until="domcontentloaded")
                        abertas.add(o)
                        time.sleep(1)
                    r = pagina.evaluate(_PEDIR, item["url"])
                except Exception as erro:
                    r = {"status": 0, "erro": type(erro).__name__}
                if r.get("status") != 200:
                    # Segunda via: quando a pagina inicial redireciona para
                    # outro endereco (cnj.jus.br para www.cnj.jus.br), o pedido
                    # de dentro dela vira pedido a outra origem e o navegador o
                    # barra. O pedido direto do navegador nao tem essa trava.
                    try:
                        resp = pagina.context.request.get(item["url"], timeout=90000)
                        if resp.ok:
                            r = {"status": 200, "b64": base64.b64encode(
                                resp.body()).decode("ascii")}
                    except Exception as erro:
                        r = dict(r, erro=f"{r.get('erro', '')} / {type(erro).__name__}")
                ultimo[o] = time.time()
                dados = base64.b64decode(r.get("b64") or "")
                tipo = "pdf" if dados[:4] == b"%PDF" else "html"
                if r.get("status") == 200 and dados:
                    nome = f"{item['n']:03d}.{tipo}"
                    (destino / nome).write_bytes(dados)
                    situacao = f"ok {tipo} {len(dados)} bytes"
                else:
                    situacao = f"falhou: {r.get('status')} {r.get('erro', '')}".strip()
                resultado.append(dict(item, situacao=situacao))
                print(f"  {item['n']:03d} {situacao}  {o}")
        finally:
            navegador.close()
    (destino / "manifesto.json").write_text(
        json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    return resultado


def empacotar(pasta: Path, zip_destino: Path) -> int:
    n = 0
    with zipfile.ZipFile(zip_destino, "w", zipfile.ZIP_DEFLATED) as z:
        for arq in sorted(pasta.iterdir()):
            if arq.is_file():
                z.write(arq, arq.name)
                n += 1
    return n


def main(argv=None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if not args:
        print("  Informe o arquivo de manuais e, se quiser, --numeros 1,3,10-16.")
        return 2
    lista = Path(args[0])
    if not lista.is_file():
        print(f"  Nao achei o arquivo {lista}.")
        print("  Salve o arquivo de manuais em docs\\pesquisa\\manuais-tribunais.md.")
        return 2
    numeros = []
    if "--numeros" in args:
        numeros = ler_numeros(args[args.index("--numeros") + 1])
    itens = ler_lista(lista.read_text(encoding="utf-8-sig"))
    if numeros:
        itens = [i for i in itens if i["n"] in numeros]
    if not itens:
        print("  Nenhum endereco para baixar.")
        return 2
    print(f"  Baixando {len(itens)} endereco(s), um de cada vez. Nenhum login.")
    pasta = lista.parent / "manuais"
    resultado = baixar(itens, pasta, oculto="--visivel" not in args)
    zip_destino = lista.parent / "manuais.zip"
    total = empacotar(pasta, zip_destino)
    ok = sum(1 for r in resultado if r["situacao"].startswith("ok"))
    print(f"\n  Baixados: {ok} de {len(resultado)}. Pacote: {zip_destino} "
          f"({total} arquivos).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
