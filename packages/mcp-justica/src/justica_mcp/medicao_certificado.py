"""Medicao em campo: entrar com o certificado digital em cada portal.

Nasceu em 09/12/2026. Antes de o certificado virar a primeira forma de entrada
da extensao, e preciso saber, portal por portal, COMO ele entra:

  - direto no navegador (o servidor pede o certificado no aperto de mao do
    TLS, e o navegador o entrega sozinho);
  - por programa local de assinatura (PJeOffice, Web Signer), que conversa
    com a pagina pelo endereco local do computador;
  - pelo gov.br;
  - ou nao entra.

Nada disso se sabe lendo codigo ou manual com certeza, entao se mede.

QUEM CLICA E A PESSOA. O programa abre o portal num navegador VISIVEL, sem o
perfil da extensao, com o certificado oferecido as origens do portal, e
OBSERVA: em que a pessoa clicou, que enderecos a pagina visitou, se ela chamou
um programa local, se algum servidor pediu certificado a uma origem que nao o
tinha. O programa nao clica em nada e nao digita nada. A pessoa clica na opcao
de certificado, entra, e fecha a janela; depois responde se entrou.

LIMITES (do advogado, em 09/12/2026): o certificado e de um socio, que
autorizou o uso para entrar e ler. Nada de abrir intimacao, assinar ou
protocolar. A instrucao impressa diz isso a pessoa, e o comando exige
`--confirmo-acesso-com-certificado`, porque o acesso fica registrado em nome
do titular.

O que a medicao grava fica na pasta de estado, em `medicoes-certificado.json`:
sem senha, sem numero de cadastro, e com os enderecos cortados no `?`.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import urlsplit

from .core.certificado import GuardaDoCertificado, origem_de

ESPERA_PADRAO = 300  # segundos para a pessoa entrar e fechar a janela

# Origens de entrada unica que os portais usam. O certificado so e entregue a
# origem listada; uma origem que pedir e nao estiver aqui aparece na medicao e
# entra na proxima rodada. [Nao verificado: lista inicial, a medicao corrige.]
ORIGENS_DE_ENTRADA_UNICA = (
    "https://sso.cloud.pje.jus.br",
    "https://sso.acesso.gov.br",
)

_CAPTURAR_CLIQUES = """(() => {
  document.addEventListener('click', (e) => {
    const el = e.target && e.target.closest
      ? e.target.closest('a,button,input,[role=button],[onclick]') || e.target
      : e.target;
    if (!el || !el.tagName) return;
    const d = {
      tag: el.tagName.toLowerCase(), id: el.id || '', nome: el.name || '',
      tipo: el.type || '', texto: (el.innerText || el.value || '').trim().slice(0, 60),
      href: (el.getAttribute && el.getAttribute('href') || '').split('?')[0].slice(0, 120),
    };
    console.debug('__justica_clique__' + JSON.stringify(d));
  }, true);
})();"""

_TEM_CAMPO_DE_SENHA = "() => !!document.querySelector('input[type=password]')"

_HOSTS_LOCAIS = ("localhost", "127.0.0.1", "[::1]")


def arquivo_de_medicoes() -> Path:
    from .core.estado import diretorio_estado

    return Path(diretorio_estado()) / "medicoes-certificado.json"


def ler_medicoes(arquivo: Optional[Path] = None) -> list:
    arquivo = arquivo or arquivo_de_medicoes()
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def origens_aprendidas(tribunal: str, sistema: str,
                       medicoes: Optional[list] = None) -> list:
    """Origens que pediram certificado sem te-lo, em medicoes anteriores."""
    saida = []
    for m in medicoes if medicoes is not None else ler_medicoes():
        if (m.get("tribunal"), m.get("sistema")) == (tribunal, sistema):
            saida.extend(m.get("origens_que_pediram_sem_ter") or [])
    return saida


def _sem_dado(url: str) -> str:
    from .portal import endereco_sem_dado

    return endereco_sem_dado(url)


class Observador:
    """Junta o que a pagina fez enquanto a pessoa entrava."""

    def __init__(self) -> None:
        self.cliques: list = []
        self.enderecos: list = []
        self.programa_local: set = set()
        self.pediram_sem_ter: set = set()
        self.gov_br = False
        self.campo_de_senha = None

    def console(self, mensagem: Any) -> None:
        texto = getattr(mensagem, "text", "")
        texto = texto() if callable(texto) else texto
        if isinstance(texto, str) and texto.startswith("__justica_clique__"):
            try:
                d = json.loads(texto[len("__justica_clique__"):])
            except ValueError:
                return
            if d.get("href"):
                d["href"] = _sem_dado(d["href"])
            self.cliques.append(d)
            del self.cliques[:-10]

    def pedido(self, requisicao: Any) -> None:
        host = (urlsplit(getattr(requisicao, "url", "")).hostname or "").lower()
        if host in _HOSTS_LOCAIS or host == "::1":
            p = urlsplit(requisicao.url)
            self.programa_local.add(f"{host}:{p.port or ''}")

    def falha(self, requisicao: Any) -> None:
        erro = getattr(requisicao, "failure", None)
        erro = erro() if callable(erro) else erro
        texto = erro if isinstance(erro, str) else str(erro or "")
        if "CLIENT_AUTH" in texto.upper():
            origem = origem_de(getattr(requisicao, "url", ""))
            if origem:
                self.pediram_sem_ter.add(origem)

    def navegou(self, endereco: str) -> None:
        limpo = _sem_dado(endereco)
        if not self.enderecos or self.enderecos[-1] != limpo:
            self.enderecos.append(limpo)
        if "acesso.gov.br" in (urlsplit(endereco).hostname or ""):
            self.gov_br = True

    def mecanismo(self) -> str:
        if self.programa_local:
            return "programa local de assinatura (" + ", ".join(
                sorted(self.programa_local)) + ")"
        if self.gov_br:
            return "gov.br"
        if self.pediram_sem_ter:
            return "certificado pedido por origem sem certificado oferecido"
        return "navegador, ou não identificado"


def _abrir_visivel(certificados: list):
    """Navegador descartavel e VISIVEL: a pessoa precisa ver e clicar."""
    from playwright.sync_api import sync_playwright

    p = sync_playwright().start()
    navegador = p.chromium.launch(
        headless=False, executable_path=os.environ.get("JUSTICA_CHROMIUM") or None)
    contexto = navegador.new_context(client_certificates=certificados or None)
    pagina = contexto.new_page()

    def fechar():
        try:
            navegador.close()
        except Exception:
            pass
        finally:
            p.stop()

    return navegador, contexto, pagina, fechar


def _esperar_a_pessoa(navegador, contexto, observador: Observador,
                      espera: int, relogio=time.monotonic) -> None:
    """Deixa os eventos correrem ate a pessoa fechar a janela ou o tempo
    acabar. Os eventos do Playwright so andam enquanto se chama o Playwright,
    por isso a espera e feita na propria pagina, em passos curtos."""
    limite = relogio() + espera
    while relogio() < limite:
        conectado = navegador.is_connected() if hasattr(
            navegador, "is_connected") else True
        vivas = [pg for pg in contexto.pages if not pg.is_closed()]
        if not conectado or not vivas:
            return
        pagina = vivas[-1]
        try:
            observador.campo_de_senha = bool(pagina.evaluate(_TEM_CAMPO_DE_SENHA))
            pagina.wait_for_timeout(700)
        except Exception:
            time.sleep(0.2)


def medir_um(config, guarda: GuardaDoCertificado, *, espera: int = ESPERA_PADRAO,
             abrir: Optional[Callable] = None, perguntar: Callable = input,
             medicoes: Optional[list] = None, relogio=time.monotonic) -> dict:
    origens = [config.url, *ORIGENS_DE_ENTRADA_UNICA,
               *origens_aprendidas(config.tribunal, config.sistema, medicoes)]
    certificados = guarda.para_o_navegador(origens)
    observador = Observador()
    navegador, contexto, pagina, fechar = (abrir or _abrir_visivel)(certificados)
    try:
        contexto.add_init_script(_CAPTURAR_CLIQUES)
        contexto.on("console", observador.console)
        contexto.on("request", observador.pedido)
        contexto.on("requestfailed", observador.falha)
        pagina.on("framenavigated", lambda quadro: observador.navegou(quadro.url)
                  if quadro == pagina.main_frame else None)
        try:
            pagina.goto(config.url, timeout=60000, wait_until="domcontentloaded")
            observador.navegou(pagina.url)
        except Exception as exc:
            observador.enderecos.append(f"falhou ao abrir: {type(exc).__name__}")
        _esperar_a_pessoa(navegador, contexto, observador, espera, relogio)
    finally:
        fechar()
    resposta = (perguntar("  Entrou no portal com o certificado? [s/n]: ") or "").strip().lower()
    # Primeira medicao em campo, 09/12/2026: o eproc do Tribunal de Justica
    # do Rio aceitou o certificado e pediu o codigo do autenticador mesmo
    # assim. Isso decide como a fase 2 entra, e nao pode depender da memoria.
    segundo_fator = (perguntar("  O portal pediu codigo do autenticador (segundo "
                               "fator)? [s/n]: ") or "").strip().lower()
    return {
        "tribunal": config.tribunal,
        "sistema": config.sistema,
        "quando": datetime.now().isoformat(timespec="minutes"),
        "entrou_segundo_a_pessoa": resposta.startswith("s"),
        "pediu_segundo_fator": segundo_fator.startswith("s"),
        "mecanismo": observador.mecanismo(),
        "cliques": observador.cliques,
        "enderecos": observador.enderecos[:20],
        "origens_com_certificado": [c["origin"] for c in certificados],
        "origens_que_pediram_sem_ter": sorted(observador.pediram_sem_ter),
        "campo_de_senha_na_ultima_tela": observador.campo_de_senha,
    }


INSTRUCAO = (
    "  O navegador vai abrir VISIVEL na tela de entrada. Voce faz, o programa so",
    "  observa:",
    "    1. clique na opcao de entrar com CERTIFICADO DIGITAL;",
    "    2. se aparecer janela de programa (PJeOffice, Web Signer) ou de escolha",
    "       de certificado, escolha o certificado do escritorio;",
    "    3. se pedir o codigo do autenticador, digite o da conta do TITULAR do",
    "       certificado; nunca marque 'Nao usar o 2FA neste dispositivo';",
    "    4. ao ver a tela inicial do portal, FECHE A JANELA do navegador.",
    "  Nao abra intimacao, processo, nem clique em mais nada: o acesso fica",
    "  registrado em nome do titular do certificado. Se nao houver opcao de",
    "  certificado, feche a janela e responda 'n'.",
)


def medir_do_terminal(*, configs: Optional[list] = None, tribunal: str = "",
                      sistema: str = "", confirmado: bool = False,
                      espera: int = ESPERA_PADRAO, guarda=None,
                      abrir: Optional[Callable] = None,
                      perguntar: Callable = input,
                      arquivo: Optional[Path] = None) -> int:
    if not confirmado:
        print("  Este comando ENTRA nos portais com o certificado digital, e o")
        print("  acesso fica registrado em nome do titular. Para seguir:")
        print("      --confirmo-acesso-com-certificado")
        return 1
    guarda = guarda or GuardaDoCertificado()
    situacao = guarda.situacao()
    if not situacao.get("pronto"):
        print(f"  Certificado nao pronto: {situacao.get('motivo') or situacao.get('aviso')}.")
        print("  Guarde com: justica-credenciais certificado-guardar --arquivo CAMINHO")
        return 2
    if configs is None:
        from .core.acesso import portais_configurados

        configs = portais_configurados()
    if tribunal:
        configs = [c for c in configs if c.tribunal.upper() == tribunal.upper()
                   and (not sistema or c.sistema.lower() == sistema.lower())]
    if not configs:
        print("  Nenhum portal configurado no .env para medir.")
        return 2

    print("=" * 72)
    print("MEDICAO: ENTRADA COM CERTIFICADO DIGITAL".center(72))
    print("=" * 72)
    print(f"  Titular: {situacao['titular']}. Valido ate {situacao['valido_ate']}.")
    print(f"  Portais: {', '.join(f'{c.tribunal}/{c.sistema}' for c in configs)}.\n")
    for linha in INSTRUCAO:
        print(linha)

    arquivo = arquivo or arquivo_de_medicoes()
    medicoes = ler_medicoes(arquivo)
    resultados = []
    for c in configs:
        print(f"\n  >>> {c.tribunal} / {c.sistema}")
        r = medir_um(c, guarda, espera=espera, abrir=abrir, perguntar=perguntar,
                     medicoes=medicoes)
        resultados.append(r)
        medicoes.append(r)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(json.dumps(medicoes, ensure_ascii=False, indent=1),
                           encoding="utf-8")
        _relatar(r)

    print("\n  RESUMO")
    for r in resultados:
        marca = "ENTROU" if r["entrou_segundo_a_pessoa"] else "nao entrou"
        if r.get("pediu_segundo_fator"):
            marca += " +2FA"
        print(f"    {r['tribunal']:6s} {r['sistema']:8s} {marca:16s} {r['mecanismo']}")
    if any(r["origens_que_pediram_sem_ter"] for r in resultados):
        print("\n  Alguma origem pediu certificado e nao o tinha: ela entra na")
        print("  proxima rodada sozinha. Repita a medicao desse portal.")
    print(f"\n  Gravado em {arquivo}. Mande ao Claude o texto do RESUMO e do")
    print("  relato de cada portal (nao ha senha nem numero de cadastro nele).")
    return 0


def _relatar(r: dict) -> None:
    print(f"    entrou (segundo voce): {'sim' if r['entrou_segundo_a_pessoa'] else 'nao'}")
    print(f"    pediu segundo fator (segundo voce): "
          f"{'sim' if r.get('pediu_segundo_fator') else 'nao'}")
    print(f"    mecanismo observado: {r['mecanismo']}")
    for d in r["cliques"][-5:]:
        alvo = f"#{d['id']}" if d.get("id") else d.get("tag", "")
        print(f"    clique: {alvo} '{d.get('texto', '')}' {d.get('href', '')}".rstrip())
    for e in r["enderecos"][-6:]:
        print(f"    passou por: {e}")
    for o in r["origens_que_pediram_sem_ter"]:
        print(f"    PEDIU CERTIFICADO SEM TER: {o}")
