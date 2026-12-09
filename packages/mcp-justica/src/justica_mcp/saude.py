"""Saude da credencial: uma conferencia so, antes de precisar dela.

Nasceu em 01/12/2026, das sugestoes aceitas pelo advogado. Cada problema abaixo
ja custou, ou custaria, uma tentativa da credencial unica do escritorio quando
descoberto na hora do login:

  - par incompleto no cofre (login ou senha faltando);
  - semente igual a de outro tribunal (gravada por cima, ou cadastro
    compartilhado: o programa relata, quem sabe qual e o advogado);
  - relogio do computador fora de hora contra o servidor do tribunal, que faz o
    codigo do autenticador ser recusado.

NAO AUTENTICA EM NADA. O relogio e medido abrindo a TELA DE ENTRADA de cada
portal configurado, que e publica, num navegador descartavel: nao usa o perfil
da extensao, nao preenche e nao clica. O cofre so e lido quanto a PRESENCA; o
valor de nenhuma credencial sai daqui.
"""

from __future__ import annotations

import os
from typing import Any, Callable, Optional

from .core import relogio


def avaliar_cofre(cofre: Any, pares: list) -> list:
    """Uma linha por par esperado: completo, semente, e com quem a semente se repete."""
    linhas = []
    for identidade in pares:
        s = cofre.situacao(identidade)
        repetida = []
        if s["semente_guardada"]:
            try:
                repetida = cofre.onde_mais_esta_esta_semente(identidade, pares)
            except Exception:
                repetida = []
        linhas.append({
            "par": identidade.rotulo,
            "pronta": bool(s["pronta_para_uso"]),
            "login": bool(s["login_guardado"]),
            "senha": bool(s["senha_guardada"]),
            "semente": bool(s["semente_guardada"]),
            "semente_igual_a": list(repetida),
        })
    return linhas


def _abrir_descartavel(oculto: bool):
    """Navegador sem o perfil da extensao: a saude nao toca na sessao guardada."""
    from playwright.sync_api import sync_playwright

    p = sync_playwright().start()
    navegador = p.chromium.launch(
        headless=oculto, executable_path=os.environ.get("JUSTICA_CHROMIUM") or None)
    pagina = navegador.new_page()

    def fechar():
        try:
            navegador.close()
        finally:
            p.stop()

    return fechar, pagina


def medir_relogios(configs: list, *, oculto: bool = True, segundos: int = 30,
                   abrir: Optional[Callable] = None) -> list:
    """O relogio contra o servidor de cada portal, pela tela de entrada publica."""
    if not configs:
        return []
    fechar, pagina = (abrir or _abrir_descartavel)(oculto)
    medidas = []
    try:
        for c in configs:
            rotulo = f"{c.tribunal} / {c.sistema}"
            try:
                pagina.goto(c.url, timeout=segundos * 1000,
                            wait_until="domcontentloaded")
                conferencia = relogio.perguntar_ao_servidor(pagina)
            except Exception as exc:
                medidas.append({"portal": rotulo, "situacao": "sem_medida",
                                "desvio": None, "motivo": type(exc).__name__})
                continue
            medidas.append({"portal": rotulo, "situacao": conferencia.situacao,
                            "desvio": conferencia.desvio,
                            "descricao": relogio.descrever(conferencia)})
    finally:
        fechar()
    return medidas


SITUACAO_DO_RELOGIO = {
    "certo": "relógio certo",
    "aviso": "ATENÇÃO",
    "recusa": "FORA DE HORA",
    "sem_medida": "não deu para medir",
}


def saude_do_terminal(*, cofre: Any = None, pares: Optional[list] = None,
                      configs: Optional[list] = None, com_relogio: bool = True,
                      oculto: bool = True, abrir: Optional[Callable] = None,
                      certificado: Any = None) -> int:
    from .core.acesso import portais_configurados
    from .core.cofre import Cofre
    from .credenciais import _pares_esperados

    cofre = cofre or Cofre()
    pares = _pares_esperados() if pares is None else pares
    configs = portais_configurados() if configs is None else configs

    print("=" * 72)
    print("SAUDE DA CREDENCIAL".center(72))
    print("=" * 72)
    print("Nenhuma autenticacao. O cofre e lido so quanto a presenca, nunca o valor.\n")

    problemas = 0
    print("  COFRE")
    for linha in avaliar_cofre(cofre, pares):
        marca = "[ok]   " if linha["pronta"] else "[FALTA]"
        if not linha["pronta"]:
            problemas += 1
        semente = "semente: sim" if linha["semente"] else "semente: nao"
        print(f"    {marca} {linha['par']:16s} {semente}")
        if linha["semente_igual_a"]:
            problemas += 1
            print(f"            semente IGUAL a de {', '.join(linha['semente_igual_a'])}:")
            print("            normal se os portais dividem um cadastro; defeito se")
            print("            os cadastros sao distintos. Veja no aplicativo se ha uma")
            print("            entrada ou duas.")

    print("\n  CERTIFICADO DIGITAL")
    try:
        from .core.certificado import GuardaDoCertificado

        cert = (certificado or GuardaDoCertificado()).situacao()
    except Exception as exc:
        cert = {"guardado": False, "motivo": f"cofre indisponivel ({type(exc).__name__})"}
    if not cert.get("guardado"):
        print("    nenhum guardado (a entrada segue por senha e segundo fator)")
    elif not cert.get("pronto"):
        problemas += 1
        print(f"    [PROBLEMA] {cert.get('motivo') or cert.get('aviso')}")
    else:
        if cert.get("aviso"):
            problemas += 1
        marca = "[ATENCAO]" if cert.get("aviso") else "[ok]     "
        print(f"    {marca} {cert['titular']}, valido ate {cert['valido_ate']}"
              + (f" ({cert['aviso']})" if cert.get("aviso") else ""))

    if com_relogio:
        print("\n  RELOGIO, contra o servidor de cada portal (tela de entrada, sem login)")
        if not configs:
            print("    Nenhum portal configurado no .env.")
        fora_de_hora = False
        for m in medir_relogios(configs, oculto=oculto, abrir=abrir):
            rotulo = SITUACAO_DO_RELOGIO.get(m["situacao"], m["situacao"])
            if m["situacao"] in ("aviso", "recusa"):
                problemas += 1
                fora_de_hora = True
            detalhe = m.get("descricao") or m.get("motivo") or ""
            print(f"    {m['portal']:16s} {rotulo}: {detalhe}")
        # So quando ha o que acertar. Na primeira medicao em campo, com os
        # relogios certos, a instrucao aparecia mesmo assim e confundia.
        if fora_de_hora:
            print()
            for linha in relogio.ACERTAR_O_RELOGIO:
                print(linha)
        print("\n  A liberacao de dispositivo do eproc ('Nao usar o 2FA neste")
        print("  dispositivo') nao e conferida aqui: ela so aparece no login.")

    print("\n  Resultado: " + ("nada a corrigir." if not problemas
                               else f"{problemas} ponto(s) a ver."))
    return 0 if not problemas else 1
