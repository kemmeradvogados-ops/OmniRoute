"""Reconhecimento de portal: descobre a estrutura da pagina sem tocar nela.

Primeiro passo do acesso autenticado, e deliberadamente o mais timido possivel.
Abre um endereco, LE a estrutura da pagina e relata. Nao preenche campo, nao
clica em botao, nao autentica, nao baixa nada.

Existe porque escrevi os adaptadores de API as cegas e o tribunal corrigiu
minhas suposicoes. Aqui o risco de supor e maior: um clique errado consome
prazo. Entao o codigo primeiro OLHA e relata, e so depois, com a estrutura
confirmada, ganha permissao de agir.

A trava de navegacao vale mesmo aqui. O endereco que o operador digita na linha
de comando e autorizado por ele, explicitamente, e vira uma permissao efemera,
valida so para aquela execucao. Se a pagina redirecionar para outro lugar, ou
se o endereco contiver termo de risco, a trava barra assim mesmo.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

import httpx

from .core.acesso import PortalNaoConfigurado, config_portal, portais_configurados
from .core.cofre import Cofre, CredencialAusente, Identidade
from .core import relogio
from .core.config import carregar_env
from .core.estado import Estado
from .core.limite_tentativas import (
    ACAO_SUCESSO, LimiteTentativas, TetoDeTentativasAtingido,
)
from .core.guarda_navegacao import (
    Acao, GuardaNavegacao, Modo, NavegacaoBloqueada, Permissao,
)

LARGURA = 74

INSTRUCAO_INSTALACAO = (
    "O reconhecimento de portal exige o Playwright, que traz um navegador\n"
    "proprio. Instale com os dois comandos:\n\n"
    '    pip install -e ".[navegador]"\n'
    "    playwright install chromium\n\n"
    "O segundo baixa cerca de 150 MB e so precisa ser feito uma vez."
)


NAVEGADOR_AUSENTE = (
    "O Playwright esta instalado, mas o navegador dele nao. Rode:\n\n"
    "    playwright install chromium\n\n"
    "Baixa cerca de 150 MB, uma vez so. Se a maquina ja tem um Chromium ou\n"
    "Chrome que voce prefere usar, aponte para ele:\n\n"
    '    $env:JUSTICA_CHROMIUM = "C:\\caminho\\para\\chrome.exe"'
)


class PortalIndisponivel(RuntimeError):
    pass


# Falhas de REDE, que nao sao defeito do programa nem do portal. O Chromium as
# devolve com estes nomes, e sem traducao elas sobem como traceback do
# Playwright no meio de uma autenticacao: trinta linhas de pilha para dizer
# "a internet caiu". Visto em campo em 30/09/2026, com ERR_NAME_NOT_RESOLVED
# num endereco que tinha resolvido normalmente minutos antes.
RECADOS_DE_REDE = {
    "ERR_NAME_NOT_RESOLVED": (
        "o seu computador nao conseguiu traduzir o endereco do portal. O "
        "navegador nem chegou a falar com o tribunal: e a rede ou o servidor de "
        "nomes, nao o portal."),
    "ERR_INTERNET_DISCONNECTED": "o computador esta sem conexao.",
    "ERR_CONNECTION_TIMED_OUT": (
        "o portal aceitou a conexao e nao respondeu no tempo. Costuma ser "
        "instabilidade do proprio tribunal."),
    "ERR_CONNECTION_REFUSED": "o servidor do portal recusou a conexao.",
    "ERR_CONNECTION_RESET": "a conexao com o portal caiu no meio.",
    "ERR_CERT_": "o certificado do portal nao foi aceito pelo navegador.",
    "ERR_PROXY_": "o proxy configurado no computador barrou a conexao.",
}


def _ir_para(pagina, url: str, segundos: int) -> None:
    """Navega ate o endereco e traduz falha de rede em recado legivel.

    Nada foi enviado ao portal quando isto falha, entao nenhuma tentativa do
    teto da conta foi gasta. Dizer isso importa: sem essa frase o operador fica
    sem saber se pode repetir o comando.
    """
    try:
        pagina.goto(url, timeout=segundos * 1000, wait_until="domcontentloaded")
    except Exception as exc:
        texto = str(exc)
        for marca, explicacao in RECADOS_DE_REDE.items():
            if marca in texto:
                raise PortalIndisponivel(
                    f"  [REDE] Nao foi possivel abrir {url}: {explicacao}\n"
                    "  Nada foi enviado ao portal e nenhuma tentativa foi gasta.\n"
                    "  Confira a conexao e repita o comando."
                ) from None
        if "Timeout" in texto and "exceeded" in texto:
            raise PortalIndisponivel(
                f"  [REDE] {url} nao terminou de carregar em {segundos}s.\n"
                "  Nada foi enviado ao portal e nenhuma tentativa foi gasta.\n"
                f"  Se o portal estiver lento, repita com --segundos {segundos * 2}."
            ) from None
        raise


# Tempo que o operador tem para marcar a caixa do desafio. Generoso de
# proposito: e uma pessoa indo ate a janela, nao uma espera de rede.
ESPERA_HUMANA_PADRAO = 180

# O navegador e a geometria da tela moram em `navegador.py` desde 22/10/2026.
# Ficam reexportados aqui porque meio pacote, e boa parte dos testes, chama
# `portal.janela_de` e `portal.abrir_navegador` por este nome; mudar isso seria
# um segundo trabalho, com risco proprio, em cima de um primeiro.
#
# O apelido TEM UM LIMITE, e esta dito no modulo de la: trocar um destes nomes
# aqui por um duble nao alcanca quem o chama de dentro de `navegador.py`.
from .navegador import (  # noqa: F401  (reexportacao deliberada)
    AREA_DA_CONSULTA,
    AREA_DO_VISUALIZADOR,
    ESCALA_PADRAO,
    FINAIS_DE_ARQUIVO,
    FarejadorDeArquivos,
    JANELA_LARGA,
    JANELA_SUPOSTA,
    JS_DA_MEDIDA_DO_CONTEUDO,
    ROLAGEM_ATE_O_ELEMENTO,
    TIPOS_DE_ARQUIVO,
    VARIAVEL_PERFIL_EFEMERO,
    _medida_perguntada,
    _na_tela,
    _pagina_dona,
    _perfil_efemero,
    _rolar_ate,
    abrir_navegador,
    alargar_a_area,
    bandeiras_do_navegador,
    caixa_de,
    caixa_na_tela,
    descrever_caixa,
    escala_da_janela,
    janela_de,
    limpar_descargas,
    medida_das_descargas,
    medida_do_conteudo,
    na_tela_ou_rolar,
    nome_do_perfil,
    os_que_cabem_na_janela,
    parece_arquivo,
    passou_da_borda,
    pasta_de_descargas,
    pasta_do_navegador,
    relatar_a_medida_do_conteudo,
    resumo_do_endereco,
)


# Palavras que nomeiam campo de senha. Comparadas sem acento e em minusculas,
# contra nome, identificador e rotulo do campo.
MARCAS_DE_CAMPO_DE_SENHA = ("senha", "password", "passwd", "contrasena", "clave")


def parece_campo_de_senha(tipo, nome, identificador, rotulo, autocomplete=None) -> bool:
    """Diz se o campo guarda senha, sem depender so do atributo `type`.

    Ate 02/10/2026 a regra era `tipo == "password"`, e o comentario dizia que o
    tipo nao muda. A tela do eproc do Rio desmentiu isso: ela traz um olhinho de
    mostrar a senha (`span#showHidePwd`) que TROCA o tipo do campo para `text`.
    Lido em campo no mapa de 02/10/2026, com `#pwdSenha tipo=text`.

    O estrago e duplo e silencioso. O relato deixava de marcar o campo como
    SENHA, que e o aviso de que ali passa segredo; e `_tem_formulario_de_login`
    passava a dizer que a tela de login nao tem formulario de login, o que faz a
    conferencia de sessao cair em INDEFINIDO numa tela que e inequivoca.
    """
    if (tipo or "").lower() == "password":
        return True
    # SO `current-password`, e nao qualquer `autocomplete` com "password".
    # A primeira versao desta funcao aceitava os dois, e a tela de cadastro do
    # eproc do Rio desmentiu isso no mesmo dia (02/10/2026): ela marca CPF, RG,
    # orgao emissor e data de emissao com `autocomplete=new-password`, que ali
    # nao descreve senha nenhuma, e sim o pedido para o navegador nao preencher
    # o campo sozinho. O relato passou a estampar ** SENHA ** em cima do CPF, e,
    # pior, `_tem_formulario_de_login` passaria a ver formulario de login numa
    # tela de cadastro: a conferencia de sessao diria FECHADA com a sessao
    # aberta. `current-password` nao tem esse uso desviado.
    if (autocomplete or "").strip().lower() == "current-password":
        return True
    texto = sem_acento(" ".join(p for p in (nome, identificador, rotulo) if p))
    return any(marca in texto for marca in MARCAS_DE_CAMPO_DE_SENHA)


@dataclass
class Campo:
    marcador: str
    tipo: str
    nome: Optional[str]
    identificador: Optional[str]
    rotulo: Optional[str]
    texto_visivel: Optional[str]
    e_senha: bool
    visivel: bool = True
    na_tela: bool = True
    habilitado: bool = True
    formulario: Optional[str] = None
    extras: dict[str, str] = None  # type: ignore[assignment]
    # Onde o elemento esta. So serve ao relato, e so aparece quando a posicao
    # foi o motivo da recusa: sem isso o relato diz "fora da tela" e nao diz
    # fora por onde, que e a unica informacao capaz de distinguir campo
    # espelho (x negativo) de botao abaixo da dobra (y maior que a altura).
    caixa: Optional[str] = None

    def linha(self) -> str:
        partes = [f"<{self.marcador}>", f"tipo={self.tipo or '-'}"]
        if self.nome:
            partes.append(f"name={self.nome}")
        if self.identificador:
            partes.append(f"id={self.identificador}")
        if self.rotulo:
            partes.append(f"rotulo={sem_dado_de_processo(self.rotulo)!r}")
        if self.texto_visivel:
            partes.append(f"texto={sem_dado_de_processo(self.texto_visivel)!r}")
        # Visibilidade e o que distingue campo real de campo espelho: dois
        # elementos com o mesmo nome, um visivel e outro nao, sao um par de
        # exibicao e armazenamento, e preencher o errado quebra em silencio.
        if not self.visivel:
            partes.append("OCULTO")
        elif not self.na_tela:
            # Campo com caixa, porem posicionado fora da area visivel. Pode ser
            # campo espelho (o advogado digita num, o script da pagina copia
            # para o outro, e preencher o errado falha calado) ou so estar
            # abaixo da dobra. A caixa diz qual dos dois.
            partes.append("FORA DA TELA")
            if self.caixa:
                partes.append(f"({self.caixa})")
        else:
            partes.append("na tela")
        if not self.habilitado:
            partes.append("desabilitado")
        if self.formulario:
            partes.append(f"form={self.formulario}")
        if self.e_senha:
            partes.append("** SENHA **")
        for chave, valor in (self.extras or {}).items():
            partes.append(f"{chave}={valor}")
        return "  ".join(partes)


def permissao_de_origem(url: str, descricao: str) -> Permissao:
    """Permissao para a ORIGEM do portal, nao para um caminho.

    Usada apenas durante a copia de documentos. Os arquivos de um processo
    ficam em caminhos proprios do mesmo portal, fora do endereco da tela, e a
    permissao ancorada no caminho exato os barrava: a trava estava certa e a
    suposicao e que era estreita demais.

    O alargamento e o minimo: mesma origem, e nada alem. Documento servido por
    outro dominio continua barrado, os termos de risco seguem valendo, e a
    autorizacao vale so enquanto `permitir_download` estiver ligado.
    """
    partes = urlparse(url)
    if partes.scheme not in ("http", "https") or not partes.netloc:
        raise PortalIndisponivel(f"Endereco invalido para origem: {url!r}")
    return Permissao(
        padrao_url=f"^{re.escape(f'{partes.scheme}://{partes.netloc}')}/",
        descricao=descricao,
        conferido_em="execucao atual",
    )


def permissao_efemera(url: str) -> Permissao:
    """Autoriza apenas o endereco que o operador digitou, nada alem dele.

    Ancorada no esquema, no dominio e no caminho exatos. Uma pagina vizinha do
    mesmo portal NAO fica autorizada por tabela.
    """
    partes = urlparse(url)
    if partes.scheme not in ("http", "https") or not partes.netloc:
        raise PortalIndisponivel(
            f"Endereco invalido: {url!r}. Cole o endereco completo da barra do "
            f"navegador, comecando em https://"
        )
    base = f"{partes.scheme}://{partes.netloc}{partes.path}"
    return Permissao(
        padrao_url=f"^{re.escape(base)}",
        descricao="endereco informado na linha de comando pelo operador",
        conferido_em="execucao atual",
    )


# Quantas opcoes de uma lista de escolha cabem no relato, o tamanho maximo de
# um valor, e a partir de quantos digitos uma sequencia so de numeros deixa de
# ser codigo e passa a cheirar a documento.
TETO_DE_OPCOES = 30
TAMANHO_DE_CODIGO = 24
DIGITOS_QUE_VIRAM_DOCUMENTO = 8


def parece_codigo(valor: str) -> bool:
    """Se o valor de uma opcao e vocabulario da pagina, e nao dado de alguem.

    Lista de escolha sem as opcoes e indocumentavel: o relato mostra que ha um
    `select` e nao diz o que escolher, e foi o que aconteceu com a tela de
    selecao de sistemas do Tribunal de Justica do Rio de Janeiro em 06/10/2026.
    Imprimir tudo tambem nao serve: a mesma etiqueta `select` serve para
    escolher o sistema e para escolher entre processos de clientes, e o relato
    e colado em conversa.

    A primeira versao cortava por tamanho, em doze caracteres, e escondeu
    justamente o que o operador procurava: `PORTALSERVICOS` tem quatorze. O
    tamanho era a medida errada. O que separa codigo de dado nao e o
    comprimento e sim a FORMA:

      - espaco ou pontuacao derrubam, e isso ja basta para nome de parte
        ("Fulano de Tal") e para numero de processo formatado
        ("0809090-88.2023.8.19.0001");
      - sequencia so de digitos com oito ou mais derruba tambem, e e esta
        linha que protege o que o tamanho nunca protegeu: numero de processo
        sem pontuacao tem vinte, cadastro de pessoa fisica tem onze, de pessoa
        juridica tem quatorze. Nenhum dos tres passa;
      - valor curto so de digitos ("1", "2") passa, porque e indice de lista e
        nao diz nada sobre ninguem.

    O que nao passa e CONTADO, nunca impresso.
    """
    limpo = (valor or "").strip()
    if not limpo or len(limpo) > TAMANHO_DE_CODIGO:
        return False
    if not limpo.replace("_", "").replace("-", "").isalnum():
        return False
    so_digitos = limpo.replace("_", "").replace("-", "")
    return not (so_digitos.isdigit() and len(so_digitos) >= DIGITOS_QUE_VIRAM_DOCUMENTO)


def opcoes_de_escolha(elemento) -> Optional[str]:
    """Resumo das opcoes de um `select`: os codigos, e a conta do resto."""
    try:
        valores = elemento.evaluate(
            "e => Array.from(e.options || []).map(o => o.value)")
    except Exception:
        return None
    if not valores:
        return None
    codigos = [v for v in valores if parece_codigo(v)]
    escondidos = len(valores) - len(codigos)
    partes = []
    if codigos:
        partes.append("|".join(codigos[:TETO_DE_OPCOES]))
        if len(codigos) > TETO_DE_OPCOES:
            partes.append(f"e mais {len(codigos) - TETO_DE_OPCOES}")
    if escondidos:
        # Contadas e nao impressas: valor que nao tem forma de codigo pode ser
        # numero de processo ou nome de parte.
        partes.append(f"{escondidos} sem forma de codigo, nao impressa(s)")
    return f"{len(valores)}: " + "; ".join(partes) if partes else str(len(valores))


def _coletar(pagina: Any) -> tuple[list[Campo], list[Campo]]:
    """Le a estrutura do formulario. Somente leitura do DOM."""
    janela = janela_de(pagina)
    largura, altura = janela["width"], janela["height"]
    campos: list[Campo] = []
    for elemento in pagina.query_selector_all("input, select, textarea"):
      # Um elemento que some no meio da leitura nao pode custar o relato
      # inteiro. Aplicacao de pagina unica remonta a tela sozinha, e o
      # identificador que ja tinha sido pego vira referencia morta: o
      # Playwright levanta erro no proximo toque. Em 06/10/2026 isso derrubou
      # a leitura do visualizador de processos do Tribunal de Justica do Rio
      # de Janeiro, que era justamente a tela que importava, e o relato saiu
      # com uma linha de erro no lugar de tudo.
      try:
        marcador = elemento.evaluate("e => e.tagName.toLowerCase()")
        tipo = (elemento.get_attribute("type") or marcador or "").lower()
        # Botoes aparecem na outra lista; repetir aqui so polui.
        if tipo in ("hidden", "button", "submit", "reset", "image"):
            continue

        identificador = elemento.get_attribute("id")
        rotulo = None
        if identificador:
            alvo = pagina.query_selector(f'label[for="{identificador}"]')
            if alvo:
                rotulo = (alvo.inner_text() or "").strip()[:60]

        extras: dict[str, str] = {}
        for atributo in ("maxlength", "autocomplete", "inputmode", "required"):
            valor = elemento.get_attribute(atributo)
            if valor is not None:
                extras[atributo] = valor or "sim"
        if marcador == "select":
            resumo = opcoes_de_escolha(elemento)
            if resumo:
                extras["opcoes"] = resumo

        medida = caixa_de(elemento)
        dentro_da_janela = caixa_na_tela(medida, largura, altura)
        campos.append(Campo(
            marcador=marcador,
            tipo=tipo,
            nome=elemento.get_attribute("name"),
            identificador=identificador,
            rotulo=rotulo or elemento.get_attribute("aria-label") or elemento.get_attribute("placeholder"),
            texto_visivel=None,
            e_senha=parece_campo_de_senha(
                tipo, elemento.get_attribute("name"), identificador,
                rotulo or elemento.get_attribute("aria-label")
                or elemento.get_attribute("placeholder"),
                extras.get("autocomplete"),
            ),
            visivel=elemento.is_visible(),
            na_tela=dentro_da_janela,
            caixa=None if dentro_da_janela else descrever_caixa(medida),
            habilitado=elemento.is_enabled(),
            formulario=elemento.evaluate("e => e.form ? (e.form.id || e.form.name || 'sem-nome') : null"),
            extras=extras,
        ))
      except Exception:
        continue

    botoes: list[Campo] = []
    for elemento in pagina.query_selector_all(
        "button, input[type=submit], input[type=button], a[role=button]"
    ):
      try:
        texto = (elemento.inner_text() or elemento.get_attribute("value") or "").strip()
        # Botao de icone nao tem texto. Sem o rotulo acessivel, ele aparece no
        # relato como `(sem id)  ''` e nao serve para nada. Foi assim que a tela
        # do processo do eproc do Rio, em 05/10/2026, mostrou quatro botoes
        # mudos: podiam ser qualquer coisa, inclusive o de copiar os autos.
        rotulo_acessivel = None
        for atributo in ("aria-label", "title", "alt"):
            valor = (elemento.get_attribute(atributo) or "").strip()
            if valor:
                rotulo_acessivel = valor[:60]
                break
        medida = caixa_de(elemento)
        dentro_da_janela = caixa_na_tela(medida, largura, altura)
        botoes.append(Campo(
            marcador=elemento.evaluate("e => e.tagName.toLowerCase()"),
            tipo=(elemento.get_attribute("type") or "").lower(),
            nome=elemento.get_attribute("name"),
            identificador=elemento.get_attribute("id"),
            rotulo=rotulo_acessivel,
            texto_visivel=texto[:50] or None,
            e_senha=False,
            visivel=elemento.is_visible(),
            na_tela=dentro_da_janela,
            caixa=None if dentro_da_janela else descrever_caixa(medida),
            habilitado=elemento.is_enabled(),
            formulario=elemento.evaluate("e => e.form ? (e.form.id || e.form.name || 'sem-nome') : null"),
            extras={},
        ))
      except Exception:
        continue
    return campos, botoes


def _formularios(pagina: Any) -> list[str]:
    saida = []
    for f in pagina.query_selector_all("form"):
        saida.append(
            f"id={f.get_attribute('id') or '-'}  name={f.get_attribute('name') or '-'}  "
            f"action={(f.get_attribute('action') or '-')[:70]}  "
            f"method={(f.get_attribute('method') or 'get').lower()}"
        )
    return saida


def _sobreposicoes(pagina: Any) -> list[str]:
    """Janela sobreposta visivel ao carregar precisa ser fechada antes do
    login, e fechar e um clique, que a trava barra por padrao. Melhor saber
    que ela existe agora do que descobrir travando."""
    saida = []
    seletores = (
        "[role=dialog]", ".modal.show", ".modal.in", ".ui-dialog",
        "[aria-modal=true]", ".swal2-container",
    )
    for seletor in seletores:
        for elemento in pagina.query_selector_all(seletor):
            if not elemento.is_visible():
                continue
            texto = re.sub(r"\s+", " ", (elemento.inner_text() or "")).strip()
            saida.append(f"{seletor}: {texto[:110] or '(sem texto)'}")
    return saida


def reconhecer(url: str, *, oculto: bool = False, segundos: int = 30) -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(INSTRUCAO_INSTALACAO, file=sys.stderr)
        return 2

    guarda = GuardaNavegacao(modo=Modo.ENSAIO, permissoes=[permissao_efemera(url)])

    print("=" * LARGURA)
    print("RECONHECIMENTO DE PORTAL".center(LARGURA))
    print("=" * LARGURA)
    print(f"Endereco: {url}")
    print("Modo ensaio: le a estrutura e NAO preenche, NAO clica, NAO autentica.\n")

    try:
        guarda.avaliar(Acao.NAVEGAR, url).exigir()
    except NavegacaoBloqueada as exc:
        print(f"  {exc}", file=sys.stderr)
        return 1

    # Escape hatch para maquina que ja tem um navegador instalado, ou quando a
    # versao do Playwright nao casa com a do navegador baixado.
    executavel = os.environ.get("JUSTICA_CHROMIUM") or None

    with sync_playwright() as p:
        try:
            navegador, pagina = abrir_navegador(p, oculto, executavel)
        except Exception as exc:
            if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
                print("\n" + NAVEGADOR_AUSENTE, file=sys.stderr)
                return 2
            raise
        try:
            _ir_para(pagina, url, segundos)
            final = pagina.url

            if final != url:
                print(f"  A pagina redirecionou para: {final}")
                try:
                    # O destino do redirecionamento tambem passa pela trava.
                    guarda.avaliar(Acao.NAVEGAR, final).exigir()
                    print("  Destino dentro do endereco autorizado.\n")
                except NavegacaoBloqueada as exc:
                    print(f"\n  TRAVA ACIONADA NO REDIRECIONAMENTO: {exc}", file=sys.stderr)
                    print("  Nada foi lido. Informe este endereco de destino.", file=sys.stderr)
                    return 1

            # `domcontentloaded` dispara antes de o script montar a tela. Ler
            # ali devolvia zero campos e zero botoes em portal que monta o
            # formulario por script, e o relato dizia "a pagina talvez monte
            # por script" quando na verdade o comando e que leu cedo demais.
            # Verificado no e-SAJ de Sao Paulo em 21 de setembro de 2026.
            _assentar(pagina, segundos)

            print(f"  Titulo da pagina: {pagina.title()!r}")

            # Primeira pergunta do reconhecimento desde 21 de setembro de 2026,
            # quando o eproc reprovou o navegador automatizado: este portal tem
            # o mesmo controle? A resposta decide se vale escrever adaptador
            # autenticado para ele, e custa uma leitura de tela, nao uma
            # tentativa de login.
            if _desafio_reprovado(pagina):
                print("  VERIFICACAO HUMANA: presente e JA REPROVOU o navegador automatizado.")
                print("    Adaptador autenticado nao e viavel aqui enquanto isso valer.")
            elif _ha_desafio_humano(pagina):
                print("  VERIFICACAO HUMANA: presente, aguardando resposta.")
                print("    Pode ou nao reprovar o navegador automatizado; so tentando se sabe.")
            else:
                print("  VERIFICACAO HUMANA: nenhuma nesta tela.")
            print()
            campos, botoes = _coletar(pagina)

            formularios = _formularios(pagina)
            print(f"  FORMULARIOS ({len(formularios)}):")
            for f in formularios:
                print(f"    {f}")

            sobreposicoes = _sobreposicoes(pagina)
            if sobreposicoes:
                print(f"\n  JANELAS SOBREPOSTAS VISIVEIS ({len(sobreposicoes)}):")
                for o in sobreposicoes:
                    print(f"    {o}")
                print("    Precisam ser fechadas antes do login, e fechar e um clique.")

            print(f"\n  CAMPOS DE FORMULARIO ({len(campos)}):")
            for c in campos:
                print(f"    {c.linha()}")
            if not campos:
                # A mensagem antiga mandava aumentar o tempo, e isso passou a
                # ser conselho errado: a espera de assentamento ja rodou. Uma
                # pagina de verdade sem campo NENHUM costuma ser tela
                # intermediaria, nao a tela de login.
                print("    (nenhum) A espera de assentamento ja rodou, entao provavelmente")
                print("    esta nao e a tela de login: pode ser portal de servicos, aviso")
                print("    ou redirecionamento. Procure o link de entrar e use o endereco dele.")

            if not campos:
                try:
                    achados = []
                    for a in pagina.query_selector_all("a[href]"):
                        texto = (a.inner_text() or "").strip()
                        alvo = (a.get_attribute("href") or "")
                        if any(termo in (texto + alvo).lower() for termo in
                               ("login", "entrar", "acesso", "autentic", "identific", "senha")):
                            achados.append((texto[:45], alvo[:95]))
                    if achados:
                        print(f"\n  LINKS QUE PARECEM LEVAR AO LOGIN ({len(achados)}):")
                        for texto, alvo in achados[:15]:
                            print(f"    {texto!r}  ->  {alvo}")
                except Exception:
                    pass

            print(f"\n  BOTOES E ACOES ({len(botoes)}):")
            for b in botoes:
                print(f"    {b.linha()}")

            print("\n  RELATO DA TRAVA:")
            for linha in guarda.relato():
                print(f"    {linha}")
        finally:
            # Fecha as abas antes do navegador. Uma aba aberta pela pagina de
            # passagem deixava o fechamento pendurado, e o operador precisou
            # interromper a execucao com o teclado. Erro ao fechar nao pode
            # custar o resultado: a consulta ja terminou aqui.
            try:
                for _aba in list(getattr(navegador, "pages", []) or []):
                    try:
                        _aba.close()
                    except Exception:
                        pass
            except Exception:
                pass
            try:
                navegador.close()
            except Exception:
                pass

    print("\n" + "=" * LARGURA)
    print("  Nada foi preenchido, clicado ou autenticado.")
    print("  Cole este relatorio para eu escrever o passo de autenticacao.")
    print("  Nenhum dado de processo aparece aqui: so a estrutura da pagina.")
    return 0




def paginas_vivas(navegador) -> list:
    """UMA fotografia das abas abertas, para quem precisa listar E escolher.

    Existe porque listar e escolher em duas leituras separadas de `pages`
    produziu, em 06/10/2026, um relato que anunciava "Lendo a aba 2" e
    descrevia a aba 1: entre as duas leituras a janela do portal abriu, e a
    lista passou a ter uma aba que a escolha ja nao tinha. Quem anuncia e quem
    le precisam olhar a MESMA lista.
    """
    try:
        return [a for a in (getattr(navegador, "pages", None) or [])
                if not a.is_closed()]
    except Exception:
        return []


def enderecos_das_abas(abas, teto: int = 10) -> list[str]:
    """Endereco de cada aba da lista recebida, sem parametros, para o relato.

    Recebe a lista pronta em vez de ir buscar no navegador: assim o relato
    descreve exatamente as abas de onde a aba lida foi tirada.

    Sem parametros, pela regra de sempre: e neles que viajam identificador de
    cliente e numero de processo.
    """
    saida = []
    for i, aba in enumerate(list(abas or [])[:teto], 1):
        try:
            endereco = (aba.url or "").split("?")[0]
        except Exception:
            endereco = "(ilegivel)"
        saida.append(f"{i}: {endereco[:100]}")
    return saida


def abas_abertas(navegador, teto: int = 10) -> list[str]:
    """Endereco de cada aba viva, sem parametros, para o relato.

    Portal que abre janela propria e depois devolve a aba de origem para outro
    lugar faz o programa e o operador olharem telas diferentes sem perceber.
    Listar as abas mostra isso de uma vez, em vez de uma deducao por rodada.
    """
    return enderecos_das_abas(paginas_vivas(navegador), teto)


def navegador_sem_aba_viva(pagina) -> bool:
    """O navegador inteiro caiu? Erro ao perguntar ja e resposta: caiu.

    SECAO 7.3 DA AUDITORIA DE 29/10 A 01/11/2026. Com o navegador morto, os
    processos seguintes do lote falhavam um a um em segundos
    (`TargetClosedError: Page.query_selector_all`), e o resumo dizia "FALHOU"
    para todos, como se tivessem sido tentados. Nenhum foi.

    O NOME DA EXCECAO NAO BASTA, e isto ja custou uma corrida antes, em
    21/10/2026, do outro lado do programa: `TargetClosedError` sozinho nao diz
    se morreu a aba, o contexto ou o navegador. A LISTA DE ABAS VIVAS diz. A
    mesma leitura vale aqui, e e por isso que esta funcao pergunta pelas abas
    em vez de olhar o tipo do erro.

    Nao levanta: quem chama decide o que fazer com a resposta.
    """
    try:
        contexto = pagina_de(pagina).context
        return not [a for a in (contexto.pages or []) if not a.is_closed()]
    except Exception:
        return True


def _aba_em_foco(navegador, inicial):
    """A aba que o operador esta vendo, que nem sempre e a que o programa abriu.

    O IdServerJus do Tribunal de Justica do Rio de Janeiro abre o sistema
    escolhido em JANELA NOVA. Ler a aba inicial depois disso descreveria a tela
    de selecao, que o operador ja deixou para tras, e o relato diria que nada
    mudou enquanto ele olha para outra coisa.

    Prefere a ultima aba aberta e viva; se nao houver nenhuma, volta para a
    inicial, porque relatar a tela errada e melhor que nao relatar nada e
    sumir com um erro de atributo.
    """
    try:
        abas = [a for a in (getattr(navegador, "pages", None) or []) if not a.is_closed()]
    except Exception:
        abas = []
    return abas[-1] if abas else inicial


def acompanhar(url: str, *, segundos: int = 30, teto: int = 20) -> int:
    """O OPERADOR navega e o programa so le a tela onde ele parar.

    Nasceu de uma pergunta do advogado em 06/10/2026: "eu posso mostrar o
    caminho clicando?". Pode, e e mais rapido que qualquer outra coisa. Ate
    aqui, descobrir um caminho de portal custava uma rodada inteira por tela:
    eu pedia um relato, ele colava, eu escrevia o passo seguinte as cegas, e
    quando o passo errava o preco as vezes era uma tentativa de login.

    A inversao e o ponto. Quem conhece o portal e quem clica; quem precisa dos
    identificadores e quem le. O programa nao navega, nao preenche e nao
    clica, e a trava fica em modo ensaio para que isso nao dependa da minha
    boa memoria: qualquer acao do programa seria barrada por ela.

    O que SAI no relato: endereco, titulo, campos, botoes, caminhos sem texto
    e sem parametro, e a estrutura das tabelas. O que NAO sai: texto de celula.
    Mesmo assim a escolha de qual tela registrar e do advogado, tela por tela,
    porque e ele quem sabe o que ha em cada uma.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(INSTRUCAO_INSTALACAO, file=sys.stderr)
        return 2

    if not sys.stdin or not sys.stdin.isatty():
        print("  [PARADO] Este comando precisa de terminal: quem conduz e voce.",
              file=sys.stderr)
        return 1

    guarda = GuardaNavegacao(
        modo=Modo.ENSAIO,
        permissoes=[permissao_de_origem(url, "acompanhamento conduzido pelo operador")],
    )

    print("=" * LARGURA)
    print("ACOMPANHAR O CAMINHO".center(LARGURA))
    print("=" * LARGURA)
    print(f"Endereco de partida: {url}")
    print("Quem navega e VOCE. O programa nao clica, nao preenche e nao navega.")
    print("A sessao ja aberta neste perfil continua valendo, entao nenhuma")
    print("tentativa de login e gasta aqui.\n")
    print("  Como funciona:")
    print("    1. a janela abre no endereco acima;")
    print("    2. voce clica ate a tela que quer me mostrar;")
    print("    3. volta aqui e aperta Enter: eu leio e descrevo aquela tela;")
    print("    4. repete quantas vezes quiser, e escreve 'fim' para encerrar.\n")
    print("  O relato traz endereco, titulo, campos, botoes, caminhos sem texto")
    print("  nem parametro, e a forma das tabelas. NAO traz texto de celula.")
    print("  Ainda assim, quem decide qual tela registrar e voce.\n")

    executavel = os.environ.get("JUSTICA_CHROMIUM") or None
    registradas = 0
    # Dito ANTES de abrir, e nao depois: o perfil persistente so aceita um
    # navegador por vez, e quando outra execucao deste programa ficou com a
    # janela aberta, a abertura fica esperando em silencio. O operador ve o
    # cabecalho, nao ve janela nenhuma e nao tem como saber o que esta havendo.
    print(f"  Abrindo o navegador no perfil {pasta_do_navegador()}...")
    print("  Se nenhuma janela aparecer em alguns segundos, procure uma janela")
    print("  deste programa ja aberta e feche-a: o perfil aceita so uma por vez.")
    with sync_playwright() as p:
        navegador, pagina = abrir_navegador(p, False, executavel)
        print("  Janela aberta.")
        try:
            guarda.avaliar(Acao.NAVEGAR, url).exigir()
            _ir_para(pagina, url, segundos)
            _assentar(pagina, segundos)
            # Dito agora, e nao so quando o operador pedir a primeira tela:
            # janela em branco com endereco e titulo certos quer dizer que a
            # pagina CARREGOU e nao esta sendo desenhada, que e problema de
            # maquina; janela em branco sem titulo e pagina que nao chegou.
            # Sem esta linha, as duas se parecem.
            try:
                print(f"  Endereco: {endereco_sem_dado(pagina.url)}")
                print(f"  Titulo: {pagina.title()!r}")
            except Exception as exc:
                print(f"  Nao consegui ler a pagina ({type(exc).__name__}).")
            print()

            while registradas < teto:
                _esvaziar_teclado()
                try:
                    resposta = input(
                        f"  Enter para registrar a tela ({registradas}/{teto} ja "
                        "registradas), ou 'fim': ").strip().lower()
                except (EOFError, KeyboardInterrupt):
                    print("\n  Encerrado por voce.")
                    break
                if resposta in ("fim", "sair", "parar", "f"):
                    break

                # UMA fotografia das abas serve para as duas coisas: dizer
                # quais existem e escolher qual ler. Em 06/10/2026, com duas
                # leituras separadas, o relato anunciou "Lendo a aba 2" e
                # descreveu a aba 1, porque a janela do portal abriu entre uma
                # leitura e a outra.
                abas = paginas_vivas(navegador)
                alvo = abas[-1] if abas else pagina
                registradas += 1
                print()
                # Antes da tela: quais abas existem. Portal que abre janela
                # propria e devolve a aba de origem para outro lugar faz o
                # programa e o operador olharem telas diferentes sem perceber.
                lista = enderecos_das_abas(abas)
                if lista:
                    print(f"    ABAS ABERTAS ({len(lista)}), sem parametros:")
                    for linha in lista:
                        print(f"      {linha}")
                    print(f"    Lendo a aba {len(lista)} (a ultima aberta e viva).")
                try:
                    _assentar(alvo, segundos)
                except Exception:
                    pass
                try:
                    _relatar_tela(alvo, f"TELA {registradas}")
                    _relatar_estrutura_de_dados(alvo)
                except Exception as exc:
                    # Janela fechada no meio da leitura e o caso comum, e nao
                    # pode derrubar o que ja foi registrado.
                    print(f"    Nao consegui ler esta tela: {type(exc).__name__}.")
                    print("    Se a janela fechou, abra de novo e aperte Enter.")
                print()
            if registradas >= teto:
                print(f"  Teto de {teto} telas atingido.")
        finally:
            try:
                for _aba in list(getattr(navegador, "pages", []) or []):
                    try:
                        _aba.close()
                    except Exception:
                        pass
            except Exception:
                pass
            try:
                navegador.close()
            except Exception:
                pass

    print("\n" + "=" * LARGURA)
    print(f"  {registradas} tela(s) registrada(s).")
    print("  O programa nao clicou, nao preencheu e nao navegou: tudo o que")
    print("  aconteceu na janela foi voce quem fez.")
    print("  RELATO DA TRAVA:")
    for linha in guarda.relato():
        print(f"    {linha}")
    return 0


def ensaiar_login(
    url: str,
    tribunal: str,
    sistema: str,
    *,
    # Mesma armadilha de `autenticar`: padrao fixo aqui vale para TODO
    # sistema. `None` significa "pegue da tabela do sistema".
    campo_usuario: Optional[str] = None,
    campo_senha: Optional[str] = None,
    campo_senha_oculto: Optional[str] = None,
    botao_entrar: Optional[str] = None,
    oculto: bool = False,
    segundos: int = 30,
    espera_humana: int = ESPERA_HUMANA_PADRAO,
    cofre: Optional[Cofre] = None,
) -> int:
    """Preenche o formulario de login e CONFERE o efeito, sem enviar.

    Por que nao envia: se o preenchimento programatico nao funcionar e o codigo
    clicar em Entrar assim mesmo, isso conta como tentativa de login falha, e
    tentativas repetidas bloqueiam a conta do advogado. O risco nao e uma
    mensagem de erro, e sim perder o acesso.

    O motivo da duvida esta na propria pagina: o campo visivel do eproc traz
    `inputmode=none`, que suprime o teclado do dispositivo. E a assinatura de
    portal com teclado virtual, onde o valor talvez so se forme a partir de
    cliques na tela. Se for esse o caso, preencher nao surte efeito, e este
    ensaio revela isso sem custo nenhum.

    A conferencia e feita lendo de volta o campo OCULTO, que e o efetivamente
    enviado. Nenhum valor de credencial e impresso: so o comprimento.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(INSTRUCAO_INSTALACAO, file=sys.stderr)
        return 2

    identidade = Identidade(tribunal, sistema)

    # A tabela do sistema preenche o que nao veio. Quem passou, manda.
    da_tabela = seletores_do_sistema(identidade.sistema)
    if campo_usuario is None:
        campo_usuario = da_tabela["campo_usuario"]
    if campo_senha is None:
        campo_senha = da_tabela["campo_senha"]
    if campo_senha_oculto is None:
        campo_senha_oculto = da_tabela["campo_senha_oculto"]
    if botao_entrar is None:
        botao_entrar = da_tabela["botao_entrar"]

    cofre = cofre or Cofre()
    try:
        login = cofre._login(identidade)
        senha = cofre._senha(identidade)
    except CredencialAusente as exc:
        print(f"  {exc}", file=sys.stderr)
        return 1

    # A tela recebe permissao de PREENCHIMENTO nos dois campos, e nenhuma
    # permissao de clique. Assim, mesmo que o codigo tentasse enviar por
    # engano, a trava barraria: a impossibilidade nao depende de eu lembrar.
    permissao = permissao_efemera(url)
    permissao = Permissao(
        padrao_url=permissao.padrao_url,
        descricao="tela de login, ensaio de preenchimento sem envio",
        conferido_em="execucao atual",
        seletores_clicaveis=(),
        seletores_preenchiveis=(campo_usuario, campo_senha),
    )
    guarda = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[permissao])

    print("=" * LARGURA)
    print("ENSAIO DE LOGIN".center(LARGURA))
    print("=" * LARGURA)
    print(f"Endereco: {url}")
    print(f"Credencial: {identidade.rotulo} (lida do cofre, nunca impressa)")
    print("Preenche e CONFERE o efeito. NAO clica em Entrar, NAO autentica.\n")

    executavel = os.environ.get("JUSTICA_CHROMIUM") or None
    with sync_playwright() as p:
        try:
            navegador, pagina = abrir_navegador(p, oculto, executavel)
        except Exception as exc:
            if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
                print("\n" + NAVEGADOR_AUSENTE, file=sys.stderr)
                return 2
            raise
        try:
            guarda.pode_executar(Acao.NAVEGAR, url)
            _ir_para(pagina, url, segundos)

            # O eproc passou a exibir o desafio "Confirme que e humano" do
            # Cloudflare antes do login. O programa nao o resolve: quem marca
            # a caixa e o operador, na janela aberta.
            if not _aguardar_desafio_humano(
                pagina, campo_usuario, espera_humana, oculto
            ):
                return 1

            botoes_antes = len(pagina.query_selector_all("button, input[type=button]"))

            # O e-SAJ de Sao Paulo entrega o botao Entrar DESABILITADO, e so o
            # habilita quando o formulario considera os campos preenchidos.
            # Sem conferir isso, o operador gastaria uma tentativa num clique
            # que nao faz nada, ou o clique esperaria ate o tempo esgotar.
            def _estado_do_botao():
                el = achar_opcional(pagina, botao_entrar)
                if el is None:
                    return None
                return el.is_enabled()

            # A TELA MANDA, e nao o nome do sistema.
            #
            # Achado em campo em 30/11/2026, no eproc do Tribunal de Justica
            # do Rio de Janeiro: o sistema e `eproc`, mas a tela e um
            # Keycloak, e os campos do eproc existem no documento como restos
            # OCULTOS. O ensaio os achava, tentava clicar, e travava trinta
            # segundos num elemento que nao estava na tela.
            #
            # O caminho de login de verdade ja perguntava a tela; o ensaio
            # ficara para tras. E aqui isso pesa mais: o ensaio existe para
            # diagnosticar DE GRACA antes de gastar a tentativa da conta, e um
            # ensaio que mente sobre os campos manda procurar defeito onde nao
            # ha.
            #
            # Quem passou seletor na linha de comando continua mandando: a
            # familia so preenche o que veio da tabela.
            da_tela = familia_da_tela(pagina)
            if da_tela is not None and da_tela["campo_usuario"] != campo_usuario:
                print(f"  A TELA E DA FAMILIA {da_tela['nome']!r}, e nao a que o "
                      "nome do sistema sugeria.")
                print("  Seguindo os seletores da tela.")
                if campo_usuario == da_tabela["campo_usuario"]:
                    campo_usuario = da_tela["campo_usuario"]
                if campo_senha == da_tabela["campo_senha"]:
                    campo_senha = da_tela["campo_senha"]
                if campo_senha_oculto == da_tabela["campo_senha_oculto"]:
                    campo_senha_oculto = da_tela["campo_senha_oculto"]
                if botao_entrar == da_tabela["botao_entrar"]:
                    botao_entrar = da_tela["botao_entrar"]
                # A PERMISSAO ACOMPANHA. Trocar o seletor sem trocar a
                # autorizacao faria a trava barrar o preenchimento, e a falha
                # pareceria do portal.
                guarda.permissoes.append(Permissao(
                    padrao_url=permissao.padrao_url,
                    descricao=f"tela de login da familia {da_tela['nome']}, "
                              "ensaio sem envio",
                    conferido_em="execucao atual",
                    seletores_clicaveis=(),
                    seletores_preenchiveis=(campo_usuario, campo_senha),
                ))
                print()

            habilitado_antes = _estado_do_botao()

            for seletor, valor, rotulo in (
                (campo_usuario, login, "usuario"),
                (campo_senha, senha, "senha"),
            ):
                # NA TELA, e nao no documento. `achar_opcional` encontra o
                # resto oculto; clicar nele trava ate o teto do Playwright.
                elemento = elemento_visivel(pagina, seletor)
                if elemento is None:
                    no_documento = achar_opcional(pagina, seletor) is not None
                    print(f"  [FALHA] Campo de {rotulo} nao esta na tela: {seletor}")
                    if no_documento:
                        # DUAS CAUSAS MUITO DIFERENTES. Ausente quer dizer que
                        # a tela mudou; presente e oculto quer dizer que esta
                        # e outra tela, com restos desta.
                        print("          Ele existe NO DOCUMENTO, mas fora da tela:")
                        print("          provavelmente esta pagina e de outra familia,")
                        print("          e o que se ve sao restos da anterior.")
                        print("          Rode `tela --arquivo ultima --parte campos`.")
                    else:
                        print("          A pagina mudou. Rode `reconhecer` de novo.")
                    return 1
                guarda.pode_executar(Acao.PREENCHER, seletor, url=url)
                elemento.click()          # foco, dentro da tela autorizada
                elemento.fill(valor)
                print(f"  Preenchido o campo de {rotulo} ({seletor}).")

            print()
            # Conferencia: o campo oculto e o que viaja no envio.
            oculto_el = achar_opcional(pagina, campo_senha_oculto)
            visivel_el = achar_opcional(pagina, campo_senha)
            tam_oculto = oculto_el.evaluate("e => (e.value || '').length") if oculto_el else None
            tam_visivel = visivel_el.evaluate("e => (e.value || '').length") if visivel_el else None
            esperado = len(senha)

            habilitado_depois = _estado_do_botao()
            print(f"  BOTAO DE ENVIO ({botao_entrar}):")
            if habilitado_antes is None:
                print("    nao encontrado nesta tela; confira o seletor com `reconhecer`.")
            elif habilitado_depois:
                print("    habilitado" + (" (ja estava)" if habilitado_antes
                                          else " apos o preenchimento"))
            else:
                print("    DESABILITADO mesmo com os campos preenchidos.")
                print("    Clicar nao surtiria efeito, e gastaria tentativa a toa.")
                print("    O formulario provavelmente exige algo mais: outra aba,")
                print("    um aceite, ou evento que o preenchimento nao disparou.")
            print()

            print("  CONFERENCIA (comprimentos, nunca o conteudo):")
            print(f"    senha no cofre           : {esperado} caracteres")
            print(f"    campo visivel  ({campo_senha}) : {tam_visivel}")
            print(f"    campo oculto   (enviado) : {tam_oculto}")

            if tam_oculto == esperado:
                veredito = "O valor CHEGOU ao campo enviado. O login programatico deve funcionar."
                proximo = "Proximo passo: clicar em Entrar e reconhecer a tela seguinte."
            elif tam_visivel == esperado and not tam_oculto:
                veredito = (
                    "O valor ficou SO no campo visivel e nao passou para o enviado. "
                    "E o comportamento esperado quando a pagina monta o valor a partir "
                    "de teclado virtual, ou quando o espelhamento depende de eventos "
                    "de digitacao que o preenchimento direto nao dispara."
                )
                proximo = (
                    "Proximo passo: digitar tecla a tecla em vez de preencher de uma "
                    "vez, e conferir de novo. NAO clicar em Entrar ate o valor chegar."
                )
            else:
                veredito = "Resultado inesperado; nao da para concluir."
                proximo = "Nao clicar em Entrar. Me mande este relatorio."

            print(f"\n  VEREDITO: {veredito}")
            print(f"  {proximo}")

            botoes_depois = len(pagina.query_selector_all("button, input[type=button]"))
            if botoes_depois > botoes_antes:
                print(f"\n  ATENCAO: apareceram {botoes_depois - botoes_antes} botoes novos apos")
                print("  o foco no campo. Indicio forte de teclado virtual na tela.")

            print("\n  RELATO DA TRAVA:")
            for linha in guarda.relato():
                print(f"    {linha}")
        finally:
            # Fecha as abas antes do navegador. Uma aba aberta pela pagina de
            # passagem deixava o fechamento pendurado, e o operador precisou
            # interromper a execucao com o teclado. Erro ao fechar nao pode
            # custar o resultado: a consulta ja terminou aqui.
            try:
                for _aba in list(getattr(navegador, "pages", []) or []):
                    try:
                        _aba.close()
                    except Exception:
                        pass
            except Exception:
                pass
            try:
                navegador.close()
            except Exception:
                pass

    print("\n" + "=" * LARGURA)
    print("  NADA foi enviado. Nenhuma tentativa de login foi registrada no portal.")
    print("  Cole este relatorio para eu decidir o passo seguinte.")
    return 0




# Pistas de que um campo pede o codigo de seis digitos do autenticador.
_PISTAS_SEGUNDO_FATOR = ("one-time-code", "otp", "token", "codigo", "código", "2fa", "duplo")


def _parece_segundo_fator(campo: "Campo") -> bool:
    # Caixa de selecao e botao de opcao nunca sao campo de codigo. Sem esta
    # linha, a caixa "Nao usar o 2FA neste dispositivo" do eproc era apontada
    # como campo do autenticador, que e o oposto do que ela faz.
    if campo.tipo in ("checkbox", "radio"):
        return False
    texto = " ".join(
        str(v).lower() for v in
        (campo.nome, campo.identificador, campo.rotulo, (campo.extras or {}).get("autocomplete"))
        if v
    )
    if any(p in texto for p in _PISTAS_SEGUNDO_FATOR):
        return True
    tamanho = (campo.extras or {}).get("maxlength")
    return tamanho in ("4", "6", "8")


# Recados que NAO sao recusa de credencial: a senha esta certa e venceu. A
# diferenca muda tudo o que se faz em seguida. Diante de "credencial recusada"
# o certo e parar e conferir o cofre; diante de senha vencida, conferir o cofre
# nao adianta nada, e insistir queima tentativas de uma conta cuja senha o
# portal ja nao aceita mais. Lido do PJe do Rio em 30/09/2026.
MARCAS_DE_SENHA_VENCIDA = (
    "senha expirada", "senha vencida", "senha esta vencida",
    "senha esta expirada", "senha e expirada",
    "expire", "solicite uma nova senha", "redefina sua senha",
    "alterar a senha", "trocar a senha", "password has expired",
)


def sem_acento(texto: str) -> str:
    """Minusculas e sem acento, para comparar rotulo de tela com marca fixa."""
    import unicodedata

    decomposto = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(c for c in decomposto if unicodedata.category(c) != "Mn")


# Enderecos que o proprio navegador usa quando NAO conseguiu carregar a pagina.
# Nao sao telas do portal: sao a ausencia de tela.
MARCAS_DE_PAGINA_DE_ERRO = ("chrome-error://", "about:neterror", "edge-error://")


def clicar_tolerando_lentidao(elemento, alvo: str, segundos: int) -> None:
    """Clica e aceita que a navegacao seguinte demore mais que o teto.

    O Playwright espera, depois do clique, pelas navegacoes que o clique
    disparou. Se o portal demora, essa espera estoura e o erro sai como se o
    CLIQUE tivesse falhado. A diferenca e enorme: no login, um clique que falhou
    nao enviou nada e pode ser refeito; um clique que aconteceu ja gastou a
    tentativa, e refazer gasta outra.

    O proprio registro do Playwright separa os dois casos, e e nele que esta
    escrito o que de fato ocorreu. Visto em campo em 05/10/2026, no eproc do Rio,
    logo depois de o portal ter ficado fora do ar:

        - performing click action
        - click action done
        - waiting for scheduled navigations to finish   <- estourou AQUI

    Quando o registro diz que o clique foi feito, seguir em frente e o certo: a
    tela seguinte sera lida como sempre, e dira o que aconteceu. Quando nao diz,
    o erro sobe inteiro, porque ai o clique realmente nao saiu.
    """
    try:
        elemento.click(timeout=segundos * 1000)
    except Exception as exc:
        if "click action done" not in str(exc):
            raise
        print(f"    O clique em {alvo} ACONTECEU; o que estourou foi a espera pela")
        print("    navegacao seguinte. O portal esta lento. Nada foi repetido.")


# Onde portais costumam pendurar aviso que aparece por cima da tela. A lista e
# larga de proposito: cada aplicacao usa a sua, e aqui o custo de olhar num
# lugar a mais e zero, enquanto o custo de nao ver o recado e uma execucao
# inteira perdida.
# AS MESMAS QUE O GRAVADOR DE TELAS CONHECE, mais as daqui. Em 24/11/2026 o
# eproc de Sao Paulo recusou a credencial dizendo "Nome de usuario ou senha
# invalida." em `.text-danger`, e essa classe nao estava em lista nenhuma do
# relato ao vivo: o operador leu "AVISO NA TELA" com a barra de acessibilidade,
# apanhada por `.modal-body`, e o recado que respondia a pergunta ficou so no
# arquivo gravado. Duas listas para o mesmo servico, e quem tinha a resposta
# nao era quem imprimia. O teste
# `test_todo_seletor_de_recado_do_gravador_tambem_e_lido_ao_vivo` guarda isso.
MARCAS_DE_AVISO = (
    "[role=alert]", "[role=status]", ".alert", ".toast", ".snackbar",
    ".notification", ".mensagem", ".message", ".v-alert", ".el-message",
    ".p-toast", ".p-toast-detail", ".p-message", ".swal2-html-container",
    ".modal-body", ".erro", ".text-danger", ".invalid-feedback", ".mat-error",
    ".empty-message", ".p-datatable-emptymessage",
)

# Texto dos botoes de fechar. Quando a aplicacao nao usa nenhuma classe
# conhecida, ELES sao a pista: um "x" que apareceu depois do envio da credencial
# quer dizer que algo foi aberto para ser lido e fechado. Visto na Central do
# Processo Eletronico do Superior Tribunal de Justica em 05/10/2026, onde o
# relato mostrou dois "x" novos e nenhuma mensagem.
MARCAS_DE_FECHAR = ("x", "✕", "×", "fechar", "close")


def avisos_na_tela(pagina, teto: int = 400) -> list[str]:
    """O que o portal escreveu em caixa de aviso, se houver.

    Serve para tela de SISTEMA, como a de login. Nao e para tela de processo: ali
    o texto da pagina e dado de cliente, e este projeto nao o imprime.
    """
    vistos, saida = set(), []

    def guardar(texto: str) -> None:
        limpo = " ".join((texto or "").split())[:teto]
        # Caixa cujo unico conteudo e o proprio botao de fechar nao tem recado
        # nenhum, e imprimi-la como "AVISO NA TELA: x" so atrapalha a leitura.
        if sem_acento(limpo) in MARCAS_DE_FECHAR:
            return
        if limpo and limpo not in vistos:
            vistos.add(limpo)
            saida.append(limpo)

    for marca in MARCAS_DE_AVISO:
        try:
            for alvo in pagina.query_selector_all(marca):
                if alvo.is_visible():
                    guardar(alvo.inner_text())
        except Exception:
            continue

    # O caminho do botao de fechar: sobe um nivel e le o que esta junto dele.
    try:
        for alvo in pagina.query_selector_all(ALVOS_CLICAVEIS):
            if not alvo.is_visible():
                continue
            texto = sem_acento(alvo.inner_text() or "").strip()
            if texto not in MARCAS_DE_FECHAR:
                continue
            guardar(alvo.evaluate(
                "e => e.parentElement ? e.parentElement.innerText : ''"))
    except Exception:
        pass
    return saida


# ==========================================================================
# De onde vem o codigo do segundo fator
#
# Duas telas parecidas pedem a mesma coisa e esperam codigos de origem
# diferente: a do aplicativo autenticador, que o cofre sabe gerar da semente,
# e a do codigo que o PROPRIO portal enviou por mensagem ou e-mail, que so a
# pessoa tem. Ter semente guardada decidia sozinho qual usar, e nas contas que
# bloqueiam por tentativa isso custa caro: a semente gera um numero que a tela
# nunca aceitaria, e a tentativa vai embora sem ninguem saber por que.
#
# Ler o que a tela ESCREVEU separa os dois de graca, antes do envio.
# ==========================================================================

MARCAS_DE_CODIGO_DO_APLICATIVO = (
    "aplicativo de autenticacao", "aplicativo autenticador",
    "aplicativo de autenticador", "autenticador", "authenticator",
    "aplicativo movel", "gerado pelo aplicativo", "codigo do aplicativo",
    "one-time", "otp",
)

MARCAS_DE_CODIGO_ENVIADO = (
    "enviamos", "foi enviado", "enviado para", "enviado ao",
    "reenviar codigo", "receber novo codigo", "reenviar o codigo",
    "sms", "mensagem de texto", "torpedo",
    "e-mail cadastrado", "email cadastrado", "caixa de entrada",
    "celular cadastrado", "telefone cadastrado",
)


def classificar_origem_do_codigo(texto: str) -> Optional[str]:
    """`aplicativo`, `enviado`, ou None quando a tela nao disse.

    O aplicativo ganha do envio quando as duas marcas aparecem. Motivo: a
    palavra "enviar" cabe no botao de qualquer uma das duas telas, enquanto
    "aplicativo de autenticacao" nao aparece por acaso numa tela que manda
    codigo por e-mail.

    Nenhuma marca encontrada devolve None, e None NAO e "enviado": na duvida o
    comando segue como seguia antes, porque chutar a origem errada e o defeito
    que esta funcao existe para evitar, e ele vale nos dois sentidos.
    """
    limpo = sem_acento(texto or "")
    if any(marca in limpo for marca in MARCAS_DE_CODIGO_DO_APLICATIVO):
        return "aplicativo"
    if any(marca in limpo for marca in MARCAS_DE_CODIGO_ENVIADO):
        return "enviado"
    return None


def texto_ao_redor(pagina, campo=None, teto: int = 1200) -> str:
    """O texto do formulario em volta do campo, ou o da tela inteira.

    Vale para tela de SISTEMA, como a de login e a do segundo fator. Nao e para
    tela de processo: ali o texto da pagina e dado de cliente, e este projeto
    nao o le.
    """
    if campo is not None:
        try:
            texto = campo.evaluate(
                "e => { const f = e.closest('form') || e.parentElement; "
                "return f ? f.innerText : ''; }")
            if texto and texto.strip():
                return " ".join(texto.split())[:teto]
        except Exception:
            pass
    try:
        return " ".join((pagina.inner_text("body") or "").split())[:teto]
    except Exception:
        return ""


def origem_do_codigo(pagina, campo=None) -> Optional[str]:
    """Le a tela do segundo fator e diz de onde o codigo deveria vir."""
    return classificar_origem_do_codigo(texto_ao_redor(pagina, campo))

def _valor_de(elemento) -> str:
    try:
        return elemento.evaluate("e => e.value || ''")
    except Exception:
        return ""


def mesmo_conteudo(escrito: str, pretendido: str) -> bool:
    """Se o que esta no campo e o mesmo valor, ainda que com outra aparencia.

    Mascara muda a APARENCIA, nao o conteudo: digita-se 13169898795 e o campo
    mostra 131.698.987-95. Comparar os dois textos letra a letra conclui que
    nada foi escrito, quando o campo esta certo.

    Foi o que aconteceu na Central do Processo Eletronico do Superior Tribunal
    de Justica em 05/10/2026: o comando abortou dizendo que o campo nao ficou
    com o valor, depois de duas tentativas de escrita que podem ter funcionado.

    A comparacao por digitos vale SO para valor que e todo digito, como CPF ou
    numero de processo. Para senha, onde nao ha mascara, a igualdade continua
    sendo exata, e tem de ser: afrouxar ali seria aceitar senha errada.
    """
    if escrito == pretendido:
        return True
    so_digitos = re.sub(r"\D", "", pretendido)
    if len(so_digitos) >= 5 and so_digitos == pretendido:
        return re.sub(r"\D", "", escrito or "") == so_digitos
    return False


# Marcadores que portal usa para esconder senha em campo de TEXTO. O eproc da
# Justica Federal da 2a Regiao declara `#pwdSenha` como `type=text` e troca o
# que foi digitado por marcador, mantendo o comprimento: em 23/10/2026 o campo
# ficou com catorze caracteres, exatamente os catorze esperados, e a
# comparacao exata recusou porque o conteudo lido eram os marcadores, nao a
# senha. Nada foi enviado e nenhuma tentativa foi gasta, o que esta certo:
# errado era concluir que a escrita falhou.
MARCADORES_DE_SENHA = "•*●·∙◦○▪"


def parece_mascarado(escrito: str) -> bool:
    """O campo devolveu marcador no lugar do que foi digitado?

    Exige UM unico caractere repetido do comeco ao fim, e que ele nao seja
    letra, digito nem espaco. Campo cheio de espaco e falha de escrita de
    verdade, e aceitar aquilo seria enviar senha em branco.
    """
    if not escrito:
        return False
    distintos = set(escrito)
    if len(distintos) != 1:
        return False
    unico = next(iter(distintos))
    if unico in MARCADORES_DE_SENHA:
        return True
    return not unico.isalnum() and not unico.isspace()


def conferiu_a_escrita(escrito: str, valor: str) -> bool:
    """Ficou o valor no campo, ou ficou o que o campo mostra no lugar dele?

    Duas respostas boas. A primeira e o conteudo igual, que e a regra. A
    segunda e o campo mascarado com o comprimento certo: ali nao da para
    conferir o conteudo, e insistir seria recusar portal que funciona.

    Comprimento diferente continua sendo falha, com mascara ou sem.
    """
    if mesmo_conteudo(escrito, valor):
        return True
    return len(escrito or "") == len(valor) and parece_mascarado(escrito)


def preencher_conferindo(elemento, valor: str, rotulo: str) -> bool:
    """Preenche e CONFERE que o valor ficou no campo. Devolve se ficou.

    Nasceu da Central do Processo Eletronico do Superior Tribunal de Justica,
    em 05/10/2026. O `fill` nao levantou erro nenhum, o botao foi clicado, a
    tentativa foi gasta, e o portal respondeu "O campo CPF deve ser preenchido".
    O campo chegou vazio do outro lado.

    Dois jeitos de escrever, nesta ordem. O `fill` resolve a maioria dos portais
    e e instantaneo. Quando ele nao pega, a digitacao tecla a tecla resolve o
    resto: campo controlado por framework de pagina unica, ou com mascara, as
    vezes so reconhece o que veio de teclado de verdade, porque e a sequencia de
    eventos de tecla que dispara a atualizacao interna.

    A conferencia importa mais que os dois: ela separa "nao consegui escrever"
    de "escrevi e o portal recusou", e essa diferenca decide se repetir o
    comando e util ou se so queima mais uma tentativa da conta.
    """
    elemento.click()
    elemento.fill(valor)
    if conferiu_a_escrita(_valor_de(elemento), valor):
        return True

    print(f"    O campo de {rotulo} nao aceitou o preenchimento direto; "
          "digitando tecla a tecla.")
    try:
        elemento.fill("")
        elemento.type(valor, delay=30)
    except Exception as exc:
        print(f"    A digitacao falhou ({type(exc).__name__}).")
        return False
    final = _valor_de(elemento)
    if conferiu_a_escrita(final, valor):
        return True
    # A FORMA do que sobrou, nunca o conteudo: o valor e dado pessoal. Saber se
    # o campo ficou vazio ou pela metade separa duas causas diferentes, e sem
    # isso a proxima tentativa seria no escuro.
    print(f"    O campo ficou com {len(final)} caractere(s) e esperava "
          f"{len(valor)}.")
    if final and len(final) == len(valor):
        iguais = "sim" if len(set(final)) == 1 else "nao"
        print(f"    O comprimento bateu e o conteudo nao. Todos os caracteres "
              f"do campo sao iguais entre si: {iguais}.")
    return False


def pagina_de_erro_do_navegador(endereco: str) -> bool:
    """Se o endereco atual e pagina de erro do navegador, e nao do portal."""
    baixo = (endereco or "").lower()
    return any(marca in baixo for marca in MARCAS_DE_PAGINA_DE_ERRO)


# Pagina de erro do SERVIDOR, que nao e a mesma coisa que pagina de erro do
# navegador. Ali o navegador nao chegou ao servidor; aqui o servidor respondeu,
# e o que ele respondeu foi um erro dele.
MARCAS_DE_ERRO_DO_SERVIDOR = (
    "service temporarily unavailable", "service unavailable",
    "temporarily unavailable", "bad gateway", "gateway time-out",
    "gateway timeout", "internal server error",
    "temporariamente indisponivel", "servico indisponivel",
    "servidor indisponivel", "em manutencao", "manutencao programada",
)

CODIGOS_DE_ERRO_DO_SERVIDOR = ("500", "502", "503", "504")


def erro_do_servidor(pagina) -> Optional[str]:
    """O titulo da pagina de erro do portal, quando e isso que esta na tela.

    Existe porque uma tela sem campo nenhum tinha uma explicacao so, e ela era
    a errada. Em 06/10/2026 o PJe do Rio respondeu "503 Service Temporarily
    Unavailable", e o comando anunciou que o campo de usuario nao foi
    encontrado. As duas frases sao verdadeiras e levam a lugares opostos: uma
    manda procurar seletor que mudou, a outra manda esperar o portal voltar.
    """
    try:
        titulo = " ".join((pagina.title() or "").split())
    except Exception:
        return None
    if not titulo:
        return None
    baixo = sem_acento(titulo)
    if any(marca in baixo for marca in MARCAS_DE_ERRO_DO_SERVIDOR):
        return titulo
    # Titulo que COMECA com o numero do erro, como "503 Service ...". Exigir o
    # comeco de proposito: um numero solto no meio de um titulo qualquer nao
    # transforma a tela em pagina de erro.
    primeiro = baixo.split(" ", 1)[0].strip(":-")
    if primeiro in CODIGOS_DE_ERRO_DO_SERVIDOR:
        return titulo
    return None


def senha_vencida(recados) -> bool:
    """Diz se algum recado da tela e de senha vencida.

    Compara sem acento de proposito: o mesmo aviso aparece escrito de varias
    formas ("senha expirada", "sua senha esta vencida"), e um acento a mais ou
    a menos nao pode decidir se o operador vai renovar a senha ou procurar
    defeito no cofre.
    """
    for recado in recados or []:
        limpo = sem_acento(recado)
        if any(sem_acento(marca) in limpo for marca in MARCAS_DE_SENHA_VENCIDA):
            return True
    return False


# Erro que o Playwright levanta quando a pagina troca de endereco no meio de
# uma leitura. Nao e defeito: e o que acontece quando a tela que se esta lendo
# some enquanto se le, e no fim do login isso e a REGRA, nao a excecao.
MARCA_DE_NAVEGACAO = "execution context was destroyed"


def leitura_perdida_para_navegacao(erro: Exception) -> bool:
    """Se este erro e a pagina tendo navegado, e nao um defeito do programa."""
    return MARCA_DE_NAVEGACAO in str(erro).lower()


def elementos_tolerando_navegacao(pagina: Any, seletor: str) -> list:
    """Os elementos deste seletor, ou lista vazia se a pagina navegou.

    Conferido em campo em 07/10/2026: logo depois do login no Portal de
    Servicos do Tribunal de Justica do Rio de Janeiro, a aba de origem volta
    para a pagina publica do tribunal. O titulo lido naquele instante era
    'Loading https://www.tjrj.jus.br/', ou seja, a tela estava indo embora
    enquanto era lida, e a leitura seguinte terminou em traceback na cara do
    advogado, com a autenticacao ja concluida e nada aproveitado.

    Lista vazia e a resposta CERTA, e nao um engano tolerado: se a tela que
    tinha a mensagem ja nao esta ali, nao ha mensagem naquela tela. Quem diz o
    que ha agora e a leitura seguinte, na tela nova.
    """
    try:
        return list(pagina.query_selector_all(seletor) or [])
    except Exception:
        return []


def titulo_tolerando_navegacao(pagina: Any) -> str:
    """O titulo da pagina, ou uma marca legivel quando ela esta navegando."""
    try:
        return pagina.title()
    except Exception:
        return "(a pagina mudou enquanto era lida)"


def _mensagens_de_erro(pagina: Any) -> list[str]:
    # SEM REPETICAO. Com a lista estreita, cada recado casava com um seletor
    # so. Alargada em 24/11/2026, ela passou a casar o MESMO elemento por mais
    # de um seletor, e o relato saiu com "Codigo autenticador invalido." duas
    # vezes na mesma tela, parecendo dois envios onde houve um. `avisos_na_tela`
    # ja nao repetia; este leitor repetia.
    saida: list[str] = []
    vistos: set = set()
    # O Keycloak, que atende o PJe, escreve o recado em classe propria: sem
    # ela, a recusa do codigo chegava ao operador como "nao passou", sem dizer
    # se o codigo estava errado, vencido ou se a conta e que foi bloqueada.
    # O PJe e feito em RichFaces, que escreve os recados em classes proprias.
    # Sem elas, a consulta publica voltava "0 resultados" sem dizer se nada foi
    # encontrado ou se o portal recusou o que foi digitado, que sao problemas
    # opostos: o primeiro e resposta, o segundo e defeito nosso.
    # `.text-danger` e as vizinhas entram pelo mesmo motivo registrado em
    # MARCAS_DE_AVISO: era a classe em que o eproc de Sao Paulo escreveu a
    # recusa da credencial, e nenhuma lista do relato ao vivo a conhecia.
    for seletor in (".alert", ".erro", ".error", "[role=alert]", "[role=status]",
                    ".infraAviso", ".msgErro", ".kc-feedback-text",
                    ".pf-c-alert__title", "#input-error-otp-code", ".input-error",
                    ".text-danger", ".invalid-feedback", ".mat-error",
                    ".mensagem", ".p-message", ".p-toast-detail",
                    ".empty-message", ".p-datatable-emptymessage",
                    ".rich-messages-label", ".rich-message-label", ".rf-msg-lbl",
                    ".rich-messages", ".msgError", ".msgInfo", ".msgWarn"):
        for elemento in elementos_tolerando_navegacao(pagina, seletor):
            # Cada elemento tambem: a pagina pode navegar ENTRE dois deles, e
            # ai a lista ja esta em maos e os elementos e que ficaram orfaos.
            try:
                if not elemento.is_visible():
                    continue
                texto = re.sub(r"\s+", " ", (elemento.inner_text() or "")).strip()
            except Exception:
                continue
            recado = texto[:160]
            if recado and recado not in vistos:
                vistos.add(recado)
                saida.append(recado)
    return saida


def entrar(
    url: str,
    tribunal: str,
    sistema: str,
    *,
    confirmado: bool = False,
    campo_usuario: str = "#txtUsuario",
    campo_senha: str = "#pwdSenha",
    campo_senha_oculto: str = "input[name=pwdSenha]",
    botao_entrar: str = "#sbmEntrar",
    oculto: bool = False,
    segundos: int = 45,
    espera_humana: int = ESPERA_HUMANA_PADRAO,
    cofre: Optional[Cofre] = None,
    estado: Optional[Estado] = None,
) -> int:
    """Envia o login UMA vez e relata a tela seguinte. Nao passa disso.

    Primeiro comando do projeto que pratica um ato no portal. Duas travas, pelo
    mesmo motivo: tentativa de login falha repetida bloqueia a conta do
    advogado.

    1. Exige confirmacao explicita do operador na linha de comando.
    2. Clica UMA vez. Nao ha repeticao, nem em caso de falha. Se falhar, para e
       relata; a decisao de tentar de novo e do advogado, nunca do codigo.

    Depois do envio apenas LE a tela seguinte. Nao preenche o codigo do segundo
    fator, nao navega para lugar nenhum, nao baixa nada.
    """
    if not confirmado:
        print(
            "Este comando ENVIA uma tentativa de login real ao portal.\n\n"
            "Tentativas falhas repetidas bloqueiam a conta do advogado, entao ele\n"
            "so roda com confirmacao expressa, e clica uma unica vez:\n\n"
            "    --confirmo-tentativa-unica\n",
            file=sys.stderr,
        )
        return 1

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(INSTRUCAO_INSTALACAO, file=sys.stderr)
        return 2

    identidade = Identidade(tribunal, sistema)
    cofre = cofre or Cofre()
    estado = estado or Estado()
    try:
        login = cofre._login(identidade)
        senha = cofre._senha(identidade)
    except CredencialAusente as exc:
        print(f"  {exc}", file=sys.stderr)
        return 1

    base = permissao_efemera(url)
    permissao = Permissao(
        padrao_url=base.padrao_url,
        descricao="tela de login, envio unico autorizado pelo operador",
        conferido_em="execucao atual",
        seletores_clicaveis=(botao_entrar,),
        seletores_preenchiveis=(campo_usuario, campo_senha),
    )
    guarda = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[permissao])

    # `entrar` envia senha de verdade, entao consome tentativa como qualquer
    # outro envio. Ficava de fora da conferencia e do teto: quem alternasse
    # entre os dois comandos podia bloquear a conta sem nunca ver um aviso.
    try:
        LimiteTentativas.do_ambiente(estado).exigir_folga()
    except TetoDeTentativasAtingido as exc:
        print(f"  {exc}", file=sys.stderr)
        return 1

    print("=" * LARGURA)
    print("ENVIO UNICO DE LOGIN".center(LARGURA))
    print("=" * LARGURA)
    print(f"Endereco: {url}")
    print(f"Credencial: {identidade.rotulo} (lida do cofre, nunca impressa)")
    print("Clica UMA vez e le a tela seguinte. Sem repeticao, sem segundo fator.\n")

    executavel = os.environ.get("JUSTICA_CHROMIUM") or None
    with sync_playwright() as p:
        try:
            navegador, pagina = abrir_navegador(p, oculto, executavel)
        except Exception as exc:
            if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
                print("\n" + NAVEGADOR_AUSENTE, file=sys.stderr)
                return 2
            raise
        try:
            guarda.pode_executar(Acao.NAVEGAR, url)
            _ir_para(pagina, url, segundos)

            # O eproc passou a exibir o desafio "Confirme que e humano" do
            # Cloudflare antes do login. O programa nao o resolve: quem marca
            # a caixa e o operador, na janela aberta.
            if not _aguardar_desafio_humano(
                pagina, campo_usuario, espera_humana, oculto
            ):
                return 1

            for seletor, valor, rotulo in (
                (campo_usuario, login, "usuario"), (campo_senha, senha, "senha"),
            ):
                elemento = achar_opcional(pagina, seletor)
                if elemento is None:
                    print(f"  [FALHA] Campo de {rotulo} nao encontrado: {seletor}.")
                    print("          Nada foi enviado. Rode `reconhecer` de novo.")
                    return 1
                guarda.pode_executar(Acao.PREENCHER, seletor, url=url)
                elemento.click()
                elemento.fill(valor)

            # Conferencia ANTES de enviar: sem isso o clique viraria tentativa
            # falha por campo vazio, que e justamente o que bloqueia a conta.
            alvo = achar_opcional(pagina, campo_senha_oculto)
            if not alvo or alvo.evaluate("e => (e.value || '').length") != len(senha):
                print("  [ABORTADO] A senha nao chegou ao campo enviado.")
                print("             NADA foi enviado, para nao gerar tentativa falha.")
                return 1
            print("  Campos preenchidos e conferidos.")

            botao = achar_opcional(pagina, botao_entrar)
            if botao is None:
                print(f"  [FALHA] Botao {botao_entrar} nao encontrado. Nada enviado.")
                return 1

            guarda.pode_executar(Acao.CLICAR, botao_entrar, url=url)
            estado.registrar(
                acao="login_tentativa_unica", tribunal=identidade.tribunal,
                sistema=identidade.sistema, resultado="enviado",
                detalhe="clique unico autorizado pelo operador",
            )
            print("  >>> ENVIANDO (uma unica vez) <<<\n")
            botao.click()
            try:
                pagina.wait_for_load_state("networkidle", timeout=segundos * 1000)
            except Exception:
                pass

            final = pagina.url
            print(f"  Endereco apos o envio: {final}")
            print(f"  Titulo: {pagina.title()!r}\n")

            erros = _mensagens_de_erro(pagina)
            if erros:
                print("  MENSAGENS NA TELA:")
                for e in erros:
                    print(f"    {e}")
                print("\n  Se indicar credencial invalida, NAO repita o comando.")
                print("  Confira a senha no cofre antes de qualquer nova tentativa.\n")

            termo = guarda._termo_de_risco(final)
            if termo is not None:
                print(f"  TRAVA: o destino contem o termo de risco {termo!r}.")
                print("  A leitura foi interrompida. Informe este endereco.")
                # Desfecho, nao um segundo envio: com o nome do envio, este
                # registro consumiria mais uma das seis tentativas por um ato
                # que nunca mandou senha nenhuma ao portal.
                estado.registrar(
                    acao="login_resultado_credencial", tribunal=identidade.tribunal,
                    sistema=identidade.sistema, resultado="destino_bloqueado", detalhe=termo,
                )
                return 1

            campos, botoes = _coletar(pagina)
            print(f"  CAMPOS NA TELA SEGUINTE ({len(campos)}):")
            for c in campos:
                marca = "  <-- PARECE SER O CODIGO DO AUTENTICADOR" if _parece_segundo_fator(c) else ""
                print(f"    {c.linha()}{marca}")

            print(f"\n  BOTOES ({len(botoes)}):")
            for b in botoes:
                print(f"    {b.linha()}")

            candidatos = [c for c in campos if _parece_segundo_fator(c) and c.na_tela]
            print()
            if candidatos:
                print(f"  Encontrado(s) {len(candidatos)} campo(s) com cara de segundo fator.")
                # A mensagem antiga presumia semente, porque o eproc foi o
                # primeiro portal implementado. O e-SAJ de Sao Paulo ENVIA o
                # codigo, e mandar o operador procurar no cofre um codigo que o
                # portal acabou de mandar por mensagem e desperdicar a validade
                # curta dele.
                if cofre.tem_semente(identidade):
                    print("  Ha semente guardada para esta credencial:")
                    print("  o proximo passo usa o codigo gerado pelo cofre.")
                else:
                    print("  NAO ha semente guardada para esta credencial, entao o codigo")
                    print("  provavelmente e ENVIADO pelo portal, por mensagem ou e-mail.")
                    print("  O proximo passo pede o codigo ao operador, na hora.")
            elif erros:
                print("  Nenhum campo de segundo fator, e ha mensagem de erro na tela:")
                print("  o envio provavelmente nao passou da autenticacao.")
            else:
                print("  Nenhum campo com cara de segundo fator. Ou o portal nao pediu")
                print("  nesta sessao, ou a tela seguinte e outra. Veja o titulo acima.")

            print("\n  RELATO DA TRAVA:")
            for linha in guarda.relato():
                print(f"    {linha}")
        finally:
            # Fecha as abas antes do navegador. Uma aba aberta pela pagina de
            # passagem deixava o fechamento pendurado, e o operador precisou
            # interromper a execucao com o teclado. Erro ao fechar nao pode
            # custar o resultado: a consulta ja terminou aqui.
            try:
                for _aba in list(getattr(navegador, "pages", []) or []):
                    try:
                        _aba.close()
                    except Exception:
                        pass
            except Exception:
                pass
            try:
                navegador.close()
            except Exception:
                pass

    print("\n" + "=" * LARGURA)
    print("  Uma tentativa, e so uma. O comando nao repete em nenhuma hipotese.")
    print("  Nenhum codigo de segundo fator foi digitado. Nada foi baixado.")
    return 0




# Prefixo que faz o alvo ser procurado pelo TEXTO, e nao por seletor de CSS.
# Dois portais ja exigiram isso: a tela "Acesso a Integra do Processo" do eproc
# do Rio, cujos botoes sao "Confirmar" e "Cancelar" sem identificador nenhum, e
# a Central do Processo Eletronico do Superior Tribunal de Justica, cujo botao
# "Entrar" tambem nao tem identificador.
#
# A comparacao e por IGUALDADE, sem acento e sem caixa, e nunca por inicio de
# palavra. Na tela do Superior Tribunal de Justica convivem "Entrar" e "Entrar
# com gov.br": casar por inicio escolheria qualquer um dos dois, e entrar pelo
# gov.br e outro caminho de autenticacao, que ninguem pediu.
# Valor de `campo_codigo` para portal cuja tela FOI LIDA e nao pede segundo
# fator. Precisa ser diferente de vazio, e a diferenca nao e de estilo.
#
# Ate 06/10/2026 os dois casos eram o mesmo vazio: "a tela foi lida e nao ha
# campo de codigo" (o DCP do Tribunal de Justica do Rio de Janeiro) e "ainda
# nao sei onde este portal pede o codigo" (a Central do Processo Eletronico do
# Superior Tribunal de Justica, que PEDE codigo). Com os dois iguais, o
# caminho escrito para o primeiro passava a valer para o segundo, e o comando
# anunciaria sessao aberta com o portal parado pedindo um codigo. Dizer
# "autenticado" sem estar e o pior desfecho possivel deste programa: tudo o
# que vier depois seria lido como se a sessao valesse.
SEM_SEGUNDO_FATOR = "sem-segundo-fator"

PREFIXO_DE_TEXTO = "texto="
ALVOS_CLICAVEIS = "button, input[type=submit], input[type=button], a"


def _por_texto_exato(pagina: Any, texto: str) -> Optional[Any]:
    alvo = sem_acento(texto).strip()
    janela = janela_de(pagina)
    candidatos = []
    for elemento in pagina.query_selector_all(ALVOS_CLICAVEIS):
        try:
            escrito = sem_acento(
                elemento.inner_text() or elemento.get_attribute("value") or "").strip()
            if escrito != alvo:
                continue
            if elemento.is_visible():
                candidatos.append(elemento)
        except Exception:
            continue
    cabem = os_que_cabem_na_janela(
        candidatos, janela["width"], janela["height"])
    return cabem[0] if cabem else None


# Elementos que RECEBEM o que se digita. Custom element nao recebe: ele e so
# a casca em volta de quem recebe.
CONTROLES_DE_FORMULARIO = ("INPUT", "TEXTAREA", "SELECT")


def _controle_preferido(candidatos: list) -> Any:
    """Entre elementos com o MESMO rotulo, o que de fato recebe digitacao.

    Lido no Portal de Servicos do Tribunal de Justica do Rio de Janeiro em
    07/10/2026, com o componente aberto no console pelo advogado: o custom
    element `app-dropdown#dropdownPerfil` carrega
    `placeholder="Selecione perfil do usuario"` NO PROPRIO HOSPEDEIRO, e o
    `input` de verdade, la dentro, carrega o mesmo `placeholder`.

    `query_selector_all` devolve na ordem do documento, e o hospedeiro vem
    antes. O programa pegava a casca: clicar nela nao aciona o que o Angular
    escuta no `input`, e `type()` nela nao escreve em lugar nenhum, porque
    custom element nao tem valor. Nada falhava, nada acontecia, e o relato
    dizia "clicar" e "preencher" com toda a razao.

    Foram tres corridas atribuindo isso a lista que nao abria, a posicao fora
    da janela e a caixa somente de leitura. Nenhuma delas era o caso.
    """
    if not candidatos:
        return None
    for elemento in candidatos:
        try:
            tag = (elemento.evaluate("e => e.tagName") or "").upper()
        except Exception:
            continue
        if tag in CONTROLES_DE_FORMULARIO:
            return elemento
    # Nenhum dos que casaram e controle: o rotulo pode estar so no hospedeiro.
    # Entao procura o controle DENTRO dele, que e onde a digitacao entraria.
    for elemento in candidatos:
        try:
            dentro = elemento.query_selector("input, textarea, select")
            if dentro is not None and dentro.is_visible():
                return dentro
        except Exception:
            continue
    return candidatos[0]


def elemento_por_rotulo(pagina: Any, rotulo: str) -> Optional[Any]:
    """Elemento visivel cujo ROTULO ACESSIVEL e exatamente este.

    Botao de icone nao tem texto: o que ele mostra e o nome do icone
    (`download_for_offline`), e quem diz o que ele faz e o `aria-label`, que no
    navegador aparece como a dica ao passar o mouse. Procurar pelo texto nao
    acha nada, e procurar por identificador tambem nao, porque o Visualizador
    de Processos do Tribunal de Justica do Rio de Janeiro nao da identificador
    a nenhum botao da barra.

    Comparacao exata e sem acento, como em `_por_texto_exato`, e pela mesma
    razao: dois rotulos podem comecar igual, e aqui um deles e o de baixar.
    """
    alvo = sem_acento(rotulo).strip()
    janela = janela_de(pagina)
    # `placeholder` entra porque nem toda caixa de escolha e botao. A do tipo
    # de usuario do Portal de Servicos do Tribunal de Justica do Rio de
    # Janeiro, lida em 06/10/2026, e `input[type=text]` cujo unico rotulo e o
    # proprio texto cinza que ela mostra: procurar por texto de botao nao acha
    # nada ali, porque texto de campo nao e texto de botao.
    for atributo in ("aria-label", "title", "alt", "placeholder"):
        try:
            achados = pagina.query_selector_all(f"[{atributo}]")
        except Exception:
            continue
        candidatos = []
        for elemento in achados:
            try:
                escrito = sem_acento(
                    elemento.get_attribute(atributo) or "").strip()
                if escrito != alvo:
                    continue
                if elemento.is_visible():
                    candidatos.append(elemento)
            except Exception:
                continue
        # A escolha entre casca e controle vem DEPOIS do corte por posicao: o
        # par hospedeiro/`input` divide o mesmo rotulo, e so um dos dois esta
        # na janela quando a tela monta duas vezes o mesmo componente.
        cabem = os_que_cabem_na_janela(
            candidatos, janela["width"], janela["height"])
        if cabem:
            return _controle_preferido(cabem)
    return None


def elemento_visivel(pagina: Any, seletor: str) -> Optional[Any]:
    """Devolve a primeira ocorrencia do seletor que esteja de fato na tela.

    O eproc monta duas barras superiores, uma para tela grande e outra para
    telefone, com os MESMOS identificadores. `query_selector` devolve a
    primeira do documento, que pode ser a oculta, e preencher a oculta falha
    em silencio: nao levanta erro, so nao acontece nada.
    """
    if seletor.startswith(PREFIXO_DE_TEXTO):
        return _por_texto_exato(pagina, seletor[len(PREFIXO_DE_TEXTO):])
    janela = janela_de(pagina)
    candidatos = []
    for elemento in pagina.query_selector_all(seletor):
        try:
            if elemento.is_visible():
                candidatos.append(elemento)
        except Exception:
            continue
    cabem = os_que_cabem_na_janela(
        candidatos, janela["width"], janela["height"])
    return cabem[0] if cabem else None


# Quanto esperar uma tela de aplicacao de pagina unica terminar de se montar.
ESPERA_PARA_A_TELA_MONTAR = 20


def esperar_elemento(pagina, seletor: str, segundos: int = ESPERA_PARA_A_TELA_MONTAR):
    """Espera o elemento aparecer, e devolve-o, ou None no fim do prazo.

    Aplicacao de pagina unica monta a tela por script DEPOIS de o endereco
    mudar. Entre a troca de rota e a montagem existe uma janela em que o
    documento esta vazio, e olhar uma vez so, logo apos chegar, cai nela.

    Foi o que aconteceu no Portal de Servicos do Tribunal de Justica do Rio de
    Janeiro em 06/10/2026, duas vezes seguidas: o relato dizia "0 campos, 0
    botoes" numa tela que o reconhecimento, feito sem pressa, mostrava com tres
    campos e dez botoes. A mensagem acusava falta de `#sistema`, o que soava
    como tela mudada, e era so pressa.
    """
    import time as _tempo

    limite = _tempo.monotonic() + max(1, segundos)
    while True:
        achado = elemento_visivel(pagina, seletor)
        if achado is not None:
            return achado
        if _tempo.monotonic() >= limite:
            return None
        try:
            pagina.wait_for_timeout(400)
        except Exception:
            _tempo.sleep(0.4)


def esperar_tela_montar(pagina, segundos: int = ESPERA_PARA_A_TELA_MONTAR) -> bool:
    """Espera a tela ter ALGUM campo ou botao. Diz se teve.

    Prova generica de que a montagem terminou, para quando nao se sabe de
    antemao qual elemento esperar. Tela de verdade tem algo; tela vazia e
    tela que ainda nao existe.
    """
    import time as _tempo

    limite = _tempo.monotonic() + max(1, segundos)
    while True:
        try:
            campos, botoes = _coletar(pagina)
        except Exception:
            campos, botoes = [], []
        if campos or botoes:
            return True
        if _tempo.monotonic() >= limite:
            return False
        try:
            pagina.wait_for_timeout(400)
        except Exception:
            _tempo.sleep(0.4)


def _perfis_disponiveis(botoes: list["Campo"]) -> list[tuple[str, str]]:
    """Botoes de escolha de inscricao na tela de selecao de perfil.

    No eproc eles vivem no formulario `frmEscolherUsuario` e trazem a inscricao
    e a qualificacao no texto, em linhas separadas.
    """
    saida = []
    for b in botoes:
        if not (b.na_tela and b.identificador and b.texto_visivel):
            continue
        if (b.formulario or "").lower().startswith("frmescolher"):
            saida.append((b.identificador, b.texto_visivel))
    return saida


def _casar_perfil(
    perfis: list[tuple[str, str]], desejado: str
) -> Optional[tuple[str, str]]:
    """Casa por trecho do rotulo, sem distinguir caixa nem espacos."""
    alvo = re.sub(r"\s+", "", desejado).lower()
    for identificador, rotulo in perfis:
        if alvo in re.sub(r"\s+", "", rotulo).lower():
            return identificador, rotulo
    return None


def _mapear_um(pagina, config, segundos: int) -> dict:
    """Le UMA tela de portal e devolve o resumo mais o relato inteiro."""
    import contextlib
    import io

    guarda = GuardaNavegacao(modo=Modo.ENSAIO,
                             permissoes=[permissao_efemera(config.url)])
    resultado = {"rotulo": config.rotulo, "url": config.url, "erro": None}
    try:
        guarda.avaliar(Acao.NAVEGAR, config.url).exigir()
        pagina.goto(config.url, timeout=segundos * 1000, wait_until="domcontentloaded")
        _assentar(pagina, segundos)
    except Exception as exc:
        resultado["erro"] = f"{type(exc).__name__}: {exc}"
        return resultado

    try:
        campos, botoes = _coletar(pagina)
        resultado["campos"], resultado["botoes"] = len(campos), len(botoes)
    except Exception:
        resultado["campos"] = resultado["botoes"] = 0
    resultado["formulario"] = _tem_formulario_de_login(pagina)
    resultado["desafio"] = _ha_desafio_humano(pagina)
    resultado["desafio_reprovado"] = _desafio_reprovado(pagina)

    relato = io.StringIO()
    with contextlib.redirect_stdout(relato):
        print(f"MAPA DE {config.rotulo}")
        print(f"Lido em modo ensaio: NAO preenche, NAO clica, NAO autentica.")
        _relatar_tela(pagina, config.rotulo)
        _relatar_estrutura_de_dados(pagina)
    resultado["relato"] = relato.getvalue()
    return resultado


def mapear(alvos=None, *, oculto: bool = False, segundos: int = 30) -> int:
    """Le a tela de entrada de cada portal do .env e grava um mapa por portal.

    Existe para separar o que custa do que nao custa. Escrever adaptador exige
    conhecer a tela, e conhecer a tela nao exige autenticar: a pagina de
    entrada e publica. Este comando le todas de uma vez, sem preencher, sem
    clicar e sem gastar tentativa nem codigo de portal nenhum, e deixa os
    relatos em arquivo para serem lidos com calma.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(INSTRUCAO_INSTALACAO, file=sys.stderr)
        return 2

    from datetime import datetime, timezone

    try:
        escolhidos = alvos_escolhidos(portais_configurados(), alvos)
    except PortalNaoConfigurado as exc:
        print(f"Portal pedido que nao esta no .env: {exc}", file=sys.stderr)
        return 1
    if not escolhidos:
        print("Nenhum portal configurado no .env "
              "(JUSTICA_PORTAL_<TRIBUNAL>_<SISTEMA>_URL).", file=sys.stderr)
        return 1

    print("=" * LARGURA)
    print("MAPA DOS PORTAIS".center(LARGURA))
    print("=" * LARGURA)
    print(f"{len(escolhidos)} portal(is) do .env. Modo ensaio: nao preenche, nao")
    print("clica, nao autentica. Nao gasta tentativa de login nem codigo.\n")

    executavel = os.environ.get("JUSTICA_CHROMIUM") or None
    momento = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    falhas = 0
    with sync_playwright() as p:
        try:
            navegador, pagina = abrir_navegador(p, oculto, executavel)
        except Exception as exc:
            if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
                print("\n" + NAVEGADOR_AUSENTE, file=sys.stderr)
                return 2
            raise
        try:
            for config in escolhidos:
                print(f"  Lendo {config.rotulo}...")
                resultado = _mapear_um(pagina, config, segundos)
                print(f"    {linha_de_resumo(resultado)}")
                if resultado.get("erro"):
                    falhas += 1
                    continue
                arquivo = (pasta_dos_mapas()
                           / f"{config.tribunal}-{config.sistema}-{momento}.txt")
                # Com marca de ordem de byte: o `Get-Content` do PowerShell le
                # UTF-8 sem marca usando a pagina de codigo do sistema, e o mapa
                # chega ao operador com "usuArio" no lugar de "usuario". E o mesmo
                # motivo pelo qual o .env e lido como utf-8-sig.
                arquivo.write_text(resultado["relato"], encoding="utf-8-sig")
                print(f"    Mapa: {arquivo}")
        finally:
            try:
                for aberta in getattr(navegador, "pages", []):
                    try:
                        aberta.close()
                    except Exception:
                        pass
                navegador.close()
            except Exception:
                pass

    print(f"\n  Pronto. Os mapas estao em {pasta_dos_mapas()}")
    print("  Nenhuma tentativa de login foi gasta.")
    return 1 if falhas == len(escolhidos) else 0


def conferir_sessao(
    url: str, tribunal: str, sistema: str, *, oculto: bool = False, segundos: int = 30
) -> int:
    """Diz se a sessao guardada no perfil ainda vale, SEM gastar tentativa.

    Por que existe: cada execucao de `consultar` custa uma tentativa de login
    do teto da conta e um codigo lido no celular, e em 22/09/2026 foram seis
    execucoes num dia so para vencer degraus de UMA tela. Este comando nao
    preenche, nao clica e nao autentica: abre o portal com o perfil que ja
    esta no disco e relata o que aparece. Se a sessao ainda valer, a consulta
    seguinte pode aproveita-la; se nao valer, o relato mostra a tela real, que
    e o que permite escrever a prova de sessao aberta sem adivinhar.

    A conclusao vem rotulada: a AUSENCIA do formulario de login nao prova que
    a sessao esta aberta, so sugere. Prova positiva exige elemento que so
    exista depois da autenticacao, e e isso que o relato procura.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(INSTRUCAO_INSTALACAO, file=sys.stderr)
        return 2

    guarda = GuardaNavegacao(modo=Modo.ENSAIO, permissoes=[permissao_efemera(url)])

    print("=" * LARGURA)
    print("CONFERENCIA DE SESSAO".center(LARGURA))
    print("=" * LARGURA)
    print(f"Portal: {tribunal.upper()} / {sistema}")
    print(f"Endereco: {url}")
    print("NAO preenche, NAO clica, NAO autentica. Nao gasta tentativa nem codigo.\n")

    try:
        guarda.avaliar(Acao.NAVEGAR, url).exigir()
    except NavegacaoBloqueada as exc:
        print(f"  {exc}", file=sys.stderr)
        return 1

    executavel = os.environ.get("JUSTICA_CHROMIUM") or None
    with sync_playwright() as p:
        try:
            navegador, pagina = abrir_navegador(p, oculto, executavel)
        except Exception as exc:
            if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
                print("\n" + NAVEGADOR_AUSENTE, file=sys.stderr)
                return 2
            raise
        try:
            _ir_para(pagina, url, segundos)
            _assentar(pagina, segundos)
            final = pagina.url
            print(f"  Endereco final: {final}")
            try:
                print(f"  Titulo: {pagina.title()!r}")
            except Exception:
                pass

            formulario_de_login = _tem_formulario_de_login(pagina)
            prova_positiva = _ja_autenticado(pagina)
            if _desafio_reprovado(pagina):
                print("  VERIFICACAO HUMANA: presente e JA REPROVOU o navegador.")
            elif _ha_desafio_humano(pagina):
                print("  VERIFICACAO HUMANA: presente, aguardando resposta.")

            situacao, linhas = veredicto_da_sessao(prova_positiva, formulario_de_login)
            print()
            for linha in linhas:
                print(f"  {linha}")

            _relatar_tela(pagina, "TELA ENCONTRADA")
            return situacao
        finally:
            try:
                for aberta in getattr(navegador, "pages", []):
                    try:
                        aberta.close()
                    except Exception:
                        pass
                navegador.close()
            except Exception:
                pass


# Seletores de entrada de cada sistema. TODOS foram LIDOS de tela real, e a
# procedencia de cada bloco esta anotada: seletor adivinhado falha em silencio,
# e em portal que limita tentativa de login o silencio custa acesso.
SELETORES_POR_SISTEMA = {
    # Conferido em campo em 22/09/2026, na autenticacao que funcionou.
    "esaj": {
        "campo_usuario": "#usernameForm",
        "campo_senha": "#passwordForm",
        "campo_senha_oculto": "input[name=password]",
        "botao_entrar": "#pbEntrar",
        "campo_codigo": "#tokenInformado",
        "botao_validar": "#btnEnviarToken",
    },
    # Lido do mapa de 22/09/2026 (eproc.jfrj.jus.br): form#frmLogin com
    # input#txtUsuario, input#pwdSenha e button#sbmEntrar. O segundo fator NAO
    # aparece nesta tela (ha so o link a#lnk2fa), e por isso os campos dele
    # ficaram como palpite ate 02/10/2026, quando a autenticacao do TRF2 passou
    # ponta a ponta: o codigo foi preenchido pelo cofre e o portal respondeu com
    # a tela de selecao de perfil. Confirmados em campo, portanto, e nao mais
    # deduzidos.
    "eproc": {
        "campo_usuario": "#txtUsuario",
        "campo_senha": "#pwdSenha",
        "campo_senha_oculto": "input[name=pwdSenha]",
        "botao_entrar": "#sbmEntrar",
        "campo_codigo": "#txtAcessoCodigo",
        "botao_validar": "#btnValidar",
    },
    # Central do Processo Eletronico do Superior Tribunal de Justica, lida do
    # mapa de 05/10/2026 (cpe.web.stj.jus.br). Aplicacao de pagina unica: a
    # pagina inteira tem TRES identificadores, `div#app`, `input#cpf` e um
    # quadro de telemetria. O campo da senha so se identifica pelo nome, e o
    # botao de entrar nao se identifica de jeito nenhum, dai o alvo por texto.
    #
    # O usuario e o CPF, e nao um nome de usuario. Ha tambem entrada por gov.br
    # e por certificado digital; nenhuma das duas esta escrita aqui, e a de
    # gov.br e a razao de o alvo por texto comparar por igualdade: "Entrar" e
    # "Entrar com gov.br" convivem na mesma tela.
    #
    # Segundo fator: NAO SE SABE. A tela de entrada nao o mostra, como nao
    # mostrava no eproc nem no PJe. Fica vazio, e `achar_opcional` trata vazio
    # como "esta tela nao tem este campo neste portal", em vez de procurar por
    # nada e levantar erro depois de a credencial ja ter sido enviada.
    "cpe": {
        "campo_usuario": "#cpf",
        "campo_senha": "input[name=password]",
        "campo_senha_oculto": "input[name=password]",
        "botao_entrar": "texto=Entrar",
        "campo_codigo": "",
        "botao_validar": "",
    },
    # Lido do mapa de 22/09/2026 (sso.cloud.pje.jus.br, Keycloak do PJe):
    # form#loginForm com input#username, input#password e input#kc-login.
    # Lida em 06/10/2026 na tela de entrada do DCP do Tribunal de Justica do
    # Rio de Janeiro, em `www3.tjrj.jus.br/idserverjus-front/#/login`. Quem
    # autentica nao e o DCP: e o IdServerJus, o controle de acesso unico do
    # tribunal, e por isso esta tela nao se parece com nenhuma das outras.
    #
    # O botao "Entrar" NAO tem identificador, entao vai pelo texto. A
    # comparacao e exata, e aqui isso basta: os outros botoes da tela sao
    # "Esqueci Minha Senha", "Libras", "Voz" e "+ Acessibilidade", e nenhum
    # comeca por "Entrar".
    #
    # Sem segundo fator. O cofre confirma, a tela confirma, e por isso os dois
    # campos de codigo ficam vazios. Se um dia a tela passar a pedir, o
    # comando relata o campo que achou em vez de dizer que ela nao apareceu.
    "dcp": {
        "campo_usuario": "#usuario",
        "campo_senha": "#senha",
        "campo_senha_oculto": "#senha",
        "botao_entrar": "texto=Entrar",
        "campo_codigo": SEM_SEGUNDO_FATOR,
        "botao_validar": "",
    },
    # O segundo fator nao aparece na tela de entrada.
    "pje": {
        "campo_usuario": "#username",
        "campo_senha": "#password",
        # [Inferencia] O mapa mostra o campo pelo id, nao pelo tipo. Este
        # seletor e so a rede de seguranca de quando o id falha, e por isso
        # fica preso ao formulario que o mapa mostrou.
        "campo_senha_oculto": "#loginForm input[type=password]",
        "botao_entrar": "#kc-login",
        # Lidos da tela de segundo fator do PJe do Rio em 22/09/2026, depois de
        # a credencial ser aceita: um campo so, `#otp`, com o rotulo "Entre no
        # seu aplicativo de autenticacao", e o mesmo `#kc-login` do login,
        # agora escrito "Validar". O identificador do botao se repete porque e
        # outra tela do mesmo Keycloak, e nao um engano.
        "campo_codigo": "#otp",
        "botao_validar": "#kc-login",
    },
}


# Familias de TELA DE LOGIN, que nao sao a mesma coisa que sistema.
#
# A tabela por sistema acima presumia que eproc tem a tela do eproc e PJe tem a
# do PJe. O eproc do Rio desmentiu isso em 05/10/2026: ele nao mostra a propria
# tela de login, redireciona para um Keycloak em `eproc-sso.tjrj.jus.br`, com
# `#username`, `#password` e `#kc-login`, os MESMOS identificadores do PJe. O
# endereco de retorno aponta para `sso.cloud.pje.jus.br`, o que explica a
# coincidencia: e a mesma infraestrutura de autenticacao do Conselho Nacional
# de Justica.
#
# Por isso a escolha final dos seletores nao pode sair so do nome do sistema.
# Ela sai da TELA, quando a tela desmente a configuracao.
FAMILIAS_DE_LOGIN = (
    {
        "nome": "eproc",
        "campo_usuario": "#txtUsuario",
        "campo_senha": "#pwdSenha",
        "campo_senha_oculto": "input[name=pwdSenha]",
        "botao_entrar": "#sbmEntrar",
        "campo_codigo": "#txtAcessoCodigo",
        "botao_validar": "#btnValidar",
    },
    {
        "nome": "stj-cpe",
        "campo_usuario": "#cpf",
        "campo_senha": "input[name=password]",
        "campo_senha_oculto": "input[name=password]",
        "botao_entrar": "texto=Entrar",
        "campo_codigo": "",
        "botao_validar": "",
    },
    {
        # Controle de acesso unico do Tribunal de Justica do Rio de Janeiro.
        # Entra nas familias porque o DCP nao e o unico servico atras dele: o
        # portal de servicos manda para ca com `sgSist` diferente, e a tela e
        # a mesma.
        "nome": "idserverjus",
        "campo_usuario": "#usuario",
        "campo_senha": "#senha",
        "campo_senha_oculto": "#senha",
        "botao_entrar": "texto=Entrar",
        "campo_codigo": SEM_SEGUNDO_FATOR,
        "botao_validar": "",
    },
    {
        "nome": "keycloak",
        "campo_usuario": "#username",
        # ONDE SE DIGITA: o campo visivel. Ele nao pode ser procurado por
        # `input[type=password]`, porque a tela traz o olhinho de mostrar a
        # senha, que troca o tipo para `text`. Lido assim na tela real do eproc
        # do Rio em 05/10/2026.
        "campo_senha": "#password",
        # O QUE E ENVIADO: o campo que o formulario POSTA, e quem posta e o
        # `name`, nunca o `id`. No eproc do Rio os dois sao o mesmo elemento,
        # porque a tela padrao do Keycloak traz `id` e `name` no mesmo campo, e
        # por isso `#password` bastava.
        #
        # O eproc de Sao Paulo desmentiu isso em 24/11/2026: a tela de
        # `sso.tjsp.jus.br` traz DOIS campos de senha no mesmo formulario, um
        # oculto com `name=password` e SEM id, e um visivel com `id=password` e
        # SEM name. O visivel e mascara; quem chega ao servidor e o oculto.
        #
        # Isto nao e detalhe de seletor. A conferencia que antecede o clique le
        # justamente este campo para abortar de graca quando a senha nao chegou
        # ao que vai ser enviado. Apontada para a mascara, ela encontraria a
        # senha digitada e mandaria seguir, e a credencial unica da banca
        # gastaria uma tentativa para receber de volta "preencha o campo".
        "campo_senha_oculto": "input[name=password]",
        "botao_entrar": "#kc-login",
        "campo_codigo": "#otp",
        "botao_validar": "#kc-login",
    },
)


def familia_da_tela(pagina) -> Optional[dict]:
    """Qual familia de tela de login esta na tela agora, se alguma.

    Decide pelo campo de usuario VISIVEL, e nao pela presenca no documento: a
    tela de um portal pode conter restos da outra, e e o que esta na frente da
    pessoa que vale.
    """
    for familia in FAMILIAS_DE_LOGIN:
        if elemento_visivel(pagina, familia["campo_usuario"]) is not None:
            return familia
    return None


def sistema_tem_seletores(sistema: str) -> bool:
    """Se a tela de entrada deste sistema ja foi lida e registrada aqui."""
    return (sistema or "").lower().strip() in SELETORES_POR_SISTEMA


def seletores_do_sistema(sistema: str) -> dict:
    """Seletores de entrada do sistema, ou os do eproc quando nao ha tabela.

    O eproc e o padrao historico do comando; manter esse desfecho evita que um
    sistema novo apareca sem seletor nenhum e o comando quebre por dentro.

    O desfecho e seguro e MENTE no relato, e por isso quem chama tem de avisar
    (ver `sistema_tem_seletores`). Procurar `#txtUsuario` num portal que nunca
    foi lido termina em "campo de usuario nao encontrado", que manda o operador
    procurar seletor que mudou quando nunca houve seletor nenhum.
    """
    return dict(SELETORES_POR_SISTEMA.get((sistema or "").lower().strip(),
                                          SELETORES_POR_SISTEMA["eproc"]))


def completar_seletores(args) -> None:
    """Preenche os seletores que o operador nao passou, pelo sistema.

    O que vem na linha de comando tem precedencia sempre: a tabela e
    conveniencia, nao autoridade. Portal muda de tela sem avisar, e o operador
    precisa poder corrigir na hora, sem esperar codigo novo.
    """
    padroes = seletores_do_sistema(getattr(args, "sistema", ""))
    for nome, valor in padroes.items():
        if getattr(args, nome, "ausente") is None and valor is not None:
            setattr(args, nome, valor)




def _consulta_publica_do_esaj(pagina, guarda, numero, segundos) -> int:
    """A consulta publica do e-SAJ do Tribunal de Justica de Sao Paulo.

    NAO RECEBE ENDERECO, e isso e deliberado: as telas dos dois graus sao
    fixas no codigo desde setembro e publicas, medido em 30/11/2026. Exigir
    chave do `.env` faria a consulta gratuita depender de configuracao que
    ela nao usa.

    O CONTEUDO NAO VAI PARA A TELA DO TERMINAL, pelo mesmo motivo dos demais:
    saida de terminal e colada em conversa, e a pagina do processo traz
    partes, advogados e movimentacao.
    """
    from .esaj import ConsultaESAJIndisponivel, buscar_publico, conferir_o_processo

    try:
        final = buscar_publico(pagina, guarda, numero, segundos)
        conferir_o_processo(pagina, numero)
    except ConsultaESAJIndisponivel as exc:
        print(f"  [PAROU] {exc}", file=sys.stderr)
        _relatar_tela(pagina, "TELA ONDE PAROU")
        return 1

    print(f"  Endereco: {endereco_sem_dado(final, 110)}")
    print(f"  Grau: {numero.grau}o, deduzido do proprio numero.")
    print("  A pagina abriu, e o numero nela confere com o pedido.")
    try:
        texto = pagina.inner_text("body") or ""
    except Exception:
        texto = ""
    print(f"  Caracteres na pagina: {len(texto)}")
    print("  O TEOR nao e impresso aqui, de proposito: esta saida e colada em")
    print("  conversa, e a pagina traz partes, advogados e movimentacao.")
    return 0

def _consulta_publica_do_portal_de_servicos(pagina, guarda, numero, url,
                                            segundos) -> int:
    """A consulta publica do Portal de Servicos do Rio de Janeiro.

    Separada em funcao propria, como as consultas autenticadas ja sao: a
    consulta virou uma funcao aninhada de novecentas e noventa e sete linhas
    uma vez, e foi partida em uma por portal justamente para nao repetir.

    O CONTEUDO NAO VAI PARA A TELA DO TERMINAL. Saida de terminal e colada em
    conversa, e o que esta ficha traz, partes, advogados, assunto e
    movimentacao, e dado de processo. O relato diz a FORMA e o endereco; o
    teor sai pela ferramenta do conector, para quem pediu.
    """
    from .dcp import ConsultaIndisponivel
    from .dcp import buscar_publico as buscar_publico_dcp

    try:
        final = buscar_publico_dcp(pagina, guarda, numero, url, segundos)
    except ConsultaIndisponivel as exc:
        print(f"  [PAROU] {exc}", file=sys.stderr)
        return 1

    print(f"  Endereco: {endereco_sem_dado(final, 110)}")
    print("  A ficha abriu, e o numero nela confere com o pedido.")
    try:
        texto = pagina.inner_text("body") or ""
    except Exception:
        texto = ""
    print(f"  Caracteres na ficha: {len(texto)}")
    print("  O TEOR nao e impresso aqui, de proposito: esta saida e colada em")
    print("  conversa, e a ficha traz partes, advogados e movimentacao.")
    print("  Use a ferramenta do conector para receber o conteudo.")
    return 0

# Um adaptador por portal, como no resto do projeto. O Portal de Servicos
# entrou em 30/11/2026: ate entao toda consulta nele gastava uma autenticacao
# da conta do escritorio, mesmo quando a tela publica bastava, e ele e o
# portal MAIS usado pela banca.
#
# FICA NO MODULO, e nao dentro da funcao, desde 30/11/2026: a habilidade que o
# plugin distribui AFIRMA ao advogado quais portais tem consulta gratuita, e a
# guarda daquele texto le esta tupla para conferir a afirmacao. Dentro da
# funcao ela so era alcancavel lendo o codigo-fonte como texto, que e
# justamente o tipo de conferencia que passa pelo motivo errado.
SISTEMAS_COM_CONSULTA_PUBLICA = ("pje", "dcp", "esaj")


def consulta_publica(tribunal: str, sistema: str, numero_processo: str, url: str,
                     *, oculto: bool = False, segundos: int = 30) -> int:
    """Consulta o processo na tela publica do portal, SEM autenticar.

    Existe por um motivo de custo, nao de conveniencia: a sessao do PJe nao
    sobrevive ao fechamento do navegador, entao toda consulta autenticada
    custa uma tentativa do teto da conta e um codigo lido no aplicativo. Para
    processo que nao corre em segredo, a tela publica responde a mesma
    pergunta por zero.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(INSTRUCAO_INSTALACAO, file=sys.stderr)
        return 2

    from .core.cnj import NumeroCNJInvalido, parse_numero
    from .pje import ConsultaPJeIndisponivel, buscar_publico, linhas_do_resultado

    escolhido = (sistema or "").lower().strip()
    if escolhido not in SISTEMAS_COM_CONSULTA_PUBLICA:
        print(f"  [NAO IMPLEMENTADO] Consulta publica escrita para "
              f"{', '.join(SISTEMAS_COM_CONSULTA_PUBLICA)}, nao para "
              f"{sistema!r}.", file=sys.stderr)
        return 1
    try:
        numero = parse_numero(numero_processo)
    except NumeroCNJInvalido as exc:
        print(f"  {exc}", file=sys.stderr)
        return 1

    guarda = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[])
    print("=" * LARGURA)
    print("CONSULTA PUBLICA".center(LARGURA))
    print("=" * LARGURA)
    print(f"Portal: {tribunal.upper()} / {sistema}")
    print(f"Processo: {numero.formatado}")
    print("Sem login: nao gasta tentativa nem codigo. Somente leitura.\n")

    executavel = os.environ.get("JUSTICA_CHROMIUM") or None
    with sync_playwright() as p:
        try:
            navegador, pagina = abrir_navegador(p, oculto, executavel)
        except Exception as exc:
            if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
                print("\n" + NAVEGADOR_AUSENTE, file=sys.stderr)
                return 2
            raise
        if escolhido == "dcp":
            return _consulta_publica_do_portal_de_servicos(
                pagina, guarda, numero, url, segundos)
        if escolhido == "esaj":
            return _consulta_publica_do_esaj(pagina, guarda, numero, segundos)
        try:
            try:
                final = buscar_publico(pagina, guarda, numero, url, segundos)
            except ConsultaPJeIndisponivel as exc:
                print(f"  [PAROU] {exc}", file=sys.stderr)
                _relatar_tela(pagina, "TELA ONDE PAROU")
                return 1

            print(f"  Endereco: {final}")
            achadas = linhas_do_resultado(pagina)
            print(f"  Linhas na tabela de resultados: {achadas}")

            # O recado do portal separa duas coisas opostas: "nao encontrei" e
            # "nao entendi o que voce digitou". Sem ele, a consulta vazia parecia
            # sempre a primeira, e um defeito nosso passaria por resposta.
            recados = _mensagens_de_erro(pagina)
            if recados:
                print("  O portal disse:")
                for recado in recados:
                    print(f"    {recado}")
            if not achadas and not recados:
                print("  Nenhum resultado e nenhum recado na tela. Pode ser processo")
                print("  em segredo de justica, numero de outro tribunal, ou a busca")
                print("  nao ter chegado a rodar.")
            # O teor NAO vai para a tela: o relato mostra a forma, e o conteudo
            # sera gravado em arquivo quando a extracao for escrita a partir
            # desta estrutura, como se fez no e-SAJ.
            _relatar_tela(pagina, "TELA DE RESULTADO")
            _relatar_estrutura_de_dados(pagina)
            print("\n  RELATO DA TRAVA:")
            for linha in guarda.relato():
                print(f"    {linha}")
            return 0
        finally:
            try:
                for aberta in getattr(navegador, "pages", []):
                    try:
                        aberta.close()
                    except Exception:
                        pass
                navegador.close()
            except Exception:
                pass


def mostrar_ambiente() -> int:
    """Diz ONDE o programa procura a configuracao e O QUE encontrou la.

    Nasceu de uma perda de tempo evitavel em 22/09/2026: o comando de mapear
    listou cinco portais lidos do `.env` e, meia hora depois, o de autenticar
    disse que nao havia portal nenhum. Sem saber em que arquivo o programa
    estava olhando, nao havia como decidir entre arquivo errado, arquivo
    movido, codificacao ilegivel e nome de chave com caractere invisivel.

    Nao imprime valor nenhum: so nomes de chave, caminhos e contagens.
    """
    from .core.acesso import rotulos_no_ambiente
    from .core.config import carregar_env, codificacao_do_env, raiz_do_pacote

    arquivo = raiz_do_pacote() / ".env"
    print("=" * LARGURA)
    print("AMBIENTE DO PROGRAMA".center(LARGURA))
    print("=" * LARGURA)
    print("Nenhum valor e impresso aqui: so nomes de chave e caminhos.\n")
    # A VERSAO VEM PRIMEIRO. Em 26/10/2026 a pasta de trabalho rodava a 0.9.3
    # enquanto a Area de Trabalho ja tinha a 0.9.4, e descobrir isso exigiu um
    # comando que inspecionava atributos do codigo-fonte. O caminho entra ao
    # lado porque e ele que separa "a versao esta velha" de "ha duas
    # instalacoes e voce atualizou a outra", que foi o caso real.
    from .core.versao import onde_esta_o_codigo, versao_instalada

    print(f"  Versao instalada: {versao_instalada()}")
    print(f"  Codigo rodando de:\n    {onde_esta_o_codigo()}\n")
    print(f"  O programa procura a configuracao em:\n    {arquivo}")

    if not arquivo.is_file():
        print("\n  ESTE ARQUIVO NAO EXISTE.")
        vizinhos = sorted(
            a.name for a in arquivo.parent.iterdir()
            if a.is_file() and a.name.lower().startswith(".env")
        ) if arquivo.parent.is_dir() else []
        if vizinhos:
            print("  Ha, na mesma pasta, arquivos de nome parecido:")
            for vizinho in vizinhos:
                print(f"    {vizinho}")
            print("  Um deles pode ser o seu, com o nome trocado.")
        else:
            print("  E nao ha nenhum arquivo de nome parecido na pasta.")
    else:
        try:
            tamanho = arquivo.stat().st_size
        except OSError:
            tamanho = -1
        print(f"  Existe, com {tamanho} byte(s).")
        if tamanho == 0:
            print("  ESTA VAZIO. Foi o que aconteceu em 22/09/2026, quando uma")
            print("  edicao esvaziou o arquivo e o programa passou a nao enxergar")
            print("  portal nenhum, sem nada na tela explicando por que.")
        print(f"  Codificacao que serve para le-lo: {codificacao_do_env(arquivo)}")

    lidas = carregar_env()
    # TODAS as chaves lidas, e nao so as `JUSTICA_*`. Ate 22/10/2026 este
    # relato filtrava por esse prefixo, e com isso escondia `DATAJUD_API_KEY`,
    # que e a credencial da base nacional e nao carrega o prefixo. O advogado
    # acrescentou a chave ao arquivo, que cresceu 71 bytes, rodou este comando
    # e viu as mesmas 14 chaves de antes, como se nada tivesse sido escrito.
    # Concluimos os dois que a chave nao estava sendo lida; ela estava.
    #
    # Um comando que existe para responder "por que o programa nao enxerga o
    # que eu escrevi" nao pode ter uma lista com filtro escondido.
    print(f"\n  CHAVES LIDAS DO ARQUIVO ({len(lidas)}):")
    for chave in sorted(lidas):
        print(f"    {chave}")
    if not lidas:
        print("    (nenhuma)")

    # O ARQUIVO PODE ESTAR CERTO E O PROGRAMA USAR OUTRA COISA. Ambiente
    # explicito vence arquivo, de proposito, e isso e invisivel: a chave esta
    # la, com o valor certo, e mesmo assim a chamada sai com outro valor e
    # volta 401. Sem esta secao nao havia como ver a diferenca.
    from .core.config import sobrescritas_pelo_ambiente

    vencidas = sobrescritas_pelo_ambiente()
    if vencidas:
        print(f"\n  CHAVES EM QUE O AMBIENTE VENCEU O ARQUIVO ({len(vencidas)}):")
        for chave, no_arquivo, no_ambiente, aviso in vencidas:
            print(f"    {chave}: arquivo com {no_arquivo} caractere(s), "
                  f"ambiente com {no_ambiente}")
            if aviso:
                print(f"      ATENCAO: {aviso}")
        print("  O valor que o programa usa e o do AMBIENTE, nao o do arquivo.")
        print("  Nenhum valor e mostrado, so o comprimento de cada um.")

    from .core.config import linhas_descartadas

    descartadas = linhas_descartadas()
    if descartadas:
        print(f"\n  LINHAS QUE NAO VIRARAM CHAVE ({len(descartadas)}):")
        for numero, chave, motivo in descartadas:
            print(f"    linha {numero}: {chave or '(sem nome)'} -- {motivo}")
        print("  Nenhum valor e mostrado. Comentario e linha em branco nao")
        print("  entram nesta lista: sao proposito, nao descarte.")

    from .core.config import pasta_das_copias_do_env

    copias = sorted(pasta_das_copias_do_env().glob("env-*.txt"))
    if copias:
        print(f"\n  COPIAS DE SEGURANCA DA CONFIGURACAO ({len(copias)}), a mais nova primeiro:")
        for copia in reversed(copias[-3:]):
            print(f"    {copia}")
        print("  Para repor, copie o conteudo da mais recente para o .env.")

    rotulos = rotulos_no_ambiente()
    print(f"\n  PORTAIS QUE O PROGRAMA ENXERGA ({len(rotulos)}):")
    for rotulo in rotulos:
        print(f"    {rotulo}")
    if not rotulos:
        print("    (nenhum)")
    return 0 if rotulos else 1


def repor_config(*, confirmar: bool = False, copia: Optional[str] = None) -> int:
    """Repoe o `.env` a partir da copia de seguranca mais recente.

    Existe por causa de 22/10/2026, e o caso merece ficar escrito porque o
    defeito foi de desenho, nao de quem digitou.

    O guia de instalacao mandava conferir `Test-Path .env` e, SE o arquivo ja
    existisse, NAO rodar a linha seguinte. Quer dizer: a protecao era o leitor
    ler um aviso e decidir nao executar um comando que estava ali, pronto, na
    linha de baixo. O advogado rodou as duas, como qualquer pessoa que segue
    uma lista faria, e `copy .env.example .env` apagou a configuracao de
    verdade: sete portais, perfis e pasta de copias viraram o arquivo de
    exemplo. Protecao que depende de alguem nao fazer o que a lista manda nao
    e protecao.

    A reposicao existia, e funcionou: `guardar_copia_do_env` tinha a copia do
    dia, gravada duas horas e meia antes. Mas custou seis comandos, uma data
    para substituir na mao (substituida errada na primeira tentativa, de novo
    por minha causa) e a leitura de uma listagem. Nada disso e trabalho de
    quem perdeu a configuracao; e trabalho que o programa devia fazer.

    Sem `--confirmar` nao toca em nada: diz qual copia usaria e o que ela tem.
    Com `--confirmar`, guarda o `.env` atual antes de substituir, porque pode
    haver nele algo escrito depois da ultima copia.
    """
    from .core.config import pasta_das_copias_do_env, raiz_do_pacote

    arquivo = raiz_do_pacote() / ".env"
    copias = sorted(pasta_das_copias_do_env().glob("env-*.txt"))
    print("=" * LARGURA)
    print("REPOR A CONFIGURACAO".center(LARGURA))
    print("=" * LARGURA)

    if not copias:
        print("\n  Nao ha copia de seguranca nenhuma para repor.")
        print(f"  Elas sao gravadas em {pasta_das_copias_do_env()}, uma por dia,")
        print("  toda vez que o programa le o .env. Se a pasta esta vazia, o")
        print("  programa nunca leu uma configuracao nesta maquina.")
        return 1

    if copia:
        escolhida = pasta_das_copias_do_env() / copia
        if not escolhida.is_file():
            print(f"\n  A copia {copia!r} nao existe. As que existem:")
            for c in reversed(copias):
                print(f"    {c.name}")
            return 1
    else:
        escolhida = copias[-1]

    atual = arquivo.stat().st_size if arquivo.is_file() else None
    print(f"\n  Configuracao atual: {arquivo}")
    if atual is None:
        print("    NAO EXISTE.")
    else:
        print(f"    {atual} byte(s).")
    print(f"\n  Copia a repor: {escolhida.name}")
    print(f"    {escolhida.stat().st_size} byte(s), de {escolhida.parent}")

    # O .env pode ser MAIS NOVO que a copia escolhida, e foi o que apareceu na
    # primeira vez que este comando rodou em campo, em 22/10/2026: a copia do
    # dia era das 10:14 e o arquivo tinha sido editado as 12:43, com uma chave
    # nova. Repor, ali, teria jogado fora a edicao. O arquivo guardado salva a
    # situacao, mas descobrir isso DEPOIS e trabalho a toa; o comando sabia dos
    # dois horarios e nao disse nada.
    if atual is not None:
        try:
            quando_o_env = arquivo.stat().st_mtime
            quando_a_copia = escolhida.stat().st_mtime
        except OSError:
            quando_o_env = quando_a_copia = None
        if quando_o_env and quando_a_copia and quando_o_env > quando_a_copia:
            from datetime import datetime

            def _momento(instante):
                return datetime.fromtimestamp(instante).strftime("%d/%m/%Y %H:%M")

            print(f"\n  ATENCAO: o .env atual e MAIS NOVO que esta copia.")
            print(f"    .env   : {_momento(quando_o_env)}")
            print(f"    copia  : {_momento(quando_a_copia)}")
            print("  O que foi escrito no arquivo depois da copia NAO esta nela,")
            print("  e repor o substitui. Confira se e isso mesmo que voce quer.")
            print("  (O .env atual e guardado antes de ser substituido.)")

    if len(copias) > 1:
        print(f"\n  Ha {len(copias)} copias. As outras, da mais nova para a mais velha:")
        for c in reversed([c for c in copias if c != escolhida][-5:]):
            print(f"    {c.name}  ({c.stat().st_size} byte(s))")
        print("  Para usar outra, repita com --copia <nome do arquivo>.")

    if not confirmar:
        print("\n  ENSAIO: nada foi alterado. Repita com --confirmar para repor.")
        return 0

    if arquivo.is_file():
        from datetime import datetime

        marca_do_tempo = datetime.now().strftime("%Y%m%d-%H%M%S")
        guardado = arquivo.with_name(f".env.substituido-{marca_do_tempo}")
        guardado.write_bytes(arquivo.read_bytes())
        print(f"\n  O .env que estava ali foi guardado em {guardado.name}.")

    arquivo.write_bytes(escolhida.read_bytes())
    print(f"  Reposto: {arquivo} agora tem {arquivo.stat().st_size} byte(s).")
    print("\n  Confira com: justica-portal ambiente")
    return 0


def _quando_tocado(pasta) -> Optional[float]:
    """Quando o arquivo mais novo da pasta foi escrito."""
    mais_novo = None
    try:
        for arquivo in pasta.iterdir():
            if not arquivo.is_file():
                continue
            quando = arquivo.stat().st_mtime
            if mais_novo is None or quando > mais_novo:
                mais_novo = quando
    except OSError:
        return None
    if mais_novo is None:
        try:
            return pasta.stat().st_mtime
        except OSError:
            return None
    return mais_novo


DIAS_PADRAO_DA_LIMPEZA = 30


def limpar_leituras(*, dias: int = DIAS_PADRAO_DA_LIMPEZA,
                    confirmar: bool = False) -> int:
    """Mostra o que ha na pasta de leituras e apaga o que passou do prazo.

    A pasta de leituras guarda os autos lidos SEM GUARDAR: ficam na maquina,
    fora do Google Drive, nao entram no indice e nao servem a mais ninguem.
    Ninguem vai apagar aquilo por conta propria, e processo grande passa de
    sessenta megabytes. Sem este comando, o disco enche em silencio.

    Sem `--confirmar` nao apaga nada. A pasta e de arquivo de processo, e
    apagar por engano ali e estrago que nenhum comando desfaz. O acervo da
    banca NAO e tocado aqui, em hipotese alguma: este comando so enxerga a
    pasta de leituras.
    """
    import shutil
    import time as _tempo

    from .core.acervo import pasta_de_leituras, processos_guardados

    raiz = pasta_de_leituras()
    print("=" * LARGURA)
    print("PASTA DE LEITURAS".center(LARGURA))
    print("=" * LARGURA)
    print(f"Pasta: {raiz}")
    print("Ela guarda os autos lidos SEM GUARDAR. O acervo da banca nao e "
          "tocado aqui.")
    if not raiz.is_dir():
        print("\n  A pasta nao existe. Nada a fazer.")
        return 0

    anterior = os.environ.get("JUSTICA_PASTA_COPIAS")
    os.environ["JUSTICA_PASTA_COPIAS"] = str(raiz)
    try:
        achados = processos_guardados()
    finally:
        if anterior is None:
            os.environ.pop("JUSTICA_PASTA_COPIAS", None)
        else:
            os.environ["JUSTICA_PASTA_COPIAS"] = anterior

    if not achados:
        print("\n  Nenhum processo lido sem guardar. Nada a fazer.")
        return 0

    limite = _tempo.time() - max(0, int(dias)) * 86400
    total_bytes = sum(p["bytes"] for p in achados)
    velhos: list = []
    print(f"\n  {len(achados)} processo(s), {total_bytes / 1_048_576:.1f} MB "
          "no total.")
    print(f"  Prazo: apagar o que nao e tocado ha mais de {dias} dia(s).\n")
    for processo in achados:
        pasta = raiz / processo["digitos"]
        # A idade sai do ARQUIVO mais novo da pasta, e nao da pasta. A data da
        # pasta nao muda quando um arquivo dentro dela e reescrito, e usa-la
        # apagaria copia recente por causa de uma pasta antiga. E o mesmo
        # criterio da listagem, de proposito: dois criterios diferentes para a
        # mesma pergunta davam respostas diferentes.
        tocado = _quando_tocado(pasta)
        if tocado is None:
            continue
        idade = int((_tempo.time() - tocado) / 86400)
        marca = "APAGAR" if tocado < limite else "manter"
        if tocado < limite:
            velhos.append(pasta)
        print(f"    [{marca}] {processo['numero']}  "
              f"{processo['bytes'] / 1_048_576:.1f} MB, {idade} dia(s)")

    if not velhos:
        print("\n  Nada passou do prazo.")
        return 0
    if not confirmar:
        print(f"\n  ENSAIO: nada foi apagado. {len(velhos)} pasta(s) seriam "
              "removidas.")
        print("  Para aplicar, repita com --confirmar.")
        return 0

    apagadas = 0
    for pasta in velhos:
        try:
            shutil.rmtree(pasta)
            apagadas += 1
        except OSError as exc:
            print(f"    Nao consegui apagar {pasta.name}: {type(exc).__name__}.")
    print(f"\n  {apagadas} pasta(s) removida(s) da pasta de leituras.")
    return 0


def reindexar(numero_bruto: str, *, confirmar: bool = False) -> int:
    """Refaz o indice de folhas de um processo a partir dos arquivos na pasta.

    Sem `--confirmar` nao toca em nada: mostra o que faria. A pasta e do
    escritorio e os arquivos sao copias de processo; apagar por engano ali e
    estrago que nao se desfaz com um comando.
    """
    from .core.acervo import (
        aplicar_reindexacao, carregar_indice, cobertura_do_acervo,
        planejar_reindexacao, relatar_a_cobertura,
    )
    from .core.cnj import parse_numero

    try:
        numero = parse_numero(numero_bruto)
    except ValueError as exc:
        print(f"Numero de processo invalido: {exc}", file=sys.stderr)
        return 1

    from pathlib import Path

    indice = carregar_indice(numero.apenas_digitos, numero.formatado)
    print("=" * LARGURA)
    print("REINDEXACAO DO ACERVO".center(LARGURA))
    print("=" * LARGURA)
    print(f"Processo: {numero.formatado}")
    print(f"Pasta: {indice.pasta}")
    if not indice.pasta.is_dir():
        print("\n  A pasta nao existe. Nada a fazer.", file=sys.stderr)
        return 1

    print(f"Indice atual: {len(indice.itens)} item(ns), {indice.ultima_folha} folha(s).")
    # A lista do que ESTA la, e nao so do que vai ficar. Sem as duas, nao da
    # para ver que a ordem mudou: em 25/10/2026 uma integra de tres partes
    # trocou de ordem no ensaio e o total continuou o mesmo, 2237 folhas, o
    # que escondeu a troca.
    if indice.itens:
        print("\n  COMO O INDICE ESTA:")
        for item in indice.itens:
            faixa = (f"fls. {item.folha_inicial}/{item.folha_final}"
                     if item.folha_inicial else "folhas nao contadas")
            print(f"    {Path(item.arquivo).name}  {faixa}  [{item.tipo}]")
    print()
    plano = planejar_reindexacao(indice)

    if plano["apagar"]:
        print("  REPETIDOS (mesmo conteudo, byte a byte):")
        for repetido in plano["apagar"]:
            print(f"    {repetido['arquivo'].name}")
            print(f"      identico a {repetido['igual_a'].name}, que fica")
    print("  COMO O INDICE VAI FICAR:")
    for item in plano["manter"]:
        faixa = (f"fls. {item['folha_inicial']}/{item['folha_final']}"
                 if item["folha_inicial"] else "folhas nao contadas")
        print(f"    {item['arquivo'].name}  {faixa}  [{item['tipo']}]")
    print(f"\n  Total: {plano['total']} folha(s).")

    # A COBERTURA, em paginas do processo. O total acima conta folha de acervo,
    # que e sequencia de chegada: ele nao sabe se duas pecas cobrem a mesma
    # pagina dos autos nem se falta pagina no meio. Ver `cobertura_do_acervo`:
    # esta conta foi feita a mao em 20/10/2026 e achou 264 folhas repetidas e
    # 26 paginas ausentes numa pasta que se apresentava como 624 folhas.
    print()
    for linha in relatar_a_cobertura(cobertura_do_acervo(indice)):
        print(f"  {linha}")

    if not confirmar:
        print("\n  ENSAIO: nada foi alterado. Para aplicar, repita com --confirmar.")
        return 0

    print()
    for linha in aplicar_reindexacao(indice, plano, apagar_repetidos=True):
        print(f"  {linha}")
    return 0


def pasta_dos_mapas() -> "Path":
    """Onde ficam os relatos de tela dos portais, um arquivo por leitura."""
    from pathlib import Path as _P

    from .core.estado import diretorio_estado

    destino = _P(diretorio_estado()) / "mapas"
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def alvos_escolhidos(configs: list, alvos: Optional[list[str]]) -> list:
    """Filtra os portais pedidos na linha de comando, no formato TRIBUNAL/sistema.

    Sem `alvos`, devolve todos os configurados. Um alvo que nao existe no .env
    NAO e ignorado em silencio: quem digitou errado precisa saber, senao acha
    que o portal foi lido quando nao foi.
    """
    if not alvos:
        return list(configs)
    escolhidos, faltando = [], []
    for alvo in alvos:
        tribunal, _, sistema = alvo.partition("/")
        achado = [c for c in configs
                  if c.tribunal.upper() == tribunal.upper().strip()
                  and (not sistema or c.sistema.lower() == sistema.lower().strip())]
        if not achado:
            faltando.append(alvo)
            continue
        escolhidos.extend(a for a in achado if a not in escolhidos)
    if faltando:
        raise PortalNaoConfigurado(", ".join(faltando), "nao esta no .env")
    return escolhidos


def linha_de_resumo(resultado: dict) -> str:
    """Uma linha por portal, para o operador ver o essencial sem abrir arquivo."""
    if resultado.get("erro"):
        return f"{resultado['rotulo']}: NAO ABRIU ({resultado['erro']})"
    partes = [f"{resultado['rotulo']}:"]
    if resultado.get("desafio_reprovado"):
        partes.append("verificacao humana JA REPROVOU o navegador")
    elif resultado.get("desafio"):
        partes.append("verificacao humana presente")
    else:
        partes.append("sem verificacao humana")
    partes.append("com formulario de login" if resultado.get("formulario")
                  else "sem formulario de login")
    partes.append(f"{resultado.get('campos', 0)} campos, {resultado.get('botoes', 0)} botoes")
    return " ".join(partes)


SESSAO_ABERTA, SESSAO_FECHADA, SESSAO_INDEFINIDA = 0, 1, 3


def veredicto_da_sessao(
    prova_positiva: bool, formulario_de_login: bool
) -> tuple[int, list[str]]:
    """Traduz o que se viu na tela em veredicto, com o rotulo certo.

    A ausencia do formulario de login NAO prova sessao aberta: o portal pode
    ter devolvido uma tela de erro, de manutencao ou de escolha de perfil.
    Concluir por ausencia aqui levaria a consulta a seguir como autenticada
    quando nao esta, e o preco disso e uma tentativa do teto da conta.
    """
    if prova_positiva:
        return SESSAO_ABERTA, [
            "SESSAO ABERTA (prova positiva na tela).",
            "A consulta pode aproveitar esta sessao sem novo codigo.",
        ]
    if formulario_de_login:
        return SESSAO_FECHADA, [
            "SESSAO FECHADA: o portal mostrou o formulario de login.",
            "A proxima consulta vai pedir credencial e codigo.",
        ]
    return SESSAO_INDEFINIDA, [
        "INDEFINIDO: nao ha formulario de login, mas tambem nao ha prova",
        "positiva de sessao aberta. Ausencia de formulario NAO e prova: o",
        "relato abaixo mostra a tela real para que a prova seja escrita a",
        "partir dela, e nao adivinhada.",
    ]


def _tem_formulario_de_login(pagina) -> bool:
    """Diz se ha campo de senha visivel na tela: e o formulario de login.

    Campo de senha e a marca mais estavel do formulario de login, porque o
    identificador muda de portal para portal e o tipo nao muda.
    """
    try:
        campos, _ = _coletar(pagina)
    except Exception:
        return False
    return any(c.e_senha and c.na_tela for c in campos)


# Quanto tempo dar para a tela de login sumir depois do envio da credencial.
ESPERA_PARA_SAIR_DO_LOGIN = 12


def esperar_sair_do_login(pagina, segundos: int = ESPERA_PARA_SAIR_DO_LOGIN) -> bool:
    """Espera, com teto, o formulario de login sair da tela. Diz se saiu.

    Aplicacao de pagina unica troca de rota sem recarregar, e nessa troca o
    formulario antigo fica no documento por um instante enquanto a tela nova e
    montada. Olhar uma vez so, logo apos o clique, pega justamente esse
    instante.

    Foi o que aconteceu no DCP do Tribunal de Justica do Rio de Janeiro em
    06/10/2026: a credencial FOI aceita, o portal ja estava indo para a tela de
    selecao de sistemas, e o comando anunciou "a credencial e que nao passou",
    com o conselho de nao repetir. Pior erro possivel nessa posicao, porque
    manda conferir um cofre que esta certo e para o acesso que ja tinha
    funcionado.

    Mensagem de erro na tela encerra a espera na hora: credencial recusada o
    portal diz, e dizer isso e justamente o que uma tela de login recusada faz.
    """
    import time as _tempo

    limite = _tempo.monotonic() + max(1, segundos)
    while True:
        if not _tem_formulario_de_login(pagina):
            return True
        if _mensagens_de_erro(pagina):
            return False
        if _tempo.monotonic() >= limite:
            return False
        try:
            pagina.wait_for_timeout(500)
        except Exception:
            _tempo.sleep(0.5)


def _relogio_impede_o_codigo(pagina, identidade, estado, recuo: str = "  ") -> bool:
    """Mede o relogio contra o servidor do tribunal antes de gerar o codigo.

    Devolve True quando o desvio faria o portal recusar o codigo do cofre: ai o
    chamador para, e nada foi digitado. Sem medida, devolve False e o caminho
    segue como antes desta conferencia existir. Ver `core/relogio.py`.
    """
    conferencia = relogio.perguntar_ao_servidor(pagina)
    if conferencia.situacao == "aviso":
        print(f"{recuo}AVISO: {relogio.descrever(conferencia)}. Ainda da para seguir,")
        print(f"{recuo}mas acerte o horario do Windows antes que a diferenca cresca.")
    if not conferencia.impede:
        return False
    print(f"{recuo}[PARADO] {relogio.descrever(conferencia)}.")
    print(f"{recuo}O codigo do autenticador sai do relogio DESTE computador, e com")
    print(f"{recuo}essa diferenca o portal tende a recusa-lo. Nada foi digitado e")
    print(f"{recuo}nenhuma tentativa foi gasta.")
    for linha in relogio.ACERTAR_O_RELOGIO:
        print(linha)
    if estado is not None:
        estado.registrar(acao="login_conferencia_do_relogio",
                         tribunal=identidade.tribunal, sistema=identidade.sistema,
                         resultado="relogio_fora_de_hora")
    return True


def autenticar(
    url: str,
    tribunal: str,
    sistema: str,
    *,
    confirmado: bool = False,
    # SEM PADRAO FIXO, de proposito. Ate 27/10/2026 estes campos nasciam com
    # os seletores do eproc, e quem chamasse sem passa-los procurava
    # `#txtUsuario` em QUALQUER portal. A linha de comando nao sentia, porque
    # `completar_seletores` preenche pelo sistema antes de chamar; a
    # ferramenta do servidor chamava direto e ia com os do eproc para o
    # Portal de Servicos, cuja tela usa `#usuario`. Dava "campo de usuario
    # nao encontrado", sempre, e o diagnostico apontava para a tela do
    # portal quando o defeito era o parametro. `None` aqui significa "pegue
    # da tabela do sistema"; valor passado continua vencendo a tabela.
    campo_usuario: Optional[str] = None,
    campo_senha: Optional[str] = None,
    campo_senha_oculto: Optional[str] = None,
    botao_entrar: Optional[str] = None,
    campo_codigo: Optional[str] = None,
    botao_validar: Optional[str] = None,
    perfil: Optional[str] = None,
    oculto: bool = False,
    segundos: int = 45,
    espera_humana: int = ESPERA_HUMANA_PADRAO,
    reenviar: bool = False,
    cofre: Optional[Cofre] = None,
    estado: Optional[Estado] = None,
    reconhecer_apos: Optional[str] = None,
    apos_autenticar: Optional[Any] = None,
) -> int:
    """Autenticacao completa: credencial, segundo fator, perfil, e para ali.

    A tela do segundo fator so existe dentro da sessao aberta pelo login, entao
    os dois passos ocorrem numa execucao so.

    Mesma disciplina do envio unico, agora em dois pontos: UMA tentativa de
    credencial e UMA de codigo. Codigo errado tambem conta como tentativa falha.

    Nunca marca a caixa "Nao usar o 2FA neste dispositivo". Marca-la facilitaria
    as proximas execucoes, e e exatamente por isso que nao se marca: o cofre ja
    gera o codigo sozinho, entao nao ha ganho, so perda de protecao da conta.
    Os botoes "Desativar 2FA" e "Cancelar Dispositivos Liberados", que dividem a
    mesma tela, ficam barrados pela lista de permissao e pelos termos de risco.

    Ao final apenas LE a tela onde parou. Nao navega, nao baixa, nao abre nada.
    """
    if not confirmado:
        print(
            "Este comando AUTENTICA de verdade no portal: envia a credencial e o\n"
            "codigo do segundo fator.\n\n"
            "Tentativas falhas repetidas bloqueiam a conta do advogado, entao ele\n"
            "so roda com confirmacao expressa, e tenta uma unica vez em cada etapa:\n\n"
            "    --confirmo-tentativa-unica\n",
            file=sys.stderr,
        )
        return 1

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(INSTRUCAO_INSTALACAO, file=sys.stderr)
        return 2

    identidade = Identidade(tribunal, sistema)

    # A tabela do sistema preenche o que nao veio. Quem passou, manda.
    da_tabela = seletores_do_sistema(identidade.sistema)
    if campo_usuario is None:
        campo_usuario = da_tabela["campo_usuario"]
    if campo_senha is None:
        campo_senha = da_tabela["campo_senha"]
    if campo_senha_oculto is None:
        campo_senha_oculto = da_tabela["campo_senha_oculto"]
    if botao_entrar is None:
        botao_entrar = da_tabela["botao_entrar"]
    if campo_codigo is None:
        campo_codigo = da_tabela["campo_codigo"]
    if botao_validar is None:
        botao_validar = da_tabela["botao_validar"]

    cofre = cofre or Cofre()
    estado = estado or Estado()
    try:
        login = cofre._login(identidade)
        senha = cofre._senha(identidade)
    except CredencialAusente as exc:
        print(f"  {exc}", file=sys.stderr)
        return 1
    # Falta de semente NAO impede autenticar. A conferencia nasceu quando o
    # eproc era o unico portal e todo segundo fator vinha de semente; no e-SAJ
    # de Sao Paulo o codigo e ENVIADO pelo portal, e exigir semente ali barrava
    # o comando antes de abrir o navegador, por uma falta que nao existe.
    #
    # O que ela ainda serve e avisar, porque sem semente o operador precisa
    # estar presente para digitar o codigo, e saber disso antes de comecar
    # evita comecar sem poder terminar.
    if not cofre.tem_semente(identidade):
        print(f"  Sem semente para {identidade.rotulo}: o codigo do segundo fator")
        print("  sera pedido a voce, se o portal exigir um. Tenha em maos o")
        print("  celular ou o e-mail que o recebe.")
        # A recusa aqui so vale se este portal REALMENTE pedir codigo. Ate
        # 27/10/2026 ela era incondicional, e barrava o Portal de Servicos do
        # Rio de Janeiro, que nao pede segundo fator nenhum: a consulta
        # autenticada pelo Claude falhava tres vezes num dia com "codigo 1",
        # por falta de uma coisa que aquele portal nao usa. E o mesmo erro que
        # o codigo ja cometera em 22/09 exigindo semente como condicao geral.
        #
        # Quem decide e a OBSERVACAO, nao o palpite: a auditoria registra, a
        # cada login, se a tela de codigo apareceu. Nunca observado continua
        # recusando, porque ai seguir gastaria uma tentativa para descobrir no
        # meio do caminho que nao da para terminar.
        if oculto:
            pede = estado.portal_pede_segundo_fator(
                identidade.tribunal, identidade.sistema)
            if pede is not False:
                motivo = ("este portal ja pediu codigo antes" if pede
                          else "nunca se observou se este portal pede codigo")
                print(f"\n  [PARADO] Sem semente, sem janela e {motivo}:",
                      file=sys.stderr)
                print("  nao haveria a quem perguntar o codigo. Nada foi enviado",
                      file=sys.stderr)
                print("  e nenhuma tentativa foi gasta. Rode uma vez pela linha de",
                      file=sys.stderr)
                print("  comando, sem --oculto: o programa anota ali se a tela de",
                      file=sys.stderr)
                print("  codigo aparece, e passa a decidir por observacao.",
                      file=sys.stderr)
                return 1
            print("  Este portal nao pediu segundo fator nas vezes observadas,")
            print("  entao a janela oculta segue.")
        print()

    base = permissao_efemera(url)
    permissao = Permissao(
        padrao_url=base.padrao_url,
        descricao="autenticacao completa autorizada pelo operador",
        conferido_em="execucao atual",
        # Apenas o necessario. A caixa de liberar dispositivo e os botoes de
        # desativar ficam de fora de proposito.
        seletores_clicaveis=(botao_entrar, botao_validar),
        seletores_preenchiveis=tuple(
            s for s in (campo_usuario, campo_senha, campo_codigo) if s
        ),
    )
    guarda = GuardaNavegacao(modo=Modo.LEITURA, permissoes=[permissao])

    # Conferido antes de abrir o navegador: se o teto foi atingido, nem se
    # chega ao portal.
    try:
        LimiteTentativas.do_ambiente(estado).exigir_folga()
    except TetoDeTentativasAtingido as exc:
        print(f"  {exc}", file=sys.stderr)
        return 1

    print("=" * LARGURA)
    print("AUTENTICACAO COMPLETA".center(LARGURA))
    print("=" * LARGURA)
    print(f"Endereco: {url}")
    print(f"Credencial: {identidade.rotulo} (lida do cofre, nunca impressa)")
    print("Uma tentativa de credencial e uma de codigo. Nao marca dispositivo confiavel.\n")

    if not sistema_tem_seletores(identidade.sistema):
        print(f"  [PARADO] A tela de entrada do sistema {identidade.sistema!r} nunca")
        print("           foi lida, e nao ha seletor registrado para ela. Seguir")
        print("           daqui usaria os seletores de OUTRO sistema e terminaria")
        print("           em 'campo de usuario nao encontrado', que mandaria voce")
        print("           procurar seletor que mudou quando nunca houve seletor.")
        print("  Nada foi enviado e nenhuma tentativa foi gasta.")
        print("  Leia a tela primeiro, sem autenticar e sem gastar tentativa:")
        print(f"    justica-portal mapear --portal {identidade.tribunal}/"
              f"{identidade.sistema}")
        estado.registrar(acao="login_etapa_credencial", tribunal=identidade.tribunal,
                         sistema=identidade.sistema,
                         resultado="sistema_sem_seletor_registrado")
        return 1

    executavel = os.environ.get("JUSTICA_CHROMIUM") or None
    with sync_playwright() as p:
        try:
            navegador, pagina = abrir_navegador(p, oculto, executavel)
        except Exception as exc:
            if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
                print("\n" + NAVEGADOR_AUSENTE, file=sys.stderr)
                return 2
            raise
        try:
            guarda.pode_executar(Acao.NAVEGAR, url)
            _ir_para(pagina, url, segundos)

            # O eproc passou a exibir o desafio "Confirme que e humano" do
            # Cloudflare antes do login. O programa nao o resolve: quem marca
            # a caixa e o operador, na janela aberta.
            if not _aguardar_desafio_humano(
                pagina, campo_usuario, espera_humana, oculto
            ):
                return 1

            # ---------- etapa 0: a sessao ja esta aberta? ----------
            # Ate 02/10/2026 esta pergunta nunca era feita ANTES. O comando
            # mandava credencial e codigo sempre, e so DEPOIS reparava que o
            # portal nao tinha pedido o segundo fator porque a sessao ja valia.
            # O preco disso aparecia inteiro em campo: o navegador roda com
            # perfil persistente, entao a sessao do eproc sobrevive entre
            # execucoes, e mesmo assim cada consulta gastava um login. Varios
            # logins seguidos do mesmo lugar foi o que acabou levantando o
            # desafio do Cloudflare no TRF2 em 02/10/2026.
            #
            # Nao se trata de contornar o desafio, e sim de parar de provoca-lo:
            # a autenticacao que nao precisava acontecer e a que nao deve
            # acontecer.
            sessao_aberta = _sessao_ja_aberta(pagina, identidade.sistema)
            if sessao_aberta:
                print("  SESSAO REAPROVEITADA: o portal ja reconhece este navegador.")
                print("  Nenhuma credencial foi enviada e nenhuma tentativa foi gasta.")
                estado.registrar(
                    acao="login_sessao_reaproveitada", tribunal=identidade.tribunal,
                    sistema=identidade.sistema, resultado="sessao_valida",
                )
                final = pagina.url

            if not sessao_aberta:
                # A tela manda mais que a configuracao. O eproc do Rio redireciona
                # para um Keycloak, e os seletores do eproc nao existem la: a
                # execucao anterior gastou trinta segundos clicando num campo
                # invisivel e parou antes de digitar. Trocar so quando o campo
                # configurado NAO esta visivel preserva o que o operador tenha
                # passado na linha de comando, que continua tendo a ultima palavra
                # quando funciona.
                if elemento_visivel(pagina, campo_usuario) is None:
                    familia = familia_da_tela(pagina)
                    if familia is not None:
                        print(f"  A tela de login e do tipo {familia['nome']!r}, e nao "
                              "a esperada para este sistema.")
                        print("  Os seletores desta execucao vem da tela, e nao da "
                              "configuracao.")
                        campo_usuario = familia["campo_usuario"]
                        campo_senha = familia["campo_senha"]
                        campo_senha_oculto = familia["campo_senha_oculto"]
                        botao_entrar = familia["botao_entrar"]
                        campo_codigo = familia["campo_codigo"]
                        botao_validar = familia["botao_validar"]
                        permissao = Permissao(
                            padrao_url=permissao_efemera(pagina.url).padrao_url,
                            descricao=f"tela de login {familia['nome']}, "
                                      "reconhecida na execucao atual",
                            conferido_em="execucao atual",
                            seletores_clicaveis=(botao_entrar, botao_validar),
                            seletores_preenchiveis=(campo_usuario, campo_senha,
                                                    campo_codigo),
                        )
                        guarda.permissoes.append(permissao)
                        url = pagina.url

                # ---------- conferencia do relogio ----------
                # Antes da senha, e nao antes do codigo: parar na etapa 2 ja
                # teria mandado a senha. Aqui nada saiu ainda. So vale quando o
                # codigo vem do cofre, que e calculado pelo relogio local.
                if cofre.tem_semente(identidade) and _relogio_impede_o_codigo(
                        pagina, identidade, estado):
                    return 1

                # ---------- etapa 1: credencial ----------
                # O formulario de login pode nao existir ainda. Em portal que
                # monta a tela por script, o endereco chega antes dos campos, e
                # olhar nesse instante faz o comando anunciar que o campo nao
                # existe numa tela que estava so terminando de se montar. Vale
                # a pena esperar aqui e nao em cada campo: quando o primeiro
                # aparece, o resto do formulario ja veio com ele.
                esperar_elemento(pagina, campo_usuario,
                                 min(segundos, ESPERA_PARA_A_TELA_MONTAR))
                for seletor, valor, rotulo in (
                    (campo_usuario, login, "usuario"), (campo_senha, senha, "senha"),
                ):
                    # `elemento_visivel`, e nao `query_selector`. O eproc monta a
                    # mesma tela duas vezes, uma para tela grande e outra para
                    # telefone, com os MESMOS identificadores, e `query_selector`
                    # devolve a primeira do documento, que pode ser a oculta.
                    # `elemento_visivel` existe no projeto desde setembro por causa
                    # disso, e a etapa de credencial era o unico lugar que ainda nao
                    # a usava. Conferido em campo em 05/10/2026 no eproc do Rio: o
                    # clique ficou 30 segundos tentando acertar um campo invisivel e
                    # terminou em traceback de Playwright.
                    elemento = elemento_visivel(pagina, seletor)
                    if elemento is None:
                        existe = achar_opcional(pagina, seletor) is not None
                        if existe:
                            print(f"  [FALHA] O campo de {rotulo} ({seletor}) existe na "
                                  "pagina, mas nenhuma copia dele esta visivel.")
                            print("  Insistir nele seria digitar onde ninguem ve. Nada "
                                  "foi enviado.")
                        else:
                            fora_do_ar = erro_do_servidor(pagina)
                            if fora_do_ar:
                                print(f"  [PARADO] O portal respondeu com pagina de erro: "
                                      f"{fora_do_ar!r}.")
                                print("  Nao e seletor mudado nem credencial recusada: o")
                                print("  portal esta fora do ar. Nada foi enviado e nenhuma")
                                print("  tentativa foi gasta. Nao ha o que conferir no cofre.")
                                print("  Repita o comando mais tarde.")
                                _relatar_tela(pagina, "TELA DE LOGIN")
                                estado.registrar(
                                    acao="login_etapa_credencial",
                                    tribunal=identidade.tribunal,
                                    sistema=identidade.sistema,
                                    resultado="portal_fora_do_ar")
                                return 1
                            montou = esperar_tela_montar(pagina, min(segundos, 5))
                            print(f"  [FALHA] Campo de {rotulo} ({seletor}) nao "
                                  "encontrado. Nada enviado.")
                            if not montou:
                                print("  A tela nao chegou a montar: nenhum campo e")
                                print("  nenhum botao apareceram no prazo. Nao e")
                                print("  seletor mudado, e repetir o comando e o certo.")
                        _relatar_tela(pagina, "TELA DE LOGIN")
                        return 1
                    guarda.pode_executar(Acao.PREENCHER, seletor, url=url)
                    if not preencher_conferindo(elemento, valor, rotulo):
                        # Parar AQUI poupa a tentativa. Clicar em Entrar com o
                        # campo vazio gasta uma tentativa da conta para receber
                        # de volta "o campo deve ser preenchido", que e um
                        # problema nosso e nao do portal.
                        print(f"  [ABORTADO] O campo de {rotulo} ({seletor}) nao "
                              "ficou com o valor digitado.")
                        print("  Nada foi enviado, e nenhuma tentativa foi gasta.")
                        _relatar_tela(pagina, "TELA DE LOGIN")
                        return 1

                alvo = achar_opcional(pagina, campo_senha_oculto)
                if not alvo or alvo.evaluate("e => (e.value || '').length") != len(senha):
                    print("  [ABORTADO] A senha nao chegou ao campo enviado. Nada enviado.")
                    return 1

                entrar_visivel = elemento_visivel(pagina, botao_entrar)
                if entrar_visivel is None:
                    print(f"  [FALHA] O botao {botao_entrar} nao esta visivel na tela. "
                          "Nada foi enviado.")
                    _relatar_tela(pagina, "TELA DE LOGIN")
                    return 1
                guarda.pode_executar(Acao.CLICAR, botao_entrar, url=url)
                estado.registrar(acao="login_etapa_credencial", tribunal=identidade.tribunal,
                                 sistema=identidade.sistema, resultado="enviado")
                print("  Etapa 1: credencial enviada (uma vez).")
                clicar_tolerando_lentidao(entrar_visivel, botao_entrar, segundos)
                try:
                    pagina.wait_for_load_state("networkidle", timeout=segundos * 1000)
                except Exception:
                    pass

                # O desafio do Cloudflare tambem aparece DEPOIS do envio da
                # credencial, e nao so na abertura da pagina. Verificado em campo em
                # 21 de setembro de 2026: o portal devolveu
                # `acao=principal&acao_retorno=login` com o botao Enviar do desafio.
                # A espera so rodava na abertura, entao o comando desistia de um
                # login que apenas aguardava a pessoa, e gastava a tentativa a toa.
                if achar_opcional(pagina, campo_codigo) is None and _ha_desafio_humano(pagina):
                    # Tres desfechos possiveis depois que a pessoa responde, e os
                    # tres precisam ser reconhecidos. Reconhecer so o segundo fator
                    # fazia o comando esperar os 180 segundos inteiros e desistir de
                    # um desafio que ja tinha sido resolvido.
                    def _passou(p):
                        alvo = achar_opcional(p, campo_codigo)
                        if alvo is not None and alvo.is_visible():
                            return True          # foi direto ao segundo fator
                        if _ja_autenticado(p):
                            return True          # foi direto a selecao de perfil
                        if _ha_desafio_humano(p):
                            return False         # ainda no desafio
                        usuario = achar_opcional(p, campo_usuario)
                        return usuario is not None and usuario.is_visible()

                    _aguardar_desafio_humano(
                        pagina, campo_codigo, espera_humana, oculto, pronto=_passou
                    )
                    # Se o portal devolveu o formulario de login, a credencial
                    # precisa ser reenviada. Este comando NAO reenvia sozinho: uma
                    # credencial recusada tambem devolve o formulario, e reenviar as
                    # cegas e como se bloqueia uma conta. O relato abaixo diz o que
                    # apareceu, e a decisao de repetir fica com o operador.
                    voltou = achar_opcional(pagina, campo_usuario)
                    if (achar_opcional(pagina, campo_codigo) is None
                            and not _ha_desafio_humano(pagina)
                            and voltou is not None and voltou.is_visible()):
                        print("\n  O portal voltou ao formulario de login apos o desafio.")
                        erros_do_desafio = _mensagens_de_erro(pagina)
                        if erros_do_desafio:
                            print("  MAS ha mensagem na tela, entao a credencial pode ter sido")
                            print("  recusada. NAO foi reenviada:")
                            for e in erros_do_desafio:
                                print(f"    {e}")
                        elif not reenviar:
                            print("  A credencial precisa ser enviada de novo. Este comando nao")
                            print("  faz isso sozinho por padrao: credencial recusada devolve a")
                            print("  mesma tela, e reenviar as cegas e como se bloqueia conta.")
                            print("  Sem mensagem de erro acima, ha dois caminhos:")
                            print("    repetir o comando (a liberacao fica guardada no perfil), ou")
                            print("    acrescentar --reenviar-apos-desafio para o reenvio na hora.")
                        else:
                            # Autorizado pelo operador na linha de comando, e so
                            # quando NAO ha mensagem de erro. Nao e repetir uma
                            # tentativa recusada: a primeira nunca chegou a ser
                            # avaliada, foi desviada para o desafio.
                            print("  Sem mensagem de erro, e o reenvio foi autorizado no comando.")
                            if _reenviar_credencial(
                                pagina, guarda, url, login, senha, campo_usuario, campo_senha,
                                campo_senha_oculto, botao_entrar, segundos,
                            ):
                                estado.registrar(
                                    acao="login_resultado_credencial",
                                    tribunal=identidade.tribunal, sistema=identidade.sistema,
                                    resultado="reenviada_apos_desafio",
                                )

                erros = _mensagens_de_erro(pagina)
                campo = achar_opcional(pagina, campo_codigo)
                if campo is None and not campo_codigo:
                    # Vazio quer dizer "ainda nao sei ONDE este portal pede o
                    # codigo", e NUNCA "este portal nao pede": quem nao pede diz
                    # isso com SEM_SEGUNDO_FATOR. Este ramo termina sempre em
                    # parada, porque daqui nao da para afirmar nem uma coisa nem
                    # a outra.
                    a_vista = seletor_de_codigo_a_vista(pagina)
                    if a_vista:
                        print("\n  [PARADO] A tela PEDE um codigo de segundo fator, e este")
                        print("           portal ainda nao tem o campo registrado aqui.")
                        print(f"           Na tela ele aparece como  {a_vista}")
                        for aviso in avisos_na_tela(pagina):
                            print(f"  AVISO NA TELA: {aviso}")
                        origem = origem_do_codigo(pagina)
                        if origem == "aplicativo":
                            print("  A tela pede o codigo do APLICATIVO autenticador.")
                        elif origem == "enviado":
                            print("  A tela diz que o codigo foi ENVIADO pelo portal.")
                        print("  A credencial foi aceita: nao e caso de conferir a senha.")
                        print("  Para seguir, repita o comando acrescentando o campo acima")
                        print("  e o botao que a tela mostra, por exemplo:")
                        print(f"    --campo-codigo {a_vista} --botao-validar texto=Confirmar")
                        print("  Isso custa mais uma tentativa de login, e e de proposito:")
                        print("  preencher campo que eu mesmo descobri, sem o seu aval,")
                        print("  esvaziaria a guarda que impede agir em tela desconhecida.")
                        _relatar_tela(pagina, "TELA DO SEGUNDO FATOR")
                        estado.registrar(
                            acao="login_etapa_segundo_fator",
                            tribunal=identidade.tribunal, sistema=identidade.sistema,
                            resultado="campo_sem_seletor_registrado")
                        return 1

                    # Nao achou campo de codigo NESTE portal, que tambem nunca
                    # declarou nao ter. Nao da para concluir coisa alguma: pode
                    # nao haver segundo fator, pode haver um que o filtro nao
                    # reconheceu, e pode a credencial ter sido recusada. Seguir
                    # como autenticado seria o pior desfecho possivel, porque
                    # tudo o que viesse depois seria lido como se a sessao
                    # valesse.
                    print("\n  [PARADO] Nao sei se este portal pede segundo fator.")
                    print("  A tabela nao declara campo de codigo para ele, e isso aqui")
                    print("  quer dizer 'ainda nao foi lido', nao 'nao pede'. Na tela")
                    print("  tambem nao achei campo nenhum com cara de codigo.")
                    print("  NAO estou dizendo que a sessao abriu: nao da para saber daqui.")
                    for aviso in avisos_na_tela(pagina):
                        print(f"  AVISO NA TELA: {aviso}")
                    for recado in _mensagens_de_erro(pagina):
                        print(f"  MENSAGEM NA TELA: {recado}")
                    print("  Confira sem gastar tentativa:")
                    print(f"    justica-portal sessao --tribunal {identidade.tribunal} "
                          f"--sistema {identidade.sistema}")
                    _relatar_tela(pagina, "TELA ONDE O LOGIN PAROU")
                    estado.registrar(
                        acao="login_etapa_segundo_fator",
                        tribunal=identidade.tribunal, sistema=identidade.sistema,
                        resultado="segundo_fator_indeterminado")
                    return 1

                if campo is None and campo_codigo == SEM_SEGUNDO_FATOR:
                    # Portal cuja tela FOI LIDA e nao pede segundo fator, como o
                    # DCP do Tribunal de Justica do Rio de Janeiro. Chegar aqui
                    # nele e o fim esperado do login, e nao "a tela do segundo
                    # fator nao apareceu": essa frase mandaria o operador
                    # desconfiar da credencial logo depois de ela ter funcionado,
                    # e o conselho que vem junto e nao repetir.
                    if pagina_de_erro_do_navegador(pagina.url):
                        print("\n  [PARADO] O navegador mostrou pagina de erro: o portal")
                        print("           nao respondeu. Nao e recusa de credencial, e")
                        print("           nao ha o que conferir no cofre.")
                        print("  Repita o comando.")
                        estado.registrar(acao="login_resultado_credencial",
                                         tribunal=identidade.tribunal,
                                         sistema=identidade.sistema,
                                         resultado="sem_resposta_do_portal")
                        return 1
                    fora_do_ar = erro_do_servidor(pagina)
                    if fora_do_ar:
                        print(f"\n  [PARADO] O portal respondeu com pagina de erro: "
                              f"{fora_do_ar!r}.")
                        print("  Esta fora do ar. Nao ha o que conferir no cofre.")
                        estado.registrar(acao="login_resultado_credencial",
                                         tribunal=identidade.tribunal,
                                         sistema=identidade.sistema,
                                         resultado="portal_fora_do_ar")
                        return 1
                    # Espera a tela sair, em vez de olhar uma vez so: a troca
                    # de rota de uma aplicacao de pagina unica deixa o
                    # formulario antigo no documento por um instante, e olhar
                    # nesse instante acusa recusa onde houve sucesso.
                    if not esperar_sair_do_login(pagina):
                        print("\n  [PARADO] O portal continua mostrando o formulario de login.")
                        for aviso in avisos_na_tela(pagina):
                            print(f"  AVISO NA TELA: {aviso}")
                        for recado in _mensagens_de_erro(pagina):
                            print(f"  MENSAGEM NA TELA: {recado}")
                        print("  Este portal nao tem segundo fator, entao nao e o codigo")
                        print("  que esta faltando: a credencial e que nao passou.")
                        print("  NAO repita antes de conferir o que ha acima: repetir uma")
                        print("  credencial recusada queima tentativa da conta.")
                        _relatar_tela(pagina, "TELA QUE APARECEU NO LUGAR")
                        estado.registrar(acao="login_resultado_credencial",
                                         tribunal=identidade.tribunal,
                                         sistema=identidade.sistema,
                                         resultado="formulario_de_login_de_volta")
                        return 1
                    print("  Etapa 2: este portal nao tem segundo fator, e a tela de")
                    print("  login ficou para tras.")
                    for aviso in avisos_na_tela(pagina):
                        print(f"  AVISO NA TELA: {aviso}")
                    estado.registrar(acao="login_etapa_segundo_fator",
                                     tribunal=identidade.tribunal,
                                     sistema=identidade.sistema,
                                     resultado="sem_segundo_fator")
                elif campo is None:
                    # Duas situacoes muito diferentes chegavam aqui com a mesma
                    # mensagem de uma linha: credencial recusada e portal que
                    # simplesmente nao pediu o segundo fator porque a sessao
                    # anterior continua valida. Sem distinguir, o operador nao
                    # sabia se devia conferir a senha ou apenas rodar de novo, e a
                    # orientacao errada custa tentativas de uma conta que bloqueia.
                    if not _ja_autenticado(pagina):
                        print("\n  [PARADO] A tela do segundo fator nao apareceu.")
                        # O que o portal ESCREVEU vale mais que a lista de
                        # campos. Na Central do Processo Eletronico do Superior
                        # Tribunal de Justica, em 05/10/2026, o relato mostrou
                        # dois botoes "x" novos e nenhuma mensagem: havia um
                        # aviso aberto na tela, e ninguem o leu.
                        for aviso in avisos_na_tela(pagina):
                            print(f"  AVISO NA TELA: {aviso}")
                        if pagina_de_erro_do_navegador(pagina.url):
                            # Distincao que muda o conselho por inteiro. O aviso
                            # padrao ("nao repita, pode ser recusa de credencial")
                            # existe para nao queimar tentativa de uma conta que
                            # bloqueia. Aqui ele seria o pior conselho possivel:
                            # nao houve resposta do portal, nao ha o que o portal
                            # tenha recusado, e repetir e justamente o certo.
                            # Visto em campo em 05/10/2026, com o servidor de
                            # autenticacao do Rio sem responder.
                            print("\n  ISTO NAO E RECUSA DE CREDENCIAL: o navegador "
                                  "mostrou pagina de erro.")
                            print("  O portal nao respondeu. Pode ser a rede daqui ou o "
                                  "proprio portal fora do ar.")
                            print("  Nao ha nada a conferir no cofre. Repita o comando "
                                  "daqui a pouco.")
                            estado.registrar(
                                acao="login_resultado_credencial",
                                tribunal=identidade.tribunal,
                                sistema=identidade.sistema,
                                resultado="portal_sem_resposta")
                            _relatar_tela(pagina, "TELA QUE APARECEU NO LUGAR")
                            return 1
                        if erros:
                            print("  Mensagens na tela:")
                            for e in erros:
                                print(f"    {e}")
                        if senha_vencida(erros):
                            # Sem esta distincao, o conselho impresso logo abaixo
                            # ("confira o cofre") manda o operador procurar defeito
                            # onde nao ha: a senha guardada esta certa, e o portal
                            # e que nao a aceita mais.
                            print("\n  ISTO NAO E RECUSA DE CREDENCIAL: a senha venceu.")
                            print("  Conferir o cofre nao resolve, e repetir o comando so")
                            print("  gasta tentativas de uma conta cuja senha o portal ja")
                            print("  nao aceita. O caminho e renovar a senha NO PORTAL, no")
                            print("  seu navegador comum, e depois grava-la aqui com:")
                            print(f"    justica-credenciais guardar --tribunal "
                                  f"{identidade.tribunal} --sistema {identidade.sistema} "
                                  "--so-senha --janela")
                            estado.registrar(
                                acao="login_resultado_credencial",
                                tribunal=identidade.tribunal,
                                sistema=identidade.sistema, resultado="senha_vencida")
                            _relatar_tela(pagina, "TELA QUE APARECEU NO LUGAR")
                            return 1
                        _relatar_tela(pagina, "TELA QUE APARECEU NO LUGAR")
                        print("\n  NAO repita o comando antes de conferir o que ha acima:")
                        print("  se for recusa de credencial, repetir queima tentativa da conta.")
                        # Nome proprio, de proposito: este e o DESFECHO da etapa,
                        # nao um segundo envio. Com o mesmo nome do envio, uma
                        # unica tentativa consumia duas das seis do teto, e o
                        # advogado ficava sem acesso na metade das tentativas que
                        # acreditava ter.
                        estado.registrar(acao="login_resultado_credencial",
                                         tribunal=identidade.tribunal,
                                         sistema=identidade.sistema, resultado="sem_tela_de_codigo")
                        return 1
                    print("  Etapa 2: o portal nao pediu o segundo fator; "
                          "a sessao ja esta autenticada.")
                    estado.registrar(acao="login_etapa_segundo_fator", tribunal=identidade.tribunal,
                                     sistema=identidade.sistema, resultado="nao_solicitado")
                else:
                    # ---------- etapa 2: segundo fator ----------
                    # Dois tipos de segundo fator, e a diferenca nao e detalhe: com
                    # semente o cofre GERA o codigo; sem semente quem o tem e a
                    # pessoa, porque o portal o enviou. Presumir semente para todos
                    # foi viavel enquanto so havia o eproc, e quebrou no e-SAJ.
                    # A tela manda mais que o cofre. Ter semente guardada decidia
                    # sozinho gerar o codigo, e numa tela que ENVIOU o codigo isso
                    # queima uma tentativa com um numero que ela nunca aceitaria.
                    origem = origem_do_codigo(pagina, campo)
                    if origem == "enviado" and cofre.tem_semente(identidade):
                        print("  A tela diz que o codigo foi ENVIADO pelo portal, e nao")
                        print("  que vem do aplicativo autenticador. A semente guardada")
                        print("  NAO foi usada: ela geraria um numero que esta tela nao")
                        print("  espera, e a tentativa seria perdida.")
                    if cofre.tem_semente(identidade) and origem != "enviado":
                        # O segundo fator e de uso unico. O portal marca como
                        # consumido o codigo que recebeu, e o mesmo numero
                        # mandado de novo volta recusado com a mesma mensagem de
                        # codigo errado. Repetir o comando dentro dos mesmos 30s
                        # manda exatamente o mesmo numero, e o operador le
                        # "codigo invalido" sobre uma semente que esta certa.
                        chave_janela = f"segundo_fator:{identidade.chave}"
                        gasta = (estado.obter_cache(chave_janela) or {}).get("valor")
                        if gasta == cofre.janela_do_codigo():
                            espera = cofre.segundos_restantes_do_codigo() + 1
                            print(f"  O codigo desta janela de 30s ja foi enviado antes. "
                                  f"Aguardando {espera}s pelo proximo, porque reenviar o")
                            print("  mesmo seria recusado mesmo com a semente certa.")
                            time.sleep(espera)
                        # Exige janela util: codigo gerado no fim da validade expira
                        # entre o preenchimento e o envio, e o portal registra falha
                        # por um motivo que nao e culpa da credencial.
                        restante = cofre.segundos_restantes_do_codigo()
                        if restante < 8:
                            print(f"  Codigo atual expira em {restante}s; aguardando a proxima janela.")
                        codigo = cofre._codigo_segundo_fator(identidade, minimo_segundos=8)
                        # A janela, nunca o codigo: guardar o codigo seria guardar
                        # credencial de uso unico num banco que nao e cofre.
                        estado.gravar_cache(chave_janela, cofre.janela_do_codigo(),
                                            timedelta(minutes=5))
                        validade = f", valido por mais {cofre.segundos_restantes_do_codigo()}s"
                    else:
                        tamanho = None
                        bruto = campo.get_attribute("maxlength")
                        if bruto and bruto.isdigit():
                            tamanho = int(bruto)
                        try:
                            rotulo_do_campo = (campo.get_attribute("aria-label")
                                               or campo.get_attribute("placeholder") or "")
                            rotulo_do_campo = " ".join(rotulo_do_campo.split())[:120] or None
                        except Exception:
                            rotulo_do_campo = None
                        codigo = _codigo_do_operador(identidade.rotulo, tamanho, oculto,
                                                     rotulo_do_campo, origem)
                        if codigo is None:
                            estado.registrar(
                                acao="login_etapa_segundo_fator", tribunal=identidade.tribunal,
                                sistema=identidade.sistema, resultado="codigo_nao_informado",
                            )
                            return 1
                        validade = " (informado pelo operador)"

                    guarda.pode_executar(Acao.PREENCHER, campo_codigo, url=url)
                    try:
                        campo.click()
                        campo.fill(codigo)
                        conferido = campo.evaluate("e => (e.value || '').length")
                    except Exception as exc:
                        # A janela pode ter sido fechada, ou a propria pessoa pode
                        # ter concluido o login nela enquanto o programa esperava o
                        # codigo no terminal. Conferido em campo em 30/09/2026: o
                        # erro subia como traceback de Playwright, o que parece
                        # defeito grave e nao e. Estes dois desfechos precisam ser
                        # ditos em portugues, porque a providencia e diferente em
                        # cada um e nenhuma delas e "conferir a senha".
                        print(f"\n  [PARADO] Nao consegui preencher o codigo: "
                              f"{type(exc).__name__}.")
                        if "closed" in str(exc).lower():
                            print("  A janela do navegador nao esta mais aberta.")
                            print("  Se foi voce que concluiu o login por la, esta tudo bem:")
                            print("  a sessao ficou no perfil. Confira sem gastar tentativa:")
                            print(f"    justica-portal sessao --tribunal {identidade.tribunal} "
                                  f"--sistema {identidade.sistema}")
                            print("  Se a janela fechou sozinha, repita o comando.")
                        estado.registrar(
                            acao="login_etapa_segundo_fator", tribunal=identidade.tribunal,
                            sistema=identidade.sistema, resultado="janela_indisponivel")
                        return 1
                    if conferido != len(codigo):
                        print(f"  [ABORTADO] O codigo nao entrou no campo ({conferido} de {len(codigo)}).")
                        print("             Nada foi enviado, para nao gastar tentativa.")
                        return 1
                    print(f"  Etapa 2: codigo preenchido{validade}.")

                    guarda.pode_executar(Acao.CLICAR, botao_validar, url=url)
                    estado.registrar(acao="login_etapa_segundo_fator", tribunal=identidade.tribunal,
                                     sistema=identidade.sistema, resultado="enviado")
                    validar_visivel = (elemento_visivel(pagina, botao_validar)
                                       or achar_opcional(pagina, botao_validar))
                    if validar_visivel is None:
                        print(f"  [FALHA] O botao {botao_validar} nao esta na tela. "
                              "O codigo foi digitado e NAO foi enviado.")
                        _relatar_tela(pagina, "TELA DO SEGUNDO FATOR")
                        return 1
                    clicar_tolerando_lentidao(validar_visivel, botao_validar, segundos)
                    try:
                        pagina.wait_for_load_state("networkidle", timeout=segundos * 1000)
                    except Exception:
                        pass

                # ---------- resultado ----------
                final = pagina.url
                print(f"\n  Endereco final: {final}")
                print(f"  Titulo: {titulo_tolerando_navegacao(pagina)!r}\n")

                erros = _mensagens_de_erro(pagina)
                if erros:
                    print("  MENSAGENS NA TELA:")
                    for e in erros:
                        print(f"    {e}")
                    print()

                ainda_pede_codigo = achar_opcional(pagina, campo_codigo) is not None
                if ainda_pede_codigo:
                    print("  A tela ainda pede o codigo: a validacao NAO passou.")
                    # O recado do portal e o que separa codigo errado de codigo
                    # vencido, e um do outro muda o que se faz em seguida: o
                    # primeiro e semente errada no cofre, o segundo e so tempo.
                    recados = _mensagens_de_erro(pagina)
                    if recados:
                        print("  O portal disse:")
                        for recado in recados:
                            print(f"    {recado}")
                    else:
                        print("  O portal nao deixou mensagem nenhuma na tela.")
                    print("  NAO repita o comando. Confira a semente com:")
                    print("    justica-credenciais testar --tribunal "
                          f"{identidade.tribunal} --sistema {identidade.sistema}")
                    estado.registrar(acao="login_etapa_segundo_fator", tribunal=identidade.tribunal,
                                     sistema=identidade.sistema, resultado="recusado")
                    # PARA AQUI. Ate 30/09/2026 nao parava: o comando imprimia
                    # "a validacao NAO passou" e seguia para a selecao de perfil e
                    # para o `apos_autenticar` como se nada tivesse acontecido. Na
                    # pratica a consulta era disparada de dentro da tela de login,
                    # o portal a devolvia para o servidor de autenticacao, e a trava
                    # a barrava por dominio diferente. Ou seja: o operador via uma
                    # falha de navegacao no fim do relato e precisava subir vinte
                    # linhas para descobrir que o defeito de verdade era o codigo
                    # recusado. Sem autenticacao, nada do que vem depois faz sentido.
                    return 1
                else:
                    print("  AUTENTICADO. A sessao esta aberta neste navegador.")
                    estado.registrar(acao="login_etapa_segundo_fator", tribunal=identidade.tribunal,
                                     sistema=identidade.sistema, resultado="autenticado")
                    # Zera o teto: a sequencia de falhas que ele mede terminou aqui.
                    estado.registrar(acao=ACAO_SUCESSO, tribunal=identidade.tribunal,
                                     sistema=identidade.sistema, resultado="autenticado")

            termo = guarda._termo_de_risco(final)
            if termo is not None:
                print(f"\n  TRAVA: o endereco final contem o termo de risco {termo!r}.")
                print("  A leitura da tela foi interrompida.")
                return 0

            # Tolerando navegacao, pela mesma razao da leitura das mensagens:
            # logo depois do login a aba de origem pode estar indo embora, e
            # nessa tela nao ha perfil para escolher mesmo. Lista vazia e a
            # resposta certa; quem decide o que fazer e o passo seguinte.
            try:
                campos, botoes = _coletar(pagina)
            except Exception as exc:
                if not leitura_perdida_para_navegacao(exc):
                    raise
                print("  A tela mudou enquanto era lida: ela estava navegando.")
                campos, botoes = [], []
            # ---------- etapa 3: perfil ----------
            # O eproc pode ter mais de uma inscricao ligada ao mesmo acesso, e
            # o perfil escolhido determina QUAIS PROCESSOS o sistema mostra.
            # Escolher por conta propria daria uma visao incompleta sem aviso,
            # entao sem indicacao do operador o comando lista e para.
            perfis = _perfis_disponiveis(botoes)
            if perfis:
                print(f"\n  SELECAO DE PERFIL ({len(perfis)} disponivel(is)):")
                for identificador, rotulo in perfis:
                    print(f"    {rotulo}   (seletor #{identificador})")

                escolhido = _casar_perfil(perfis, perfil) if perfil else None
                if perfil and escolhido is None:
                    print(f"\n  Nenhum perfil corresponde a {perfil!r}. Nada foi selecionado.")
                    print("  Use um dos rotulos acima, ou parte dele.")
                    return 1
                if escolhido is None:
                    print("\n  Perfil nao indicado, entao nada foi selecionado.")
                    print("  O perfil determina quais processos aparecem, e escolher")
                    print("  por conta propria daria visao incompleta sem aviso.")
                    print("  Repita o comando acrescentando, por exemplo:")
                    print(f"    --perfil {perfis[0][1].split()[0]}")
                    return 0

                identificador, rotulo = escolhido
                seletor = f"#{identificador}"
                # A tela de perfil fica em endereco proprio, fora da permissao
                # do login, e a trava barrou o clique na primeira versao. Ela
                # estava certa. A autorizacao aqui e estreita de proposito:
                # vale so para esta tela e so para o botao do perfil escolhido,
                # em vez de liberar o endereco inteiro.
                guarda.permissoes.append(Permissao(
                    padrao_url=permissao_efemera(pagina.url).padrao_url,
                    descricao=f"selecao do perfil {rotulo.splitlines()[0]}",
                    conferido_em="execucao atual",
                    seletores_clicaveis=(seletor,),
                ))
                guarda.pode_executar(Acao.CLICAR, seletor, url=pagina.url)
                print(f"\n  Selecionando o perfil {rotulo.splitlines()[0]}...")
                pagina.query_selector(seletor).click()
                try:
                    pagina.wait_for_load_state("networkidle", timeout=segundos * 1000)
                except Exception:
                    pass
                estado.registrar(acao="login_etapa_perfil", tribunal=identidade.tribunal,
                                 sistema=identidade.sistema, resultado=rotulo.splitlines()[0])
                print(f"  Endereco: {endereco_sem_dado(pagina.url)}")
                print(f"  Titulo: {pagina.title()!r}")
                campos, botoes = _coletar(pagina)

            if reconhecer_apos:
                # Varias telas numa autenticacao so. Cada login custa uma
                # tentativa do teto e um codigo que o operador precisa ler no
                # celular; reconhecer tela a tela multiplicava esse custo por
                # um motivo que era so de implementacao.
                destinos = ([reconhecer_apos] if isinstance(reconhecer_apos, str)
                            else list(reconhecer_apos))
                for i, destino in enumerate(destinos, 1):
                    print(f"\n  ===== TELA {i} de {len(destinos)} =====")
                    destino = destino_resolvido(pagina, destino)
                    if destino is None:
                        continue
                    _reconhecer_dentro_da_sessao(pagina, guarda, destino, segundos)

            if apos_autenticar is not None:
                # Quem precisa continuar dentro da sessao recebe a pagina ja
                # autenticada. Evita duplicar o fluxo de login, que e a parte
                # mais delicada e ja validada em campo.
                resultado = apos_autenticar(pagina, guarda, estado, identidade)
                print("\n  RELATO DA TRAVA:")
                for linha in guarda.relato():
                    print(f"    {linha}")
                return resultado if isinstance(resultado, int) else 0

            print(f"\n  ESTRUTURA DA TELA ONDE PAROU ({len(campos)} campos, {len(botoes)} botoes):")
            for c in campos[:15]:
                print(f"    {c.linha()}")
            for b in botoes[:20]:
                print(f"    {b.linha()}")

            # Campo e botao nao descrevem tela de escolha: ali o que leva
            # adiante sao ligacoes e blocos com identificador. O relato parava
            # nos dois primeiros e saia vazio justamente na tela que diz para
            # onde ir, e descobrir isso custava outra tentativa de login.
            try:
                caminhos = caminhos_de_navegacao(pagina.query_selector_all("a[href]"))
            except Exception:
                caminhos = []
            if caminhos:
                print(f"\n  CAMINHOS DE NAVEGACAO ({len(caminhos)}), sem texto "
                      "e sem parametros:")
                for caminho in caminhos[:40]:
                    print(f"    {caminho}")
            _relatar_estrutura_de_dados(pagina)

            print("\n  RELATO DA TRAVA:")
            for linha in guarda.relato():
                print(f"    {linha}")
        finally:
            # Fecha as abas antes do navegador. Uma aba aberta pela pagina de
            # passagem deixava o fechamento pendurado, e o operador precisou
            # interromper a execucao com o teclado. Erro ao fechar nao pode
            # custar o resultado: a consulta ja terminou aqui.
            try:
                for _aba in list(getattr(navegador, "pages", []) or []):
                    try:
                        _aba.close()
                    except Exception:
                        pass
            except Exception:
                pass
            try:
                navegador.close()
            except Exception:
                pass

    print("\n" + "=" * LARGURA)
    print("  Uma tentativa em cada etapa. Nada foi repetido.")
    print("  A caixa de dispositivo confiavel NAO foi marcada.")
    print("  Nada foi navegado, aberto ou baixado alem da tela de chegada.")
    return 0




def consultas_gravadas(chave: str) -> list:
    """As consultas ja gravadas deste processo, da mais nova para a mais velha.

    POR QUE ISTO E UMA FERRAMENTA, E NAO SO UM DETALHE INTERNO

    Em 27/10/2026 uma consulta autenticada foi paga, executou, leu a tela e
    GRAVOU o resultado, e mesmo assim ninguem o viu: a entrega ao cliente
    passou de sessenta segundos e a chamada foi encerrada antes. O dado
    estava no disco o tempo todo, e nao havia como alcanca-lo sem autenticar
    de novo.

    Autenticacao e o recurso caro deste programa. Pagar duas vezes pelo mesmo
    dado, tendo ele gravado, e o desperdicio que esta funcao evita.
    """
    import pathlib as _pathlib

    from .core.estado import diretorio_estado

    pasta = diretorio_estado() / "consultas"
    if not pasta.is_dir():
        return []
    achados = [a for a in pasta.glob(f"{chave}-*.json") if a.is_file()]
    return sorted(achados, key=lambda a: a.stat().st_mtime, reverse=True)


def _gravar_consulta(dados: dict, chave: str) -> "pathlib.Path":
    """Grava a consulta em arquivo local, no diretorio de estado do servidor."""
    import json
    import pathlib
    from datetime import datetime, timezone

    from .core.estado import diretorio_estado

    pasta = diretorio_estado() / "consultas"
    pasta.mkdir(parents=True, exist_ok=True)
    marca = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destino = pasta / f"{chave}-{marca}.json"
    destino.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    return destino


def _ler_a_tela_do_dcp(pagina, guarda, numero, identidade, estado_local,
                       segundos: int = 45,
                       com_movimentacoes: bool = True) -> dict:
    """Le a tela do processo do Portal de Servicos, grava e devolve os dados.

    Um lugar so para as tres coisas que a consulta precisa fazer depois da
    busca: ler, gravar em arquivo e alimentar a comparacao de novidades. O
    comando de terminal e a ferramenta do servidor chamam esta mesma funcao,
    porque duas copias disso divergem no primeiro conserto.

    Nada e impresso aqui. O que pode ir ao terminal e contagem, e quem decide
    imprimir e quem chamou; o conteudo fica no arquivo.
    """
    from .dcp import MARCA_DA_TELA_DO_PROCESSO, esperar_a_tela_do_processo
    from .dcp import extrair as extrair_dcp

    from .dcp import (mostrar_todos_os_movimentos,
                      percorrer_as_paginas_de_movimentos)

    from .telas import gravar_a_tela

    quadro, botao = esperar_a_tela_do_processo(pagina, segundos)
    endereco_do_quadro = getattr(quadro, "url", "") or ""
    gravar_a_tela(quadro, "tela-do-processo")

    # A tela mostra UM movimento, o ultimo. O resto do historico esta atras do
    # botao "Todos Os Movimentos", lido na estrutura da tela real em
    # 13/10/2026. Sem este clique a consulta devolveria o ultimo andamento como
    # se fosse o historico, que e o erro que o e-SAJ ja ensinou a nao cometer.
    # Ler o historico custa: abrir, esperar montar, e percorrer 21 paginas num
    # processo grande. Quem so quer um documento nao precisa pagar isso, e foi
    # o advogado quem pediu, em 13/10/2026, para o teste de download nao
    # depender dele. A capa e as partes continuam saindo.
    if com_movimentacoes:
        historico = mostrar_todos_os_movimentos(quadro, guarda)
        # A lista de movimentos e PAGINADA: dez `app-movimento` por vez, com um
        # `p-paginator` ao lado, lidos na estrutura da tela real em 13/10/2026.
        # Ler so a primeira pagina entregaria dez de um historico inteiro, e
        # entregaria como se fosse tudo.
        paginas = percorrer_as_paginas_de_movimentos(quadro, guarda)
    else:
        historico = {"situacao": "nao pedido (--sem-movimentacoes)"}
        paginas = {"situacao": "nao percorridas (--sem-movimentacoes)",
                   "paginas": 0, "movimentacoes": []}

    dados = extrair_dcp(quadro)
    if len(paginas["movimentacoes"]) > len(dados.get("movimentacoes") or []):
        dados["movimentacoes"] = paginas["movimentacoes"]
        dados["totais"]["movimentacoes"] = len(paginas["movimentacoes"])
        # A CONTAGEM POR ORIGEM TEM DE ACOMPANHAR A LISTA QUE FICOU.
        #
        # Ela nasce em `extrair`, que le UMA tela. Quando a paginacao junta
        # varios lotes, a lista cresce e a contagem fica descrevendo so o
        # ultimo. Em 28/10/2026 o relatorio dizia 72 movimentacoes e, logo
        # abaixo, uma decomposicao que somava 12: os numeros falavam de duas
        # listas diferentes, e so dava para perceber isso somando a mao.
        from .dcp import _por_origem

        dados["estrutura"]["movimentacoes_por_origem"] = _por_origem(
            paginas["movimentacoes"])
        # A CONTAGEM DE DATAS DE PUBLICACAO TAMBEM TEM DE SEGUIR A LISTA.
        #
        # Ela nasce no leitor, que ve UMA tela. Em 29/10/2026 o relatorio
        # mostrou `com_data_de_publicacao: 0` com `blocos: 4`: eram os quatro
        # da ULTIMA pagina, os movimentos mais antigos, que nao tem data de
        # publicacao. Os que tem estao na primeira. O zero nao falava da lista
        # de 53, e dava a entender que o conserto do rotulo nao tinha
        # funcionado.
        #
        # Contar na lista acumulada custa uma linha e nao depende de qual tela
        # ficou por ultimo.
        fases = dict(dados["estrutura"].get("fases_da_capa") or {})
        fases["com_data_de_publicacao"] = sum(
            1 for m in paginas["movimentacoes"]
            if "publicado em" in str((m or {}).get("descricao") or ""))
        # `blocos` conta BLOCO DE FASE, e so ele. Em 29/10/2026 o relatorio
        # de um processo de primeiro grau mostrou "BLOCOS DE FASE: blocos:
        # 99" num caso em que as 99 movimentacoes vieram de `app-movimento`:
        # o numero estava certo e o nome dele, errado. Numero com nome que
        # nao descreve o que foi contado e a mesma familia de defeito do
        # numero sem escopo.
        de_bloco_de_fase = sum(
            1 for m in paginas["movimentacoes"]
            if "bloco de fase" in str((m or {}).get("origem") or "").lower()
            or "bloco de FASE ATUAL" in str((m or {}).get("origem") or ""))
        fases["blocos"] = de_bloco_de_fase
        fases["contado_na_lista_inteira"] = True
        dados["estrutura"]["fases_da_capa"] = fases
    dados["numero"] = numero.formatado
    dados["tribunal"] = identidade.tribunal
    dados["sistema"] = identidade.sistema
    # O GRAU VEM DA TELA QUANDO A TELA DIZ, e da deducao quando ela se cala.
    #
    # Deduzir pelo numero nao serve aqui: no Portal de Servicos o numero unico
    # e o mesmo em todas as instancias, e quem escolhe a instancia e a linha
    # do resultado. Em 29/10/2026 o arquivo marcava `grau: 1` numa tela cujo
    # titulo era "Consulta Processual por Numero - Segunda Instancia".
    from .dcp import grau_declarado_pela_tela

    da_tela = grau_declarado_pela_tela(dados)
    dados["grau"] = da_tela if da_tela is not None else numero.grau
    dados["grau_declarado_pela_tela"] = da_tela is not None
    dados["endereco"] = endereco_sem_dado(
        endereco_do_quadro or getattr(pagina, "url", "") or "")

    # PROVA POSITIVA de que a tela lida e a do processo, e nao o formulario de
    # busca, que mora no mesmo quadro e tem rotulos iguais aos de uma capa.
    # Sem ela, em 13/10/2026, a leitura devolveu sete rotulos e nenhuma
    # movimentacao sem dizer de que tela eles vieram, e nao havia como saber
    # pelo terminal se o processo tinha chegado.
    #
    # TRES provas, e qualquer uma basta: o botao do Visualizador, que so existe
    # depois que a busca devolve; a rota `detalhes-processo` da aplicacao de
    # fora; e o endereco do proprio quadro do conteudo.
    #
    # A terceira entrou em 27/10/2026. No registro de SEGUNDO GRAU a rota de
    # fora permanece `#/consproc/consultaportal` e o conteudo chega no quadro
    # `.../ejud/ConsultaProcesso.aspx`. Com as duas provas antigas, a chegada
    # dava por nao confirmada numa tela em que o processo estava inteiro
    # diante do programa, com dez tabelas e a integra do acordao clicavel.
    from .dcp import MARCAS_DO_QUADRO

    endereco_minusculo = (endereco_do_quadro or "").lower()
    dados["leitura"]["tela_do_processo_confirmada"] = bool(
        botao is not None
        or MARCA_DA_TELA_DO_PROCESSO in endereco_do_quadro
        or any(marca in endereco_minusculo for marca in MARCAS_DO_QUADRO))
    dados["leitura"]["endereco_do_quadro"] = endereco_sem_dado(
        endereco_do_quadro or "(sem endereco)")
    dados["leitura"]["todos_os_movimentos"] = historico["situacao"]
    dados["leitura"]["paginas_de_movimentacao"] = paginas["situacao"]
    dados["arquivo"] = str(_gravar_consulta(dados, numero.apenas_digitos))

    # A movimentacao do Portal de Servicos nao traz numero de evento, so data e
    # descricao, como no e-SAJ. A data faz as vezes de codigo: comparar por
    # (data, descricao) e o que a tela permite.
    #
    # SEM HISTORICO NAO SE GRAVA SNAPSHOT, e esta linha vale mais do que
    # parece. A tela do processo mostra UM movimento, o ultimo; o historico
    # inteiro esta atras do botao "Todos Os Movimentos". Com
    # `--sem-movimentacoes`, `dados["movimentacoes"]` fica com o que estava na
    # tela, e gravar isso por cima do snapshot anterior trocaria uma base de
    # comparacao completa por uma de um item so. A proxima consulta inteira
    # devolveria o historico inteiro como NOVIDADE, e ninguem teria como
    # desconfiar: o relatorio estaria correto em relacao ao que ficou gravado.
    #
    # Preservar o snapshot antigo e o comportamento certo: ele descreve a
    # ultima vez em que o historico foi REALMENTE lido, que e exatamente com o
    # que a proxima leitura precisa ser comparada.
    if com_movimentacoes:
        estado_local.gravar_snapshot(
            numero.apenas_digitos,
            [{"data_hora": m["data"], "codigo": m["data"], "nome": m["descricao"]}
             for m in dados["movimentacoes"]],
        )
    dados["leitura"]["snapshot_atualizado"] = bool(com_movimentacoes)
    estado_local.registrar(
        acao="leitura_da_tela_do_processo", tribunal=identidade.tribunal,
        sistema=identidade.sistema, numero=numero.formatado,
        resultado=(f"{dados['totais']['principais']} rotulo(s), "
                   f"{dados['totais']['movimentacoes']} movimentacao(oes)"),
    )
    return dados


# O botao de Download Completo do eproc nao tem UM identificador so. Cada
# instalacao carrega o sufixo do tribunal que a originou, e dois ja foram
# lidos em tela real: `RS` no eproc do Rio de Janeiro, em 05/10/2026, e `TRF4`
# no eproc de segunda instancia do Tribunal Regional Federal da 2a Regiao, em
# 23/10/2026. Supor que o segundo seria igual ao primeiro foi o que fez a
# consulta terminar sem arquivo, com o botao desenhado na tela.
#
# A lista e so de seletores LIDOS. Nenhum foi deduzido a partir da sigla de
# outro tribunal: quando aparecer um terceiro, o relato da tela vai mostra-lo,
# como mostrou este.
BOTOES_DA_INTEGRA = (
    "#btnDownloadCompletoRS",
    "#btnDownloadCompletoTRF4",
)


def achar_botao_da_integra(pagina):
    """O primeiro botao de copia integral que estiver VISIVEL na tela.

    Devolve `(seletor, elemento)`, ou `(None, None)`. O seletor volta junto
    porque a trava precisa dele: autorizar o clique num seletor e clicar em
    outro seria autorizacao de mentira.
    """
    for seletor in BOTOES_DA_INTEGRA:
        elemento = elemento_visivel(pagina, seletor)
        if elemento is not None:
            return seletor, elemento
    return None, None


# Palavras que denunciam um caminho de copia dos autos. Comparadas SEM ACENTO,
# contra o texto do link ou do botao.
TERMOS_DE_COPIA = ("gerar", "download", "baixar", "completo", "integra", "autos",
                   "copia")

# O eproc do Rio nao tem `#btnDownloadCompletoRS`. Ele tem, no quadro "Acoes" da
# tela do processo, um link escrito "Acesso integra do processo", conferido na
# tela real em 05/10/2026. O operador informou, na mesma data, que clicar nele
# dispara um SEGUNDO FATOR, como no login: acessar os autos inteiros exige mais
# que estar autenticado.
MARCA_DO_ACESSO_A_INTEGRA = "integra do processo"

# Campos de codigo ja vistos em tela real, nas duas familias de portal. A ordem
# importa pouco; o que importa e so aceitar o que esta VISIVEL.
CAMPOS_DE_CODIGO = ("#otp", "#txtAcessoCodigo")
BOTOES_DE_CODIGO = ("#kc-login", "#btnValidar")

# Nem todo botao de validar tem identificador. A tela "Acesso a Integra do
# Processo" do eproc do Rio, lida em 05/10/2026 dentro do quadro embutido, tem
# `#txtAcessoCodigo` e dois botoes SEM ID: "Confirmar" e "Cancelar". Quando o
# identificador falha, o texto e o que resta, e ele e bom o bastante desde que
# o que NAO deve ser clicado esteja nomeado tambem.
TEXTOS_DE_CONFIRMAR = ("confirmar", "validar", "enviar", "ok", "prosseguir")
TEXTOS_A_NUNCA_CLICAR = ("cancelar", "limpar", "voltar", "fechar", "sair")

# Segundo passo da copia integral no eproc, lido da tela real da Justica Federal
# do Rio em 02/10/2026. O primeiro clique nao devolve arquivo: leva a
# `acao=selecionar_processos_agendar_arquivo_completo`, cujo titulo e "Agenda
# geracao de arquivo completo do processo" e cujos unicos botoes proprios sao
# `#btnGerar` ("Gerar Arquivo Completo") e `#btnVoltar`.
#
# "Agenda" no titulo e no nome da acao e um aviso que vale levar a serio: o
# portal pode nao devolver o arquivo na hora, e sim enfileirar a geracao. Por
# isso o codigo abaixo nao afirma que o arquivo vem; ele clica, espera, e
# relata a tela quando nao vier.
# Quanto se espera pelo arquivo no PRIMEIRO clique, o do botao da tela do
# processo. Curto de proposito: em duas execucoes reais, 02 e 05/10/2026, esse
# clique NUNCA devolveu arquivo. O efeito dele e navegar para a tela de
# geracao, e so. Esperar os mesmos 45s da operacao inteira era jogar fora
# quarenta e cinco segundos em toda consulta, por um arquivo que ninguem nunca
# viu chegar por ali. O clique continua; o que encolheu foi a espera.
TETO_DO_DOWNLOAD_DIRETO = 8

# Gravacao em blocos do arquivo completo. Ver `_gravar_em_blocos`.
#
# O BLOCO E O TETO DE MEMORIA desta operacao: nunca se segura mais que isto de
# cada vez, entao um processo de 33 MB custa o mesmo que um de 3 MB. Um mega e
# grande o bastante para nao transformar o download em milhares de escritas
# pequenas, e pequeno o bastante para caber numa maquina apertada, que foi
# exatamente o caso que trouxe este conserto.
TAMANHO_DO_BLOCO = 1024 * 1024

# Prazo da conexao, e nao do arquivo inteiro: o eproc monta o arquivo ANTES de
# comecar a responder, e depois disso os blocos vem em ritmo de rede. Prazo
# curto demais aqui mataria um download que estava indo bem.
TEMPO_DO_BLOCO = 120

BOTAO_GERAR_INTEGRA = "#btnGerar"
MARCA_DA_TELA_DE_GERACAO = "agendar_arquivo_completo"

# O que o portal escreve enquanto monta o arquivo. Lido da tela real do eproc do
# Rio em 05/10/2026: "Status do download: Em processamento: 31% (solicitacao foi
# feita em ...)" e "Dependendo do tamanho do processo, este procedimento pode
# demorar algumas horas". Isso NAO e falha: e a resposta certa a um pedido que
# acabou de ser aceito.
MARCAS_DE_GERACAO_EM_CURSO = ("em processamento", "sendo processado",
                              "aguarde", "em andamento")

# Devolvido quando a geracao foi PEDIDA e aceita, e o arquivo vira depois. Nao e
# arquivo, e tambem nao e falha; confundir os dois fazia o relato terminar em
# "copia nao concluida (TimeoutError)" depois de tudo ter dado certo.
GERACAO_PEDIDA = "geracao pedida"

# Terceiro e ultimo passo, lido da tela real da Justica Federal do Rio em
# 05/10/2026, numa execucao posterior ao pedido de geracao. A MESMA tela que
# antes trazia "Gerar Arquivo Completo" passa a trazer, quando o arquivo fica
# pronto:
#
#     'BAIXAR ARQUIVO PARTE 1'  -> https://eproc-down.jfrj.jus.br/...
#     'BAIXAR ARQUIVO PARTE 2'  -> https://eproc-down.jfrj.jus.br/...
#     'forcar nova geracao de download completo'
#
# Tres coisas que essa leitura ensinou e que nao dava para supor:
#   1. a copia vem PARTIDA, e o numero de partes depende do processo;
#   2. os arquivos moram em OUTRO endereco (`eproc-down`), e nao no portal;
#   3. a mesma tela serve para pedir a geracao e para buscar o resultado.
MARCA_DE_PARTE = "baixar arquivo parte"

# ARQUIVO COMPLETO EM UMA PARTE SO.
#
# Conferido em campo em 30/10/2026, no eproc do Tribunal de Justica do Estado
# do Rio de Janeiro: quando o arquivo nao vem partido, o rotulo perde o
# "PARTE 1" e fica apenas "BAIXAR ARQUIVO". Oito processos ficaram parados por
# causa disso, com o link na tela o tempo todo e o comando clicando em gerar.
#
# A prova de que era so o rotulo esta nos processos que davam certo antes:
# eram justamente os de duas partes.
#
# Comparado por IGUALDADE, e nao por conteudo, para nao casar com frases
# vizinhas que apenas contenham essas duas palavras.
MARCA_DE_ARQUIVO_UNICO = "baixar arquivo"

# A acao que o portal de fato chama, vista no endereco do link. Serve de rede
# para quando o rotulo mudar outra vez: o rotulo e da tela, a acao e do portal.
MARCA_DO_ENDERECO_DO_COMPLETO = "download_completo_download"

# NUNCA clicado por conta propria. Este link descarta o arquivo que ja esta
# pronto e manda gerar tudo de novo: quem o aperta por engano joga fora o
# trabalho e volta para a fila. Esta aqui para ser RECONHECIDO e evitado.
MARCA_DE_NOVA_GERACAO = "nova geracao"


# Marcadores do desafio "Confirme que e humano" do Cloudflare, visto no eproc
# do Tribunal Regional Federal da 2a Regiao em 21 de setembro de 2026.
MARCAS_DESAFIO = (
    'iframe[src*="challenges.cloudflare.com"]',
    'input[name="cf-turnstile-response"]',
    ".cf-turnstile",
    "#cf-challenge-running",
)

# reCAPTCHA do Google NAO entra em MARCAS_DESAFIO, e a diferenca e de desenho.
# O Cloudflare so bota a marca na pagina quando esta cobrando o desafio, entao
# achar a marca e achar o desafio. O reCAPTCHA mora na pagina o tempo todo:
# pode estar vazio, invisivel, ou so ser acionado no envio. Tratar os dois
# igual faria o comando esperar o operador marcar uma caixa que talvez nunca
# apareca, em TODA execucao daquele portal.
#
# Ignora-lo tambem nao serve: o relato diria "desafio: nao" numa tela que
# carrega reCAPTCHA, e quando o portal recusasse o login ninguem saberia por
# que. Entao ele vira AVISO, e nao veredicto.
MARCAS_DE_RECAPTCHA = (
    "#recaptcha",
    ".g-recaptcha",
    'iframe[src*="recaptcha"]',
    'script[src*="recaptcha"]',
    "[data-sitekey]",
)


# Texto que o Turnstile mostra quando REPROVA a verificacao. Visto em campo em
# 21 de setembro de 2026, no eproc do Tribunal Regional Federal da 2a Regiao.
MARCAS_DESAFIO_REPROVADO = (
    "falha na verificacao", "falha na verificação",
    "verification failed", "solucao de problemas", "solução de problemas",
)


def _desafio_reprovado(pagina) -> bool:
    """Diz se o desafio REPROVOU a verificacao, em vez de apenas aguardar.

    A diferenca importa muito para quem esta diante da tela. Aguardando, marcar
    a caixa resolve. Reprovado, marcar a caixa nao resolve nunca: o que foi
    recusado e o navegador automatizado, nao a pessoa. Sem distinguir, o
    operador fica clicando numa caixa que jamais vai passar.

    O texto vive dentro do quadro do proprio Cloudflare, entao a busca percorre
    os quadros da pagina, e nao so o documento principal.
    """
    alvos = [pagina]
    try:
        alvos.extend(pagina.frames)
    except Exception:
        pass
    for alvo in alvos:
        try:
            texto = (alvo.inner_text("body") or "").lower()
        except Exception:
            continue
        if any(marca in texto for marca in MARCAS_DESAFIO_REPROVADO):
            return True
    return False


def _assentar(pagina, segundos: int) -> None:
    """Espera a pagina assentar antes de ler a estrutura.

    Duas esperas, e a segunda existe porque a primeira nao basta: portais que
    montam a tela por script terminam a rede antes de terminar o desenho, e ler
    naquele instante devolve uma pagina vazia que parece um portal sem
    formulario. Sem isso o relato induz ao erro oposto do util: diz que nao ha
    nada onde ha tudo.
    """
    try:
        pagina.wait_for_load_state("networkidle", timeout=min(segundos, 20) * 1000)
    except Exception:
        pass
    try:
        # Um campo ou um botao ja indica tela montada. O tempo curto e de
        # proposito: e retoque, nao espera principal.
        pagina.wait_for_selector(
            "input, select, textarea, button, a[role=button]", timeout=5000
        )
    except Exception:
        pass


def _ha_desafio_humano(pagina) -> bool:
    for marca in MARCAS_DESAFIO:
        try:
            if pagina.query_selector(marca) is not None:
                return True
        except Exception:
            continue
    return False


def recaptcha_na_pagina(pagina) -> Optional[str]:
    """A marca de reCAPTCHA que esta na pagina, se houver, ou None.

    Lido na tela de entrada do DCP do Tribunal de Justica do Rio de Janeiro em
    06/10/2026: `div#recaptcha` presente, e o relato anunciando "desafio de
    verificacao humana detectado: nao". As duas coisas eram verdadeiras ao
    mesmo tempo, e juntas enganavam.

    Devolve a marca para o relato, nunca para decidir esperar o operador: ver
    o comentario em MARCAS_DE_RECAPTCHA.
    """
    for marca in MARCAS_DE_RECAPTCHA:
        try:
            if pagina.query_selector(marca) is not None:
                return marca
        except Exception:
            continue
    return None


def seletor_de_codigo_a_vista(pagina) -> Optional[str]:
    """Campo de codigo visivel na tela, para portal sem seletor registrado.

    Seletor vazio na tabela quer dizer "ainda nao sei ONDE este portal pede o
    codigo", e nao "este portal nao pede". Com os dois tratados igual, a tela
    do segundo fator da Central do Processo Eletronico do Superior Tribunal de
    Justica seria anunciada como "a tela do segundo fator nao apareceu", que e
    o contrario do que estava acontecendo, e mandaria o operador conferir a
    senha quando a senha ja tinha sido aceita.

    Devolve o seletor APENAS para o relato. Quem autoriza preencher um campo
    descoberto assim e o operador, passando --campo-codigo na linha de comando:
    achar sozinho e depois dar permissao a si mesmo esvaziaria a guarda de
    navegacao, que existe justamente para nao agir em tela que nao se conhece.
    """
    try:
        campos, _ = _coletar(pagina)
    except Exception:
        return None
    for campo in campos:
        if not campo.visivel or campo.e_senha:
            continue
        if not _parece_segundo_fator(campo):
            continue
        if campo.identificador:
            return f"#{campo.identificador}"
        if campo.nome:
            return f"input[name={campo.nome}]"
    return None


def achar_opcional(pagina, seletor):
    """`query_selector` que entende seletor vazio e seletor por TEXTO.

    Porta unica para procurar seletor que veio da tabela de portais. O prefixo
    `texto=` e invencao deste projeto, para botao sem identificador, e o
    navegador nao o conhece: passar `texto=Entrar` direto ao `query_selector`
    levanta "Unknown engine". Aconteceu no primeiro ensaio do DCP do Tribunal
    de Justica do Rio de Janeiro, em 06/10/2026, porque so `elemento_visivel`
    sabia ler o prefixo e varios pontos chamavam o navegador sem passar por ela.

    Seletor vazio quer dizer "esta tela nao tem este campo NESTE portal", e nao
    "procure por nada". A diferenca importa porque passar vazio ao navegador
    levanta erro, e o erro cairia DEPOIS de a credencial ja ter sido enviada:
    a tentativa de login estaria gasta e o operador veria um erro de programa
    no lugar da tela do portal. Foi o que quase aconteceu ao levar o PJe para
    o comando de autenticacao, onde nenhuma tela mostrou segundo fator ainda.
    """
    if not seletor or seletor == SEM_SEGUNDO_FATOR:
        return None
    if seletor.startswith(PREFIXO_DE_TEXTO):
        return _por_texto_exato(pagina, seletor[len(PREFIXO_DE_TEXTO):])
    try:
        return pagina.query_selector(seletor)
    except Exception:
        return None


def _aguardar_desafio_humano(
    pagina, seletor_esperado: str, segundos: int, oculto: bool, pronto=None
) -> bool:
    """Espera o OPERADOR resolver o desafio do Cloudflare, na janela aberta.

    Este projeto NAO resolve, contorna nem disfarca o desafio. Ele e um
    controle de seguranca do tribunal, e automatiza-lo seria contornar protecao
    de terceiro em nome do advogado, com o risco recaindo sobre ele. O caminho
    honesto e o unico oferecido: a pessoa marca a caixa, e o programa espera.

    Por isso tambem nao funciona com `--oculto`: sem janela visivel nao ha como
    um humano responder, e fingir que ha seria mentir para o operador.

    Devolve True quando o caminho esta livre, False quando o tempo acabou.
    """
    if not _ha_desafio_humano(pagina):
        return True

    print("\n  DESAFIO DO CLOUDFLARE NA TELA (\"Confirme que e humano\").")
    if oculto:
        print("  O navegador esta oculto, entao ninguem pode responder.")
        print("  Repita o comando SEM --oculto para resolver o desafio a mao.")
        return False
    print("  Este programa nao resolve o desafio: ele e protecao do tribunal, e")
    print("  automatiza-lo seria contorna-la em seu nome, com o risco sendo seu.")
    print(f"\n  >>> Va ate a janela do navegador, marque a caixa e, se houver botao,")
    print(f"  >>> clique em Enviar. Aguardando ate {segundos}s.")

    # Depois do desafio o portal nem sempre volta para a mesma tela: resolvido
    # no meio do login, ele pode ir direto ao segundo fator ou a selecao de
    # perfil. Esperar so por uma tela faria o comando desistir de um login que
    # deu certo.
    if pronto is None:
        def pronto(p):
            alvo = achar_opcional(p, seletor_esperado)
            return alvo is not None and alvo.is_visible()

    limite = time.monotonic() + segundos
    avisado = 0
    while time.monotonic() < limite:
        try:
            if pronto(pagina):
                print("  Desafio resolvido. Seguindo.")
                return True
        except Exception:
            pass
        if _desafio_reprovado(pagina):
            print("\n  O DESAFIO REPROVOU A VERIFICACAO (\"Falha na verificacao\").")
            print("  Marcar a caixa de novo nao resolve: o que foi recusado e o")
            print("  navegador automatizado, nao o senhor. O tribunal ligou um")
            print("  controle cuja finalidade e impedir acesso por programa.")
            print("\n  Este projeto nao disfarca a automacao para passar por ele.")
            print("  Caminhos que continuam valendo:")
            print("    - as fontes publicas (base nacional e Diario Eletronico),")
            print("      que nao tem desafio nem login;")
            print("    - o acesso pelo navegador do proprio advogado, a mao;")
            print("    - perguntar ao tribunal se ha via programatica autorizada.")
            return False
        restante = int(limite - time.monotonic())
        if restante // 30 != avisado // 30 and restante > 0:
            print(f"    aguardando... {restante}s")
        avisado = restante
        pagina.wait_for_timeout(1500)

    ainda = "sim" if _ha_desafio_humano(pagina) else "nao"
    print(f"  Tempo esgotado. Desafio ainda na tela: {ainda}.")
    if ainda == "nao":
        print("  O desafio saiu, mas a tela seguinte nao foi reconhecida.")
        print("  Veja o relato abaixo: pode ser que o portal tenha voltado ao login.")
    else:
        print("  A caixa continua por marcar, ou a resposta nao foi aceita.")
    return False


def _esvaziar_teclado() -> None:
    """Descarta o que foi digitado antes da pergunta.

    Best-effort e silencioso: falhar aqui nao pode atrapalhar a pergunta, que
    e o que importa.
    """
    try:
        import msvcrt

        while msvcrt.kbhit():
            msvcrt.getwch()
        return
    except Exception:
        pass
    try:
        import termios

        termios.tcflush(sys.stdin, termios.TCIFLUSH)
    except Exception:
        pass


# `--reconhecer-apos inicio`: segue o link de inicio da propria tela.
#
# Nasceu em 01/12/2026. No eproc da 2a Regiao a autenticacao desemboca em
# "Alterar Cadastro", e nao no painel, e o endereco do painel leva parametro de
# sessao que nao da para escrever de antemao. Pedir ao advogado que navegasse e
# colasse a tela foi recusado por ele, com razao: nao escala. O link de inicio
# esta na propria tela (`a#btn-home`, medido naquele dia), e segui-lo e
# NAVEGAR para o mesmo portal: passa pela trava como qualquer outro destino,
# inclusive pelos termos de risco, e nao clica em nada.
DESTINO_INICIO = "inicio"
SELETOR_DO_INICIO = "a#btn-home"


def endereco_do_inicio(pagina) -> Optional[str]:
    """O endereco do link de inicio da tela, ou None se ele nao existir."""
    try:
        elemento = pagina.query_selector(SELETOR_DO_INICIO)
        if elemento is None:
            return None
        href = elemento.get_attribute("href") or ""
    except Exception:
        return None
    href = href.strip()
    if not href or href.startswith(("#", "javascript:")):
        return None
    return urljoin(pagina.url, href)


def destino_resolvido(pagina, destino: str) -> Optional[str]:
    """O endereco a reconhecer: o pedido, ou o do link de inicio para `inicio`."""
    if destino.strip().lower() != DESTINO_INICIO:
        return destino
    endereco = endereco_do_inicio(pagina)
    if endereco is None:
        print(f"    O link de inicio ({SELETOR_DO_INICIO}) nao existe nesta tela. "
              "Nada foi lido.")
        return None
    print(f"    Destino: o link de inicio da propria tela ({SELETOR_DO_INICIO}).")
    return endereco


def _abrir_dentro_da_sessao(pagina, guarda, destino: str, segundos: int,
                            descricao: str) -> bool:
    """Leva a sessao ja autenticada a outra tela DO MESMO portal.

    So NAVEGA. A autorizacao acrescentada e de mesma origem e nao libera
    clique nem preenchimento, e o destino passa pelos termos de risco como
    qualquer outro endereco: `dar-ciencia` no proprio portal continua barrado.

    Devolve True quando a tela carregou, e False quando a trava barrou ou a
    pagina nao veio. Em ambos os casos de falha o motivo ja foi impresso: quem
    chama nao precisa repetir o recado, e nao deve seguir lendo a tela.
    """
    guarda.permissoes.append(permissao_de_origem(pagina.url, descricao))
    try:
        guarda.avaliar(Acao.NAVEGAR, destino, url=destino).exigir()
    except NavegacaoBloqueada as exc:
        print(f"    TRAVA: {exc}")
        print("    Nada foi lido. O destino precisa ser do mesmo portal.")
        return False
    try:
        pagina.goto(destino, timeout=segundos * 1000, wait_until="domcontentloaded")
    except Exception as exc:
        print(f"    Nao carregou: {type(exc).__name__}: {exc}")
        return False
    _assentar(pagina, segundos)
    return True


def _reconhecer_dentro_da_sessao(pagina, guarda, destino: str, segundos: int) -> None:
    """Le a estrutura de uma tela DENTRO da sessao ja autenticada.

    O comando `reconhecer` abre sessao nova e por isso nunca enxerga o que so
    existe depois do login: a tela de consulta, a lista de intimacoes, o
    processo. Sem isto, escrever o adaptador de cada portal novo exigiria
    adivinhar seletores, que e o erro que este projeto existe para evitar.

    So LE. A autorizacao e de mesma origem do portal e nao libera clique nem
    preenchimento nenhum, e o destino passa pelos termos de risco como qualquer
    outro endereco.
    """
    # Sem parametro: no eproc o endereco leva valor de sessao, e o relato e
    # feito para ser colado. Visto na medicao de 01/12/2026.
    print(f"\n  RECONHECENDO DENTRO DA SESSAO: {endereco_sem_dado(destino)}")
    if not _abrir_dentro_da_sessao(
            pagina, guarda, destino, segundos,
            "reconhecimento de tela interna, somente leitura"):
        return
    _relatar_tela(pagina, "TELA INTERNA")
    try:
        campos, _ = _coletar(pagina)
    except Exception as exc:
        print(f"    Estrutura ilegivel: {type(exc).__name__}: {exc}")
        return
    print(f"    CAMPOS ({len(campos)}):")
    for c in campos:
        print(f"      {c.linha()}")

    # Portais montam o menu como paineis sanfonados: os links existem no
    # documento mesmo com o painel fechado. Lista-los revela o endereco da tela
    # de consulta sem clicar em nada e sem eu adivinhar, que e o ponto todo do
    # reconhecimento. Visto no e-SAJ de Sao Paulo, 21 de setembro de 2026.
    _relatar_estrutura_de_dados(pagina)
    _listar_ligacoes(pagina)


def _relatar_estrutura_de_dados(pagina, teto: int = 40) -> None:
    """Descreve onde os dados moram, sem mostrar os dados.

    Partes, movimentacoes e documentos vivem em tabelas e em elementos com
    identificador, nao em campos de formulario, entao o relato de campos nao os
    enxerga. Sem isto, escrever a extracao de cada portal exigiria adivinhar
    seletor de tabela.

    Reporta identificador, classe e tamanho, e NAO reporta texto de celula. A
    promessa do reconhecimento e que nenhum dado de processo apareca no relato,
    porque ele e colado em conversa. Nome de parte e teor de movimentacao sao
    justamente o que nao pode sair dali.
    """
    try:
        tabelas = pagina.query_selector_all("table")
    except Exception as exc:
        print(f"    Tabelas ilegiveis: {type(exc).__name__}: {exc}")
        return

    print(f"    TABELAS ({len(tabelas)}), so estrutura, sem conteudo:")
    for i, tabela in enumerate(tabelas[:teto]):
        try:
            ident = tabela.get_attribute("id") or ""
            classe = (tabela.get_attribute("class") or "")[:45]
            linhas = len(tabela.query_selector_all("tr"))
            colunas = len(tabela.query_selector_all("tr:first-child > *"))
        except Exception:
            continue
        rotulo = f"#{ident}" if ident else (f".{classe}" if classe else "(sem id nem classe)")
        print(f"      {rotulo:46s} {linhas} linha(s) x {colunas} coluna(s)")

    try:
        marcados = pagina.query_selector_all("[id]")
    except Exception:
        return
    nomes: list[str] = []
    for el in marcados:
        try:
            ident = el.get_attribute("id") or ""
            marcador = el.evaluate("e => e.tagName.toLowerCase()")
        except Exception:
            continue
        if not ident or marcador in ("script", "style", "link", "meta"):
            continue
        nomes.append(f"{marcador}#{ident}")
    # Teto proprio, e alto: identificador e estrutura pura, nao dado de
    # processo, e cortar em 40 escondeu justamente o que faltava. O e-SAJ poe o
    # identificador da tabela de movimentacoes no `tbody`, nao na `table`, e
    # esses vinham depois do corte. Perder uma execucao autenticada por causa
    # de um teto de listagem e caro: custa uma tentativa e um codigo lido no
    # celular.
    teto_ids = 500
    if nomes:
        # Agrupa ANTES do corte: sem isso, oitocentos irmaos numerados ocupavam
        # as quinhentas linhas e empurravam para fora justamente o que
        # distingue a tela.
        linhas = agrupar_identificadores(nomes)
        print(f"    ELEMENTOS COM IDENTIFICADOR ({len(nomes)} em "
              f"{len(linhas)} familia(s)"
              + (f", mostrando {teto_ids}" if len(linhas) > teto_ids else "") + "):")
        for linha in linhas[:teto_ids]:
            print(f"      {linha}")


# A partir de quantos irmaos numerados a familia vira uma linha so.
TETO_DE_IRMAOS_NUMERADOS = 3

_FINAL_NUMERADO = re.compile(r"^(.*?)(\d+)$")


def agrupar_identificadores(nomes: list[str]) -> list[str]:
    """Junta numa linha so a familia de identificadores que so muda de numero.

    O indice do Visualizador de Processos do Tribunal de Justica do Rio de
    Janeiro, lido em 06/10/2026, tem 1633 elementos com identificador, dos
    quais mais de oitocentos sao `div#node-1`, `div#node-2` e assim por diante.
    O relato gastava quinhentas linhas com eles, empurrava para fora do corte o
    que de fato distingue a tela e tornava a leitura penosa de colar e de ler.

    Numero de irmao nao e informacao: a familia e. Uma linha diz o padrao e
    quantos sao, e quem precisar de um deles sabe como escreve-lo.
    """
    from collections import OrderedDict

    familias: "OrderedDict[str, list[str]]" = OrderedDict()
    for nome in nomes:
        casado = _FINAL_NUMERADO.match(nome)
        chave = casado.group(1) + "<n>" if casado else nome
        familias.setdefault(chave, []).append(nome)

    saida = []
    for chave, membros in familias.items():
        if len(membros) > TETO_DE_IRMAOS_NUMERADOS:
            saida.append(f"{chave} x{len(membros)}")
        else:
            saida.extend(membros)
    return saida


# Parametros de endereco que carregam a identidade de quem esta logado. O
# relato de ligacoes imprime o endereco INTEIRO de proposito: e dele que sai o
# `acao=` de cada tela, que e o ponto do reconhecimento. Mas no painel do eproc
# da 2a Regiao, medido em 01/12/2026, as filas das secoes levam
# `loginUsuario=<inscricao na Ordem>`, e o relato e feito para ser colado em
# conversa. Inscricao na Ordem e dado pessoal, e este repositorio e publico:
# ha guarda propria contra ela neste mesmo projeto desde 22/10/2026.
PARAMETROS_DE_IDENTIDADE = ("loginUsuario", "usuario", "login", "cpf", "oab")

_VALOR_DE_IDENTIDADE = re.compile(
    r"(?i)\b(" + "|".join(PARAMETROS_DE_IDENTIDADE) + r")=[^&#\s]+")


def endereco_sem_inscricao(endereco: str) -> str:
    """O endereco com o valor dos parametros de identidade omitido.

    Omite o VALOR e mantem o nome do parametro: quem le o relato precisa saber
    que a tela pede identidade, e nao precisa saber de quem.
    """
    return _VALOR_DE_IDENTIDADE.sub(lambda m: f"{m.group(1)}=<omitido>",
                                    endereco or "")


def _listar_ligacoes(pagina, teto: int = 60) -> None:
    try:
        ancoras = pagina.query_selector_all("a[href]")
    except Exception as exc:
        print(f"    Ligacoes ilegiveis: {type(exc).__name__}: {exc}")
        return
    vistos: set = set()
    linhas: list[tuple[str, str]] = []
    for a in ancoras:
        try:
            alvo = (a.get_attribute("href") or "").strip()
            texto = " ".join((a.inner_text() or "").split())[:50]
        except Exception:
            continue
        if not alvo or alvo.startswith(("#", "javascript:")) or alvo in vistos:
            continue
        vistos.add(alvo)
        linhas.append((texto, alvo))
    print(f"    LIGACOES ({len(linhas)}"
          + (f", mostrando {teto}" if len(linhas) > teto else "") + "):")
    for texto, alvo in linhas[:teto]:
        print(f"      {texto or '(sem texto)':42s} -> "
              f"{endereco_sem_inscricao(alvo)[:100]}")


# --------------------------------------------------------------------------
# LEITURA DO PAINEL: o nome de cada fila e QUANTOS processos ha nela.
#
# Medido no eproc da 2a Regiao em 01/12/2026. Depois do login a sessao
# desemboca em "Alterar Cadastro"; o link de inicio da propria tela
# (`a#btn-home`) leva ao "Painel do Advogado", e e dali que esta leitura le.
#
# O QUE ELA LE, E O QUE NAO LE. Le nome de localizador ("Processos com prazo
# em aberto") e quantidade (um numero). NAO le, e nao pode ler, numero de
# processo e nome de parte: a saida do terminal e colada em conversa, e numero
# e nome sao dado de cliente num repositorio publico. O guarda disso nao e a
# boa vontade de quem escreve: e `rotulo_de_localizador`, que RECUSA todo texto
# com corrida de digitos, e `quantidade_de_localizador`, que recusa numero
# grande demais para ser contagem de fila.
#
# E ELA NAO CLICA EM NADA. Clicar num localizador do painel abre a lista de
# intimacoes, e abrir intimacao DA CIENCIA e inicia prazo. A leitura so olha a
# tela onde o inicio parou.
# --------------------------------------------------------------------------

# A partir de quantos digitos seguidos o texto deixa de ser nome de fila e
# passa a poder ser dado de alguem. Rotulo de verdade chega a tres ("art. 334
# do Codigo de Processo Civil", "ultimos 30 dias"); numero de processo tem sete
# so no sequencial, e inscricao na Ordem tem seis.
DIGITOS_QUE_DENUNCIAM_DADO = 4

# Quantos digitos uma contagem de fila pode ter. Cinco cabe qualquer acervo de
# banca e nao cabe sequencial de processo, que tem sete.
DIGITOS_DA_QUANTIDADE = 5

TETO_DO_ROTULO = 70

_CORRIDA_DE_DIGITOS = re.compile(r"\d{%d,}" % DIGITOS_QUE_DENUNCIAM_DADO)
_SO_DIGITOS = re.compile(r"^\d+$")


@dataclass(frozen=True)
class Localizador:
    """Uma fila do painel: como ela se chama e quantos processos ha nela."""

    nome: str
    quantidade: int


@dataclass(frozen=True)
class GrupoDoPainel:
    """Um bloco do painel, com as filas que ele reune."""

    nome: str
    localizadores: tuple


def rotulo_de_localizador(texto: Optional[str]) -> Optional[str]:
    """O nome da fila, ou None quando aquele texto nao pode ser publicado.

    Recusa, de proposito, mais do que o estritamente necessario: texto longo,
    texto so de digitos e qualquer texto com corrida de digitos. Deixar passar
    um numero de processo custa muito mais do que perder um rotulo.
    """
    limpo = " ".join((texto or "").split())
    if not limpo or len(limpo) > TETO_DO_ROTULO:
        return None
    if _SO_DIGITOS.match(limpo) or _CORRIDA_DE_DIGITOS.search(limpo):
        return None
    return limpo


def quantidade_de_localizador(texto: Optional[str]) -> Optional[int]:
    """Quantos processos ha na fila, ou None quando aquilo nao e contagem."""
    limpo = " ".join((texto or "").split())
    if not _SO_DIGITOS.match(limpo) or len(limpo) > DIGITOS_DA_QUANTIDADE:
        return None
    return int(limpo)


def localizadores_da_linha(celulas) -> tuple[list, list]:
    """Casa cada rotulo com a quantidade que vem DEPOIS dele, na mesma linha.

    `celulas` sao pares (texto, identificador) na ordem em que aparecem.

    Ler pela ORDEM, e nao por coluna fixa, e o ponto. A medicao de 01/12/2026
    mostrou tabelas de quatro colunas e de duas na mesma tela, e um relato de
    estrutura nao diz em qual coluna mora o numero. Supor a coluna custaria
    outra autenticacao para descobrir que a suposicao estava errada.

    Devolve o que casou e, em separado, os rotulos que ficaram SEM quantidade.
    Os orfaos sao relatados, nunca descartados em silencio: e por eles que se
    descobre que a tela mudou de forma.
    """
    achados: list = []
    orfaos: list = []
    pendente: Optional[str] = None
    for texto, identificador in celulas:
        quantidade = quantidade_de_localizador(texto)
        if quantidade is not None:
            if pendente is not None:
                achados.append(Localizador(pendente, quantidade))
                pendente = None
            continue
        rotulo = (rotulo_de_localizador(texto)
                  or rotulo_de_localizador(identificador))
        if rotulo is None:
            continue
        if pendente is not None:
            orfaos.append(pendente)
        pendente = rotulo
    if pendente is not None:
        orfaos.append(pendente)
    return achados, orfaos


def _celulas_da_linha(linha) -> list:
    """Os pares (texto, identificador) de uma linha, na ordem da tela.

    Quando a celula tem dentro dela uma ligacao cujo texto e a contagem, a
    celula vira DUAS: o rotulo primeiro e a contagem depois. No painel medido a
    contagem e um link, e sem esta separacao o texto da celula sairia como
    "Processos com prazo em aberto 1", que nao casa com nada.
    """
    pares: list = []
    try:
        celulas = linha.query_selector_all("td, th")
    except Exception:
        return pares
    for celula in celulas:
        try:
            texto = celula.inner_text() or ""
        except Exception:
            texto = ""
        try:
            identificador = celula.get_attribute("id") or ""
        except Exception:
            identificador = ""
        contagens: list = []
        try:
            for ancora in celula.query_selector_all("a"):
                dentro = ancora.inner_text() or ""
                if quantidade_de_localizador(dentro) is not None:
                    contagens.append(dentro)
        except Exception:
            contagens = []
        if contagens:
            proprio = texto
            for cada in contagens:
                proprio = proprio.replace(cada, " ")
            pares.append((proprio, identificador))
            pares.extend((cada, "") for cada in contagens)
        else:
            pares.append((texto, identificador))
    return pares


def _nome_do_grupo(bloco) -> str:
    """Como o bloco se chama: a legenda dele, ou o identificador dele."""
    try:
        legenda = bloco.query_selector("legend")
    except Exception:
        legenda = None
    if legenda is not None:
        try:
            nome = rotulo_de_localizador(legenda.inner_text())
        except Exception:
            nome = None
        if nome:
            return nome
    try:
        return rotulo_de_localizador(bloco.get_attribute("id")) or "(bloco sem nome)"
    except Exception:
        return "(bloco sem nome)"


def ler_painel(pagina) -> tuple[list, list]:
    """Le o painel inteiro: os blocos, suas filas e as quantidades.

    Le apenas os blocos MAIS INTERNOS. Portal aninha bloco dentro de bloco, e
    contar o de fora junto com o de dentro faria cada fila aparecer duas vezes,
    com nomes de grupo diferentes, que e pior do que nao contar.
    """
    try:
        blocos = pagina.query_selector_all("fieldset")
    except Exception as exc:
        print(f"    Painel ilegivel: {type(exc).__name__}: {exc}")
        return [], []

    grupos: list = []
    orfaos: list = []
    for bloco in blocos:
        try:
            if bloco.query_selector("fieldset") is not None:
                continue
        except Exception:
            pass
        nome = _nome_do_grupo(bloco)
        try:
            linhas = bloco.query_selector_all("tr")
        except Exception:
            continue
        do_bloco: list = []
        for linha in linhas:
            achados, sobras = localizadores_da_linha(_celulas_da_linha(linha))
            do_bloco.extend(achados)
            orfaos.extend(f"{nome}: {cada}" for cada in sobras)
        if do_bloco:
            grupos.append(GrupoDoPainel(nome, tuple(do_bloco)))
    return grupos, orfaos


def relatar_painel(grupos: list, orfaos: list, teto_de_orfaos: int = 30) -> None:
    """Imprime o painel lido: nome e quantidade, e nada alem disso."""
    print("\n  PAINEL DO ADVOGADO")
    print("  Nome do localizador e QUANTIDADE. Nenhum processo foi aberto,")
    print("  entao ninguem recebeu ciencia e nenhum prazo comecou por isto.")

    if not grupos:
        print("\n  NENHUM LOCALIZADOR RECONHECIDO nesta tela.")
        print("  Isso NAO quer dizer que nao ha prazo: quer dizer que a leitura")
        print("  nao reconheceu a tela. Confira com `--reconhecer-apos inicio`,")
        print("  que imprime a estrutura, antes de concluir qualquer coisa.")
    total = 0
    filas = 0
    for grupo in grupos:
        print(f"\n    {grupo.nome}")
        for cada in grupo.localizadores:
            print(f"      {cada.quantidade:>6}  {cada.nome}")
            total += cada.quantidade
            filas += 1
    if grupos:
        print(f"\n  {len(grupos)} bloco(s), {filas} localizador(es), "
              f"{total} processo(s) somado(s).")

    if orfaos:
        # Orfao e o aviso de que a tela mudou de forma. Calar aqui faria a
        # leitura parecer completa justamente quando ela deixou de ser.
        print(f"\n  SEM QUANTIDADE AO LADO ({len(orfaos)}): o rotulo foi lido e "
              "o numero nao.")
        print("  A tela pode ter mudado de forma. Nao conclua ausencia de prazo "
              "destes:")
        for cada in orfaos[:teto_de_orfaos]:
            print(f"      {cada}")


def painel_do_advogado(
    url: Optional[str],
    tribunal: str,
    sistema: str,
    *,
    confirmado: bool = False,
    perfil: Optional[str] = None,
    oculto: bool = False,
    segundos: int = 45,
    espera_humana: int = ESPERA_HUMANA_PADRAO,
    reenviar: bool = False,
    cofre: Optional[Cofre] = None,
    estado: Optional[Estado] = None,
) -> int:
    """Autentica UMA vez, vai ao inicio e le o painel. Nao abre nada.

    Existe para responder "quanta coisa ha para fazer" sem dar ciencia a nada.
    Era a pergunta que so tinha resposta abrindo a lista de intimacoes, e abrir
    intimacao inicia prazo: a pergunta barata estava custando caro.
    """
    def depois(pagina, guarda, estado_local, identidade):
        destino = destino_resolvido(pagina, DESTINO_INICIO)
        if destino is None:
            return 1
        print(f"\n  INDO AO PAINEL: {endereco_sem_dado(destino)}")
        if not _abrir_dentro_da_sessao(
                pagina, guarda, destino, segundos,
                "leitura do painel, somente leitura"):
            return 1
        try:
            print(f"    Titulo: {pagina.title()!r}")
        except Exception:
            pass
        grupos, orfaos = ler_painel(pagina)
        relatar_painel(grupos, orfaos)
        estado_local.registrar(
            acao="leitura_de_painel", tribunal=identidade.tribunal,
            sistema=identidade.sistema,
            resultado=f"{len(grupos)} bloco(s), {len(orfaos)} sem quantidade")
        return 0 if grupos else 1

    return autenticar(
        url, tribunal, sistema, confirmado=confirmado, perfil=perfil,
        oculto=oculto, segundos=segundos, espera_humana=espera_humana,
        reenviar=reenviar, cofre=cofre, estado=estado, apos_autenticar=depois,
    )


def _codigo_do_operador(rotulo: str, tamanho: Optional[int], oculto: bool,
                        rotulo_do_campo: Optional[str] = None,
                        origem: Optional[str] = None) -> Optional[str]:
    """Pede ao operador o codigo do segundo fator.

    Nem todo portal usa codigo gerado de semente. O e-SAJ de Sao Paulo envia um
    por mensagem ou e-mail, verificado em campo em 21 de setembro de 2026 pelo
    botao "Receber novo codigo" e pela ausencia de semente no cofre. Para esses,
    o cofre nao tem o que gerar: quem tem o codigo e a pessoa.

    Sem janela e sem terminal nao ha a quem perguntar, entao recusa em vez de
    ficar esperando uma resposta que nunca vem. Vale para a ferramenta do
    servidor, que roda sempre oculta.
    """
    if oculto:
        print("  [PARADO] O portal pede um codigo que ELE envia, e nao ha como")
        print("           perguntar a ninguem nesta execucao. Rode pela linha de")
        print("           comando, sem --oculto, com o codigo em maos.")
        return None
    if not sys.stdin or not sys.stdin.isatty():
        print("  [PARADO] O portal pede um codigo enviado por ele, e esta execucao")
        print("           nao tem terminal para perguntar. Rode direto no PowerShell.")
        return None

    # Teclas digitadas enquanto o navegador carregava ficam na fila e sao
    # consumidas pela primeira pergunta, que entao recusa um codigo que o
    # operador nem chegou a digitar. Visto em campo em 21 de setembro de 2026.
    _esvaziar_teclado()

    limite = f" ({tamanho} digitos)" if tamanho else ""
    # Nem todo codigo e ENVIADO pelo portal: o PJe pede o do aplicativo
    # autenticador, e dizer "confira sua mensagem ou e-mail" mandava o operador
    # esperar uma mensagem que nunca chegaria. Quando a tela traz o proprio
    # rotulo do campo, ele e repetido aqui: o portal explica melhor do que uma
    # suposicao minha sobre como cada tribunal manda o codigo.
    if rotulo_do_campo:
        print(f"\n  O portal pede um codigo{limite}. Ele diz: {rotulo_do_campo!r}")
    elif origem == "aplicativo":
        print(f"\n  O portal pede um codigo{limite} do seu APLICATIVO autenticador.")
        print("  Nao espere mensagem nem e-mail: este codigo nao e enviado.")
    elif origem == "enviado":
        print(f"\n  O portal ENVIOU um codigo{limite}, por mensagem ou e-mail.")
    else:
        print(f"\n  O portal pede um codigo{limite}. Pode vir por mensagem, por")
        print("  e-mail ou do seu aplicativo autenticador, conforme o tribunal.")
    print("  Ele tem validade curta, entao digite assim que o tiver.")
    for tentativa in range(3):
        try:
            digitado = input(f"  Codigo para {rotulo} (vazio cancela): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n  Cancelado pelo operador. Nada foi enviado.")
            return None
        if not digitado:
            print("  Cancelado. Nada foi enviado.")
            return None
        if not digitado.isdigit():
            print("  So digitos. Tente de novo.")
            continue
        if tamanho and len(digitado) != tamanho:
            print(f"  O campo aceita {tamanho} digitos e voce informou {len(digitado)}.")
            continue
        return digitado
    print("  Tres tentativas de digitacao sem acerto. Nada foi enviado.")
    return None


def _reenviar_credencial(
    pagina, guarda, url, login, senha, campo_usuario, campo_senha,
    campo_senha_oculto, botao_entrar, segundos,
) -> bool:
    """Reenvia a credencial UMA vez, apos o desafio ter sido resolvido.

    Nao e repetir uma tentativa recusada. A primeira nunca chegou a ser
    avaliada: foi desviada para o desafio do Cloudflare, e o portal devolveu o
    formulario em branco. Quem chama ja conferiu que nao ha mensagem de erro na
    tela e que o operador autorizou na linha de comando.

    Nao conta como nova tentativa no teto, pelo mesmo motivo: e a conclusao do
    envio que ja foi contado, nao um segundo envio.
    """
    for seletor, valor, rotulo in (
        (campo_usuario, login, "usuario"), (campo_senha, senha, "senha"),
    ):
        elemento = achar_opcional(pagina, seletor)
        if elemento is None:
            print(f"    [FALHA] Campo de {rotulo} sumiu. Nada reenviado.")
            return False
        guarda.pode_executar(Acao.PREENCHER, seletor, url=pagina.url)
        elemento.click()
        elemento.fill(valor)

    alvo = achar_opcional(pagina, campo_senha_oculto)
    if not alvo or alvo.evaluate("e => (e.value || '').length") != len(senha):
        print("    [ABORTADO] A senha nao chegou ao campo enviado. Nada reenviado.")
        return False

    guarda.pode_executar(Acao.CLICAR, botao_entrar, url=pagina.url)
    botao = achar_opcional(pagina, botao_entrar)
    if botao is None:
        print("    [FALHA] Botao de entrar sumiu. Nada reenviado.")
        return False
    print("    Credencial reenviada (uma vez).")
    botao.click()
    try:
        pagina.wait_for_load_state("networkidle", timeout=segundos * 1000)
    except Exception:
        pass
    return True


def _ja_autenticado(pagina) -> bool:
    """Diz se a sessao ja esta aberta, por evidencia positiva na tela.

    So devolve verdadeiro quando a tela de selecao de perfil esta presente.
    Essa tela nao existe antes da autenticacao, entao serve de prova; deduzir
    do endereco ou da ausencia da tela de codigo seria concluir a partir de
    ausencia, e o preco de errar aqui e seguir como autenticado quando a
    credencial foi recusada.
    """
    try:
        _, botoes = _coletar(pagina)
    except Exception:
        return False
    return bool(_perfis_disponiveis(botoes))


# Prova POSITIVA de sessao aberta, por sistema. Cada entrada e um seletor que
# so existe DEPOIS do login, conferido nos mapas das duas telas reais.
#
#   eproc  o mapa da tela de entrada (02/10/2026) tem `#txtUsuario`, `#pwdSenha`
#          e `#sidebar-searchbox`, e NAO tem a barra de busca de processo. O
#          mapa de dentro, do mesmo dia, tem `#txtNumProcessoPesquisaRapida` em
#          `form#formPesquisaRapida`. A presenca dela separa as duas telas.
#
# O PJe nao esta aqui de proposito: nenhuma tela interna dele foi lida ainda, e
# inventar uma prova faria o comando seguir como autenticado sem estar.
PROVA_DE_SESSAO_POR_SISTEMA = {
    "eproc": ("#txtNumProcessoPesquisaRapida",),
}


def _sessao_ja_aberta(pagina, sistema: str) -> bool:
    """Diz se a sessao ja vale, por PROVA POSITIVA e nunca por ausencia.

    Duas condicoes, as duas necessarias. Nao pode haver formulario de login na
    tela, e tem de haver algo que so existe depois do login. Concluir por
    ausencia aqui seria o pior erro possivel: o comando seguiria como
    autenticado numa tela de erro ou de manutencao, tentaria consultar, e o
    operador leria "processo nao encontrado" sobre um processo que existe.
    """
    if _tem_formulario_de_login(pagina):
        return False
    if _ja_autenticado(pagina):
        return True
    for prova in PROVA_DE_SESSAO_POR_SISTEMA.get((sistema or "").lower().strip(), ()):
        if elemento_visivel(pagina, prova) is not None:
            return True
    return False


def caminhos_de_navegacao(ligacoes) -> list[str]:
    """Caminhos distintos das ligacoes da tela, SEM texto e SEM parametros.

    Depois do login, a pergunta que importa e para onde ir: onde fica a
    consulta, onde ficam os autos. Isso esta nos enderecos do menu.

    O texto da ligacao NAO e impresso, e a parte depois da interrogacao
    tambem nao. Numa tela de painel, o texto de um item costuma ser o nome de
    uma parte ou o numero de um processo, e os parametros carregam
    identificador de cliente; o caminho, sozinho, diz o que precisa ser dito
    sem levar dado de ninguem para um relatorio que vai ser colado num chat.
    """
    from urllib.parse import urlparse

    vistos = []
    for ligacao in ligacoes:
        try:
            href = (ligacao.get_attribute("href") or "").strip()
        except Exception:
            continue
        if not href or href.startswith(("javascript:", "mailto:")):
            continue
        # `#` sozinho, ou `#secao`, e ancora na propria pagina e nao leva a
        # lugar nenhum. Mas `#/rota` e caminho de aplicacao de pagina unica, e
        # e ali que mora o menu inteiro desses portais. Descartar os dois
        # juntos fazia o relato do IdServerJus do Tribunal de Justica do Rio de
        # Janeiro, lido em 06/10/2026, sair sem um caminho sequer, bem na tela
        # de escolha do sistema. A regra de nao imprimir parametro continua
        # valendo: o que vem depois da interrogacao fica de fora.
        if href.startswith("#"):
            if not href.startswith("#/"):
                continue
            caminho = href.split("?", 1)[0]
            if caminho not in vistos:
                vistos.append(caminho)
            continue
        pedaco = urlparse(href)
        caminho = pedaco.path or "/"
        if pedaco.netloc:
            caminho = f"{pedaco.scheme}://{pedaco.netloc}{caminho}"
        if caminho not in vistos:
            vistos.append(caminho)
    return vistos


# Quantos botoes com o MESMO texto ainda contam como controle. Acima disso sao
# itens de uma lista, e o rotulo de cada um e conteudo, nao estrutura.
TETO_DE_BOTOES_IGUAIS = 2

_NUMERO_CNJ = re.compile(r"\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}")
_DATA = re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b")
_SEQUENCIA_LONGA = re.compile(r"\b\d{8,}\b")


def sem_dado_de_processo(texto: str) -> str:
    """Troca por marca o que, num rotulo, e dado e nao estrutura."""
    limpo = texto or ""
    limpo = _NUMERO_CNJ.sub("<numero de processo>", limpo)
    limpo = _DATA.sub("<data>", limpo)
    limpo = _SEQUENCIA_LONGA.sub("<numero>", limpo)
    return limpo



def abrir_a_tela(pagina, destino: str, segundos: int, *, erro,
                 ja_autenticou: bool = False) -> None:
    """Abre uma tela de portal e, se ele demorar, DIZ ISSO.

    Nasceu em `pje.py` em 29/11/2026, quando a consulta publica do Tribunal
    de Justica do Rio de Janeiro estourou o teto de 30 segundos e o comando
    terminou com trinta linhas de rastreamento do Playwright. Medido do lado
    de fora: a pagina final levava 55 segundos. O portal e lento; o teto e
    que era curto.

    Mudou para ca em 30/11/2026, quando a consulta publica do Portal de
    Servicos passou a precisar da mesma cortesia. Copiar o trecho criaria o
    quarto caso de informacao duplicada da semana, e duplicata nao fica
    igual: fica divergente.

    `erro` e a recusa que cada portal levanta, porque quem chama trata a sua
    propria. DUAS COISAS QUE A FRASE NUNCA PODE CONFUNDIR: demora do portal
    nao e ausencia do processo, e depois de autenticar a tentativa da conta
    do escritorio JA FOI PAGA, entao repetir custa outra.
    """
    try:
        from playwright.sync_api import TimeoutError as _TempoEsgotado
    except ImportError:  # pragma: no cover - sem navegador nao se chega aqui
        _TempoEsgotado = ()
    try:
        pagina.goto(destino, timeout=segundos * 1000,
                    wait_until="domcontentloaded")
    except _TempoEsgotado:
        custo = (
            "A tentativa de autenticacao JA FOI CONSUMIDA: repetir gasta "
            "outra. "
            if ja_autenticou else
            "Nada foi pesquisado, e isto nao custou tentativa nenhuma. "
        )
        raise erro(
            f"A tela do portal nao respondeu em {segundos} segundos. "
            f"{custo}"
            "O portal esta lento, nao ausente: isto NAO diz que o processo "
            "nao existe. Repita dando mais tempo, com --segundos 120, e se "
            "insistir, tente mais tarde."
        ) from None


def endereco_sem_dado(url: str, teto: int = 100) -> str:
    """O endereco como ele pode ser lido em voz alta, impresso ou colado.

    Endereco nao e estrutura: depois da busca, e nele que viaja o numero do
    processo. O relato prometia nao imprimir dado de cliente e imprimia o
    endereco cru, com parametros, exatamente nas telas onde ja ha processo.

    Corta no `?`, como a lista de abas sempre fez, e ainda passa o resto por
    `sem_dado_de_processo`: ha portal que poe o numero no proprio caminho, e
    nesse caso cortar o parametro nao resolveria nada.
    """
    limpo = (url or "").split("?")[0].split("#")[0]
    marca = (url or "")[len(limpo):].split("?")[0]
    return sem_dado_de_processo(limpo + marca)[:teto]


def linhas_de_botoes(botoes, prefixo: str = "") -> list[str]:
    """Descreve os botoes SEM despejar o indice do processo junto.

    Lido no Visualizador de Processos do Tribunal de Justica do Rio de Janeiro
    em 06/10/2026: a arvore de documentos e feita de botoes, e o rotulo de cada
    um e o proprio andamento ("Alternar 45 - Juntada - Extrato da GRERJ - dia
    27/04/2018"). O relato prometia nao imprimir texto de celula e imprimiu os
    andamentos, porque ali eles nao estao em celula nenhuma: estao em rotulo de
    botao. A promessa estava certa e a regra que a sustentava era estreita
    demais, e o relato foi colado numa conversa.

    A regra nova separa controle de item de lista pela REPETICAO. Botao de
    barra de ferramentas e unico: "Baixar o processo atual em PDF" aparece uma
    vez. Item de arvore vem aos montes, todos com o mesmo texto visivel
    ("expand_more"), cada um com um rotulo diferente, e e o rotulo que carrega
    o dado. Grupo grande vira contagem, sem rotulo nenhum.

    O que ainda imprime passa por `sem_dado_de_processo`, como segunda rede.
    """
    from collections import OrderedDict

    grupos: "OrderedDict[str, list]" = OrderedDict()
    for botao in botoes:
        grupos.setdefault((botao.texto_visivel or "")[:50], []).append(botao)

    saida = []
    for texto, membros in grupos.items():
        if len(membros) > TETO_DE_BOTOES_IGUAIS:
            # Quantos do grupo estao de fato na janela. Um grupo de oito em que
            # NENHUM esta na tela e exatamente o que parou a consulta em
            # 09/10/2026, e a contagem antiga nao mostrava isso: dizia so
            # "x8". Sem este numero o relato nao distingue "o botao nao existe"
            # de "o botao existe e esta abaixo da dobra".
            saida.append(
                f"{prefixo}{texto!r} x{len(membros)}  "
                f"({sum(1 for b in membros if b.na_tela)} na tela)  "
                "(rotulos omitidos: em grupo grande, rotulo e conteudo do processo)")
            continue
        for botao in membros:
            alvo = (botao.identificador and f"#{botao.identificador}") or (
                botao.nome and f"[name={botao.nome}]") or "(sem id)"
            marca = (f" rotulo={sem_dado_de_processo(botao.rotulo)!r}"
                     if botao.rotulo else "")
            if not botao.visivel:
                lugar = "  OCULTO"
            elif not botao.na_tela:
                lugar = f"  FORA DA TELA ({botao.caixa or 'sem caixa'})"
            else:
                lugar = "  na tela"
            saida.append(
                f"{prefixo}{alvo:40s} {sem_dado_de_processo(texto)!r}{marca}{lugar}")
    return saida


# O dominio de primeiro nivel da Justica brasileira. Ele e RESTRITO: so orgao
# do Poder Judiciario registra sob ele, e e isso que torna a regra abaixo
# segura sem precisar listar servidor por servidor.
DOMINIO_DA_JUSTICA = ".jus.br"


def anfitriao_de(endereco: str) -> str:
    """So o servidor do endereco, que e o que decide para onde vai a senha."""
    from urllib.parse import urlparse

    try:
        return urlparse(endereco or "").netloc or "(endereco sem servidor)"
    except Exception:
        return "(endereco ilegivel)"


def do_mesmo_tribunal(endereco_da_pagina: str, endereco_do_quadro: str) -> bool:
    """Diz se o quadro pertence a Justica, e nao a um terceiro.

    Era `netloc != casa`, igualdade exata de servidor, e isso ficou estreito
    demais em 23/10/2026: a Area de Download do PJe do Rio poe o conteudo num
    quadro servido por `pje-frontend-docs.tjrj.jus.br`, enquanto a pagina vem
    de `tjrj.pje.jus.br`. Servidores diferentes, mesmo tribunal, e o relato
    saiu descrevendo so a moldura: 84 elementos, nenhum do que importava.

    Comparar o dominio registravel tambem nao resolve: `tjrj.pje.jus.br` da
    `pje.jus.br` e `pje-frontend-docs.tjrj.jus.br` da `tjrj.jus.br`. Sao
    DOMINIOS diferentes de verdade, do sistema nacional e do tribunal, e
    ambos legitimos.

    A regra que funciona e a do dominio: `.jus.br` e restrito ao Poder
    Judiciario. Quadro servido de la e sistema de tribunal; o video do YouTube
    da pagina inicial continua de fora, que e o caso para o qual a regra
    antiga nasceu.

    Esta funcao decide o que o programa LE, nunca o que ele faz: quem autoriza
    acao e a trava de navegacao, por outro caminho.
    """
    from urllib.parse import urlparse

    try:
        casa = (urlparse(endereco_da_pagina).netloc or "").lower()
        fora = (urlparse(endereco_do_quadro).netloc or "").lower()
    except Exception:
        return False
    if not casa or not fora:
        return False
    if fora == casa:
        return True
    return casa.endswith(DOMINIO_DA_JUSTICA) and fora.endswith(DOMINIO_DA_JUSTICA)


def quadros_do_mesmo_portal(pagina, teto: int = 3) -> list:
    """Quadros embutidos que pertencem a Justica, nunca a terceiros.

    O Portal de Servicos do Tribunal de Justica do Rio de Janeiro poe a
    consulta processual inteira dentro de um `iframe`. Lido em 06/10/2026, o
    relato da tela dizia "0 campos de 10" e listava campos de um formulario de
    fale-conosco: o formulario que importa estava no quadro, e o relato nao
    descia ate la. Para quem le o relato, a tela parecia vazia.

    Quem decide se o quadro entra e `do_mesmo_tribunal`, e o porque esta la.
    """
    try:
        casa = pagina.url
        quadros = list(pagina.frames or [])[1:]
    except Exception:
        return []
    escolhidos = []
    for quadro in quadros:
        try:
            endereco = quadro.url or ""
        except Exception:
            continue
        if not endereco or endereco.startswith("about:"):
            continue
        if not do_mesmo_tribunal(casa, endereco):
            continue
        escolhidos.append(quadro)
        if len(escolhidos) >= teto:
            break
    return escolhidos


def _relatar_tela(pagina, titulo: str) -> None:
    """Descreve a tela atual, sem tocar em nada.

    Existe porque o clique na copia integral NAO devolve arquivo: o eproc abre
    uma tela intermediaria pedindo que o arquivo seja gerado. Adivinhar o
    seletor dessa tela seria exatamente o erro que este projeto evita, entao o
    comando relata o que encontrou e para, para que o seletor real seja
    conferido em campo antes de virar codigo.

    GRAVA a tela, alem de descreve-la, e isso foi acrescentado em 23/10/2026
    depois de uma promessa que o programa nao cumpria. `--gravar-telas` anuncia
    "Gravando a FORMA de cada tela", mas `gravar_a_tela` so era chamada em
    `dcp.py` e num ponto de `portal.py`: o caminho do PJe nunca gravava nada.
    O advogado rodou a consulta do PJe com a opcao ligada, os autos abriram,
    e a tela que eu precisava para escrever o extrator nao estava no disco.
    Descobrir isso custou a corrida inteira, que gasta uma autenticacao.

    Relatar e gravar sao a MESMA ocasiao: o relato acontece exatamente onde a
    tela interessa, porque e onde o programa para ou chega a algum lugar novo.
    Separar as duas coisas era so o motivo de uma delas faltar.

    A gravacao nunca derruba o relato: `gravar_a_tela` ja devolve `None` em vez
    de levantar, e aqui ela entra protegida de qualquer jeito.
    """
    try:
        from .telas import gravar_a_tela

        gravar_a_tela(pagina, sem_acento(titulo).lower().replace(" ", "-")[:60])
    except Exception:
        # Gravar e conveniencia de diagnostico. Falhar aqui nao pode tirar do
        # operador o relato, que e o que ele esta esperando ver.
        pass
    print(f"\n    ----- {titulo} -----")
    print(f"    Endereco: {endereco_sem_dado(pagina.url)}")
    try:
        print(f"    Titulo: {pagina.title()!r}")
    except Exception:
        pass
    try:
        campos, botoes = _coletar(pagina)
    except Exception as exc:
        primeira = " ".join(str(exc).split("\n")[0].split())[:160]
        print(f"    Nao foi possivel ler a estrutura: {type(exc).__name__}: {primeira}")
        return
    janela = janela_de(pagina)
    print(f"    JANELA MEDIDA: {janela['width']}x{janela['height']} "
          "(e contra ela que 'na tela' e decidido)")
    print(f"    {relatar_a_medida_do_conteudo(pagina)}")
    visiveis = [b for b in botoes if b.na_tela]
    # Os campos vinham sendo coletados e NUNCA impressos. O relato existe para
    # que um seletor seja escrito a partir da tela real, e sem os campos ele
    # servia so para metade do trabalho: no e-SAJ os campos foram achados por
    # acaso, na lista de elementos com identificador, e na tela de segundo
    # fator do PJe, em 22/09/2026, nao havia essa lista e o relato terminou
    # sem dizer onde se digita o codigo. Nenhum VALOR e impresso, so a forma.
    na_tela = [c for c in campos if c.na_tela]
    print(f"    CAMPOS NA TELA ({len(na_tela)} de {len(campos)}):")
    for c in na_tela:
        alvo = (c.identificador and f"#{c.identificador}") or (
            c.nome and f"[name={c.nome}]") or "(sem id)"
        marcas = [f"tipo={c.tipo or '?'}"]
        if c.e_senha:
            marcas.append("SENHA")
        if c.rotulo:
            marcas.append(f"rotulo={c.rotulo[:30]!r}")
        print(f"      {alvo:40s} {' '.join(marcas)}")
    if not na_tela:
        for c in campos[:20]:
            alvo = (c.identificador and f"#{c.identificador}") or (
                c.nome and f"[name={c.nome}]") or "(sem id)"
            print(f"      (fora da tela) {alvo:30s} tipo={c.tipo or '?'}")
        if not campos:
            print("      (nenhum)")

    print(f"    BOTOES NA TELA ({len(visiveis)} de {len(botoes)}):")
    for linha in linhas_de_botoes(visiveis, prefixo="      "):
        print(linha)
    if not visiveis:
        for linha in linhas_de_botoes(botoes[:20], prefixo="      (fora da tela) "):
            print(linha)
    try:
        quadros = pagina.query_selector_all("iframe")
        if quadros:
            print(f"    QUADROS EMBUTIDOS ({len(quadros)}):")
            for q in quadros[:10]:
                print(f"      src={(q.get_attribute('src') or '(sem src)')[:90]}")
    except Exception:
        pass
    # Antes do resto: numa tela cujo conteudo mora em quadro, o relato do
    # documento de fora descreve a moldura e nada mais.
    for quadro in quadros_do_mesmo_portal(pagina):
        try:
            dentro, acoes = _coletar(quadro)
        except Exception as exc:
            print(f"    QUADRO {endereco_sem_dado(quadro.url, 90)}: ilegivel "
                  f"({type(exc).__name__})")
            continue
        print(f"\n    ----- DENTRO DO QUADRO {endereco_sem_dado(quadro.url, 90)} -----")
        print(f"    {relatar_a_medida_do_conteudo(quadro)}")
        # A contagem e a dos que estao NA TELA, mesmo quando a lista impressa
        # e a de reserva. Antes a linha reaproveitava o tamanho da lista
        # impressa, e com a reserva de vinte itens ela anunciava "20 de 61" com
        # ZERO botoes na janela: o numero que importava desaparecia atras do
        # teto da reserva, e a corrida de 09/10/2026 foi lida como se houvesse
        # botao na tela quando nao havia nenhum.
        na_tela_no_quadro = [c for c in dentro if c.na_tela]
        print(f"    CAMPOS NO QUADRO ({len(na_tela_no_quadro)} de {len(dentro)} na tela):")
        for c in (na_tela_no_quadro or dentro[:20]):
            print(f"      {c.linha()}")
        if not dentro:
            print("      (nenhum)")
        visiveis_no_quadro = [b for b in acoes if b.na_tela]
        print(f"    BOTOES NO QUADRO ({len(visiveis_no_quadro)} de {len(acoes)} na tela):")
        for linha in linhas_de_botoes(visiveis_no_quadro or acoes[:20], prefixo="      "):
            print(linha)
        if not acoes:
            print("      (nenhum)")
        print(f"    ----- FIM DO QUADRO -----\n")

    print(f"    Desafio de verificacao humana detectado: "
          f"{'sim' if _ha_desafio_humano(pagina) else 'nao'}")
    marca_recaptcha = recaptcha_na_pagina(pagina)
    if marca_recaptcha and not _ha_desafio_humano(pagina):
        print(f"    A pagina carrega reCAPTCHA ({marca_recaptcha}), hoje sem desafio")
        print("    na tela. Pode ser invisivel ou acionado so no envio: se o portal")
        print("    recusar o login sem dizer por que, esta e a primeira suspeita.")
    ligacoes = pagina.query_selector_all("a[href]")
    interessantes = []
    for a in ligacoes:
        texto = (a.inner_text() or "").strip()
        # SEM ACENTO, e esta linha custou uma noite. O botao de copia do eproc do
        # Rio chama-se "Acesso integra do processo", com acento no i, e
        # `"integra" in "íntegra"` e falso. O relato jurou que a tela nao tinha
        # botao de copia enquanto ele estava ali, escrito em portugues correto.
        # Ja "Arrecadacao Integrada", que nao tem acento, passava e virava ruido.
        if any(t in sem_acento(texto) for t in TERMOS_DE_COPIA):
            interessantes.append((texto[:60], (a.get_attribute("href") or "")[:90]))
    if interessantes:
        print(f"    LIGACOES COM TERMO DE COPIA ({len(interessantes)}):")
        for texto, href in interessantes[:15]:
            print(f"      {texto!r}  ->  {href}")

    caminhos = caminhos_de_navegacao(ligacoes)
    if caminhos:
        print(f"    CAMINHOS DE NAVEGACAO ({len(caminhos)}), sem texto e sem parametros:")
        for caminho in caminhos[:25]:
            print(f"      {caminho}")


# Onde o eproc costuma escrever o recado da tela, em ordem do mais estreito
# para o mais largo. Lidos dos mapas reais de 02 e 05/10/2026.
AREAS_DE_RECADO = ("#divInfraAreaDados", "#divInfraAreaTelaD", "#divInfraAreaTela", "body")


def _recado_da_tela(pagina, limite: int = 800) -> str:
    """O texto que o portal escreveu nesta tela, encurtado.

    Existe por uma lacuna que custou uma execucao inteira: o relato desta casa
    imprime ESTRUTURA e nunca conteudo, por causa de dado de cliente. Isso esta
    certo para tela de processo. Para uma tela de sistema, como a que confirma
    o pedido de geracao de arquivo, vira um buraco: o portal explica ali o que
    vai acontecer e para onde ir buscar, e ninguem le.
    """
    for area in AREAS_DE_RECADO:
        try:
            alvo = pagina.query_selector(area)
            if alvo is None:
                continue
            texto = " ".join((alvo.inner_text() or "").split())
        except Exception:
            continue
        if texto:
            return texto[:limite]
    return ""


def _itens_do_menu(pagina, teto: int = 60) -> list[str]:
    """Os rotulos do menu lateral, sem endereco e sem repeticao.

    Rotulo de menu e texto do sistema, nao dado de processo: "Consultas",
    "Relatorios" e afins. Serve para achar por onde se chega a uma tela que
    ainda nao foi vista, como a dos arquivos ja gerados.
    """
    vistos, saida = set(), []
    try:
        for item in pagina.query_selector_all("#sidebar-wrapper a, #main-menu a"):
            texto = " ".join((item.inner_text() or "").split())[:40]
            if texto and texto not in vistos:
                vistos.add(texto)
                saida.append(texto)
    except Exception:
        return saida
    return saida[:teto]


def _gerar_integra_do_eproc(pagina, guarda, segundos: int):
    """Segundo clique da copia integral no eproc: a tela que pede para GERAR.

    Devolve o download, ou None quando esta nao e a tela de geracao ou quando o
    clique nao trouxe arquivo. None NAO quer dizer que deu errado para sempre:
    o nome da acao no portal fala em agendar, entao e possivel que o arquivo
    seja montado depois. Quem chama relata a tela nesse caso, que e o unico
    jeito honesto de descobrir o que vem a seguir.

    Nao tenta adivinhar nada alem disto. Em particular, nao procura o arquivo
    gerado em lista nenhuma do portal: essa tela ainda nao foi vista.
    """
    if MARCA_DA_TELA_DE_GERACAO not in (pagina.url or ""):
        # Outra tela. Clicar um botao chamado "Gerar" numa tela que nao e a
        # conferida seria exatamente o chute que este projeto evita.
        return None
    botao = elemento_visivel(pagina, BOTAO_GERAR_INTEGRA)
    if botao is None:
        return None

    print("    O portal abriu a tela de geracao do arquivo completo.")
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao="gerar o arquivo completo do processo, tela do proprio portal",
        conferido_em="execucao atual",
        seletores_clicaveis=(BOTAO_GERAR_INTEGRA,),
    ))
    guarda.pode_executar(Acao.CLICAR, BOTAO_GERAR_INTEGRA, url=pagina.url)
    try:
        with pagina_de(pagina).expect_download(timeout=segundos * 1000) as info:
            botao.click()
    except Exception as exc:
        print(f"    A geracao foi pedida e o arquivo nao veio em {segundos}s "
              f"({type(exc).__name__}).")
        print("    O nome da acao no portal fala em AGENDAR, entao o arquivo pode estar")
        print("    sendo montado para depois. Nada foi perdido e nada foi clicado alem")
        print("    do botao de gerar.")
        recado = _recado_da_tela(pagina)
        if recado:
            print("\n    O QUE O PORTAL ESCREVEU NESTA TELA:")
            print(f"      {recado}")
        if any(m in sem_acento(recado) for m in MARCAS_DE_GERACAO_EM_CURSO):
            # Desfecho BOM, e precisa ser dito como tal. O portal aceitou o
            # pedido e esta montando o arquivo; ele avisa por e-mail quando
            # terminar, e pode demorar horas. Tratar isto como falha fazia o
            # relato pedir conferencia de seletor onde nao falta seletor nenhum.
            print("\n    O portal ACEITOU o pedido e esta montando o arquivo.")
            print("    Nao ha nada a corrigir aqui: rode o mesmo comando mais tarde")
            print("    e as partes prontas serao baixadas sozinhas.")
            return GERACAO_PEDIDA
        itens = _itens_do_menu(pagina)
        if itens:
            print(f"\n    MENU DO PORTAL ({len(itens)} item(ns)), para achar onde o")
            print("    arquivo gerado fica guardado:")
            for item in itens:
                print(f"      {item}")
        return None
    return info.value


# O eproc do Rio abre a integra DENTRO DA PROPRIA PAGINA, num quadro embutido,
# e nao em aba nova. Lido da tela real em 05/10/2026, depois do clique:
#
#     src=controlador.php?acao=processo_vista_sem_procuracao&txtNumProcesso=...
#
# O link, alias, e `javascript:void(0)`: nao ha endereco para seguir, so o
# efeito do script. Procurar o segundo fator e os arquivos no documento de cima
# nao acha nada, porque tudo esta dentro do quadro.
MARCA_DO_QUADRO_DA_INTEGRA = "processo_vista"


def pagina_de(janela):
    """A pagina a que a janela pertence, ou ela propria se ja for pagina.

    Quadro embutido nao tem contexto nem espera de download: quem tem e a
    pagina que o contem. Sem isto, operar dentro do quadro quebra com
    AttributeError no primeiro download.
    """
    return getattr(janela, "page", None) or janela


def quadro_da_integra(pagina):
    """O quadro embutido onde a integra do processo foi aberta, se houver."""
    try:
        quadros = list(pagina.frames)
    except Exception:
        return None
    for quadro in quadros:
        try:
            endereco = quadro.url or ""
        except Exception:
            continue
        if MARCA_DO_QUADRO_DA_INTEGRA in endereco:
            return quadro
    return None


def _acesso_a_integra(pagina):
    """O link "Acesso integra do processo" do quadro Acoes, se estiver na tela.

    Procura pelo TEXTO, sem acento, e nao pelo identificador: o link nao tem id
    na tela do Rio, e o texto e o unico sinal estavel que ele oferece.
    """
    for alvo in pagina.query_selector_all("a, button"):
        try:
            if not alvo.is_visible():
                continue
            texto = sem_acento(alvo.inner_text() or "")
        except Exception:
            continue
        if MARCA_DO_ACESSO_A_INTEGRA in texto:
            return alvo
    return None


def _botao_de_confirmar(pagina) -> tuple:
    """O botao que envia o codigo: por identificador, ou pelo texto.

    Devolve `(elemento, rotulo)`, ou `(None, None)`. O rotulo e o que aparece no
    relato da trava, e quando o botao nao tem identificador ele e o proprio
    texto, que e o unico sinal que a tela oferece.

    "Cancelar" e os seus irmaos sao nomeados para serem EVITADOS, e nao por
    excesso de zelo: naquela tela eles ficam lado a lado com "Confirmar", e
    clicar no errado fecha o acesso que acabou de ser pedido.
    """
    for candidato in BOTOES_DE_CODIGO:
        achado = elemento_visivel(pagina, candidato)
        if achado is not None:
            return achado, candidato
    for alvo in pagina.query_selector_all("button, input[type=submit], input[type=button], a"):
        try:
            if not alvo.is_visible():
                continue
            # `bruto` e o que esta escrito, e vai para o relato da trava; `texto`
            # e a versao sem acento e em minusculas, que serve para comparar.
            # Misturar os dois faria o relato dizer 'botao:"confirmar"' onde a
            # tela diz "Confirmar", e o operador confere o relato contra a tela.
            bruto = (alvo.inner_text() or alvo.get_attribute("value") or "").strip()
            texto = sem_acento(bruto)
        except Exception:
            continue
        if not texto or any(m in texto for m in TEXTOS_A_NUNCA_CLICAR):
            continue
        if any(texto.startswith(m) for m in TEXTOS_DE_CONFIRMAR):
            return alvo, f'botao:"{bruto[:30]}"'
    return None, None


def _responder_segundo_fator(pagina, guarda, identidade, segundos: int) -> bool:
    """Responde o segundo fator que o portal pede para abrir os autos.

    Devolve True quando respondeu, False quando NAO havia o que responder (a
    tela nao pediu codigo). Levanta quando pediu e nao foi possivel responder:
    seguir adiante sem o aceite daria a impressao de que a copia falhou por
    outro motivo.

    Por que isso existe: no eproc do Rio, estar autenticado nao basta para abrir
    os autos inteiros. O clique em "Acesso integra do processo" pede um segundo
    fator novo, como no login. Informado pelo operador em 05/10/2026.
    """
    campo = seletor = None
    for candidato in CAMPOS_DE_CODIGO:
        achado = elemento_visivel(pagina, candidato)
        if achado is not None:
            campo, seletor = achado, candidato
            break
    if campo is None:
        return False

    print("    O portal pede um segundo fator para abrir os autos.")
    cofre = Cofre()
    if not cofre.tem_semente(identidade):
        raise ConteudoInesperado(
            f"o portal pediu codigo para abrir os autos e nao ha semente para "
            f"{identidade.rotulo} no cofre. A consulta acima vale; so a copia parou.")

    if _relogio_impede_o_codigo(pagina, identidade, None, recuo="    "):
        raise ConteudoInesperado(
            "o relogio deste computador esta fora de hora, e o codigo do cofre "
            "seria recusado. O codigo NAO foi digitado. A consulta acima vale; "
            "so a copia parou.")

    restante = cofre.segundos_restantes_do_codigo()
    if restante < 8:
        print(f"    Codigo atual expira em {restante}s; aguardando a proxima janela.")
    codigo = cofre._codigo_segundo_fator(identidade, minimo_segundos=8)

    botao, botao_seletor = _botao_de_confirmar(pagina)
    if botao is None:
        raise ConteudoInesperado(
            "o campo do codigo apareceu, mas nenhum botao de confirmar, nem por "
            "identificador nem por texto. O codigo NAO foi digitado.")

    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao="segundo fator para abrir os autos",
        conferido_em="execucao atual",
        seletores_clicaveis=(botao_seletor,),
        seletores_preenchiveis=(seletor,),
    ))
    guarda.pode_executar(Acao.PREENCHER, seletor, url=pagina.url)
    campo.click()
    campo.fill(codigo)
    guarda.pode_executar(Acao.CLICAR, botao_seletor, url=pagina.url)
    botao.click()
    _assentar(pagina, segundos)
    print("    Codigo do cofre enviado.")
    return True


def _links_das_partes(pagina) -> list:
    """Os links de BAIXAR ARQUIVO PARTE da tela, na ordem em que aparecem.

    Casa pelo texto do link, e nao pelo endereco: o endereco traz um ticket
    gerado na hora, que muda a cada geracao, enquanto o rotulo e estavel. O
    link de forcar nova geracao fica de fora por nome proprio, e nao por
    acidente de ordem.
    """
    achados = []
    vistos: set = set()
    for link in pagina.query_selector_all("a[href]"):
        try:
            texto = sem_acento(link.inner_text() or "").strip().lower()
            endereco = link.get_attribute("href") or ""
        except Exception:
            continue
        # SEMPRE PRIMEIRO. A marca do arquivo unico e mais larga que a das
        # partes, e o link de forcar nova geracao tambem comeca por "baixar"
        # em algumas telas: a exclusao tem de vir antes de qualquer aceitacao.
        # Clicar ali descarta o arquivo pronto e devolve o processo para a fila.
        if MARCA_DE_NOVA_GERACAO in texto:
            continue
        if not endereco:
            continue
        serve = (
            MARCA_DE_PARTE in texto
            # ARQUIVO EM UMA PARTE SO. Conferido em campo em 30/10/2026, no
            # eproc do Rio: quando o completo nao e partido, o rotulo perde o
            # "PARTE 1" e fica apenas "BAIXAR ARQUIVO". A comparacao e EXATA,
            # e nao por conteudo, para "baixar arquivo" nao casar com frases
            # vizinhas que apenas contenham essas palavras.
            or texto == MARCA_DE_ARQUIVO_UNICO
            # E pelo endereco, que e o que o portal de fato chama. Serve de
            # rede quando o rotulo muda de novo.
            or MARCA_DO_ENDERECO_DO_COMPLETO in endereco
        )
        if not serve:
            continue
        # O MESMO ENDERECO NAO ENTRA DUAS VEZES. Em 30/10/2026 a tela trouxe
        # dois links para o mesmo arquivo, e a parte unica foi gravada duas
        # vezes, com 49.570.614 bytes cada; o indice daquelas pastas conta
        # folhas em dobro ate hoje.
        if endereco in vistos:
            continue
        vistos.add(endereco)
        achados.append(link)
    return achados


def _gravar_pela_sessao(contexto, endereco: str, arquivo) -> str:
    """Busca o arquivo pelo endereco, usando a sessao que o navegador ja tem.

    Por que nao esperar o evento de download: os links de parte abrem em ABA
    NOVA, conferido em campo em 05/10/2026. O clique funcionava, as duas abas
    abriam com os PDFs, e a espera morria na aba velha, onde download nenhum
    acontece. Mesma armadilha ja vista no e-SAJ, e mesma saida: com o endereco
    em maos, buscar o arquivo pela sessao e mais simples e mais firme que
    perseguir o evento de uma aba que o navegador pode ate fechar sozinho.

    Recusa o que nao for arquivo. Uma pagina de erro do portal tem endereco de
    arquivo e corpo de HTML, e gravada com nome de PDF ela entra no acervo como
    se fossem autos: o advogado so descobre ao abrir, meses depois.
    """
    # O FLUXO NAO PODE PROVAR NADA DE NEGATIVO, e por isso qualquer desfecho
    # ruim dele cai para a sessao do navegador, inclusive recusa de conteudo.
    #
    # Ele e um atalho: carrega os biscoitos do navegador, mas nao e o
    # navegador. Se a sessao nao viajar inteira, o portal devolve tela de
    # login, que e HTML, e tratar isso como "o arquivo nao e arquivo"
    # transformaria um download que funciona numa falha dura. Quem pode
    # afirmar que o portal nao entregou e a sessao autenticada, e so ela.
    if _tem_sessao_para_o_fluxo(contexto):
        try:
            return _gravar_em_blocos(contexto, endereco, arquivo)
        except Exception as exc:
            print(f"      A gravacao em blocos nao entregou "
                  f"({type(exc).__name__}). Seguindo pela sessao do "
                  f"navegador, que gasta mais memoria.")

    resposta = contexto.request.get(endereco)
    if not resposta.ok:
        raise ConteudoInesperado(f"o portal respondeu {resposta.status}")
    corpo = resposta.body()
    if corpo[:4] not in (b"%PDF", b"PK\x03\x04"):
        tipo = (resposta.headers or {}).get("content-type", "desconhecido")
        raise ConteudoInesperado(
            f"o que veio nao e PDF nem arquivo compactado (tipo {tipo}, "
            f"{len(corpo)} byte(s))")
    arquivo.write_bytes(corpo)
    return str(arquivo)


# A espera pelo arquivo do eproc, DENTRO da sessao ja autenticada.
#
# A primeira volta pergunta cedo, porque processo pequeno fica pronto rapido e
# nao faz sentido dormir meia hora por ele. Dali em diante o intervalo cresce,
# porque montagem de processo grande leva horas e perguntar a cada minuto gasta
# volta a toa. O teto existe para a espera nao virar um intervalo longo demais
# entre uma pergunta e outra justamente quando o arquivo acabou de ficar pronto.
ESPERA_INICIAL_ENTRE_VOLTAS = 60
ESPERA_MAXIMA_ENTRE_VOLTAS = 10 * 60
CRESCIMENTO_DA_ESPERA = 1.8


def esperar_a_integra_do_eproc(pagina, guarda, destino, chave: str, *,
                               minutos: int, segundos: int) -> list:
    """Espera o portal montar o arquivo, sem sair da sessao autenticada.

    ESCRITA EM 03/11/2026, pelo item 7 da auditoria de 30/10. A primeira
    chamada do download integral so PEDE a montagem, e e preciso chamar de novo
    depois. A auditoria propos reagendar sozinho.

    Reagendar re-autentica a cada tentativa, e a credencial do tribunal e UMA,
    do escritorio: dez tentativas sao dez autenticacoes somadas ao teto de todos
    os que trabalham com ela. Com oito processos pendentes, oitenta. Esperar
    dentro da sessao ja paga custa ZERO autenticacao a mais, por mais voltas que
    de.

    Vale para o eproc porque o operador confirmou, em 03/11/2026, que a sessao
    de la dura bastante. No Portal de Servicos do Rio a sessao e curta, e por
    isso este caminho NAO serve para ele.

    A ESPERA E PEDIDA, nunca automatica. Segurar o navegador aberto por horas e
    decisao do operador, ainda mais numa maquina que opera com 30 a 90 MB
    livres, como a auditoria registrou. Com `minutos=0` nada acontece.
    """
    if minutos <= 0:
        return []

    limite = time.monotonic() + minutos * 60
    espera = ESPERA_INICIAL_ENTRE_VOLTAS
    volta = 0
    print(f"\n    Esperando o portal montar o arquivo, por ate {minutos} "
          f"minuto(s), NESTA MESMA sessao: nenhuma autenticacao a mais sera "
          f"gasta, por mais voltas que isto de.")

    while time.monotonic() < limite:
        volta += 1
        time.sleep(espera)
        espera = min(espera * CRESCIMENTO_DA_ESPERA, ESPERA_MAXIMA_ENTRE_VOLTAS)

        # A SESSAO PRIMEIRO. Sessao caida PARECE arquivo que nao fica pronto, e
        # confundir as duas faria a espera consumir o prazo inteiro contra uma
        # tela morta, para terminar dizendo que o portal demorou. A prova e
        # positiva, como manda `_sessao_ja_aberta`: concluir por ausencia aqui
        # seria repetir o erro que aquela funcao existe para impedir.
        if not _sessao_ja_aberta(pagina, "eproc"):
            print("\n    A SESSAO CAIU durante a espera, e isto nao e o mesmo "
                  "que o arquivo nao ter ficado pronto.")
            print("    O pedido de montagem continua de pe no portal: repita o "
                  "comando mais tarde e as partes prontas serao recolhidas,")
            print("    por UMA autenticacao.")
            return []

        try:
            partes = _partes_ja_prontas((pagina,), guarda, destino, chave,
                                        segundos)
        except Exception as exc:
            print(f"    A leitura da tela falhou nesta volta "
                  f"({type(exc).__name__}). Segue esperando.")
            continue
        if partes:
            print(f"\n    O arquivo ficou pronto na volta {volta}.")
            return partes
        restante = int((limite - time.monotonic()) / 60)
        print(f"    Volta {volta}: ainda nao ha arquivo. Restam cerca de "
              f"{max(restante, 0)} minuto(s) de espera.")

    print(f"\n    O prazo de {minutos} minuto(s) acabou e o arquivo nao ficou "
          f"pronto. Nada se perdeu: o pedido de montagem continua de pe,")
    print("    e repetir o comando mais tarde recolhe as partes por UMA "
          "autenticacao.")
    return []


def _biscoitos_do_navegador(contexto) -> dict:
    """Os biscoitos da sessao, no formato que um cliente de rede entende.

    Vazio quando o contexto nao sabe informa-los, e nesse caso o fluxo nem e
    tentado: sem sessao o portal so devolveria tela de login, e o pedido seria
    uma ida de rede gasta para nada.
    """
    biscoitos: dict = {}
    try:
        for biscoito in contexto.cookies() or []:
            nome, valor = biscoito.get("name"), biscoito.get("value")
            if nome is not None and valor is not None:
                biscoitos[str(nome)] = str(valor)
    except Exception:
        return {}
    return biscoitos


def _tem_sessao_para_o_fluxo(contexto) -> bool:
    return bool(_biscoitos_do_navegador(contexto))


def _gravar_em_blocos(contexto, endereco: str, arquivo) -> str:
    """O mesmo arquivo, gravado pedaco a pedaco, sem passar inteiro pela memoria.

    ESCRITA EM 01/11/2026, pelo item 8 da auditoria de 30/10: falha de memoria
    no download integral de um processo de 33 MB, numa maquina que operava com
    30 a 90 MB livres.

    `body()` do Playwright nao transmite em blocos: ele materializa a resposta
    inteira. Para 33 MB isso exige 33 MB de uma vez, mais a copia que o proprio
    Playwright guarda enquanto monta o retorno. Em blocos nunca se segura mais
    que um pedaco, entao o tamanho do processo deixa de importar.

    A SESSAO VAI NOS BISCOITOS. O endereco da parte e autenticado, e sem eles
    o portal devolveria tela de login. Os biscoitos saem do proprio navegador,
    que e quem autenticou.

    [Inferencia] O bilhete do endereco e tratado como reutilizavel dentro da
    mesma geracao, conforme o comentario de `_links_das_partes` ("um ticket
    gerado na hora, que muda a cada geracao"). Se ele fosse de uso unico, uma
    tentativa falha aqui queimaria o bilhete e o caminho de recuo falharia
    tambem. Nao foi medido em campo.
    """
    biscoitos = _biscoitos_do_navegador(contexto)

    primeiro = True
    with httpx.Client(timeout=TEMPO_DO_BLOCO, follow_redirects=True,
                      cookies=biscoitos) as cliente:
        with cliente.stream("GET", endereco) as resposta:
            if getattr(resposta, "status_code", 200) >= 400:
                raise ConteudoInesperado(
                    f"o portal respondeu {resposta.status_code}")
            # Gravado so depois de o PRIMEIRO pedaco provar que e arquivo.
            # Deixar o arquivo crescer para conferir no fim gravaria lixo em
            # disco e gastaria justamente a memoria que se queria poupar.
            try:
                with open(arquivo, "wb") as destino:
                    for pedaco in resposta.iter_bytes(chunk_size=TAMANHO_DO_BLOCO):
                        if primeiro:
                            if bytes(pedaco[:4]) not in (b"%PDF", b"PK\x03\x04"):
                                tipo = (resposta.headers or {}).get(
                                    "content-type", "desconhecido")
                                raise ConteudoInesperado(
                                    f"o que veio nao e PDF nem arquivo "
                                    f"compactado (tipo {tipo})")
                            primeiro = False
                        destino.write(pedaco)
            except BaseException:
                # NADA FICA EM DISCO quando a gravacao nao termina. Arquivo
                # pela metade, com nome de peca, e o defeito que o item 9
                # desta mesma auditoria descreve: parece baixado e nao esta.
                try:
                    Path(arquivo).unlink(missing_ok=True)
                except OSError:
                    pass
                raise
    if primeiro:
        raise ConteudoInesperado("o portal nao devolveu conteudo nenhum")
    return str(arquivo)


class ConteudoInesperado(RuntimeError):
    """O endereco respondeu, mas o que veio nao e arquivo."""


def _partes_ja_prontas(documentos, guarda, destino, chave: str,
                       segundos: int) -> list:
    """O arquivo JA GERADO, procurado em cada documento, na ordem dada.

    Escrita em 30/10/2026. A tela de geracao do eproc tanto pode ser um quadro
    embutido quanto a propria pagina de cima, e qual dos dois depende do
    caminho por onde se chegou. Procurar num so perde o arquivo pronto que
    esta no outro, que foi o que deixou oito processos parados.

    Erro na leitura de um documento NAO cancela a procura no seguinte: um
    quadro que o portal trocou sob os pes e coisa corriqueira aqui, e
    desistir por causa dele seria desistir com o arquivo do lado.
    """
    for documento in documentos:
        if documento is None:
            continue
        try:
            partes = _baixar_partes_do_eproc(documento, guarda, destino, chave,
                                             segundos)
        except Exception as exc:
            print(f"    A leitura desta tela falhou ({type(exc).__name__}: "
                  f"{str(exc).strip().splitlines()[0][:120]}). Segue para a "
                  "proxima.")
            continue
        if partes:
            return partes
    return []


def _baixar_partes_do_eproc(pagina, guarda, destino, chave: str,
                            segundos: int) -> list:
    """Baixa as partes do arquivo completo que o portal ja gerou.

    Devolve a lista dos arquivos gravados, na ordem das partes. Lista vazia
    quer dizer que esta tela nao tem parte nenhuma pronta, que e o caso normal
    logo depois de pedir a geracao.

    Cada parte abre em aba nova. O endereco dessa aba e que vale, e nao o do
    link: ele e o que o navegador de fato resolveu, com ticket, sessao e tudo.
    O link serve para achar e para clicar; a aba, para saber o endereco certo.

    Uma parte que falha NAO cancela as outras: copia parcial e pior que copia
    nenhuma se passar por inteira, entao cada falha e dita em voz alta e quem
    chama decide. O que nao se faz aqui, em hipotese alguma, e clicar no link
    de forcar nova geracao para "tentar de novo": isso descartaria o arquivo
    pronto e devolveria o processo para a fila.
    """
    from pathlib import Path

    links = _links_das_partes(pagina)
    if not links:
        return []

    print(f"    O portal ja tem o arquivo pronto, em {len(links)} parte(s).")
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao="baixar as partes do arquivo completo ja gerado",
        conferido_em="execucao atual",
    ))

    destino.mkdir(parents=True, exist_ok=True)
    gravados = []
    for ordem, link in enumerate(links, 1):
        rotulo = f"parte {ordem} de {len(links)}"
        aba = None
        try:
            with pagina_de(pagina).context.expect_page(timeout=segundos * 1000) as info:
                link.click()
            aba = info.value
            try:
                aba.wait_for_load_state("domcontentloaded", timeout=segundos * 1000)
            except Exception:
                # Aba que ja virou arquivo nao termina de "carregar", e isso nao
                # e erro: o endereco dela ja e o que interessa.
                pass
            endereco = aba.url
        except Exception:
            # Sem aba nova, resta o endereco do proprio link. Pode faltar o que
            # o portal acrescenta na hora, e por isso e a segunda opcao.
            endereco = link.get_attribute("href") or ""

        if not endereco:
            print(f"      {rotulo}: nao deu para saber o endereco do arquivo.")
            _fechar(aba)
            continue

        guarda.pode_executar(Acao.BAIXAR, endereco, url=pagina.url)
        nome = _nome_do_endereco(endereco) or f"{chave}-parte{ordem}.pdf"
        arquivo = Path(destino) / f"integra-parte{ordem}-{nome}"
        try:
            _gravar_pela_sessao(pagina_de(pagina).context, endereco, arquivo)
        except Exception as exc:
            print(f"      {rotulo}: nao gravou ({type(exc).__name__}: {exc}).")
            _fechar(aba)
            continue
        print(f"      {rotulo}: {arquivo.name} "
              f"({arquivo.stat().st_size // 1024} KB)")
        gravados.append(str(arquivo))
        _fechar(aba)

    if gravados and len(gravados) != len(links):
        # Dizer isto importa mais que o numero: um acervo com metade dos autos
        # que se apresenta como integra e uma armadilha para a proxima consulta,
        # que vai achar que ja tem tudo.
        print(f"      ATENCAO: {len(gravados)} de {len(links)} partes gravadas. "
              "A copia esta INCOMPLETA.")
    return gravados


def _fechar(aba) -> None:
    if aba is None:
        return
    try:
        aba.close()
    except Exception:
        pass


def _nome_do_endereco(endereco: str) -> str:
    """O nome do arquivo que o endereco carrega, quando carrega.

    O eproc poe o nome no parametro `file`, e ele ja vem com numero do processo
    e data da geracao, que e exatamente o que se quer no acervo.
    """
    from urllib.parse import parse_qs, urlparse

    try:
        campos = parse_qs(urlparse(endereco).query)
    except Exception:
        return ""
    for chave in ("file", "arquivo", "nome"):
        valores = campos.get(chave) or []
        if valores:
            return valores[0].rstrip("/").split("/")[-1][:120]
    return ""


# Rotulo do alvo no relato da trava. O link nao tem identificador na tela do
# Rio, entao o que o identifica e o proprio texto.
SELETOR_DO_ACESSO = 'a:"Acesso integra do processo"'


def _integra_pelo_acesso(pagina, guarda, acesso, destino, chave: str,
                         identidade, segundos: int,
                         minutos_de_espera: int = 0) -> list:
    """Caminho da copia no eproc do Rio, pelo quadro "Acoes" da tela do processo.

    Tres diferencas em relacao ao do Tribunal Regional Federal da 2a Regiao, e
    as tres vieram da tela real e do operador, em 05/10/2026: o alvo e um link
    com texto, e nao um botao com identificador; o clique pede um SEGUNDO FATOR,
    porque estar autenticado nao basta para abrir os autos inteiros; e o
    resultado pode vir em aba nova.

    Do segundo fator em diante, o caminho volta a ser o mesmo do eproc ja
    conhecido: partes prontas, ou pedido de geracao. Se nao for, o relato da
    tela diz o que e, e nada e adivinhado.
    """
    print('    O portal do Rio usa "Acesso integra do processo", e nao um botao.')
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao="abrir a integra do processo pelo quadro Acoes",
        conferido_em="execucao atual",
        seletores_clicaveis=(SELETOR_DO_ACESSO,),
    ))
    guarda.pode_executar(Acao.CLICAR, SELETOR_DO_ACESSO, url=pagina.url)

    abertas: list = []
    try:
        pagina_de(pagina).context.on("page", lambda p: abertas.append(p))
    except Exception:
        pass
    acesso.click()
    _assentar(pagina, segundos)

    # A integra pode abrir em aba nova, como as partes do arquivo. Quando abre,
    # e nela que esta tudo o que interessa daqui para a frente.
    janela = pagina
    if abertas:
        janela = abertas[-1]
        try:
            janela.wait_for_load_state("domcontentloaded", timeout=segundos * 1000)
        except Exception:
            pass
        _assentar(janela, segundos)
        print("    Os autos abriram em aba nova.")
    else:
        # Caminho do Rio: nao ha aba nova, ha quadro embutido na mesma pagina.
        quadro = quadro_da_integra(pagina)
        if quadro is not None:
            janela = quadro
            print("    Os autos abriram num quadro embutido na propria pagina.")

    try:
        respondeu = _responder_segundo_fator(janela, guarda, identidade, segundos)
    except ConteudoInesperado as exc:
        print(f"    [PAROU] {exc}")
        _relatar_tela(janela, "TELA DO SEGUNDO FATOR DA INTEGRA")
        return []

    if respondeu:
        # O quadro de antes NAO serve mais. Ao aceitar o codigo, o portal troca
        # o conteudo do quadro, e o objeto antigo fica solto: qualquer leitura
        # nele levanta erro do Playwright sem mensagem util. Foi o que aconteceu
        # em campo em 05/10/2026, com a execucao terminando em "(Error)" seco,
        # depois de o codigo ter sido aceito.
        _assentar(pagina, segundos)
        renovado = quadro_da_integra(pagina)
        janela = renovado if renovado is not None else pagina

    try:
        recados = _mensagens_de_erro(janela)
    except Exception:
        recados = []
    for recado in recados:
        print(f"    O portal disse: {recado}")

    # ANTES DE CLICAR EM QUALQUER COISA: o que ja esta pronto.
    #
    # Ate 30/10/2026 esta busca vinha DEPOIS do botao, e so na pagina de cima.
    # Com oito processos do eproc parados, a tela ja mostrava os links "BAIXAR
    # ARQUIVO" e nenhum arquivo vinha: o codigo achava o botao de Download
    # Completo, clicava, esperava oito segundos e so entao procurava as
    # partes, no documento errado. Os links prontos moram na tela de geracao,
    # que e `janela`, e nao na pagina de cima.
    #
    # Duas razoes para olhar primeiro, e a segunda e a que pesa:
    #
    #   - olhar e de graca e instantaneo; clicar pode custar horas de fila;
    #   - este mesmo arquivo se recusa a clicar em "forcar nova geracao"
    #     porque isso DESCARTA o arquivo pronto e devolve o processo para a
    #     fila. Nao se sabe se o botao de Download Completo faz o mesmo, e a
    #     ordem certa torna a pergunta irrelevante: com o arquivo em maos, nao
    #     se clica em nada.
    partes = _partes_ja_prontas((janela, pagina), guarda, destino, chave,
                                segundos)
    if partes:
        return partes

    # O ACHADO de 05/10/2026: liberado o acesso, a PAGINA DE CIMA ganha
    # `#btnDownloadCompletoRS`, que antes nao existia nela. E o mesmo botao do
    # Tribunal Regional Federal da 2a Regiao. Daqui em diante os dois tribunais
    # sao o mesmo portal, e seria desperdicio escrever um caminho so para o Rio.
    seletor, botao = achar_botao_da_integra(pagina)
    if botao is not None:
        print("    Nada pronto na tela. O botao de Download Completo "
              "apareceu, e e por ele que se pede a geracao.")
        return _fluxo_do_botao_de_copia(pagina, guarda, botao, seletor,
                                        destino, chave, segundos,
                                        minutos_de_espera)

    baixado = _gerar_integra_do_eproc(janela, guarda, segundos)
    if baixado is GERACAO_PEDIDA:
        return esperar_a_integra_do_eproc(
            janela, guarda, destino, chave,
            minutos=minutos_de_espera, segundos=segundos)
    if baixado is not None:
        from pathlib import Path

        destino.mkdir(parents=True, exist_ok=True)
        sugerido = baixado.suggested_filename or f"{chave}-integra.pdf"
        arquivo = Path(destino) / f"integra-{sugerido}"
        baixado.save_as(str(arquivo))
        return [str(arquivo)]

    print("    A tela dos autos nao tem parte pronta nem botao de gerar conhecido.")
    _relatar_tela(janela, "TELA DOS AUTOS")
    return []


def _baixar_integra(pagina, guarda, destino, chave: str, identidade,
                    segundos: int, minutos_de_espera: int = 0) -> list:
    """Copia integral pelo botao do proprio portal.

    Unico download que exige clique: o botao nao tem endereco proprio, o
    arquivo e montado pelo servidor sob demanda. Por isso o alvo e liberado
    nominalmente, e so nesta operacao.

    Em campo, em 21 de setembro de 2026, este clique NAO devolveu arquivo: o
    eproc abre uma tela intermediaria pedindo que a copia seja gerada. O
    comando nao adivinha o segundo clique. Ele relata a tela que apareceu, com
    os botoes e as ligacoes candidatas, para que o seletor real seja conferido
    antes de virar codigo. Adivinhar aqui e o erro que este projeto existe para
    evitar: um clique errado no portal custa caro.
    """
    from pathlib import Path  # noqa: F401  (usado no fluxo do botao)

    seletor, botao = achar_botao_da_integra(pagina)
    if botao is None:
        # Beco, se parar aqui calado. Conferido em campo em 05/10/2026: o eproc
        # do Rio nao tem `#btnDownloadCompletoRS` na tela do processo, e o
        # comando dizia so "botao de copia integral nao encontrado nesta tela",
        # sem entregar nada com que descobrir qual e o botao de la. O relato
        # lista os botoes e as ligacoes com termo de copia, que e exatamente o
        # material para escrever o seletor certo sem adivinhar.
        # Antes de desistir, o caminho do Rio: o quadro "Acoes" da tela do
        # processo traz "Acesso integra do processo", que nao e botao com
        # identificador, e sim um link com texto.
        acesso = _acesso_a_integra(pagina)
        if acesso is not None:
            return _integra_pelo_acesso(pagina, guarda, acesso, destino, chave,
                                        identidade, segundos,
                                        minutos_de_espera)
        print(f"    Nenhum botao de copia integral nesta tela "
              f"({', '.join(BOTOES_DA_INTEGRA)}), e tambem nao ha")
        print('    link de "acesso a integra do processo".')
        _relatar_tela(pagina, "TELA DO PROCESSO")
        itens = _itens_do_menu(pagina)
        if itens:
            print(f"\n    MENU DO PORTAL ({len(itens)} item(ns)), caso a copia dos")
            print("    autos more no menu e nao na tela do processo:")
            for item in itens:
                print(f"      {item}")
        return []

    # A MESMA guarda do caminho do Rio, pela mesma razao. Aqui a tela e a do
    # processo, onde normalmente nao ha arquivo pronto, e a busca devolve
    # vazio sem custo nenhum. Ela fica porque metade consertada e como o
    # defeito nasce: em 29/10/2026, tres dos quatro caminhos de consulta
    # tratavam `--documentos nenhum` e o quarto nao, e foi o quarto que
    # baixou autos contra o pedido do advogado.
    partes = _partes_ja_prontas((pagina,), guarda, destino, chave, segundos)
    if partes:
        return partes

    return _fluxo_do_botao_de_copia(pagina, guarda, botao, seletor, destino,
                                    chave, segundos, minutos_de_espera)


def _fluxo_do_botao_de_copia(pagina, guarda, botao, seletor: str, destino,
                             chave: str, segundos: int,
                             minutos_de_espera: int = 0) -> list:
    """Do botao de Download Completo em diante: gerar e baixar as partes.

    Separado de `_baixar_integra` porque o Rio chega a este mesmo botao por
    outro caminho. Conferido em campo em 05/10/2026: no eproc do Rio o botao NAO
    existe na tela do processo e PASSA A EXISTIR depois que o acesso a integra e
    liberado pelo segundo fator. Daquele ponto em diante, os dois tribunais sao
    o mesmo portal.
    """
    from pathlib import Path

    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao="copia integral pelo botao do portal",
        conferido_em="execucao atual",
        seletores_clicaveis=(seletor,),
    ))
    guarda.pode_executar(Acao.CLICAR, seletor, url=pagina.url)

    # A tela intermediaria pode vir como aba nova. Sem capturar a aba, o
    # relato descreveria a pagina antiga e nao diria nada de util.
    nova: list = []
    try:
        pagina.context.on("page", lambda p: nova.append(p))
    except Exception:
        pass

    try:
        with pagina.expect_download(timeout=TETO_DO_DOWNLOAD_DIRETO * 1000) as info:
            botao.click()
    except Exception:
        # Caminho NORMAL, e nao falha. Dizer "nao devolveu arquivo" aqui fazia
        # o relato comecar por um erro que nao existe, e quem lesse so o comeco
        # concluiria que a copia tinha dado errado quando ela mal tinha
        # comecado.
        print("    O botao leva a tela de geracao, e nao devolve arquivo direto.")
        _assentar(pagina, segundos)
        # Ordem deliberada. Primeiro procura o que JA ESTA PRONTO: pedir
        # geracao nova por cima de um arquivo pronto descartaria o arquivo e
        # devolveria o processo para a fila. So quando nao ha parte nenhuma e
        # que se pede a geracao.
        partes = _baixar_partes_do_eproc(pagina, guarda, destino, chave, segundos)
        if partes:
            return partes
        baixado = _gerar_integra_do_eproc(pagina, guarda, segundos)
        if baixado is GERACAO_PEDIDA:
            return esperar_a_integra_do_eproc(
                pagina, guarda, destino, chave,
                minutos=minutos_de_espera, segundos=segundos)
        if baixado is None:
            print("    Segue o que ha na tela, para o seletor ser conferido antes de")
            print("    virar codigo. Nada mais foi clicado.")
            _relatar_tela(pagina, "TELA APOS O CLIQUE")
            for i, p in enumerate(nova):
                try:
                    p.wait_for_load_state("domcontentloaded", timeout=5000)
                except Exception:
                    pass
                _relatar_tela(p, f"ABA NOVA {i + 1}")
            raise
        destino.mkdir(parents=True, exist_ok=True)
        sugerido = baixado.suggested_filename or f"{chave}-integra.zip"
        arquivo = Path(destino) / f"integra-{sugerido}"
        baixado.save_as(str(arquivo))
        return [str(arquivo)]

    baixado = info.value
    destino.mkdir(parents=True, exist_ok=True)
    sugerido = baixado.suggested_filename or f"{chave}-integra.zip"
    arquivo = Path(destino) / f"integra-{sugerido}"
    baixado.save_as(str(arquivo))
    return [str(arquivo)]


# Sistemas que TEM caminho de consulta escrito e conferido em tela real. O que
# nao esta aqui e recusado antes de autenticar, em vez de gastar uma tentativa
# do teto da conta para descobrir no meio do caminho.
#
#   esaj   conferido em campo em 22/09/2026, ponta a ponta, ate a integra.
#   eproc  busca rapida em toda tela; a autenticacao segue barrada pelo
#          Cloudflare, mas a consulta em si esta escrita.
#   pje    caminho fotografado pelo operador em 30/09/2026, do menu ate os autos
#          em aba nova. Os identificadores dos campos nao apareceram nas fotos,
#          entao o adaptador procura os campos pela forma e confere o que
#          digitou antes de pesquisar; se a forma nao bater, ele para.
SISTEMAS_COM_CONSULTA = frozenset({"esaj", "eproc", "pje", "dcp"})

# Conferidos na tela real do TRF2 em 02/10/2026, depois da selecao de perfil:
# `input#txtNumProcessoPesquisaRapida` com rotulo "Número do processo", e
# `button[name=btnPesquisaRapidaSubmit]`, os dois em `form=formPesquisaRapida`.
# A mesma leitura confirmou as duas coisas que justificam usar a busca rapida
# aqui: o portal desemboca na tela de cadastro (`frmPessoaAlteracao`), e a busca
# vive em formulario separado dela, entao consultar nao encosta no cadastro. E
# confirmou tambem o par visivel/oculto de cada campo, que e o motivo de
# `elemento_visivel` existir.
BUSCA_RAPIDA = "#txtNumProcessoPesquisaRapida"
BOTAO_BUSCA = "button[name=btnPesquisaRapidaSubmit]"


def _capturar_dcp(pagina, guarda, estado_local, identidade, numero,
                  perfil, url_de_login: str, guardado: dict,
                  linha: int = 1) -> int:
    """O caminho do DCP para a ferramenta do servidor. SOMENTE LEITURA.

    Faz o mesmo que o comando de terminal faz ate a tela do processo, e para
    ai: nao abre o Visualizador, nao pede justificativa, nao baixa nada. Abrir
    os autos e entrar no processo, e isso continua exigindo pedido explicito do
    advogado pela linha de comando.
    """
    from .dcp import (ConsultaIndisponivel, PerfilNaoInformado,
                      entrar_no_portal_de_servicos, escolher_perfil,
                      na_tela_de_perfil, reencontrar_o_portal)
    from .dcp import buscar as buscar_dcp

    segundos = 45
    try:
        pagina = entrar_no_portal_de_servicos(pagina, guarda, segundos)
    except ConsultaIndisponivel as exc:
        guardado["erro"] = f"Portal de Servicos nao abriu: {exc}"
        return 1
    _assentar(pagina, segundos)
    pagina = reencontrar_o_portal(pagina, 15)

    if na_tela_de_perfil(pagina):
        if not (perfil or "").strip():
            guardado["erro"] = (
                "O Portal de Servicos pede o tipo de usuario e nenhum esta "
                "configurado. O operador define JUSTICA_PORTAL_TJRJ_DCP_PERFIL "
                "no .env; o agente nao escolhe perfil, porque o perfil decide o "
                "que a sessao enxerga.")
            return 1
        try:
            escolher_perfil(pagina, guarda, perfil, segundos)
        except (PerfilNaoInformado, NavegacaoBloqueada, ConsultaIndisponivel) as exc:
            guardado["erro"] = f"Tipo de usuario nao foi aceito: {exc}"
            return 1
        _assentar(pagina, segundos)
        pagina = reencontrar_o_portal(pagina, 15)

    da_lista: dict = {}
    try:
        buscar_dcp(pagina, guarda, numero, url_de_login, segundos,
                   linha=linha, relato=da_lista)
    except ConsultaIndisponivel as exc:
        guardado["erro"] = f"A busca nao chegou ao processo: {exc}"
        return 1

    dados = _ler_a_tela_do_dcp(pagina, guarda, numero, identidade,
                               estado_local, segundos)

    # MOLDURA DO PORTAL NAO E PROCESSO SEM MOVIMENTACAO.
    #
    # `abrir_o_processo_da_lista` devolve "clicado" logo apos o clique, sem
    # comprovar chegada. Quando a tela de detalhes nao monta, o leitor extrai
    # o que ha: menu lateral, cabecalho, janelas de aviso. O resultado sai
    # com zero partes e zero movimentacoes, e o campo
    # `tela_do_processo_confirmada` sai `false` dentro da leitura.
    #
    # Em 27/10/2026 isso chegou ao advogado como "nenhuma parte, nenhuma
    # movimentacao e nenhum dado de capa", que ele poderia ler como processo
    # vazio. Processo dado como vazio e da mesma familia de processo dado
    # como inexistente: prazo perdido.
    #
    # Entao vira FALHA DE NAVEGACAO, explicita. O arquivo gravado continua no
    # disco e e nomeado no recado, porque e a prova para consertar a
    # navegacao sem gastar outra autenticacao.
    if (dados.get("leitura") or {}).get("tela_do_processo_confirmada") is False:
        guardado["erro"] = (
            "A linha foi clicada mas a tela do processo nao se confirmou: o "
            "que a pagina mostrava era a moldura do portal, nao os detalhes. "
            "Isso NAO significa processo sem movimentacao, significa que a "
            "navegacao nao chegou. Nada foi lido do processo. A leitura "
            f"ficou gravada em {dados.get('arquivo') or '(nao gravada)'} e a "
            "tela em `justica-portal telas`, para conserto sem nova "
            "autenticacao."
        )
        return 1
    # O MESMO NUMERO EM MAIS DE UMA LINHA e o caso do recurso: havendo
    # Apelacao Civel ou Agravo de Instrumento, a busca devolve uma linha por
    # grau ou serventia, cada uma com historico proprio. A leitura entregue
    # e de UMA delas, e omitir isso faria o advogado tomar a parte pelo todo.
    linhas = da_lista.get("linhas")
    if linhas and linhas > 1:
        dados["outros_registros"] = {
            "quantos": linhas,
            "aberto": da_lista.get("escolhida"),
            "como_a_tela_descreve": da_lista.get("descricoes") or [],
            "aviso": (
                f"A busca devolveu {linhas} linhas com este numero e a de "
                f"numero {da_lista.get('escolhida')} foi aberta. Cada linha "
                "costuma ser o processo num grau ou numa serventia "
                "diferente, com historico proprio. O que vem abaixo e a "
                "leitura de UMA delas. Mostre a lista ao advogado, pergunte "
                "qual ele quer e repita a consulta com `linha` igual ao "
                "numero dela. Cada repeticao custa uma tentativa."
            ),
        }
    guardado["dados"] = dados
    return 0


def consultar_processo_estruturado(
    tribunal: str,
    sistema: str,
    numero_processo: str,
    *,
    cofre: Optional[Cofre] = None,
    estado: Optional[Estado] = None,
    solicitante: Optional[str] = None,
    linha: int = 1,
) -> dict:
    """Consulta e devolve os dados, sem imprimir nada.

    Usada pela ferramenta do servidor. O endereco e o perfil vem do ambiente,
    e nao de parametro: o agente nao deve precisar saber o endereco do portal
    nem ter como apontar a autenticacao para outro lugar.
    """
    import io
    from contextlib import redirect_stdout

    from .core.acesso import autenticado_habilitado, config_portal

    if not autenticado_habilitado():
        raise PermissionError(
            "Acesso autenticado desligado. Ligar permite que o agente dispare "
            "autenticacao real no tribunal com a credencial do advogado, e isso "
            "e decisao do operador. Para habilitar, defina no .env: "
            "JUSTICA_ACESSO_AUTENTICADO=1"
        )

    config = config_portal(tribunal, sistema)

    # O GRAU ESCOLHE O ENDERECO. Ate 24/11/2026 esta funcao autenticava sempre
    # em `config.url`, o endereco de PRIMEIRO grau, ainda que o de segundo
    # estivesse configurado: processo de segunda instancia era procurado na
    # instalacao de primeira e voltava "nao encontrado", desfecho que se
    # confunde com processo inexistente. A varredura de sistemas ja decide
    # assim desde 26/10/2026 (`sondar_sistemas`); aqui faltava.
    #
    # FORA DO PORTAL DE SERVICOS, apenas. La o endereco e o MESMO nos dois
    # graus, e quem diz o grau e a LINHA do resultado da busca, jamais o
    # numero: deduzir o grau do numero ali mandaria a consulta para um endereco
    # de segundo grau que nao existe.
    if Identidade(tribunal, sistema).sistema == "dcp":
        endereco, perfil_da_consulta = config.url, config.perfil
    else:
        from .core.cnj import parse_numero

        grau_pedido = parse_numero(numero_processo).grau
        endereco = config.url_do_grau(grau_pedido)
        perfil_da_consulta = config.perfil_do_grau(grau_pedido)
        if not endereco:
            from .core.tribunais import motivo_sem_segundo_grau

            # Com motivo registrado, dizer o motivo. Sugerir a chave do .env
            # seria pedir que alguem configure um endereco que nao existe.
            motivo = motivo_sem_segundo_grau(tribunal, sistema)
            remedio = (
                f", porque {motivo}." if motivo else
                ". Para configurar, no .env: JUSTICA_PORTAL_"
                f"{tribunal.upper()}_{sistema.upper()}_2G_URL=https://..."
            )
            raise RuntimeError(
                f"O numero informado e de segunda instancia e {config.rotulo} "
                f"nao tem endereco de segundo grau configurado" + remedio
                + " Nenhuma autenticacao foi tentada, e nenhuma tentativa da "
                "credencial foi gasta: consultar o primeiro grau devolveria "
                "'nao encontrado' sobre processo que esta no segundo."
            )

    # GRAVA A TELA, sempre. A consulta do servidor nao gravava, e em
    # 27/10/2026 a leitura do registro de segundo grau devolveu "1 rotulo, 0
    # movimentacoes" sem deixar nada no disco para olhar. Uma autenticacao
    # paga, um leitor que nao reconheceu a pagina, e nenhuma prova do que
    # havia nela: a pergunta seguinte custaria outra autenticacao.
    #
    # A varredura de sistemas ja liga a gravacao por conta propria, pelo
    # mesmo motivo. Aqui faltava.
    from .telas import ligar_gravacao

    ligar_gravacao()
    guardado: dict = {}

    def capturar(pagina, guarda, estado_local, identidade):
        from .core.cnj import parse_numero
        from .extracao import esperar_tela_do_processo, extrair_processo

        numero = parse_numero(numero_processo)
        # O caminho do Portal de Servicos nao e o do eproc: nao ha barra de
        # busca rapida, ha entrada pela tela de selecao, escolha do tipo de
        # usuario e menu. Ate 13/10/2026 a ferramenta do servidor recusava o
        # DCP por nao ter este ramo, e o caminho existia so pela linha de
        # comando.
        if identidade.sistema == "dcp":
            return _capturar_dcp(
                pagina, guarda, estado_local, identidade, numero,
                config.perfil, config.url, guardado, linha=linha)
        atual = pagina.url
        campo = elemento_visivel(pagina, BUSCA_RAPIDA)
        botao = elemento_visivel(pagina, BOTAO_BUSCA)
        if campo is None or botao is None:
            guardado["erro"] = "Busca rapida nao encontrada na tela."
            return 1
        guarda.permissoes.append(Permissao(
            padrao_url=permissao_efemera(atual).padrao_url,
            descricao="busca rapida de processo, somente leitura",
            conferido_em="execucao atual",
            seletores_clicaveis=(BOTAO_BUSCA,),
            seletores_preenchiveis=(BUSCA_RAPIDA,),
        ))
        guarda.pode_executar(Acao.PREENCHER, BUSCA_RAPIDA, url=atual)
        campo.click()
        campo.fill(numero.formatado)
        guarda.pode_executar(Acao.CLICAR, BOTAO_BUSCA, url=atual)
        botao.click()
        try:
            pagina.wait_for_load_state("networkidle", timeout=45000)
        except Exception:
            pass
        if guarda._termo_de_risco(pagina.url) is not None:
            guardado["erro"] = "Destino com termo de risco; leitura interrompida."
            return 1
        esperar_tela_do_processo(pagina, 45)
        dados = extrair_processo(pagina, numero.formatado)
        dados["arquivo"] = str(_gravar_consulta(dados, numero.apenas_digitos))
        estado_local.gravar_snapshot(
            numero.apenas_digitos,
            [{"data_hora": e["data_hora"], "codigo": e["evento"], "nome": e["descricao"]}
             for e in dados["eventos"]],
        )
        # O SOLICITANTE vem de fora e atravessa a sessao autenticada. Com
        # credencial compartilhada, o portal do tribunal nao distingue quem
        # consultou, e a unica resposta possivel a "quem fez este acesso"
        # esta nesta linha. Ate 27/10/2026 ela saia em branco justamente na
        # ferramenta que toca o tribunal.
        estado_local.registrar(
            acao="consulta_processo_autenticada", solicitante=solicitante,
            tribunal=identidade.tribunal,
            sistema=identidade.sistema, numero=numero.formatado,
            resultado=f"{dados['totais']['eventos']} evento(s)",
        )
        guardado["dados"] = dados
        return 0

    # A saida do fluxo interativo nao interessa aqui; o que importa e o
    # dicionario. Capturar evita poluir o canal do servidor.
    #
    # O ERRO PADRAO TAMBEM E CAPTURADO, e isso nao e detalhe. `autenticar`
    # explica por escrito cada recusa ANTES do login (credencial ausente, sem
    # semente e sem janela, teto atingido, sistema sem seletor), e todas essas
    # explicacoes vao para o erro padrao. Capturando so a saida padrao, elas
    # se perdiam e o advogado recebia "Consulta nao concluida (codigo 1)",
    # que nao diz nada. Em 26/10/2026 esse texto apareceu tres vezes no mesmo
    # dia sem que ninguem pudesse agir sobre ele.
    from contextlib import redirect_stderr

    saida, erros = io.StringIO(), io.StringIO()
    with redirect_stdout(saida), redirect_stderr(erros):
        codigo = autenticar(
            endereco, tribunal, sistema, confirmado=True,
            perfil=perfil_da_consulta,
            oculto=True, cofre=cofre, estado=estado, apos_autenticar=capturar,
        )
    if "dados" not in guardado:
        raise RuntimeError(
            guardado.get("erro")
            or _porque_parou(erros.getvalue(), saida.getvalue(), codigo))
    return guardado["dados"]


# As marcas com que o programa anuncia que parou. Elas existem desde sempre no
# relato da linha de comando, e sao o jeito confiavel de achar a explicacao no
# meio do resto: banner, endereco, rotulo da credencial e progresso.
MARCAS_DE_PARADA = ("[PARADO]", "[FALHA]", "[ATENCAO]")


def _porque_parou(erro_padrao: str, saida_padrao: str, codigo: int) -> str:
    """Transforma o que `autenticar` escreveu numa frase, venha de onde vier.

    OS DOIS CANAIS, e nao so um. `autenticar` explica suas recusas ora no
    erro padrao, ora na saida padrao, sem convencao: credencial ausente e
    falta de semente vao para o erro; sistema sem seletor, botao invisivel e
    as recusas de dentro do navegador vao para a saida.

    Em 26/10/2026 passei a capturar so o erro padrao, e em 27/10 a consulta
    falhou de novo devolvendo "o programa nao explicou por que" sobre uma
    recusa que ESTAVA explicada, na saida padrao, que eu capturava e
    descartava. Ou seja: a correcao anterior olhou metade do problema.
    """
    def uteis(texto: str) -> list:
        return [l.strip() for l in (texto or "").splitlines() if l.strip()]

    linhas = uteis(erro_padrao)
    if not linhas:
        # Na saida padrao a explicacao vem marcada; o resto e progresso.
        todas = uteis(saida_padrao)
        marcadas = [l for l in todas if any(m in l for m in MARCAS_DE_PARADA)]
        # Sem marca, as ULTIMAS linhas sao a melhor aposta: a explicacao vem
        # imediatamente antes de o programa desistir.
        linhas = marcadas or todas[-3:]

    if not linhas:
        return (f"Consulta nao concluida (codigo {codigo}) e o programa nao "
                "escreveu nada. Rode o mesmo pedido pela linha de comando "
                "para ver a tela inteira.")
    return "A consulta parou: " + " ".join(linhas[:3])


def _paginas_pedidas(bruto: Any) -> tuple:
    """As paginas que `--pular 781,1342` nomeia. Recusa silenciosa nao existe.

    Entrada torta vira lista vazia e um recado, nao uma excecao: o comando que
    recebe `--pular abc` deve dizer isso e seguir, e nao morrer depois da
    autenticacao com a credencial ja gasta.
    """
    if not bruto:
        return ()
    saida = []
    sobrou = []
    for pedaco in str(bruto).replace(";", ",").split(","):
        limpo = pedaco.strip()
        if not limpo:
            continue
        if limpo.isdigit() and int(limpo) > 0:
            saida.append(int(limpo))
        else:
            sobrou.append(limpo)
    if sobrou:
        print("  [ATENCAO] --pular ignorou o que nao e pagina: "
              + ", ".join(repr(s) for s in sobrou[:10]), file=sys.stderr)
    return tuple(sorted(set(saida)))


# A Area de Download do PJe, pelo caminho que a tela dos autos declarou entre
# os de navegacao em 23/10/2026. Nao e endereco adivinhado.
CAMINHO_DA_AREA_DE_DOWNLOAD = "/1g/AreaDeDownload/listView.seam"


# Quantos elementos um quadro precisa ter para contar como "montado". Um
# aplicativo Angular recem-carregado tem a moldura e quase nada; a tela de
# verdade traz lista, botoes e linhas. Doze e baixo de proposito: errar para o
# lado de relatar cedo e melhor que esperar o teto inteiro numa tela vazia de
# verdade, porque o relato de uma tela vazia tambem e informacao.
MINIMO_PARA_O_QUADRO_CONTAR_COMO_MONTADO = 12


def esperar_o_quadro_montar(pagina, segundos: int,
                            minimo: int = MINIMO_PARA_O_QUADRO_CONTAR_COMO_MONTADO
                            ) -> bool:
    """Espera o conteudo do quadro aparecer. Devolve se apareceu.

    Escrito em 23/10/2026 para a Area de Download do PJe, que e um aplicativo
    Angular dentro de um quadro: na primeira corrida em que o quadro foi
    enxergado, o relato saiu com UM botao e nenhum campo, porque a tela ainda
    nao tinha sido desenhada quando ele correu.

    Devolver `False` nao e falha: quer dizer que a tela continuou vazia, e isso
    e informacao tambem. Quem chama relata do mesmo jeito.
    """
    import time as _tempo

    limite = _tempo.monotonic() + max(1, segundos)
    while _tempo.monotonic() < limite:
        for quadro in quadros_do_mesmo_portal(pagina):
            try:
                quantos = len(quadro.query_selector_all("a, button, tr, li, td"))
            except Exception:
                quantos = 0
            if quantos >= minimo:
                return True
        try:
            pagina.wait_for_timeout(1000)
        except Exception:
            break
    return False


def _relatar_area_de_download(aba, guarda, segundos: int) -> None:
    """Vai ate a Area de Download e RELATA a tela, sem clicar em nada.

    A corrida de 23/10/2026 fez o pedido inteiro, com o painel aberto, a faixa
    conferida e o botao clicado, e nenhum arquivo chegou pelo navegador em
    45s. Isso nao e falha: o PJe gera o arquivo e o deixa nesta tela.

    Buscar o arquivo aqui ainda NAO esta escrito, e nao vai ser escrito as
    cegas. O relato abaixo e o que permite escreve-lo contra a tela de
    verdade, que e a regra desta casa desde que supor custou quatro corridas
    em outubro.
    """
    from urllib.parse import urlparse

    from .core.guarda_navegacao import Acao, Permissao

    try:
        partes = urlparse(aba.url)
        destino = f"{partes.scheme}://{partes.netloc}{CAMINHO_DA_AREA_DE_DOWNLOAD}"
    except Exception:
        print("    Nao deu para montar o endereco da Area de Download.")
        return

    guarda.permissoes.append(Permissao(
        padrao_url=f"^{re.escape(destino)}",
        descricao="area de download do PJe, somente leitura",
        conferido_em="execucao atual",
    ))
    try:
        guarda.pode_executar(Acao.NAVEGAR, destino, url=destino)
        aba.goto(destino, timeout=segundos * 1000, wait_until="domcontentloaded")
        _assentar(aba, segundos)
    except Exception as exc:
        print(f"    Nao foi possivel abrir a Area de Download "
              f"({type(exc).__name__}).")
        return

    # O conteudo e um aplicativo Angular dentro de um quadro, e ele desenha
    # DEPOIS de carregar. Relatar sem esperar foi o que trouxe "1 botao, 0
    # campos" na corrida de 23/10/2026.
    montou = esperar_o_quadro_montar(aba, segundos)
    if not montou:
        print(f"    O quadro da Area de Download continuou sem conteudo depois "
              f"de {segundos}s.")
        print("    O relato abaixo e o que ha nela assim mesmo.")
    _relatar_tela(aba, "AREA DE DOWNLOAD DO PJE")
    _relatar_estrutura_de_dados(aba)
    print("\n    A busca do arquivo nesta tela ainda NAO esta escrita. O "
          "relato acima")
    print("    e a forma dela, sem conteudo, e e dele que ela sera escrita. "
          "Nada foi")
    print("    inventado, e nada foi clicado aqui.")


# Quanto esperar pelo EVENTO de download antes de admitir que ele nao vem.
# O PJe nao entrega os autos gerados como download: ele ABRE o PDF no leitor
# do navegador. Esperar o evento por quinze minutos, como se fez em
# 23/10/2026, e esperar por algo que nunca vai chegar, e enquanto se espera o
# endereco assinado do arquivo expira. Um minuto basta para o caso em que o
# portal de fato baixa.
ESPERA_DO_EVENTO_DE_DOWNLOAD = 60

# De quanto em quanto tempo se olha de novo, enquanto o portal gera o arquivo.
INTERVALO_DA_ESPERA_DO_ARQUIVO = 3


def e_documento_avulso(url: str, de: int, ate: int) -> bool:
    """O endereco e de UM documento deste processo, e nao dos autos inteiros?

    A tela dos autos traz um leitor de PDF com um documento dentro, e o
    endereco dele passa pela rede sozinho. Em 23/10/2026 o resgate pegou esse
    documento e o gravou como `autos-...pdf`: catorze folhas no lugar do
    processo, sem nada no arquivo dizendo isso. Gravar meio processo achando
    que e inteiro e pior do que nao gravar.

    O teste nao adivinha: o ultimo pedaco do caminho e o identificador do
    documento, e a faixa `de`..`ate` acabou de ser lida da linha do tempo
    DESTE processo. Caindo dentro dela, e um documento dele, nao o conjunto.
    """
    caminho = (url or "").split("?")[0].split("#")[0].rstrip("/")
    ultimo = caminho.rsplit("/", 1)[-1]
    if not ultimo.isdigit():
        return False
    try:
        identificador = int(ultimo)
    except ValueError:
        return False
    menor, maior = (de, ate) if de <= ate else (ate, de)
    return menor <= identificador <= maior


# O leitor de PDF embutido do navegador serve o arquivo por um endereco
# proprio, de extensao. Ler o CORPO dele nao sai da maquina: nenhum pedido vai
# para servidor nenhum, o conteudo ja esta aqui. Por isso ele entra como
# candidato a LEITURA, nunca a pedido novo.
ESQUEMA_DO_LEITOR = "chrome-extension:"


def so_para_ler(endereco: str) -> bool:
    return (endereco or "").lower().startswith(ESQUEMA_DO_LEITOR)


def candidatos_do_faro(farejador, aba, desde: int, de: int, ate: int) -> list:
    """Os achados que podem ser os autos.

    Ficam de fora: o que e de fora do tribunal (exceto o fluxo do leitor, que
    nao e pedido a ninguem), o documento avulso que o leitor da propria tela
    carrega, e o endereco `blob:`, que e esse mesmo documento visto por outro
    nome e que nao da para pedir de novo.
    """
    if farejador is None:
        return []
    try:
        daqui = aba.url
    except Exception:
        daqui = ""
    uteis = []
    for achado in farejador.novos(desde):
        endereco = achado.get("url") or ""
        if endereco.lower().startswith("blob:"):
            continue
        if e_documento_avulso(endereco, de, ate):
            continue
        if not (do_mesmo_tribunal(daqui, endereco) or so_para_ler(endereco)):
            continue
        uteis.append(achado)
    return uteis


def _gravar_o_corpo(corpo: bytes, pasta, nome: str, recuo: str):
    """Grava o que o navegador ja recebeu, DEPOIS de conferir que e PDF.

    A conferencia nao e zelo excessivo: em 23/10/2026 o corpo que veio tinha
    536 bytes e comecava em `<!doc`, uma pagina, e foi gravado e indexado como
    se fossem os autos. Arquivo errado no acervo e pior que acervo vazio,
    porque o erro so aparece quando alguem for ler.
    """
    from pathlib import Path as _P

    from .navegador import parece_pdf, primeiros_bytes

    if not parece_pdf(corpo):
        print(f"{recuo}  O que veio NAO e PDF: {len(corpo or b'')} byte(s), "
              f"comecando em '{primeiros_bytes(corpo)}'.")
        print(f"{recuo}  Nao gravei. Seguindo para o proximo endereco.")
        return None
    alvo = _P(pasta)
    alvo.mkdir(parents=True, exist_ok=True)
    arquivo = alvo / nome
    try:
        arquivo.write_bytes(corpo)
    except OSError as exc:
        print(f"{recuo}  O arquivo veio do navegador e a gravacao falhou: "
              f"{type(exc).__name__}.")
        return None
    print(f"{recuo}  Arquivo tirado do proprio navegador ({len(corpo)} "
          "byte(s)), sem pedir de novo.")
    return arquivo


def _resgatar_pelo_faro(farejador, aba, guarda, pasta, numero,
                        recuo: str = "    ", desde: int = 0,
                        de: int = 0, ate: int = 0):
    """Traz o arquivo que o navegador ja viu, pelo corpo ou pelo endereco.

    DUAS ordens importam aqui, e errar qualquer uma delas custou uma corrida.

    A primeira e o que se considera: SO o que passou depois do marco. A tela
    dos autos ja traz um leitor com um documento dentro, e sem o marco o
    resgate gravava aquele documento como se fosse o processo inteiro.

    A segunda e por onde se busca: primeiro o CORPO da resposta que o
    navegador ja recebeu, e so depois o pedido novo pelo endereco. O deposito
    de objetos do tribunal responde 403 a pedido repetido de endereco
    assinado, que e o que se viu em 23/10/2026, e o corpo nao depende de
    assinatura nenhuma porque o arquivo ja esta na maquina.

    Nao clica e nao navega. E so do MESMO tribunal: endereco de arquivo vindo
    de fora da Justica nao e dos autos, e esta funcao nao e porta para buscar
    arquivo em servidor qualquer.
    """
    from pathlib import Path as _P

    from .core.guarda_navegacao import Acao, Permissao
    from .dcp import baixar_pelo_endereco
    from .navegador import parece_pdf, primeiros_bytes

    if farejador is None:
        return None
    vistos = farejador.novos(desde)
    if not vistos:
        print(f"{recuo}O navegador nao viu endereco de arquivo nenhum passar "
              "depois do pedido.")
        return None

    farejador.relatar(recuo, desde=desde)
    achados = candidatos_do_faro(farejador, aba, desde, de, ate)
    if not achados:
        print(f"{recuo}Nenhum dos enderecos serve: ou e de fora do tribunal, "
              "ou e UM documento")
        print(f"{recuo}deste processo e nao os autos. Nada foi gravado, "
              "deliberadamente.")
        return None

    nome = f"autos-{numero.apenas_digitos}.pdf"
    for achado in achados:
        endereco = achado.get("url") or ""
        guarda.permissoes.append(Permissao(
            padrao_url=f"^{re.escape(endereco)}$",
            descricao="arquivo que o proprio navegador trouxe, so leitura",
            conferido_em="execucao atual",
        ))
        try:
            guarda.pode_executar(Acao.NAVEGAR, endereco, url=endereco)
        except Exception as exc:
            print(f"{recuo}  A guarda recusou o endereco "
                  f"({type(exc).__name__}).")
            continue
        print(f"{recuo}  Do navegador: {resumo_do_endereco(endereco)}")
        corpo = farejador.corpo(achado)
        if corpo:
            gravado = _gravar_o_corpo(corpo, pasta, nome, recuo)
            if gravado:
                return gravado
        else:
            print(f"{recuo}  O corpo nao estava mais com o navegador.")
        if so_para_ler(endereco):
            # Fluxo do leitor: nao se pede de novo. Nao ha a quem pedir.
            continue
        print(f"{recuo}  Pedindo de novo pelo endereco.")
        trazido = baixar_pelo_endereco(
            aba.context, endereco, pasta, "autos",
            sugerido=f"{numero.apenas_digitos}.pdf", recuo=f"{recuo}  ")
        if not trazido:
            continue
        # O pedido novo tambem passa pela conferencia: um 403 do deposito de
        # objetos chega como pagina, com estado 200 e corpo de erro.
        caminho = _P(trazido)
        try:
            conteudo = caminho.read_bytes()
        except OSError:
            conteudo = b""
        if parece_pdf(conteudo):
            return caminho
        print(f"{recuo}  O que veio pelo endereco NAO e PDF: "
              f"{len(conteudo)} byte(s), comecando em "
              f"'{primeiros_bytes(conteudo)}'. Apaguei.")
        try:
            caminho.unlink()
        except OSError:
            pass
    return None


def _arquivo_e_pdf(caminho) -> bool:
    """O arquivo em disco comeca com a marca do PDF?"""
    from .navegador import FOLGA_DA_MARCA_DO_PDF, parece_pdf

    try:
        with open(caminho, "rb") as arquivo:
            return parece_pdf(arquivo.read(FOLGA_DA_MARCA_DO_PDF))
    except OSError:
        return False


def _esperar_o_arquivo_do_pje(farejador, aba, guarda, pasta, numero, marco,
                              prazo: int, descargas, antes, de: int, ate: int):
    """Espera o arquivo APARECER, olhando os dois lugares onde ele pode cair.

    O evento de download nao vem porque o PJe nao baixa o arquivo: ele o abre
    no leitor do navegador. Quem avisa que ele chegou, entao, e o faro. A pasta
    do navegador continua sendo olhada porque outro portal, ou outro ajuste do
    navegador, pode fazer a transferencia de verdade.

    O laco e curto de proposito. Pedir o endereco de novo so funciona enquanto
    ele vale, e endereco de deposito de objetos vem assinado e vence: esperar
    quinze minutos para so entao tentar foi o que devolveu 403 em 23/10/2026.
    """
    import time as _tempo
    from pathlib import Path as _P

    from .dcp import resgatar_descarga

    limite = _tempo.monotonic() + max(1, prazo)
    avisou = False
    # Avanca conforme os candidatos vao sendo tentados e recusados. Um
    # candidato que nao era PDF nao pode fazer o laco desistir: o arquivo de
    # verdade pode estar a caminho, e olhar de novo os mesmos so repetiria o
    # relato ate o prazo acabar.
    atual = marco
    while _tempo.monotonic() < limite:
        if candidatos_do_faro(farejador, aba, atual, de, ate):
            trazido = _resgatar_pelo_faro(farejador, aba, guarda, pasta,
                                          numero, desde=atual, de=de, ate=ate)
            if trazido:
                return trazido
            atual = farejador.marco()
        resgatado = resgatar_descarga(
            descargas, antes, pasta, f"autos-{numero.apenas_digitos}",
            espera=1, recuo="    ")
        if resgatado:
            return _P(resgatado)
        if not avisou:
            print("    Esperando o portal gerar o arquivo. Isso pode levar "
                  "minutos e nao")
            print("    imprime nada enquanto corre.")
            avisou = True
        # A espera e PEDIDA AO NAVEGADOR, e nao dormida aqui. No Playwright
        # sincrono os ouvintes so correm quando se chama o navegador: um
        # `sleep` deixaria o faro surdo justamente durante a espera, que e
        # quando o arquivo passa.
        try:
            aba.wait_for_timeout(INTERVALO_DA_ESPERA_DO_ARQUIVO * 1000)
        except Exception:
            break
    print(f"    O arquivo nao apareceu em {prazo}s por caminho nenhum.")
    return None


def _baixar_autos_do_pje(aba, guarda, numero, de: int, ate: int,
                         estado_local, identidade, segundos: int,
                         prazo_do_arquivo: Optional[int] = None) -> None:
    """Pede os autos pelo painel do PJe e resgata o arquivo para o acervo.

    A faixa vem da LINHA DO TEMPO ja percorrida ate o fim, e quem chama ja
    recusou pedir com leitura incompleta.

    Quatro redeas. As tres primeiras vieram do Portal de Servicos, a duras
    penas: ouvir o evento de download; se nada vier, procurar o arquivo novo na
    pasta do navegador; e, se nem isso, ir ate a Area de Download, que e uma
    tela PROPRIA do PJe e nao um erro.

    A quarta nasceu em 23/10/2026, quando as tres falharam juntas e o arquivo
    existia assim mesmo, de 507 folhas, visto aberto no leitor de PDF do
    navegador. Ela nao espera o arquivo CHEGAR: anota o endereco dele caso ele
    apenas PASSE, e entao pede de novo pela sessao. Ver `FarejadorDeArquivos`.

    DOIS prazos, e confundi-los foi o que fez as tres primeiras falharem
    juntas naquela corrida. `segundos` e prazo de TELA: a tela que nao monta
    nele esta quebrada. `prazo_do_arquivo` e prazo de ARQUIVO: o portal GERA
    o PDF quando se pede, e um de 507 folhas nao fica pronto em 45s. O
    caminho do PJe passava `segundos` nos dois lugares, entao o programa
    desistia de esperar o arquivo antes de o portal ter terminado de faze-lo,
    e a desistencia saia escrita como se nada tivesse sido entregue. Ver
    `espera_do_arquivo`, cujo texto ja dizia isso desde o Portal de Servicos.

    Nada e inventado sobre o terceiro caso: `/1g/AreaDeDownload/listView.seam`
    apareceu entre os caminhos de navegacao da tela dos autos em 23/10/2026.
    Se for por ali, a corrida seguinte e que vai buscar, e isso fica dito em
    vez de o programa fingir que baixou.
    """
    from pathlib import Path as _P

    from .core.acervo import (
        REPETIDA_IGUAL, REPETIDA_NO_TEXTO, REPETIDA_SUSPEITA, carregar_indice,
        garantir_pasta,
    )
    from .dcp import espera_do_arquivo, instantaneo_da_pasta
    from .navegador import FarejadorDeArquivos, pasta_de_descargas
    from .pje import DownloadDoPJeIndisponivel, pedir_o_download_dos_autos

    prazo = espera_do_arquivo(
        prazo_do_arquivo if prazo_do_arquivo else segundos)
    indice = carregar_indice(numero.apenas_digitos, numero.formatado)
    pasta = garantir_pasta(numero.apenas_digitos)
    print(f"\n  Pasta do processo: {pasta}")
    print(f"  Pedindo os autos de {de} a {ate}, em ordem crescente.")
    print(f"  Prazo do ARQUIVO: {prazo}s (o que o portal tem para GERAR o "
          f"PDF, que nao e o prazo de tela, de {segundos}s).")

    descargas = pasta_de_descargas()
    antes = instantaneo_da_pasta(descargas)
    # A quarta redea. As tres primeiras esperam o arquivo CHEGAR; esta anota o
    # endereco dele caso ele apenas PASSE, que foi o que aconteceu em
    # 23/10/2026. Ela e ligada antes do pedido porque o endereco so passa uma
    # vez.
    farejador = FarejadorDeArquivos(aba.context)
    farejador.ligar()
    # O marco separa o que ja estava na tela do que o PEDIDO trouxe. Ver
    # `FarejadorDeArquivos.marco`: sem ele, o documento que o leitor de PDF da
    # propria tela carrega e gravado no lugar dos autos.
    marco = farejador.marco()
    guarda.permitir_download = True
    baixado = None
    try:
        try:
            with aba.expect_download(
                    timeout=ESPERA_DO_EVENTO_DE_DOWNLOAD * 1000) as aviso:
                pedir_o_download_dos_autos(aba, guarda, de=de, ate=ate,
                                           segundos=segundos)
            arquivo = pasta / f"autos-{numero.apenas_digitos}.pdf"
            aviso.value.save_as(str(arquivo))
            baixado = arquivo
            print(f"    Arquivo gravado: {arquivo.name}")
        except DownloadDoPJeIndisponivel as exc:
            print(f"    [PAROU] {exc}")
            _relatar_tela(aba, "PAINEL DE DOWNLOAD DO PJE")
            farejador.desligar()
            return
        except Exception as exc:
            # O evento nao veio, e no PJe ele nao vem mesmo: o portal ABRE o
            # PDF gerado no leitor do navegador em vez de baixa-lo. Continuar
            # esperando o evento seria esperar o que nao existe, enquanto o
            # endereco assinado do arquivo vence.
            print(f"    O evento de download nao veio em "
                  f"{ESPERA_DO_EVENTO_DE_DOWNLOAD}s ({type(exc).__name__}). "
                  "No PJe isso e o esperado:")
            print("    ele ABRE o PDF no leitor do navegador em vez de "
                  "baixa-lo.")
            baixado = _esperar_o_arquivo_do_pje(
                farejador, aba, guarda, pasta, numero, marco, prazo,
                descargas, antes, de, ate)
    finally:
        guarda.permitir_download = False

    if baixado is None:
        print("    Nenhum arquivo chegou pelo navegador. O PEDIDO FOI FEITO: o")
        print("    painel abriu, a faixa entrou conferida e o botao foi "
              "clicado.")
        print("    O PJe tambem deixa o arquivo na AREA DE DOWNLOAD, que e "
              "uma tela")
        print("    propria do portal. Indo ate la, com o faro ligado.")
        _relatar_area_de_download(aba, guarda, segundos)
        baixado = _resgatar_pelo_faro(farejador, aba, guarda, pasta, numero,
                                      desde=marco, de=de, ate=ate)

    farejador.desligar()

    if baixado is None:
        estado_local.registrar(
            acao="download_dos_autos_do_pje", tribunal=identidade.tribunal,
            sistema=identidade.sistema, numero=numero.formatado,
            resultado="pedido feito, arquivo na area de download",
        )
        return

    # Ultima conferencia, e ela vale para TODOS os caminhos, inclusive o
    # evento de download e a pasta do navegador. O acervo e o que o escritorio
    # vai ler depois: entrar nele arquivo que nao e PDF, com nome de autos, e
    # pior do que nao entrar nada.
    from .core.acervo import parece_truncado as _cortado

    if _cortado(baixado):
        # Comeca com a marca de PDF e nao termina com a de fim. Indexar isso
        # seria registrar como integra um arquivo que abre mostrando so o
        # comeco, e quem o lesse depois concluiria que o processo acaba ali.
        print(f"    O arquivo chegou CORTADO: nao tem a marca de fim do PDF. "
              f"NAO indexei, e ele ficou em {baixado.name}")
        print("    para voce conferir. Baixe de novo.")
        estado_local.registrar(
            acao="download_dos_autos_do_pje", tribunal=identidade.tribunal,
            sistema=identidade.sistema, numero=numero.formatado,
            resultado="chegou arquivo cortado, nao indexado",
        )
        return

    if not _arquivo_e_pdf(baixado):
        print(f"    O arquivo que chegou NAO e PDF. NAO indexei, e ele ficou "
              f"em {baixado.name}")
        print("    para voce conferir o que o portal mandou.")
        estado_local.registrar(
            acao="download_dos_autos_do_pje", tribunal=identidade.tribunal,
            sistema=identidade.sistema, numero=numero.formatado,
            resultado="chegou arquivo que nao e pdf, nao indexado",
        )
        return

    veredicto, gemeo = indice.avaliar_repeticao(baixado)
    if veredicto in (REPETIDA_IGUAL, REPETIDA_NO_TEXTO):
        qual = ("identica a" if veredicto == REPETIDA_IGUAL
                else "com o MESMO TEXTO de")
        print(f"    COPIA REPETIDA: {qual} {_P(gemeo.arquivo).name} "
              f"({gemeo.faixa()}), ja no acervo. O indice NAO foi alterado.")
        if baixado != _P(gemeo.arquivo) and _P(gemeo.arquivo).is_file():
            try:
                baixado.unlink()
                print("    O arquivo repetido foi removido da pasta.")
            except OSError as exc:
                print(f"    Nao consegui remover o repetido: {exc}")
    elif veredicto == REPETIDA_SUSPEITA:
        print(f"    ATENCAO: mesmo numero de paginas de "
              f"{_P(gemeo.arquivo).name} ({gemeo.faixa()}), com texto "
              f"diferente. NAO indexei:")
        print("    numerar folha errada e pior que nao numerar. O arquivo "
              f"esta em {baixado}.")
    else:
        item = indice.acrescentar(baixado, "integra")
        indice.gravar()
        print(f"    AUTOS gravados: {baixado.name} ({item.faixa()}).")
    estado_local.registrar(
        acao="download_dos_autos_do_pje", tribunal=identidade.tribunal,
        sistema=identidade.sistema, numero=numero.formatado,
        documento=str(baixado), resultado=veredicto,
    )


# --------------------------------------------------------------------------
# Um portal por funcao.
#
# Ate 24/10/2026 os quatro caminhos moravam dentro de uma funcao aninhada de
# 997 linhas, com 26 pontos de saida. Ela funcionava, e foi assim que os
# quatro portais ficaram provados em campo, mas qualquer mudanca que
# atravessasse os quatro precisava ser feita quatro vezes no mesmo lugar, e
# percorrer VARIOS processos numa corrida so era impossivel: cada `return`
# encerrava a corrida inteira.
#
# A separacao nao mudou uma linha do corpo de nenhum dos quatro. Os blocos
# foram movidos como estavam, e o que era nome do fechamento virou parametro
# com o MESMO nome. Refatoracao que reescreve enquanto move e refatoracao que
# nao se consegue conferir.
# --------------------------------------------------------------------------


def pediu_documentos(documentos) -> bool:
    """O operador pediu copia dos autos?

    Escrita em 29/10/2026 porque a resposta estava dada em quatro lugares e
    um deles respondia diferente. O e-SAJ, o DCP e o eproc comparavam com
    'nenhum'; o PJe perguntava `if not documentos`, e 'nenhum' e texto nao
    vazio, portanto verdadeiro. Quem pedia explicitamente para NAO baixar
    baixava.

    A pergunta e uma so, entao passa a ter uma resposta so.
    """
    return (documentos or "").strip().lower() not in ("", "nenhum")


def _consultar_esaj(pagina, guarda, estado_local, identidade, *, numero,
                    documentos, segundos) -> int:
    """O caminho do e-SAJ, do Tribunal de Justica de Sao Paulo.

    Duas telas de consulta, uma por grau, com o numero partido em dois campos.
    """
    from .esaj import ConsultaESAJIndisponivel, buscar as buscar_esaj

    print(f"  e-SAJ, {numero.grau_nome} (deduzida do proprio numero).")
    try:
        buscar_esaj(pagina, guarda, numero, segundos)
    except ConsultaESAJIndisponivel as exc:
        print(f"  [FALHA] {exc}")
        return 1
    print(f"  Endereco: {endereco_sem_dado(pagina.url)}")

    from .esaj import expandir_movimentacoes_ate_o_fim
    from .esaj import extrair as extrair_esaj
    from .esaj import extrair_movimentacoes as _contar_movs

    # O historico verdadeiro so existe depois deste clique, e uma
    # expansao so trazia um pedaco. Autorizado pelo operador em 22 de
    # setembro de 2026: clicar ate a opcao sumir.
    expansao = expandir_movimentacoes_ate_o_fim(
        pagina, guarda, segundos, contar=lambda p: len(_contar_movs(p))
    )
    if expansao["expansoes"]:
        print(f"  Movimentacoes expandidas {expansao['expansoes']}x "
              f"({expansao['motivo']}).")
        estado_local.registrar(
            acao="expandir_movimentacoes", tribunal=identidade.tribunal,
            sistema=identidade.sistema, numero=numero.formatado,
            resultado=f"{expansao['expansoes']}x, {expansao['motivo']}",
        )
        if expansao["motivo"] == "teto de expansoes atingido":
            print("    ATENCAO: o teto foi atingido e o botao ainda estava la.")
            print("    A lista pode continuar incompleta.")

    dados = extrair_esaj(pagina)
    dados["numero"] = numero.formatado
    dados["tribunal"] = identidade.tribunal
    dados["sistema"] = identidade.sistema
    dados["grau"] = numero.grau
    dados["endereco"] = pagina.url

    principais = dados["principais"]
    print("\n  EXTRAIDO:")
    for rotulo in ("classe", "assunto", "foro", "vara", "juiz"):
        if principais.get(rotulo):
            print(f"    {rotulo}: {principais[rotulo]}")
    print(f"    partes: {dados['totais']['partes']}   "
          f"movimentacoes: {dados['totais']['movimentacoes']}")
    if dados["movimentacoes_origem"] == "varredura":
        # Vindas de tabela sem identificador. A pagina do e-SAJ tem
        # varias com data: peticoes diversas, incidentes, audiencias.
        # Chama-las de movimentacoes seria afirmar o que nao se sabe, e
        # o advogado leria um historico que talvez nao seja o historico.
        print("    ATENCAO: estas linhas vieram de uma tabela SEM identificador,")
        print("    achada por ter datas. A pagina tem outras tabelas com data")
        print("    (peticoes, incidentes, audiencias). CONFIRA no portal se e")
        print("    mesmo o historico de movimentacoes antes de confiar nelas.")
    if not dados["movimentacoes_completas"]:
        # Entregar a lista parcial como completa faria o advogado
        # concluir que nao ha andamento anterior, que e pior que nao
        # entregar nada. O clique que expande ainda nao foi conferido
        # em campo, e nao vai ser adivinhado.
        print("    ATENCAO: a pagina ainda oferece \"exibir mais movimentacoes\".")
        print("    A lista acima e PARCIAL. O clique que expande ainda nao foi")
        print("    conferido em campo, entao nao e dado por este comando.")
    if dados["pasta_digital"]:
        print(f"    integra disponivel em: {dados['pasta_digital'][:70]}")
    for m in dados["movimentacoes"][:5]:
        print(f"      {m['data']}  {m['descricao'][:70]}")

    if pediu_documentos(documentos):
        from .core.acervo import (
            AcervoIndisponivel, carregar_indice, garantir_pasta,
        )
        from .esaj import copiar_pasta_digital

        try:
            indice = carregar_indice(numero.apenas_digitos, numero.formatado)
            pasta = garantir_pasta(numero.apenas_digitos)
            print(f"\n  Pasta do processo: {pasta}")
            guarda.permitir_download = True
            # O caminho que funciona e o que o operador descreveu e
            # fotografou: clicar em "Visualizar autos", marcar "Todas",
            # "Baixar PDF", "Arquivo unico" e "Continuar". Buscar pelo
            # endereco falhou por tres caminhos conferidos em campo, porque
            # o ticket da Pasta Digital so e montado no instante do clique.
            from .esaj import copiar_autos_pelo_visualizador

            resultado = copiar_autos_pelo_visualizador(
                pagina, guarda, pasta, numero.apenas_digitos, segundos
            )
            janela = resultado.pop("janela", None)
            if resultado["situacao"] != "gravada" and janela is not None:
                # Parou no meio: relatar a tela e o que permite escrever o
                # passo que faltou, sem adivinhar seletor.
                if resultado["situacao"] == "download_perdido":
                    print(f"    O arquivo foi baixado mas nao pode ser gravado: "
                          f"{resultado.get('detalhe', '')}")
                else:
                    print(f"    Nao concluiu no passo {resultado.get('passo', '?')}.")
                _relatar_tela(janela, "PASTA DIGITAL")
                _relatar_estrutura_de_dados(janela)
            if janela is not None:
                try:
                    janela.close()
                except Exception:
                    pass
            guarda.permitir_download = False
            if resultado["situacao"] == "gravada":
                from pathlib import Path as _P

                from .core.acervo import (
                    REPETIDA_IGUAL, REPETIDA_NO_TEXTO, REPETIDA_SUSPEITA,
                )

                baixado = _P(resultado["arquivo"])
                veredicto, gemeo = indice.avaliar_repeticao(baixado)
                if veredicto == REPETIDA_IGUAL:
                    # Indexar de novo diria que o processo tem o dobro de
                    # folhas que tem. Folha errada em citacao e o pior
                    # defeito possivel neste indice.
                    print(f"    COPIA REPETIDA: identica a "
                          f"{_P(gemeo.arquivo).name} ({gemeo.faixa()}), ja no acervo.")
                    print("    O indice NAO foi alterado, para nao renumerar folhas.")
                    if baixado != _P(gemeo.arquivo) and _P(gemeo.arquivo).is_file():
                        try:
                            baixado.unlink()
                            print("    O arquivo repetido foi removido da pasta.")
                        except OSError as exc:
                            print(f"    Nao consegui remover o repetido: {exc}")
                    estado_local.registrar(
                        acao="copia_repetida", tribunal=identidade.tribunal,
                        sistema=identidade.sistema, numero=numero.formatado,
                        documento=str(baixado), resultado=gemeo.faixa(),
                    )
                elif veredicto == REPETIDA_NO_TEXTO:
                    # Bytes diferentes, TEXTO identico folha a folha.
                    # Nao ha o que o advogado decida aqui: a diferenca
                    # esta no carimbo de geracao que o portal escreve
                    # dentro do PDF, fora da camada de texto.
                    print(f"    Esta copia tem o MESMO TEXTO de "
                          f"{_P(gemeo.arquivo).name} ({gemeo.faixa()}), "
                          "folha a folha.")
                    print("    Os bytes diferem so no carimbo de geracao, que o")
                    print("    proprio portal escreve dentro do PDF. E a mesma")
                    print("    integra, entao o indice NAO foi alterado.")
                    if baixado != _P(gemeo.arquivo) and _P(gemeo.arquivo).is_file():
                        try:
                            baixado.unlink()
                            print("    O arquivo repetido foi removido da pasta.")
                        except OSError as exc:
                            print(f"    Nao consegui remover o repetido: {exc}")
                    estado_local.registrar(
                        acao="copia_repetida_no_texto",
                        tribunal=identidade.tribunal, sistema=identidade.sistema,
                        numero=numero.formatado, documento=str(baixado),
                        resultado=gemeo.faixa(),
                    )
                elif veredicto == REPETIDA_SUSPEITA:
                    print(f"    ATENCAO: esta copia tem o mesmo numero de paginas de "
                          f"{_P(gemeo.arquivo).name} ({gemeo.faixa()}), mas o "
                          "conteudo difere.")
                    print("    Pode ser a MESMA copia com data de geracao diferente,")
                    print("    que o proprio portal escreve dentro do PDF. NAO indexei:")
                    print("    numerar folha errada e pior que nao numerar. O arquivo")
                    print(f"    esta em {baixado}. Confira e me diga o que fazer.")
                    estado_local.registrar(
                        acao="copia_suspeita_de_repeticao",
                        tribunal=identidade.tribunal, sistema=identidade.sistema,
                        numero=numero.formatado, documento=str(baixado),
                        resultado=gemeo.faixa(),
                    )
                else:
                    item = indice.acrescentar(baixado, "integra")
                    indice.gravar()
                    print(f"    COPIA INTEGRAL gravada: {baixado.name} "
                          f"({item.faixa()})")
                    estado_local.registrar(
                        acao="copia_integral", tribunal=identidade.tribunal,
                        sistema=identidade.sistema, numero=numero.formatado,
                        documento=resultado["arquivo"], resultado=item.faixa(),
                    )
            else:
                print(f"    COPIA NAO CONCLUIDA ({resultado['situacao']}): "
                      f"{resultado.get('detalhe', '')}")
                for pista in resultado.get("pistas") or []:
                    print(f"      {pista}")
                print("    Nada foi inventado: o download real sera escrito depois")
                print("    de conferido o que a pasta digital devolve.")
        except AcervoIndisponivel as exc:
            # A consulta ja terminou e ja foi gravada. Derrubar tudo por causa da
            # pasta de copias seria jogar fora o trabalho que deu certo por causa
            # do que deu errado depois.
            guarda.permitir_download = False
            print(f"\n  [ACERVO] {exc}")
            print("  A consulta acima vale e ja esta no arquivo indicado abaixo.")
            print("  Repita o comando mais tarde para a parte de copia, ou confira")
            print("  se o Google Drive esta sincronizando.")

    dados["arquivo"] = str(_gravar_consulta(dados, numero.apenas_digitos))
    # Alimenta a comparacao de novidades, igual ao eproc. Sem isto, Sao
    # Paulo ficaria fora do monitoramento: a consulta traria os dados e
    # o `verificar_novos_andamentos` nunca saberia que eles existiram.
    # A movimentacao do e-SAJ nao tem numero de evento, so data e
    # descricao, entao a data faz as vezes de codigo; comparar por
    # (data, descricao) e o que a pagina permite.
    estado_local.gravar_snapshot(
        numero.apenas_digitos,
        [{"data_hora": m["data"], "codigo": m["data"], "nome": m["descricao"]}
         for m in dados["movimentacoes"]],
    )
    print(f"\n  Conteudo completo em: {dados['arquivo']}")
    print("  O arquivo contem dado de cliente. Nao o cole em conversa nenhuma.")
    estado_local.registrar(
        acao="consulta_processo_autenticada", tribunal=identidade.tribunal,
        sistema=identidade.sistema, numero=numero.formatado,
        resultado=f"{dados['totais']['movimentacoes']} movimentacao(oes)",
    )
    return 0


def subir_a_escada(degraus, tentar, minutos_de) -> dict:
    """Corre os degraus em ordem ate um deles entregar. Devolve o relato.

    PEDIDO DO ADVOGADO EM 08/10/2026, REFEITO EM 04/11/2026: "a integra
    primeiro, e os lotes por conta propria quando ela nao vem".

    O pedido de outubro foi recusado por medicao: em 20/10 a integra e o lote
    de 300 nao entregaram nada em 900s cada, e o padrao passou a ir direto ao
    documento a documento. O que mudou agora e o ORCAMENTO DE TEMPO: com 5
    minutos na integra e 3 em cada lote, a escada inteira custa no maximo 11
    minutos antes de chegar ao caminho que entrega, contra meia hora de
    espera cega em outubro. E outra conta, e e ela que torna o pedido viavel.

    O QUE JA VEIO NAO SE PERDE AO DESCER, regra do operador. Os arquivos de
    todos os degraus sao somados, e nao substituidos: um lote que entregou
    oito de dez blocos mantem os oito, e o degrau seguinte so busca o que
    falta, porque `ja_baixado` pula o que esta em disco.

    O ORCAMENTO E O UNICO SINAL DE FALHA que existe nos dois primeiros
    degraus, e isso precisa ficar dito porque e desconfortavel: medido em
    20/10, o portal nao entrega a integra e TAMBEM NAO RECUSA; o indicador de
    geracao nunca chega a aparecer. Daqui, portal lento e portal quebrado sao
    a mesma coisa. Descer de degrau e decisao do relogio, nao do portal.

    Erro num degrau NAO derruba a escada: ele e anotado e o degrau seguinte
    corre. Parar na primeira queda deixaria de tentar justamente o caminho
    que funciona, que e sempre o ultimo.
    """
    arquivos: list = []
    relato: list = []
    for degrau in degraus:
        minutos = minutos_de(degrau)
        teto = f"{minutos} min" if minutos else "sem teto"
        print(f"\n  [DEGRAU] {degrau} ({teto}).")
        try:
            veio = list(tentar(degrau, minutos) or [])
        except Exception as exc:
            primeira = str(exc).strip().splitlines()[:1]
            detalhe = primeira[0][:160] if primeira else "sem mensagem"
            relato.append({"degrau": degrau, "arquivos": 0,
                           "erro": f"{type(exc).__name__}: {detalhe}"})
            print(f"  [DEGRAU FALHOU] {degrau}: {type(exc).__name__}: "
                  f"{detalhe}")
            continue
        arquivos.extend(veio)
        relato.append({"degrau": degrau, "arquivos": len(veio), "erro": None})
        if veio:
            print(f"  [DEGRAU ENTREGOU] {degrau}: {len(veio)} arquivo(s). "
                  "A escada para aqui.")
            return {"arquivos": arquivos, "relato": relato,
                    "degrau_que_entregou": degrau}
        print(f"  [DEGRAU VAZIO] {degrau} nao entregou nada dentro do "
              "orcamento. Descendo.")
    return {"arquivos": arquivos, "relato": relato,
            "degrau_que_entregou": None}


def _reabrir_a_entrada_do_portal(pagina, guarda, url: str, segundos: int):
    """Volta ao endereco de entrada, SEM digitar credencial nenhuma.

    A sessao do IdServerJus continua valendo; o que se perdeu foi a tela. Por
    isso aqui so se navega: autenticar custaria uma tentativa da conta
    compartilhada do escritorio, e nao ha nada a autenticar.
    """
    guarda.permissoes.append(permissao_de_origem(
        url, "voltar a entrada do Portal de Servicos, mesma sessao"))
    alvo = pagina_de(pagina)
    alvo.goto(url, wait_until="domcontentloaded",
              timeout=max(segundos, 15) * 1000)
    _assentar(alvo, segundos)
    return alvo


def entrar_com_segunda_chance(entrar, pagina, guarda, url: str, segundos: int):
    """Entra no Portal de Servicos, e tenta de novo UMA vez se a tela sumiu.

    SECAO 7.1 DA AUDITORIA DE 29/10 A 01/11/2026. Depois do primeiro processo
    de um lote, os seguintes falhavam em cerca de dois minutos cada, com "a
    tela de selecao de sistemas nao tem #sistema" e o endereco em
    `www.tjrj.jus.br`. Treze dos catorze processos de um lote morreram assim.

    A causa: quem corre o lote entrega sempre a aba de ORIGEM, que voltou para
    a pagina publica, e a aba do portal do processo anterior ja nao existe.
    `entrar_no_portal_de_servicos` sabe comecar da lista de sistemas ou de uma
    aba do portal viva, e nao havia nenhuma das duas.

    A saida NAO e autenticar de novo. A sessao continua valendo e o que falta e
    voltar ao endereco de entrada: reabrir custa uma navegacao, autenticar
    custaria uma tentativa da conta do escritorio inteiro.

    UMA VEZ SO. Se a sessao tiver caido de verdade, a tela de login aparece, a
    lista continua ausente e o processo para como antes. Insistir contra sessao
    morta gastaria minutos por processo, e o lote tem catorze.
    """
    from .dcp import ConsultaIndisponivel

    try:
        return entrar(pagina, guarda, segundos)
    except ConsultaIndisponivel:
        if not url:
            # Sem para onde voltar, reabrir seria navegar as cegas.
            raise
        print("  A tela de entrada do portal nao estava mais la. Voltando ao "
              "endereco de entrada, na MESMA sessao, sem novo login.")
        pagina = _reabrir_a_entrada_do_portal(pagina, guarda, url, segundos)
        return entrar(pagina, guarda, segundos)


def _consultar_dcp(pagina, guarda, estado_local, identidade, *, numero,
                   documentos, linha_do_resultado, motivo, paginas_a_pular,
                   perfil, segundos, segundos_download, sem_movimentacoes,
                   url) -> int:
    """O caminho do Portal de Servicos do Tribunal de Justica do Rio de Janeiro.

    Entrada pela tela de selecao, escolha do tipo de usuario e menu. Nao ha
    barra de busca rapida.
    """
    from .dcp import (MOTIVO_PADRAO, PAGINAS_POR_LOTE,
                      ConsultaIndisponivel, DownloadIndisponivel,
                      MotivoNaoInformado, PerfilNaoInformado,
                      abrir_visualizador, baixar_em_lotes,
                      baixar_integra, baixar_uma_peca,
                      entrar_no_portal_de_servicos, escolher_perfil,
                      espera_do_arquivo, na_tela_de_perfil,
                      reencontrar_o_portal)
    from .dcp import buscar as buscar_dcp
    from .dcp import resumo_seguro

    print("  DCP, pelo Portal de Servicos (telas lidas em 06/10/2026).")
    # A entrada pela tela de selecao NAO e etapa decorativa. Conferido
    # em campo em 06/10/2026: navegar direto para a consulta devolveu a
    # pagina publica do tribunal. A sessao do IdServerJus existe, e o
    # Portal de Servicos so e alcancado pela entrega que aquele
    # formulario faz.
    try:
        pagina = entrar_com_segunda_chance(
            entrar_no_portal_de_servicos, pagina, guarda, url, segundos)
    except ConsultaIndisponivel as exc:
        print(f"  [PAROU] {exc}")
        _relatar_tela(pagina, "TELA DE SELECAO DE SISTEMAS")
        return 1
    print(f"  Portal de Servicos aberto: {endereco_sem_dado(pagina.url, 80)}")
    _assentar(pagina, segundos)
    # A aba que o programa segura pode ter ido embora enquanto a tela
    # montava. Em 06/10/2026 foi isso: a janela aceita como portal
    # virou `www.tjrj.jus.br`, e o comando a levou ate o fim.
    pagina = reencontrar_o_portal(pagina, min(segundos, 15))
    print(f"  Tela do portal: {endereco_sem_dado(pagina.url, 80)}")

    # O portal pergunta o TIPO DE USUARIO antes de deixar entrar, e o
    # perfil decide o que a sessao enxerga, como a inscricao no eproc.
    if na_tela_de_perfil(pagina):
        try:
            escolher_perfil(pagina, guarda, perfil, segundos)
        except PerfilNaoInformado as exc:
            print(f"  [PAROU] {exc}")
            _relatar_tela(pagina, "TELA DO TIPO DE USUARIO")
            return 1
        except NavegacaoBloqueada as exc:
            # A trava barrando o proprio programa e defeito DESTE lado,
            # nao do portal, e nao pode chegar ao operador como
            # traceback: ele nao tem o que fazer com um, e o traceback
            # parece defeito grave do navegador.
            print(f"  [PAROU] A trava barrou uma acao do proprio comando: {exc}")
            print("  Isto e defeito deste programa, nao do portal. Nada")
            print("  foi feito na tela, e a sessao continua aberta.")
            _relatar_tela(pagina, "TELA DO TIPO DE USUARIO")
            return 1
        print(f"  Tipo de usuario: {perfil}.")
        _assentar(pagina, segundos)
        pagina = reencontrar_o_portal(pagina, min(segundos, 15))

    try:
        buscar_dcp(pagina, guarda, numero, url, segundos,
                   linha_do_resultado)
    except ConsultaIndisponivel as exc:
        # O PERFIL PODE SER PEDIDO DEPOIS, e ate 04/11/2026 isso derrubava a
        # consulta com a autenticacao ja paga.
        #
        # Visto em campo nesta data, no acervo do operador: a tela do portal
        # estava em `#/dashboard` quando o programa perguntou "e a tela de
        # perfil?". Nao era. Ele seguiu para a busca e, nesse meio-tempo, o
        # portal navegou para `#/usuarios/alterar-perfil`. A verificacao do
        # perfil era feita UMA VEZ, e foi feita cedo demais.
        #
        # O proprio programa descreveu o defeito e parou: a recusa de
        # `abrir_consulta_pelo_menu` ja diz "se o endereco ainda for
        # /usuarios/alterar-perfil, a escolha do perfil e que nao chegou ao
        # fim". Sabia e nao agia.
        #
        # Escolher o perfil agora NAO custa credencial: a sessao continua
        # aberta, e o perfil vem do .env quando nao foi dado no comando (ver
        # `args.perfil = config.perfil`). UMA vez so: se a segunda tambem
        # falhar, a tela e outra e insistir nao a muda.
        if not na_tela_de_perfil(pagina):
            print(f"  [PAROU] {exc}")
            _relatar_tela(pagina, "TELA ONDE PAROU")
            return 1
        print("  O portal pediu o TIPO DE USUARIO DEPOIS de abrir o painel.")
        print("  Escolhendo o perfil agora, na MESMA sessao, e repetindo a "
              "busca. Sem novo login.")
        try:
            escolher_perfil(pagina, guarda, perfil, segundos)
            print(f"  Tipo de usuario: {perfil}.")
            _assentar(pagina, segundos)
            pagina = reencontrar_o_portal(pagina, min(segundos, 15))
            buscar_dcp(pagina, guarda, numero, url, segundos,
                       linha_do_resultado)
        except (ConsultaIndisponivel, PerfilNaoInformado,
                NavegacaoBloqueada) as depois_do_perfil:
            print(f"  [PAROU] {depois_do_perfil}")
            # A PRIMEIRA RECUSA SOBREVIVE: e ela que descreve a tela onde a
            # consulta realmente travou.
            print(f"  O QUE A TELA DIZIA ANTES DE O PERFIL SER ESCOLHIDO, que "
                  f"e o diagnostico que vale: {exc}")
            _relatar_tela(pagina, "TELA ONDE PAROU")
            return 1
    except NavegacaoBloqueada as exc:
        # Mesma razao da escolha do perfil, logo acima, e o caso
        # aconteceu em 16/10/2026: a trava barrou o clique na linha do
        # resultado porque o pedido vinha com o endereco do QUADRO e a
        # permissao estava escrita com o da PAGINA. Defeito deste lado,
        # e chegou ao advogado como vinte linhas de traceback.
        print(f"  [PAROU] A trava barrou uma acao do proprio comando: {exc}")
        print("  Isto e defeito deste programa, nao do portal. Nada")
        print("  foi feito na tela, e a sessao continua aberta.")
        _relatar_tela(pagina, "TELA ONDE PAROU")
        return 1
    print(f"  Endereco: {endereco_sem_dado(pagina.url)}")
    for recado in _mensagens_de_erro(pagina):
        print(f"    O portal disse: {recado}")
    estado_local.registrar(
        acao="consulta_processo_autenticada", tribunal=identidade.tribunal,
        sistema=identidade.sistema, numero=numero.formatado,
        resultado="busca enviada",
    )

    # LER a tela do processo, e nao so chegar a ela. Ate 13/10/2026 o
    # caminho do DCP passava direto daqui para os documentos: a
    # consulta nao devolvia capa nem movimentacao, nao gravava arquivo
    # e nao alimentava a comparacao de novidades, entao processo do Rio
    # de Janeiro ficava fora do monitoramento. A leitura e generica e
    # vem marcada como tal dentro do proprio arquivo.
    dados = _ler_a_tela_do_dcp(
        pagina, guarda, numero, identidade, estado_local, segundos,
        com_movimentacoes=not sem_movimentacoes)
    print("\n  LIDO DA TELA DO PROCESSO:")
    for linha in resumo_seguro(dados):
        print(f"    {linha}")
    print(f"  Conteudo completo em: {dados['arquivo']}")
    print("  O arquivo contem dado de cliente. Nao o cole em conversa "
          "nenhuma.")

    # Abrir os autos e um SEGUNDO passo, e so acontece quando o
    # operador pede documentos. Consultar e ler a capa; abrir o
    # visualizador e entrar nos autos, e as duas coisas nao se
    # confundem so porque ficam na mesma tela.
    if not pediu_documentos(documentos):
        print("  Documentos nao pedidos: o visualizador NAO foi aberto.")
        return 0

    try:
        janela = abrir_visualizador(
            pagina, guarda, segundos,
            motivo=(motivo or "").strip() or MOTIVO_PADRAO)
    except (ConsultaIndisponivel, MotivoNaoInformado) as exc:
        print(f"  [PAROU] {exc}")
        _relatar_tela(pagina, "TELA DO PROCESSO")
        return 1
    print(f"  Visualizador aberto: {endereco_sem_dado(janela.url, 80)}")
    _assentar(janela, segundos)

    # As tres formas de baixar, pedidas pelo advogado em 08/10/2026
    # depois de a integra nao vir de uma vez: tudo num arquivo so,
    # UMA peca pela pagina em que ela comeca, ou o processo inteiro
    # em lotes de N paginas.
    escolha = (documentos or "").strip().lower()
    arquivos = []
    # Prazo de ARQUIVO, que nunca e o de tela: o portal gera o PDF
    # quando se pede, e um lote de 300 paginas leva o tempo que leva.
    prazo_do_arquivo = espera_do_arquivo(
        segundos_download if segundos_download else segundos)
    try:
        from .core.acervo import garantir_pasta

        # A pasta de descargas do navegador cresce para sempre, e nada
        # nunca a limpou. Ver o bloco em `limpar_descargas`: ela entrou
        # na lista de suspeitos da queda do navegador de 21/10/2026,
        # junto das falhas de gravacao com OSError. O que e anterior a
        # esta corrida ja foi resgatado ou ja se perdeu.
        import time as _tempo

        _inicio_da_corrida = _tempo.time()
        _quantos, _bytes = limpar_descargas(_inicio_da_corrida)
        _restam, _ocupado = medida_das_descargas()
        if _quantos:
            print(f"  Cache do navegador: {_quantos} arquivo(s) "
                  f"anteriores apagados, {_bytes // (1024 * 1024)} MB "
                  "liberados.")
        print(f"  Cache do navegador em {pasta_de_descargas()}: "
              f"{_restam} arquivo(s), {_ocupado // (1024 * 1024)} MB.")

        pasta = garantir_pasta(numero.apenas_digitos)
        if escolha.startswith("peca:"):
            alvo = escolha.split(":", 1)[1].strip()
            if not alvo.isdigit():
                print(f"  [PAROU] --documentos peca:{alvo!r} nao e uma "
                      "pagina. Use o numero que aparece ao lado do nome "
                      "do documento no indice, por exemplo peca:92.")
                return 1
            arquivos = [baixar_uma_peca(
                janela, guarda, pasta, numero.apenas_digitos,
                int(alvo), prazo_do_arquivo)]
        elif (escolha in ("um-a-um", "um a um", "umaum", "cada",
                          "um-a-um-sem-contidos")
              or escolha.startswith("um-a-um:")
              or escolha.startswith("um-a-um-sem-contidos:")):
            # O unico tamanho que este portal entrega. Ver o bloco em
            # `baixar_um_a_um`: integra e lote de 25 documentos nao
            # vieram em 900s; um documento de 131 paginas veio, e em
            # 20/10/2026 os 35 documentos do processo vieram assim.
            from .dcp import (TETO_DE_DOCUMENTOS_UM_A_UM,
                              baixar_um_a_um)

            def reabrir_o_visualizador():
                # A aba do portal AGORA, e nao a que foi capturada no
                # comeco da consulta. Em 20/10/2026 o reabrir morreu
                # com TargetClosedError na terceira peca: a aba
                # capturada tambem ja nao respondia. Ver
                # `aba_do_portal_viva`.
                from .dcp import aba_do_portal_viva

                return abrir_visualizador(aba_do_portal_viva(pagina),
                                          guarda, segundos, motivo)

            teto_do_percurso = TETO_DE_DOCUMENTOS_UM_A_UM
            if ":" in escolha:
                pedido = escolha.split(":", 1)[1].strip()
                if not pedido.isdigit() or int(pedido) < 1:
                    print(f"  [PAROU] {pedido!r} nao e um numero de "
                          "documentos. Use 'um-a-um:400'.")
                    return 1
                teto_do_percurso = int(pedido)
            # OPCAO DO ADVOGADO, NUNCA O PADRAO. Sem ela, peca contida e
            # baixada assim mesmo, porque a conteneza e inferida da faixa e
            # falta invisivel na pasta e o pior resultado deste programa.
            sem_contidos = escolha.startswith("um-a-um-sem-contidos")
            if sem_contidos:
                print("  Pecas contidas serao PULADAS, e so quando a faixa "
                      "inteira estimada ja estiver em disco.")
                print("  A conteneza e inferida da faixa, nao do conteudo: "
                      "cada pulo sai nomeado para conferencia na leitura.")
            resposta = baixar_um_a_um(
                janela, guarda, pasta, numero.apenas_digitos,
                reabrir_o_visualizador, prazo_do_arquivo,
                teto=teto_do_percurso, pular=paginas_a_pular,
                pular_contidos=sem_contidos)
            janela = resposta["janela"]
            arquivos = resposta["arquivos"]
            if resposta["pulados"]:
                print(f"  {len(resposta['pulados'])} documento(s) ja "
                      "estavam em disco e foram pulados.")
            if resposta["falhas"]:
                print(f"  [INCOMPLETO] {len(resposta['falhas'])} "
                      "documento(s) nao vieram:")
                for falha in resposta["falhas"][:10]:
                    print(f"    {falha}")
                if len(resposta["falhas"]) > 10:
                    print(f"    e mais {len(resposta['falhas']) - 10}.")
                print("  Os que deram certo estao em disco e valem. "
                      "Repita o comando: o que ja esta gravado e "
                      "pulado.")
            if not arquivos and not resposta["pulados"]:
                raise DownloadIndisponivel(
                    "Nenhum documento foi gravado. "
                    + "; ".join(resposta["falhas"][:3]))
        elif escolha.startswith("lote:"):
            # UM lote so, contado a partir de 1. A divisao nao muda: o
            # lote 2 de quatro tem as mesmas paginas, sozinho ou no
            # meio dos outros.
            alvo = escolha.split(":", 1)[1].strip()
            if not alvo.isdigit() or int(alvo) < 1:
                print(f"  [PAROU] --documentos lote:{alvo!r} nao e um "
                      "numero de lote. Use lote:1, lote:2 e assim por "
                      "diante, ou 'lotes' para todos.")
                return 1
            arquivos = baixar_em_lotes(
                janela, guarda, pasta, numero.apenas_digitos,
                PAGINAS_POR_LOTE, prazo_do_arquivo, apenas=int(alvo))
        elif (escolha in ("cascata", "escada")
              or escolha.startswith("cascata:")
              or escolha.startswith("escada:")):
            # A ESCADA QUE O ADVOGADO PEDIU EM 08/10/2026 E DE NOVO EM
            # 04/11/2026, agora com orcamento de tempo. Ver `subir_a_escada`.
            #
            # OPCAO, NUNCA O PADRAO. O padrao vai direto ao documento a
            # documento desde 20/10/2026, por medicao, e nao foi tocado: num
            # processo pequeno a escada gasta ate 11 minutos antes de chegar
            # onde se sabe que entrega, e num lote de catorze isso e mais de
            # duas horas que hoje ninguem paga.
            from .dcp import (DEGRAU_INTEGRA, DEGRAU_UM_A_UM,
                              PAGINAS_DO_DEGRAU,
                              TETO_DE_DOCUMENTOS_UM_A_UM, _paginas_do_indice,
                              baixar_em_lotes, baixar_integra,
                              baixar_um_a_um, degraus_da_cascata,
                              minutos_do_degrau, porte_do_processo,
                              recado_do_porte)

            # O TETO DO ULTIMO DEGRAU PRECISA CABER NO PROCESSO.
            #
            # Defeito achado em 04/11/2026, antes de chegar ao operador: num
            # processo grande a escada manda para o documento a documento, e
            # ela chamava com o teto padrao de 200. O acervo dele tem 338
            # documentos, entao o degrau recusaria por TETO, a escada contaria
            # como degrau falhado e, nao havendo degrau seguinte, diria
            # "nenhum degrau entregou". A recusa seria NOSSA e pareceria do
            # portal, que e a pior forma de errar: manda procurar defeito onde
            # nao ha.
            teto_da_escada = TETO_DE_DOCUMENTOS_UM_A_UM
            if ":" in escolha:
                pedido = escolha.split(":", 1)[1].strip()
                if not pedido.isdigit() or int(pedido) < 1:
                    print(f"  [PAROU] {pedido!r} nao e um numero de "
                          "documentos. Use 'cascata:400'.")
                    return 1
                teto_da_escada = int(pedido)

            paginas_do_indice = _paginas_do_indice(janela, segundos)
            for linha in recado_do_porte(paginas_do_indice):
                print(f"  {linha}")
            porte = porte_do_processo(paginas_do_indice)
            degraus = degraus_da_cascata(porte)
            print(f"  Escada para processo {porte}: "
                  + " -> ".join(degraus) + ".")
            # DITO ANTES DE COMECAR, e nao depois de gastar os degraus: saber
            # no fim que o ultimo degrau nunca teve como rodar seria descobrir
            # tarde o que ja se sabia no inicio.
            if (DEGRAU_UM_A_UM in degraus
                    and len(paginas_do_indice) > teto_da_escada):
                print(f"  [PAROU] O indice tem {len(paginas_do_indice)} "
                      f"documento(s), acima do teto de {teto_da_escada} do "
                      "ultimo degrau da escada.")
                print("  Sem o ultimo degrau a escada nao tem como terminar, "
                      "e ele e o unico caminho")
                print("  visto entregar neste portal. Repita com "
                      f"--documentos cascata:{len(paginas_do_indice)}.")
                print("  Nada foi baixado, e a sessao continua aberta: "
                      "repetir nao gasta autenticacao nova.")
                return 1

            def _reabrir_na_escada():
                from .dcp import aba_do_portal_viva

                return abrir_visualizador(aba_do_portal_viva(pagina),
                                          guarda, segundos, motivo)

            def _tentar(degrau, minutos):
                prazo = minutos * 60 if minutos else prazo_do_arquivo
                if degrau == DEGRAU_INTEGRA:
                    return [baixar_integra(janela, guarda, pasta,
                                           numero.apenas_digitos, prazo)]
                if degrau in PAGINAS_DO_DEGRAU:
                    return baixar_em_lotes(
                        janela, guarda, pasta, numero.apenas_digitos,
                        PAGINAS_DO_DEGRAU[degrau], prazo)
                resposta = baixar_um_a_um(
                    janela, guarda, pasta, numero.apenas_digitos,
                    _reabrir_na_escada, prazo_do_arquivo,
                    teto=teto_da_escada, pular=paginas_a_pular)
                return resposta["arquivos"]

            fim = subir_a_escada(degraus, _tentar, minutos_do_degrau)
            arquivos = fim["arquivos"]
            if fim["degrau_que_entregou"] is None:
                print("  [NENHUM DEGRAU ENTREGOU] A escada foi ate o fim e "
                      "nada veio. O que ja estava em disco continua la.")
            elif fim["degrau_que_entregou"] != DEGRAU_UM_A_UM:
                print(f"  [ANOTE] O degrau '{fim['degrau_que_entregou']}' "
                      "entregou. Em 20/10/2026 ele nao entregava: se isto se "
                      "repetir, o portal mudou e o padrao merece ser revisto.")

        elif escolha.startswith("lotes"):
            _, _, quanto = escolha.partition(":")
            tamanho_do_lote = (int(quanto) if quanto.strip().isdigit()
                               else PAGINAS_POR_LOTE)
            arquivos = baixar_em_lotes(
                janela, guarda, pasta, numero.apenas_digitos,
                tamanho_do_lote, prazo_do_arquivo)
        else:
            # O PADRAO vai para `um-a-um`, que e o unico tamanho de
            # selecao que este portal foi visto entregar.
            #
            # Isto contraria uma instrucao do advogado, e por isso fica
            # escrito. Em 08/10/2026 ele pediu "a integra primeiro, e os
            # lotes por conta propria quando ela nao vem: eu queria isso
            # como padrao para problemas como esse". A instrucao foi
            # dada quando ninguem sabia que NENHUM dos dois vem. O que
            # se mediu em campo em 20/10/2026, no mesmo processo e na
            # mesma corrida:
            #
            #   integra (35 documentos)          nada em 900s
            #   lote de 25 documentos, 300 pag.  nada em 900s
            #   1 documento de 131 paginas       gravado
            #
            # A integra continua inteira, para quem a pedir de proposito
            # com `--documentos integra`: nada foi tirado. O que mudou e
            # a aposta do PADRAO, porque gastar 900s num caminho que
            # nunca foi visto entregar, e depois mais 900s noutro
            # igual, e meia hora da vida de quem roda o comando.
            #
            # A desistencia do portal, que existe desde 20/10/2026, nao
            # salva aqui: ela so dispara quando o indicador de geracao
            # CHEGA A APARECER, e na integra ele nunca apareceu.
            #
            # O teto de documentos continua valendo: `um-a-um` com teto
            # padrao recusa indice grande e diz como subi-lo. O padrao
            # nao comeca horas de download sozinho.
            from .dcp import baixar_um_a_um as _um_a_um

            print("  Padrao: um download por documento. A integra e o "
                  "lote de 300 paginas nao foram vistos entregar neste "
                  "portal (medido em 20/10/2026); para tenta-los assim "
                  "mesmo, use --documentos integra ou --documentos "
                  "lotes.")

            def _reabrir_padrao():
                from .dcp import aba_do_portal_viva

                return abrir_visualizador(aba_do_portal_viva(pagina),
                                          guarda, segundos, motivo)

            resposta = _um_a_um(
                janela, guarda, pasta, numero.apenas_digitos,
                _reabrir_padrao, prazo_do_arquivo,
                pular=paginas_a_pular)
            janela = resposta["janela"]
            arquivos = resposta["arquivos"]
            if resposta["pulados"]:
                print(f"  {len(resposta['pulados'])} documento(s) ja "
                      "estavam em disco e foram pulados.")
            if resposta["falhas"]:
                print(f"  [INCOMPLETO] {len(resposta['falhas'])} "
                      "documento(s) nao vieram:")
                for falha in resposta["falhas"][:10]:
                    print(f"    {falha}")
                if len(resposta["falhas"]) > 10:
                    print(f"    e mais {len(resposta['falhas']) - 10}.")
                print("  Os que deram certo estao em disco e valem. "
                      "Repita o comando: o que ja esta gravado e "
                      "pulado.")
    except DownloadIndisponivel as exc:
        print(f"  [PAROU] {exc}")
        _relatar_tela(janela, "TELA DO VISUALIZADOR")
        return 1
    finally:
        _fechar(janela)

    total = 0
    for arquivo in arquivos:
        tamanho = 0
        try:
            import os as _os

            tamanho = _os.path.getsize(arquivo)
        except OSError:
            pass
        total += tamanho
        print(f"\n  Gravado em {arquivo}")
        print(f"  Tamanho: {tamanho} byte(s).")
    # Dito sempre, e nao so quando algo parece errado: o advogado
    # informou que processo grande as vezes nao baixa de uma vez, e um
    # PDF parcial guardado como integra nao se denuncia sozinho.
    if len(arquivos) == 1 and not escolha.startswith("peca:"):
        print("  CONFIRA se o arquivo tem o processo inteiro. Processo "
              "grande as vezes nao baixa de uma vez, e daqui nao da "
              "para saber.")
    estado_local.registrar(
        acao="copia_integral", tribunal=identidade.tribunal,
        sistema=identidade.sistema, numero=numero.formatado,
        resultado=f"{len(arquivos)} arquivo(s) gravado(s)",
        detalhe=str(total),
    )
    return 0


def _consultar_pje(pagina, guarda, estado_local, identidade, *, numero,
                   aceitar_termo, documentos, segundos, segundos_download,
                   url) -> int:
    """O caminho do PJe, com o numero partido em seis campos e os autos em aba
    nova, depois do aviso de responsabilidade."""
    from .pje import (ConsultaPJeIndisponivel, abrir_processo,
                      buscar_autenticado, parece_aviso_de_responsabilidade)

    print("  PJe, consulta autenticada (caminho fotografado em 30/09/2026).")
    try:
        final = buscar_autenticado(pagina, guarda, numero, url, segundos)
    except ConsultaPJeIndisponivel as exc:
        print(f"  [PAROU] {exc}")
        _relatar_tela(pagina, "TELA ONDE PAROU")
        _relatar_estrutura_de_dados(pagina)
        return 1
    print(f"  Endereco: {final}")

    recados = _mensagens_de_erro(pagina)
    for recado in recados:
        print(f"    O portal disse: {recado}")

    estado_local.registrar(
        acao="consulta_processo_autenticada", tribunal=identidade.tribunal,
        sistema=identidade.sistema, numero=numero.formatado,
        resultado="busca enviada",
    )

    # Abrir os autos e um SEGUNDO passo, separado de proposito: o clique
    # no numero levanta o aviso de responsabilidade da resolucao nº. 121
    # do Conselho Nacional de Justica, e aceita-lo e ato do advogado, nao
    # do programa. Sem o aceite explicito o comando mostra o texto do
    # aviso e para.
    try:
        aba, avisos = abrir_processo(
            pagina, guarda, numero, aceitar_termo=aceitar_termo,
            segundos=segundos)
    except ConsultaPJeIndisponivel as exc:
        print(f"  [PAROU] {exc}")
        _relatar_tela(pagina, "TELA DO RESULTADO")
        return 1

    for aviso in avisos:
        print("\n  O PORTAL PEDIU UM ACEITE, E ELE NAO FOI DADO:")
        for pedaco in aviso.splitlines():
            if pedaco.strip():
                print(f"    {pedaco.strip()}")
        if parece_aviso_de_responsabilidade(aviso):
            print("    Este e o aviso de responsabilizacao civil, "
                  "administrativa e criminal.")

    if aba is None:
        if avisos:
            print("\n  Nada foi aberto. Leia o aviso acima; se for o caso de")
            print("  aceita-lo, repita o comando com --aceito-o-termo.")
        else:
            print("\n  O clique no numero nao abriu aba nova nem mostrou aviso.")
            print("  Nada foi aberto.")
        _relatar_tela(pagina, "TELA DO RESULTADO")
        return 1

    print("\n  O aceite foi dado pelo operador e os autos abriram em aba nova.")
    estado_local.registrar(
        acao="aceite_do_termo_de_responsabilidade",
        tribunal=identidade.tribunal, sistema=identidade.sistema,
        numero=numero.formatado, resultado="autos abertos",
    )
    # A tela e SEMPRE gravada aqui, mesmo quando a leitura abaixo
    # acerta: a linha do tempo foi escrita contra o que a tela de
    # 23/10/2026 declarou, e nao contra a arvore de nos dela, que nao
    # existia no disco porque `--gravar-telas` nao gravava fora do
    # Portal de Servicos. Enquanto a leitura nao for conferida em mais
    # de um processo, a tela gravada e o que permite consertar sem
    # gastar outra autenticacao do advogado.
    _relatar_tela(aba, "AUTOS DO PROCESSO (ABA NOVA)")

    from .pje import (faixa_de_identificadores, ler_a_linha_do_tempo,
                      percorrer_a_linha_do_tempo)

    # ROLAR ANTES DE LER. A linha do tempo carrega por rolagem, e ler
    # sem rolar devolve so a primeira leva. Em 23/10/2026 a primeira
    # trazia 24 documentos, de 211055786 a 301359755, e a peticao
    # inicial, de identificador 128507266, estava mais abaixo: pedir o
    # download com aquela faixa traria os autos pela metade.
    percurso = percorrer_a_linha_do_tempo(aba)
    if percurso["rolagens"]:
        print(f"\n  Linha do tempo percorrida: {percurso['rolagens']} "
              f"rolagem(ns).")
    if percurso["aviso"]:
        print(f"  ATENCAO: {percurso['aviso']}")

    linha = ler_a_linha_do_tempo(aba)
    if linha["aviso"]:
        print(f"\n  LINHA DO TEMPO: {linha['aviso']}")
        _relatar_estrutura_de_dados(aba)
    else:
        eventos = linha["eventos"]
        # `pecas_da_linha`, e NAO `documentos`: `documentos` e
        # parametro de `consultar_processo`, o da opcao do mesmo nome.
        # Usa-lo aqui o tornaria local de `depois` na funcao inteira, e
        # a leitura dele no ramo do Portal de Servicos viraria
        # UnboundLocalError em tempo de execucao. Uma guarda pegou.
        pecas_da_linha = [e for e in eventos if e["e_documento"]]
        print(f"\n  LINHA DO TEMPO: {len(eventos)} evento(s), "
              f"{len(pecas_da_linha)} documento(s).")
        # Dito alto quando NAO se chegou ao fim: a diferenca entre
        # "o processo tem isto" e "esta parte tem isto". O percurso
        # acima ja tentou rolar ate a ultima pagina; se nao chegou, o
        # aviso dele ja saiu, e aqui fica a contagem.
        if linha["paginas"]:
            print(f"  Pagina {linha['pagina']} de {linha['paginas']}"
                  + ("." if percurso["completa"]
                     else ", e o percurso NAO chegou ao fim."))
        primeiro, ultimo = faixa_de_identificadores(eventos)
        if primeiro is not None:
            print(f"  Identificadores de {primeiro} a {ultimo}.")
        dados_da_linha = {
            "numero": numero.formatado,
            "sistema": "pje",
            "pagina": linha["pagina"],
            "paginas": linha["paginas"],
            "eventos": eventos,
            "faixa_de_identificadores": [primeiro, ultimo],
            # Gravado junto, e nao so impresso: quem ler este arquivo
            # depois precisa saber se ele cobre o processo ou um
            # pedaco dele. Faixa sem essa marca e armadilha.
            "linha_do_tempo_completa": percurso["completa"],
        }
        arquivo = _gravar_consulta(dados_da_linha, numero.apenas_digitos)
        print(f"\n  Conteudo completo em: {arquivo}")
        print("  O arquivo contem dado de cliente. Nao o cole em "
              "conversa nenhuma.")
        estado_local.registrar(
            acao="linha_do_tempo_do_pje", tribunal=identidade.tribunal,
            sistema=identidade.sistema, numero=numero.formatado,
            resultado=f"{len(eventos)} evento(s)",
        )
    if not pediu_documentos(documentos):
        print("\n  O download dos autos NAO foi pedido. Para pedi-lo, "
              "repita com --documentos integra.")
    elif not percurso["completa"]:
        # RECUSA DELIBERADA. A faixa sai da linha do tempo, e linha do
        # tempo incompleta da faixa incompleta: o arquivo viria com um
        # pedaco do processo e nada no PDF diria isso. Melhor nao
        # baixar do que baixar meio processo achando que e inteiro.
        print("\n  O download NAO foi pedido: a linha do tempo nao foi "
              "percorrida ate o fim,")
        print("  entao a faixa de identificadores cobre so parte do "
              "processo. Baixar assim")
        print("  traria os autos pela metade, e o arquivo nao diria "
              "isso em lugar nenhum.")
    elif primeiro is None:
        print("\n  O download NAO foi pedido: a linha do tempo nao "
              "trouxe documento nenhum.")
    else:
        _baixar_autos_do_pje(
            aba, guarda, numero, primeiro, ultimo,
            estado_local, identidade, segundos,
            prazo_do_arquivo=segundos_download)
    try:
        aba.close()
    except Exception:
        pass
    return 0


def buscar_no_eproc(pagina, guarda, numero, segundos) -> tuple:
    """Digita o numero na busca rapida do eproc e envia. So isso.

    Extraida de `_consultar_eproc` em 25/10/2026 para a sonda de sistema
    poder reusa-la: a busca e identica, o que muda e o que se faz com a tela
    depois. Devolve (enviada, porque), e nao imprime nem decide nada, porque
    quem sonda relata diferente de quem consulta.
    """
    atual = pagina.url
    campo = elemento_visivel(pagina, BUSCA_RAPIDA)
    if campo is None:
        return False, "Campo de busca rapida nao encontrado na tela."
    botao = elemento_visivel(pagina, BOTAO_BUSCA)
    if botao is None:
        return False, "Botao de busca nao encontrado na tela."

    # Autorizacao estreita: so a busca, so nesta tela. O formulario de
    # cadastro que divide a pagina continua inteiramente barrado.
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(atual).padrao_url,
        descricao="busca rapida de processo, somente leitura",
        conferido_em="execucao atual",
        seletores_clicaveis=(BOTAO_BUSCA,),
        seletores_preenchiveis=(BUSCA_RAPIDA,),
    ))

    guarda.pode_executar(Acao.PREENCHER, BUSCA_RAPIDA, url=atual)
    campo.click()
    campo.fill(numero.formatado)
    conferido = campo.evaluate("e => (e.value || '').length")
    if not conferido:
        return False, "O numero nao entrou no campo. Nada foi enviado."

    guarda.pode_executar(Acao.CLICAR, BOTAO_BUSCA, url=atual)
    botao.click()
    try:
        pagina.wait_for_load_state("networkidle", timeout=segundos * 1000)
    except Exception:
        pass
    return True, "busca enviada"


def _consultar_eproc(pagina, guarda, estado_local, identidade, *, numero,
                     documentos, segundos, minutos_de_espera: int = 0) -> int:
    """O caminho do eproc, pela barra de busca rapida, que existe em toda tela.

    E tambem o caminho padrao: portal novo que tenha busca rapida cai aqui.
    """
    estado_local.registrar(
        acao="consulta_processo_autenticada", tribunal=identidade.tribunal,
        sistema=identidade.sistema, numero=numero.formatado, resultado="enviada",
    )
    enviada, porque = buscar_no_eproc(pagina, guarda, numero, segundos)
    if not enviada:
        print(f"  [FALHA] {porque}")
        return 1

    final = pagina.url
    print(f"  Endereco: {final}")
    print(f"  Titulo: {pagina.title()!r}")

    termo = guarda._termo_de_risco(final)
    if termo is not None:
        print(f"\n  TRAVA: o destino contem o termo de risco {termo!r}.")
        print("  A leitura foi interrompida. Informe este endereco.")
        return 1

    erros = _mensagens_de_erro(pagina)
    if erros:
        print("\n  MENSAGENS NA TELA:")
        for e in erros:
            print(f"    {e}")

    from .extracao import esperar_tela_do_processo, extrair_processo, resumo

    # Esperar o CONTEUDO, e nao so a rede. O eproc chega nesta tela com
    # `autocarregar=true`, navega no meio do caminho e traz os eventos
    # depois do desenho: ler naquele instante devolve zero tabela, que e
    # indistinguivel de processo inexistente.
    _assentar(pagina, segundos)
    chegou = esperar_tela_do_processo(pagina, segundos)
    if chegou == "nada":
        print("  A tela do processo nao apareceu no tempo dado.")
    elif chegou == "capa":
        print("  A capa do processo apareceu, mas nenhuma linha de evento.")
    dados = extrair_processo(pagina, numero.formatado)
    if not dados["eventos"]:
        print("\n  [ATENCAO] Nenhum evento extraido. A tela pode ter outra")
        print("  estrutura, ou o processo pode estar em segredo de justica.")
        print(f"  Tabelas na pagina: "
              f"{[t.get_attribute('id') or '-' for t in pagina.query_selector_all('table')]}")
        # Conteudo dentro de quadro embutido e a explicacao mais comum para
        # "zero tabelas" numa tela que visivelmente tem tabelas: a leitura
        # de cima nao atravessa o quadro. Contar por quadro separa isso de
        # processo que realmente nao existe ali.
        try:
            for quadro in pagina.frames[1:]:
                quantas = len(quadro.query_selector_all("table"))
                print(f"    quadro embutido {quadro.name or '(sem nome)'}: "
                      f"{quantas} tabela(s)")
        except Exception as exc:
            print(f"    Quadros embutidos ilegiveis: {type(exc).__name__}")
        # O relato inteiro, e nao so a contagem. Sem ele este ponto vira um
        # beco: o comando diz que nao achou e nao entrega nada com que
        # escrever a leitura certa. E o mesmo que o e-SAJ e o PJe ja fazem
        # quando param no meio.
        _relatar_tela(pagina, "TELA DA CONSULTA")
        _relatar_estrutura_de_dados(pagina)
        print("\n  RELATO DA TRAVA:")
        for linha in guarda.relato():
            print(f"    {linha}")
        return 1

    # O conteudo vai para arquivo; o terminal recebe so o resumo. Despejar
    # dezenas de eventos na tela convida a colar dado de cliente onde nao
    # deve, e o arquivo e o que o restante do sistema vai consumir.
    destino = _gravar_consulta(dados, numero.apenas_digitos)
    print("\n  EXTRAIDO:")
    for linha in resumo(dados):
        print(f"    {linha}")

    # Alimenta o mesmo mecanismo de comparacao da Fase 1, de modo que
    # `verificar_novos_andamentos` passe a enxergar tambem o autenticado.
    registro = estado_local.gravar_snapshot(
        numero.apenas_digitos,
        [{"data_hora": e["data_hora"], "codigo": e["evento"], "nome": e["descricao"]}
         for e in dados["eventos"]],
    )
    if registro.get("primeiro"):
        print("\n    Referencia inicial gravada para comparacao futura.")
    elif registro["mudou"]:
        print(f"\n    Houve mudanca desde a consulta anterior "
              f"({registro['coletado_em']}).")
    else:
        print("\n    Sem mudanca desde a consulta anterior.")

    # ---------- copias dos documentos ----------
    if pediu_documentos(documentos):
        from .core.acervo import (
            AcervoIndisponivel, carregar_indice, decidir_estrategia,
            garantir_pasta, pdfs_fora_do_indice,
        )
        from .documentos import baixar_documentos_dos_eventos

        try:
            indice = carregar_indice(numero.apenas_digitos, numero.formatado)
            # A pasta nasce aqui, e nao no instante de gravar o primeiro
            # arquivo: ela e o endereco do processo no acervo, e precisa
            # existir mesmo que a consulta nao copie nada.
            pasta = garantir_pasta(numero.apenas_digitos)
            print(f"  Pasta do processo: {pasta}")
            avulsos = pdfs_fora_do_indice(indice)
            if avulsos:
                print(f"  ATENCAO: {len(avulsos)} arquivo(s) na pasta fora do indice, "
                      f"por exemplo {avulsos[0]}.")
                print("  Nao da para saber o que eles cobrem, entao nao contam como copia.")
            guarda.permissoes.insert(0, permissao_de_origem(
                pagina.url, "documentos do processo, mesma origem do portal"
            ))
            guarda.permitir_download = True
            print()

            if documentos == "auto":
                estrategia = decidir_estrategia(indice, dados["eventos"])
                print(f"  ACERVO: {estrategia['motivo']}")
            elif documentos == "integra":
                estrategia = {"acao": "integra", "motivo": "Integra pedida no comando."}
            else:
                quantos = 5
                if documentos.startswith("ultimos:"):
                    try:
                        quantos = max(int(documentos.split(":", 1)[1]), 1)
                    except ValueError:
                        quantos = 5
                estrategia = {"acao": "ultimos", "quantos": quantos}

            if estrategia["acao"] == "integra":
                print("  COPIA INTEGRAL (pelo botao do portal)...")
                falhou = False
                try:
                    # A copia do eproc vem PARTIDA: conferido em campo em
                    # 05/10/2026, com duas partes. O numero depende do
                    # processo, entao aqui se recebe uma lista.
                    arquivos = _baixar_integra(
                        pagina, guarda, pasta, numero.apenas_digitos,
                        identidade, segundos, minutos_de_espera
                    )
                except Exception as exc:
                    arquivos, falhou = [], True
                    # O nome da classe sozinho nao diz nada: o Playwright chama
                    # tudo de `Error`, e a execucao de 05/10/2026 terminou num
                    # "(Error)" seco que nao permitia decidir nada. A PRIMEIRA
                    # linha da mensagem diz o essencial; o resto e o despejo do
                    # log, que sepultava o relato da tela impresso acima.
                    primeira = str(exc).strip().splitlines()[:1]
                    detalhe = primeira[0][:160] if primeira else "sem mensagem"
                    print(f"    Copia integral nao concluida "
                          f"({type(exc).__name__}: {detalhe}).")
                if arquivos:
                    from pathlib import Path as _P

                    from .core.acervo import maior_evento

                    ate = maior_evento(dados["eventos"])
                    # Cada parte entra como um item, e a numeracao de folhas
                    # segue continua de uma para a outra. Juntar as partes num
                    # arquivo so seria mais bonito e exigiria supor o formato
                    # delas, que ainda nao foi visto.
                    for ordem, arquivo in enumerate(arquivos, 1):
                        item = indice.acrescentar(
                            _P(arquivo), "integra", evento_ate=ate,
                            rotulo=(f"parte {ordem} de {len(arquivos)}"
                                    if len(arquivos) > 1 else None),
                        )
                        print(f"    gravada: {_P(arquivo).name}  ({item.faixa()})")
                        estado_local.registrar(
                            acao="copia_integral", tribunal=identidade.tribunal,
                            sistema=identidade.sistema, numero=numero.formatado,
                            documento=arquivo, resultado=item.faixa(),
                        )
                    print(f"    cobrindo ate o evento {ate}")
                elif not falhou:
                    # Mensagem NEUTRA de proposito. Ela dizia "botao de copia
                    # integral nao encontrado nesta tela", o que passou a ser
                    # falso no dia em que o pedido de geracao passou a ser
                    # aceito: o botao foi encontrado, clicado, e o portal
                    # respondeu que esta montando o arquivo. Quem le so o fim
                    # da saida concluiria o contrario do que aconteceu. O
                    # motivo verdadeiro, qualquer que seja, ja foi impresso
                    # pelas funcoes acima, que sabem qual e.
                    print("    Nenhum arquivo gravado nesta execucao; o motivo "
                          "esta logo acima.")

            elif estrategia["acao"] == "complemento":
                faltantes = estrategia["faltantes"]
                if not faltantes:
                    print("    Nada a complementar.")
                else:
                    # Um evento sintetico por documento faltante preserva o
                    # vinculo com o evento de origem no nome do arquivo.
                    pendentes = [
                        {**f["evento"], "documentos": [f["documento"]]} for f in faltantes
                    ]
                    copia = baixar_documentos_dos_eventos(
                        pagina, guarda, pendentes, pasta, quantos_eventos=len(pendentes)
                    )
                    print(f"  COMPLEMENTO: {len(copia.gravadas)} documento(s)")
                    from pathlib import Path as _P

                    for c in copia.gravadas:
                        item = indice.acrescentar(
                            _P(c.arquivo), "documento", evento=c.evento, rotulo=c.rotulo
                        )
                        print(f"    ev{c.evento} {c.rotulo}  ->  {item.faixa()}")
                        estado_local.registrar(
                            acao="copia_documento", tribunal=identidade.tribunal,
                            sistema=identidade.sistema, numero=numero.formatado,
                            documento=c.arquivo, resultado=item.faixa(),
                        )
                    for c in copia.falhas:
                        print(f"    falhou ev{c.evento} {c.rotulo}: {c.erro}")

            else:
                quantos = estrategia["quantos"]
                print(f"  COPIAS DOS {quantos} EVENTO(S) MAIS RECENTES...")
                copia = baixar_documentos_dos_eventos(
                    pagina, guarda, dados["eventos"], pasta, quantos_eventos=quantos
                )
                from pathlib import Path as _P

                for linha in copia.resumo():
                    print(f"    {linha}")
                for c in copia.gravadas:
                    item = indice.acrescentar(
                        _P(c.arquivo), "documento", evento=c.evento, rotulo=c.rotulo
                    )
                    estado_local.registrar(
                        acao="copia_documento", tribunal=identidade.tribunal,
                        sistema=identidade.sistema, numero=numero.formatado,
                        documento=c.arquivo, resultado=item.faixa(),
                    )

            guarda.permitir_download = False
            if not indice.vazio:
                indice.gravar()
                print(f"\n  Acervo: {indice.ultima_folha} folha(s) em {indice.pasta}")
        except AcervoIndisponivel as exc:
            # A consulta ja terminou e ja foi gravada. Derrubar tudo por causa da
            # pasta de copias seria jogar fora o trabalho que deu certo por causa
            # do que deu errado depois.
            guarda.permitir_download = False
            print(f"\n  [ACERVO] {exc}")
            print("  A consulta acima vale e ja esta no arquivo indicado abaixo.")
            print("  Repita o comando mais tarde para a parte de copia, ou confira")
            print("  se o Google Drive esta sincronizando.")

    print(f"\n  Conteudo completo em: {destino}")
    print("  O arquivo contem dado de cliente. Nao o cole em conversa nenhuma.")
    estado_local.registrar(
        acao="consulta_processo_autenticada", tribunal=identidade.tribunal,
        sistema=identidade.sistema, numero=numero.formatado,
        resultado=f"{dados['totais']['eventos']} evento(s)",
    )
    return 0


def consultar_processo(
    url: str,
    tribunal: str,
    sistema: str,
    numero_processo: str,
    *,
    campo_usuario: str = "#txtUsuario",
    campo_senha: str = "#pwdSenha",
    campo_senha_oculto: str = "input[name=pwdSenha]",
    botao_entrar: str = "#sbmEntrar",
    campo_codigo: str = "#txtAcessoCodigo",
    botao_validar: str = "#btnValidar",
    documentos: str = "auto",
    confirmado: bool = False,
    aceitar_termo: bool = False,
    motivo: Optional[str] = None,
    segundos_download: Optional[int] = None,
    sem_movimentacoes: bool = False,
    # Quantos minutos esperar, DENTRO da sessao ja autenticada, o portal
    # montar o arquivo completo. Zero e nao esperar, que e o padrao: segurar o
    # navegador aberto por horas e decisao do operador. Ver
    # `esperar_a_integra_do_eproc`. So vale para o eproc, porque so la a
    # sessao dura e so la ha prova positiva de sessao aberta.
    minutos_de_espera: int = 0,
    # Qual das linhas do resultado abrir. A busca por numero unico devolve mais
    # de uma quando o processo existe em serventias ou graus diferentes, e cada
    # uma tem historico proprio. Ver o bloco em `JS_DAS_LINHAS_DESCRITAS`.
    #
    # O nome e longo de proposito. Chamado so de `linha`, ele colidia com o
    # `for linha in ...` que existe dentro da funcao aninhada que o usa, e
    # Python entao tratava o nome como variavel LOCAL dela: a leitura antes do
    # laco virava `UnboundLocalError` e derrubava a corrida depois da
    # autenticacao, com a credencial ja gasta. Nenhum teste pegou porque
    # nenhum deles executava aquele trecho.
    processos_adicionais: Any = (),
    linha_do_resultado: int = 1,
    paginas_a_pular: Any = (),
    perfil: Optional[str] = None,
    oculto: bool = False,
    segundos: int = 45,
    espera_humana: int = ESPERA_HUMANA_PADRAO,
    reenviar: bool = False,
    cofre: Optional[Cofre] = None,
    estado: Optional[Estado] = None,
) -> int:
    """Autentica e consulta um processo pela busca rapida do portal.

    Usa a barra de busca que o eproc mantem em TODAS as telas. Isso contorna a
    tela de atualizacao cadastral em que a autenticacao desemboca quando o
    portal a exige: o campo de busca vive em `formPesquisaRapida`, formulario
    distinto do `frmPessoaAlteracao`, entao consultar nao encosta no cadastro.

    Somente leitura. Preenche o numero, envia a busca e relata a tela. Nao abre
    documento, nao baixa nada, nao toca em expediente.
    """
    from .core.cnj import NumeroCNJInvalido, parse_numero

    # TODOS os numeros sao conferidos ANTES de abrir o navegador. Descobrir na
    # quarta consulta que o terceiro numero tem digito verificador errado
    # custaria a corrida inteira, e a corrida ja custou a autenticacao.
    try:
        numeros = [parse_numero(bruto) for bruto
                   in [numero_processo] + list(processos_adicionais or ())]
    except NumeroCNJInvalido as exc:
        print(f"  {exc}", file=sys.stderr)
        return 1
    numero = numeros[0]

    # A recusa vem ANTES de autenticar, e essa ordem e o ponto. Ate aqui, pedir
    # consulta num sistema sem adaptador autenticava primeiro, gastava uma
    # tentativa do teto da conta e so entao falhava, com uma mensagem que ainda
    # por cima acusava a tela errada ("campo de busca rapida nao encontrado"),
    # como se o portal tivesse mudado. Gastar credencial para descobrir que o
    # programa nao sabe fazer aquilo e o pior desperdicio possivel: ele ja sabia
    # disso antes de abrir o navegador.
    if (sistema or "").lower().strip() not in SISTEMAS_COM_CONSULTA:
        print(f"  [NAO IMPLEMENTADO] A consulta de processo ainda nao existe "
              f"para o sistema {sistema!r}.", file=sys.stderr)
        print(f"  Hoje ha consulta para: {', '.join(sorted(SISTEMAS_COM_CONSULTA))}.",
              file=sys.stderr)
        print("  Nada foi enviado ao portal e nenhuma tentativa de login foi "
              "gasta.", file=sys.stderr)
        return 1

    # ANTES de autenticar, em voz alta: o grau do processo e o servidor para
    # onde a credencial vai. Os dois ja eram sabidos aqui e nenhum era dito.
    # Em 23/10/2026 um processo de segunda instancia da Justica Federal da 2a
    # Regiao foi consultado no portal da PRIMEIRA, porque a chave do arquivo de
    # configuracao chamava-se TRF2 e guardava o endereco da secao judiciaria. A
    # autenticacao foi gasta antes de alguem notar. Dizer as duas coisas custa
    # duas linhas e teria evitado a corrida inteira.
    print(f"\n  Processo de {numero.grau_nome} (deduzida do proprio numero: "
          f"origem {numero.origem}).")
    print(f"  A credencial vai para: {anfitriao_de(url)}")
    print("  Confira que o portal e o do grau do processo. Primeiro e segundo "
          "grau costumam")
    print("  ter enderecos diferentes, e o nome da chave no .env nao garante "
          "qual e qual.")

    # NO DCP O GRAU NAO ESTA NO NUMERO: ESTA NA LINHA DO RESULTADO.
    #
    # Medido na consulta de 27/10/2026: um unico numero devolveu CINCO linhas,
    # e cada uma e o processo numa instancia diferente, com historico proprio.
    # A primeira era de primeiro grau, a segunda e a quinta eram Apelacao, a
    # terceira Recurso Especial e a quarta Agravo em Recurso Especial.
    #
    # Sem `--linha`, abre a 1. Naquela execucao o operador pediu `--grau 2`,
    # recebeu a linha 1, que e de primeiro grau, e a autenticacao foi gasta sem
    # tocar no segundo grau. O programa sabia disso antes de abrir o navegador:
    # `--grau` escolhe qual numero de teste usar, e no DCP o numero e o mesmo
    # nas duas instancias.
    if (sistema or "").lower().strip() == "dcp":
        print("  No Portal de Servicos o numero unico e O MESMO em todas as "
              "instancias, e o")
        print("  grau NAO se escolhe pelo numero: escolhe-se pela LINHA do "
              "resultado da busca.")
        if linha_do_resultado in (None, 1):
            print("  Sem --linha, abre a linha 1. A lista das linhas sai logo "
                  "abaixo, com a")
            print("  instancia de cada uma; para abrir outra, repita com "
                  "--linha <numero>.")

    def um_processo(pagina, guarda, estado_local, identidade, numero):
        """Escolhe o caminho do portal e corre UM processo.

        Cada sistema tem a sua forma de chegar ao processo, e a diferenca nao
        e cosmetica: o eproc tem barra de busca rapida em toda tela, o e-SAJ
        tem duas telas de consulta, uma por grau, com o numero partido em dois
        campos. Tratar tudo como eproc foi possivel enquanto so havia eproc.
        """
        if identidade.sistema == "esaj":
            return _consultar_esaj(
                pagina, guarda, estado_local, identidade, numero=numero,
                documentos=documentos, segundos=segundos)
        if identidade.sistema == "dcp":
            return _consultar_dcp(
                pagina, guarda, estado_local, identidade, numero=numero,
                documentos=documentos, linha_do_resultado=linha_do_resultado,
                motivo=motivo, paginas_a_pular=paginas_a_pular, perfil=perfil,
                segundos=segundos, segundos_download=segundos_download,
                sem_movimentacoes=sem_movimentacoes, url=url)
        if identidade.sistema == "pje":
            return _consultar_pje(
                pagina, guarda, estado_local, identidade, numero=numero,
                aceitar_termo=aceitar_termo, documentos=documentos,
                segundos=segundos, segundos_download=segundos_download,
                url=url)
        return _consultar_eproc(
            pagina, guarda, estado_local, identidade, numero=numero,
            documentos=documentos, segundos=segundos,
            minutos_de_espera=minutos_de_espera)

    def depois(pagina, guarda, estado_local, identidade):
        """Corre os processos pedidos, todos na MESMA sessao autenticada.

        A economia nao e pequena. Ate 24/10/2026 cada processo custava uma
        autenticacao, mesmo sendo do mesmo portal e logo em seguida: o
        navegador fechava e tudo recomecava. Dez processos custavam dez
        autenticacoes, num teto que conta por hora e que, com credencial
        compartilhada, e do escritorio inteiro.

        Falha num processo NAO derruba os seguintes. Ela e dita, contada e o
        laco segue: numa corrida de dez, perder o restante porque o terceiro
        nao abriu seria trocar nove resultados por um erro. O codigo de saida
        no fim diz se houve alguma falha, para quem roda por script.

        NAVEGADOR MORTO E OUTRA COISA, e a diferenca nao e sutil. Secao 7.3 da
        auditoria de 29/10 a 01/11/2026: com o navegador caido, os processos
        seguintes falhavam um a um em segundos e o resumo dizia "FALHOU" para
        todos, como se tivessem sido tentados. Processo que ninguem tentou
        contado como falha e pior que silencio: o advogado le "FALHOU" e
        conclui que o portal recusou aquele processo, quando o portal nunca foi
        perguntado. Entao, quando nao resta aba viva, o laco PARA e os que
        sobraram sao listados como NAO TENTADO, com o nome que lhes cabe.
        """
        quantos = len(numeros)
        falharam: list = []
        nao_tentados: list = []
        for posicao, cada in enumerate(numeros, start=1):
            if posicao > 1:
                print("\n" + "-" * LARGURA)
                print(f"  PROCESSO {posicao} de {quantos}, na mesma sessao. "
                      "Nenhuma autenticacao nova.")
                print("-" * LARGURA)
            print(f"\n  CONSULTA DO PROCESSO {cada.formatado}")
            try:
                codigo = um_processo(pagina, guarda, estado_local, identidade,
                                     cada)
            except Exception as exc:
                # O que derrubaria a corrida inteira vira falha DESTE processo.
                # A primeira linha diz o essencial; o resto e despejo de log.
                primeira = str(exc).strip().splitlines()[:1]
                detalhe = primeira[0][:160] if primeira else "sem mensagem"
                print(f"\n  [FALHOU] {cada.formatado}: "
                      f"{type(exc).__name__}: {detalhe}")
                codigo = 1
            if codigo:
                falharam.append(cada.formatado)
            # A CONFERENCIA VEM DEPOIS DE CADA PROCESSO, inclusive dos que
            # deram certo: o navegador cai ao GERAR o arquivo do documento, e
            # o processo que o pediu pode terminar bem logo antes de a janela
            # morrer. Conferir so depois de falha deixaria o lote seguir contra
            # um navegador que ja nao existe.
            if navegador_sem_aba_viva(pagina):
                nao_tentados = [n.formatado for n in numeros[posicao:]]
                print("\n  [PAROU O LOTE] Nao ha mais aba viva neste "
                      "navegador: ele caiu.")
                print("  Os processos abaixo NAO foram tentados. Repetir o "
                      "comando com eles")
                print("  recomeca a autenticacao, porque a sessao mora no "
                      "navegador que caiu.")
                break
        if quantos > 1:
            print("\n" + "=" * LARGURA)
            print(f"  {quantos - len(falharam) - len(nao_tentados)} de "
                  f"{quantos} processo(s) concluido(s), com UMA autenticacao.")
            for formatado in falharam:
                print(f"    FALHOU: {formatado}")
            for formatado in nao_tentados:
                print(f"    NAO TENTADO: {formatado}")
            print("=" * LARGURA)
        return 1 if (falharam or nao_tentados) else 0

    return autenticar(
        url, tribunal, sistema, confirmado=confirmado, perfil=perfil,
        campo_usuario=campo_usuario, campo_senha=campo_senha,
        campo_senha_oculto=campo_senha_oculto, botao_entrar=botao_entrar,
        campo_codigo=campo_codigo, botao_validar=botao_validar,
        oculto=oculto, segundos=segundos, espera_humana=espera_humana,
        reenviar=reenviar, cofre=cofre, estado=estado, apos_autenticar=depois,
    )


def sondar_sistemas(
    numeros_brutos: list,
    *,
    tribunal: Optional[str] = None,
    sistemas: Optional[list] = None,
    conferir_segundo_grau: bool = False,
    confirmado: bool = False,
    oculto: bool = False,
    segundos: int = 45,
    espera_humana: int = ESPERA_HUMANA_PADRAO,
    cofre: Optional[Cofre] = None,
    estado: Optional[Estado] = None,
) -> int:
    """Descobre em qual sistema cada processo corre, com UMA autenticacao por
    sistema e nenhuma por processo.

    O Tribunal de Justica do Rio de Janeiro opera tres sistemas ao mesmo
    tempo. Descobrir um por um custaria uma tentativa autenticada por
    processo, de uma janela de dezoito por hora que, com credencial
    compartilhada, e do escritorio inteiro. Aqui a lista inteira e procurada
    dentro de cada sessao ja aberta: dez processos custam o mesmo que dois.

    Sistema cuja fila esvaziou NAO e aberto. Se todos forem achados no eproc,
    que e o primeiro da ordem, a corrida custa uma autenticacao.
    """
    from .core.acesso import (PortalNaoConfigurado, autenticado_habilitado,
                              config_portal)
    from .core.cnj import parse_numero
    from .core.sondagem import (ProcessosDeTribunaisDiferentes,
                                sondar_em_lote)
    from .core.tribunais import identificar_tribunal
    from .telas import ligar_gravacao
    from . import sondas as _sondas

    if not autenticado_habilitado():
        print("Acesso autenticado desligado. Para habilitar, defina no .env: "
              "JUSTICA_ACESSO_AUTENTICADO=1", file=sys.stderr)
        return 1

    # A gravacao de telas e LIGADA pela propria varredura, e nao deixada a
    # cargo de uma variavel de ambiente que o operador precise lembrar.
    # Enquanto a sonda nao souber reconhecer a tela de "nada encontrado", a
    # tela gravada E metade do resultado: sem ela, a corrida gasta
    # autenticacao e nao deixa com que escrever o reconhecimento. Foi o que
    # aconteceu em 26/10/2026, com tres autenticacoes e colheita vazia.
    ligar_gravacao()

    # TODOS os numeros sao conferidos ANTES de qualquer navegador abrir. Numero
    # errado descoberto no meio da corrida ja custou a autenticacao.
    try:
        numeros = [parse_numero(bruto) for bruto in numeros_brutos]
    except ValueError as exc:
        print(f"Numero de processo invalido: {exc}", file=sys.stderr)
        return 1
    if not numeros:
        print("Nenhum processo informado.", file=sys.stderr)
        return 1

    # Antes de olhar configuracao: tribunais misturados e erro de quem pediu,
    # e dizer isso vale mais do que listar variaveis de ambiente que faltam.
    casas = {n.chave_segmento_tribunal for n in numeros}
    if len(casas) > 1:
        print("Uma varredura, um tribunal. Vieram processos de "
              f"{len(casas)} tribunais diferentes. Separe por tribunal e rode "
              "uma varredura para cada.", file=sys.stderr)
        return 1

    codigo_do_tribunal = tribunal
    try:
        achado = identificar_tribunal(numeros[0].chave_segmento_tribunal)
    except Exception as exc:
        print(f"Tribunal fora do escopo: {exc}", file=sys.stderr)
        return 1
    codigo_do_tribunal = codigo_do_tribunal or achado.codigo

    # Sistema sem endereco no .env fica de fora da varredura, e isso e dito.
    # Deixa-lo dentro faria o relatorio contar uma autenticacao que nunca
    # houve e apresentar como "nao achado" um sistema onde ninguem buscou.
    configurados: dict = {}
    de_fora: list = []
    pedidos = [s.lower() for s in sistemas] if sistemas else None
    for candidato in achado.sistemas_candidatos:
        if pedidos is not None and candidato.value not in pedidos:
            continue
        try:
            configurados[candidato.value] = config_portal(
                codigo_do_tribunal, candidato.value)
        except PortalNaoConfigurado as exc:
            de_fora.append((candidato.value, str(exc)))

    print("=" * LARGURA)
    print("SONDAGEM DE SISTEMA".center(LARGURA))
    print("=" * LARGURA)
    print(f"Tribunal: {achado.codigo}, {achado.nome}")
    print(f"Processos: {len(numeros)}")
    print(f"Sistemas a varrer, nesta ordem: "
          f"{', '.join(configurados) or 'nenhum'}")
    for nome, porque in de_fora:
        print(f"  FORA: {nome} nao sera sondado. {porque}")
    if not configurados:
        print("\nNenhum sistema configurado para sondar.", file=sys.stderr)
        return 1
    # AS ETAPAS SAO (SISTEMA, GRAU), e nao so sistema: primeiro e segundo grau
    # sao instalacoes diferentes, com autenticacao propria cada uma. Comeca
    # pelo grau que os NUMEROS indicam, que e a hipotese mais barata, e so
    # depois vai ao outro, porque o numero nao diz a instancia atual: recurso
    # nos autos principais sobe com o mesmo numero (Resolucao nº. 65/2008,
    # artigo 3º, § 2º). Entre 25 e 26/10/2026 quatro varreduras procuraram dois
    # processos so em primeira instancia, por nao haver endereco de segundo
    # grau no .env, e devolveram "nao achado" sem nunca ter olhado la.
    indicados = sorted({cada.grau for cada in numeros})
    ordem_dos_graus = indicados + [g for g in (1, 2) if g not in indicados]
    etapas: list = []
    sem_segundo_grau: list = []
    for grau in ordem_dos_graus:
        for candidato in achado.sistemas_candidatos:
            config = configurados.get(candidato.value)
            if config is None:
                continue
            if config.url_do_grau(grau):
                etapas.append((candidato, grau))
            elif grau == 2:
                sem_segundo_grau.append(candidato.value)

    from .core.tribunais import motivo_sem_segundo_grau

    for nome in sem_segundo_grau:
        # Com motivo registrado, dizer o motivo. Sugerir a chave do .env
        # seria pedir que alguem configure um endereco que nao existe.
        motivo = motivo_sem_segundo_grau(codigo_do_tribunal, nome)
        if motivo:
            print(f"  SEM 2o GRAU: {nome} nao sera varrido em segundo grau "
                  f"porque {motivo}.")
        else:
            print(f"  SEM 2o GRAU: {nome} nao tem endereco de segundo grau no "
                  f".env. Para configurar: "
                  f"JUSTICA_PORTAL_{codigo_do_tribunal.upper()}_{nome.upper()}"
                  "_2G_URL=https://...")
    print(f"Custo maximo: {len(etapas)} autenticacao(oes) "
          f"({', '.join(f'{s.value} {g}g' for s, g in etapas)}), "
          "independentemente de quantos processos.")

    def sonda(sistema, grau, pendentes):
        config = configurados[sistema.value]
        endereco = config.url_do_grau(grau)
        perfil_do_grau = config.perfil_do_grau(grau)
        respostas: dict = {}

        def depois(pagina, guarda, estado_local, identidade):
            # O preparo corre UMA vez por sessao, antes da primeira busca. O
            # Portal de Servicos precisa dele: a sessao termina o login na
            # tela de selecao de sistemas, e buscar dali devolve a pagina
            # publica do tribunal. Em 26/10/2026 a sonda pulou esse passo e as
            # quatro buscas estouraram, gastando a autenticacao inteira.
            preparo = _sondas.preparar(
                sistema.value, pagina, guarda, perfil_do_grau, segundos)
            if not preparo.pronto:
                print(f"      [PAROU] A sessao nao ficou pronta: "
                      f"{preparo.detalhe}")
                print("      Nenhum processo foi procurado neste sistema. A "
                      "ausencia NAO foi confirmada para nenhum deles.")
                for cada in pendentes:
                    respostas[cada.apenas_digitos] = None
                return 1
            pagina = preparo.pagina

            quantos = len(pendentes)
            for posicao, cada in enumerate(pendentes, start=1):
                print(f"\n  [{sistema.value} {grau}o grau] {posicao} de "
                      f"{quantos}: {cada.formatado}")
                resposta = _sondas.procurar(
                    sistema.value, pagina, guarda, cada, endereco, segundos,
                    perfil_do_grau)
                respostas[cada.apenas_digitos] = resposta.valor
                marca = {True: "ACHADO", False: "nao esta aqui",
                         None: "nao confirmado"}[resposta.valor]
                print(f"      {marca}. {resposta.detalhe}")
                estado_local.registrar(
                    acao="sondagem_de_sistema", tribunal=identidade.tribunal,
                    sistema=sistema.value, numero=cada.formatado,
                    resultado=marca)
            return 0

        print("\n" + "-" * LARGURA)
        print(f"  ABRINDO {sistema.value.upper()}, {grau}o GRAU: uma "
              f"autenticacao para {len(pendentes)} processo(s).")
        print("-" * LARGURA)
        autenticar(
            endereco, codigo_do_tribunal, sistema.value,
            confirmado=confirmado, perfil=perfil_do_grau, oculto=oculto,
            segundos=segundos, espera_humana=espera_humana,
            cofre=cofre, estado=estado, apos_autenticar=depois,
        )
        return respostas

    try:
        relato = sondar_em_lote(
            numeros, estado or Estado(), sonda,
            etapas=etapas,
            conferir_segundo_grau=conferir_segundo_grau,
        )
    except ProcessosDeTribunaisDiferentes as exc:
        print(f"\n{exc}", file=sys.stderr)
        return 1

    print("\n" + "=" * LARGURA)
    print("RESULTADO".center(LARGURA))
    print("=" * LARGURA)
    print(f"Autenticacoes gastas: {relato['autenticacoes']} "
          f"({', '.join(relato['sistemas_abertos']) or 'nenhuma'}).")
    resolvidos = 0
    for linha in relato["linhas"]:
        print(f"\n  {linha['numero']}")
        for nome in relato["ordem"]:
            valor = linha["por_sistema"].get(nome, "nao sondado")
            marca = {True: "ACHADO", False: "nao esta aqui",
                     None: "nao confirmado",
                     "nao sondado": "nao sondado"}[valor]
            print(f"    {nome:<6} {marca}")
        if linha["sistema"]:
            resolvidos += 1
            print(f"    -> {linha['sistema']} (confianca {linha['confianca']})")
        print(f"    {linha['observacao']}")
    print("\n" + "=" * LARGURA)
    print(f"  {resolvidos} de {len(relato['linhas'])} processo(s) resolvido(s) "
          f"com {relato['autenticacoes']} autenticacao(oes).")
    print("  O que foi resolvido ficou no historico da banca, na pasta de "
          "copias: ninguem precisa sondar de novo.")
    print("=" * LARGURA)
    return 0


AJUDA_URL = ("endereco do portal; quando omitido, vem do .env "
             "(JUSTICA_PORTAL_<TRIBUNAL>_<SISTEMA>_URL)")


def _do_ambiente(args) -> None:
    """Completa endereco e perfil a partir do .env quando nao vieram no comando.

    O endereco ja morava no ambiente para o servidor, mas a linha de comando o
    exigia de novo a cada execucao. Repetir o endereco a mao convida a errar o
    destino da autenticacao, que e exatamente o que este projeto nao pode
    deixar acontecer. O que vier no comando continua tendo precedencia.
    """
    if (getattr(args, "url", None)
            and getattr(args, "perfil", "ausente") is not None
            and getattr(args, "processo", "ausente") is not None):
        return
    try:
        config = config_portal(args.tribunal, args.sistema)
    except PortalNaoConfigurado:
        if not getattr(args, "url", None):
            raise
        return
    if not args.url:
        args.url = config.url
        print(f"Endereco vindo do .env para {config.rotulo}.")
    if getattr(args, "perfil", "ausente") is None and config.perfil:
        args.perfil = config.perfil
    # `--processo` e repetivel, entao chega como lista. Vazia ou ausente, o
    # processo de teste do .env entra como a unica entrada.
    if getattr(args, "processo", "ausente") in (None, []):
        # Quando o portal tem processo de teste dos dois graus, `--grau 2` diz
        # qual usar. Sem indicacao fica o de primeiro grau, que e o caso comum.
        grau = getattr(args, "grau", 1) or 1
        escolhido = config.processo_teste_2g if grau == 2 else config.processo_teste
        # A RECAIDA PARA O PROCESSO DE PRIMEIRO GRAU PRECISA SER DITA.
        #
        # Em 27/10/2026 uma consulta pedida com `--grau 2` imprimiu "Processo
        # vindo do .env (2º grau)" e, tres linhas abaixo, "Processo de primeira
        # instancia". As duas frases vinham do mesmo programa, na mesma
        # execucao, e se contradiziam: nao havia processo de teste de segundo
        # grau configurado, a recaida entrou calada e o rotulo continuou
        # dizendo 2º. A autenticacao foi gasta e o segundo grau nao foi tocado.
        caiu_para_o_primeiro = False
        if escolhido is None and grau == 2:
            escolhido = config.processo_teste
            caiu_para_o_primeiro = escolhido is not None
        if escolhido:
            args.processo = [escolhido]
            if caiu_para_o_primeiro:
                print(f"Processo vindo do .env para {config.rotulo} "
                      f"(1º grau).")
                print("ATENCAO: voce pediu --grau 2, e NAO ha processo de "
                      "teste de segundo grau")
                print(f"configurado para {config.rotulo}. Entrou o de primeiro "
                      "grau.")
            else:
                print(f"Processo vindo do .env para {config.rotulo} "
                      f"({'2º' if grau == 2 else '1º'} grau).")


# Quantas familias de identificador o relato mostra. Elas servem para
# reconhecer o desenho da tela, e as maiores ja dizem isso.
TETO_DE_FAMILIAS = 20


def _linha_de_lista(titulo: str, itens: list, teto: int = 40) -> list[str]:
    """Titulo com contagem e os itens, cortados no teto, ja filtrados."""
    if not itens:
        return [f"  {titulo} (0): (nenhum)"]
    mostrados = [sem_dado_de_processo(str(x)) for x in itens[:teto]]
    sobra = f"  (+{len(itens) - teto})" if len(itens) > teto else ""
    return [f"  {titulo} ({len(itens)}):{sobra}"] + [f"    {x}" for x in mostrados]


def resolver_a_consulta(caminho: str) -> "pathlib.Path":
    """Aceita `ultima`, o nome solto do arquivo, ou o caminho inteiro.

    O comando `tela` ja fazia isso desde 23/10/2026, e `estrutura` nao. Em
    28/10/2026 a diferenca cobrou: a instrucao trazia um marcador de texto
    para ser substituido, `<o arquivo que a consulta imprimir>`, e ele foi
    colado como estava. O Windows respondeu "Invalid argument".

    Marcador em linha de comando e erro a espera, porque a linha PARECE
    pronta. Ja custou tres vezes neste projeto, sempre do mesmo jeito. A
    correcao nao e escrever o aviso maior: e o comando saber se virar.

    `ultima` escolhe a consulta mais recente por data de arquivo. Nome solto
    e procurado na pasta das consultas. Caminho inteiro continua valendo.
    """
    import pathlib

    from .core.estado import diretorio_estado

    bruto = (caminho or "").strip().strip('"').strip("'")
    pasta = diretorio_estado() / "consultas"
    if bruto.lower() in ("ultima", "última", "last"):
        gravadas = sorted((a for a in pasta.glob("*.json") if a.is_file()),
                          key=lambda a: a.stat().st_mtime)
        if gravadas:
            return gravadas[-1]
        return pasta / "nenhuma-consulta-gravada.json"
    alvo = pathlib.Path(bruto).expanduser()
    if alvo.is_file():
        return alvo
    if alvo.parent in (pathlib.Path("."), pathlib.Path("")):
        vizinho = pasta / alvo.name
        if vizinho.is_file():
            return vizinho
    return alvo


def mostrar_estrutura(caminho: str) -> int:
    """Imprime SO o bloco de estrutura de uma consulta ja gravada.

    O arquivo da consulta tem dado de cliente e por isso nao se cola em lugar
    nenhum. O bloco `estrutura`, nao: ele foi feito para ser mostrado, nao
    guarda valor de campo, so a FORMA da tela (tabelas com cabecalho,
    familias de identificador, nomes de botao, titulos de secao e o
    vocabulario de rotulos). Tudo ainda passa por `sem_dado_de_processo` na
    saida, como segunda rede.

    Existe para evitar o que custou mais caro neste projeto: gastar uma
    autenticacao do advogado so para descobrir o que a tela oferecia. Quando
    uma corrida para sem achar um botao, a resposta ja esta no arquivo que ela
    acabou de gravar.
    """
    import json
    import pathlib

    alvo = resolver_a_consulta(caminho)
    try:
        bruto = json.loads(alvo.read_text(encoding="utf-8"))
    except FileNotFoundError:
        # O RECADO PRECISA ENSINAR A SAIDA, e nao so constatar a falta. Em
        # 28/10/2026 um marcador de texto foi colado como caminho, e a
        # resposta do sistema nao dizia que existe `--arquivo ultima`.
        print(f"Arquivo nao encontrado: {alvo}\n"
              "Confira o caminho. `--arquivo ultima` abre a consulta mais "
              "recente sem precisar dele.", file=sys.stderr)
        return 1
    except OSError as erro:
        # Mesma razao do recado em `telas.py`: caminho invalido nao e defeito
        # do programa, e o rastro de pilha enterra a unica frase util.
        print(f"Nao foi possivel abrir {alvo}: "
              f"{erro.strerror or type(erro).__name__}.\nConfira o caminho.",
              file=sys.stderr)
        return 1
    except json.JSONDecodeError as erro:
        print(f"O arquivo nao e JSON valido: {erro.msg} (linha {erro.lineno}).",
              file=sys.stderr)
        return 1
    if not isinstance(bruto, dict):
        print("O arquivo nao tem a forma de uma consulta.", file=sys.stderr)
        return 1

    estrutura = bruto.get("estrutura") or {}
    leitura = bruto.get("leitura") or {}
    _nao_lidas = estrutura.get("secoes_nao_lidas") or []
    _conferido = leitura.get("conferido") or {}
    totais = bruto.get("totais") or {}
    if not estrutura:
        print("Este arquivo nao tem bloco de estrutura.", file=sys.stderr)
        return 1

    linhas = ["", "ESTRUTURA DA TELA LIDA (sem valor de campo)", "=" * 60]
    confirmada = leitura.get("tela_do_processo_confirmada")
    linhas.append(f"  tela do processo confirmada: "
                  f"{'sim' if confirmada else 'nao'}")
    linhas.append(f"  endereco do quadro: "
                  f"{leitura.get('endereco_do_quadro') or '(nao registrado)'}")
    linhas.append(f"  todos os movimentos: "
                  f"{leitura.get('todos_os_movimentos') or '(nao registrado)'}")
    linhas.append(f"  paginas de movimentacao: "
                  f"{leitura.get('paginas_de_movimentacao') or '(nao registrado)'}")
    linhas.append(f"  totais: principais={totais.get('principais', 0)} "
                  f"partes={totais.get('partes', 0)} "
                  f"mandados={totais.get('mandados', 0)} "
                  f"movimentacoes={totais.get('movimentacoes', 0)} "
                  f"documentos_listados={totais.get('documentos_listados', 0)}")
    if _conferido:
        conferidos = [k for k, v in _conferido.items() if v]
        pendentes = [k for k, v in _conferido.items() if not v]
        # O QUE ESTA BANDEIRA DIZ, e o que ela NAO diz. Ela diz que a REGRA de
        # leitura daquele bloco foi conferida contra tela real. Nao diz que os
        # valores foram conferidos um a um: isso nunca foi feito por este
        # programa, em bloco nenhum.
        #
        # O rotulo anterior era "conferido contra a tela real", e em
        # 28/10/2026, assim que a capa passou a ser reconhecida, ele virou
        # afirmacao maior do que a que se podia fazer.
        linhas.append("  regra de leitura conferida contra a tela real: "
                      + (", ".join(conferidos) if conferidos else "(nada)"))
        linhas.append("    (a regra, nao os valores: estes nao sao conferidos "
                      "um a um em bloco nenhum)")
        if pendentes:
            linhas.append("  REGRA NAO CONFERIDA: " + ", ".join(pendentes))
        # O recado da capa sai SEMPRE, reconhecida ou nao. Ate 28/10/2026 ele
        # so saia quando havia pendencia, e sumiu da tela no dia em que a capa
        # passou a ser reconhecida, que e quando ele passou a ser necessario.
        recado = leitura.get("o_que_nao_foi_conferido")
        if recado:
            linhas.append(f"    {recado}")
    if _nao_lidas:
        linhas.append(f"  SECOES QUE A LEITURA NAO APROVEITA ({len(_nao_lidas)}):")
        for titulo in _nao_lidas[:20]:
            linhas.append(f"    {titulo}")
        if len(_nao_lidas) > 20:
            linhas.append(f"    e mais {len(_nao_lidas) - 20}.")

    tabelas = estrutura.get("tabelas") or []
    linhas.append(f"  TABELAS ({len(tabelas)}):")
    if not tabelas:
        linhas.append("    (nenhuma)")
    for tabela in tabelas:
        cabecalhos = ", ".join(
            sem_dado_de_processo(str(c)) for c in (tabela.get("cabecalhos") or []))
        linhas.append(
            f"    id={tabela.get('id') or '-'}  classe="
            f"{(tabela.get('classe') or '-')[:40]}  "
            f"linhas={tabela.get('linhas', 0)}  colunas={tabela.get('colunas', 0)}"
            + (f"  cabecalhos=[{cabecalhos}]" if cabecalhos else ""))

    botoes = estrutura.get("botoes") or []
    linhas.append(f"  BOTOES ({len(botoes)} textos distintos):")
    if not botoes:
        linhas.append("    (nenhum)")
    for botao in botoes:
        rotulos = [sem_dado_de_processo(str(r)) for r in (botao.get("rotulos") or [])]
        marca = f"  rotulos=[{', '.join(rotulos)}]" if rotulos else ""
        linhas.append(f"    {sem_dado_de_processo(str(botao.get('texto') or ''))!r}"
                      f" x{botao.get('quantas', 0)}{marca}")

    secoes = estrutura.get("secoes") or []
    linhas.append(f"  SECOES ({len(secoes)}):")
    if not secoes:
        linhas.append("    (nenhuma)")
    for secao in secoes:
        linhas.append(f"    {secao.get('nivel') or '-'}  "
                      f"{sem_dado_de_processo(str(secao.get('titulo') or ''))}")

    linhas += _linha_de_lista("ROTULOS QUE A TELA OFERECE",
                              estrutura.get("rotulos_candidatos") or [])
    linhas += _linha_de_lista("ROTULOS LIDOS", estrutura.get("rotulos_lidos") or [])

    familias = estrutura.get("familias") or {}
    maiores = sorted(familias.items(), key=lambda par: -int(par[1] or 0))
    linhas.append(f"  FAMILIAS DE IDENTIFICADOR ({len(familias)}), as maiores:")
    if not maiores:
        linhas.append("    (nenhuma)")
    for prefixo, quantas in maiores[:TETO_DE_FAMILIAS]:
        linhas.append(f"    {sem_dado_de_processo(str(prefixo))} x{quantas}")

    linhas.append(f"  COMPONENTES DE MOVIMENTO: "
                  f"{estrutura.get('componentes_de_movimento', 0)}")

    # A TABELA DE DOCUMENTOS DO SEGUNDO GRAU.
    #
    # Em 27/10/2026 a leitura dela passou a funcionar e este relatorio nao a
    # mostrava: o dado era gravado no arquivo e nao chegava a quem precisava
    # dele. E o mesmo defeito que este projeto vem consertando o dia todo, e
    # aqui fui eu quem o cometeu, no mesmo dia.
    documentos = estrutura.get("colunas_dos_documentos") or []
    linhas.append(f"  TABELA DE DOCUMENTOS ({len(documentos)}):")
    if not documentos:
        linhas.append("    (nenhuma: esta tela nao tem ancora de documento)")
    for tabela in documentos:
        de_onde = tabela.get("de_onde_veio_a_data") or {}
        onde = ", ".join(f"{k}={v}" for k, v in sorted(de_onde.items()) if v)
        linhas.append(
            f"    id={tabela.get('id') or '-'}  classe="
            f"{(tabela.get('classe') or '-')[:40]}  "
            f"documentos={tabela.get('documentos', 0)}  "
            f"linhas_sem_documento={tabela.get('linhas_sem_documento', 0)}")
        linhas.append(f"      de onde veio a data: {onde or '(nenhuma data)'}")
        forma = tabela.get("forma_por_coluna") or {}
        if forma:
            partes = []
            for coluna in sorted(forma, key=lambda c: int(c) if str(c).isdigit() else 0):
                contagem = ", ".join(f"{k} x{v}" for k, v in
                                     sorted((forma[coluna] or {}).items()))
                partes.append(f"coluna {coluna}: {contagem}")
            for parte in partes:
                linhas.append(f"      {parte}")
    linhas.append(f"  ANDAMENTOS FORA DA TABELA DE DOCUMENTOS: "
                  f"{estrutura.get('fora_da_tabela_de_documentos', 0)}")

    # OS BLOCOS DE FASE. Terceira vez nesta semana que um dado e gravado e nao
    # chega a quem precisa dele, e desta vez em cima do conserto que eu tinha
    # feito justamente para isso. Sem esta linha nao da para saber quantos
    # movimentos trouxeram data de publicacao, que e a data que conta para
    # prazo, nem quantos blocos foram descartados por nao ter nome.
    fases = estrutura.get("fases_da_capa") or {}
    if fases:
        linhas.append("  BLOCOS DE FASE:")
        for chave in ("blocos", "nome_da_fase", "descricao_depois",
                      "com_data_de_publicacao", "sem_nome_descartados",
                      "sem_data"):
            linhas.append(f"    {chave}: {fases.get(chave, 0)}")
        # DE QUE LISTA ESTES NUMEROS FALAM. Sem isto, `com_data_de_publicacao:
        # 0` lido numa consulta paginada parece dizer que nenhum movimento tem
        # data de publicacao, quando fala so da ultima pagina.
        linhas.append(
            "    (contados na lista inteira)" if fases.get("contado_na_lista_inteira")
            else "    (contados na ULTIMA tela lida, nao na lista acumulada)")

    # DE ONDE VEIO CADA MOVIMENTACAO, so a contagem por origem.
    #
    # A origem diz qual regra achou o andamento e, na segunda passada, em que
    # tabela e sob que cabecalho. Nao e conteudo do processo, e e o unico jeito
    # de saber se os andamentos que vieram de fora da tabela de documentos sao
    # andamento mesmo ou campo da capa lido como tal: na tela do segundo grau
    # a capa tem 'Data do Movimento:', 'Data da Sessao:' e 'Data da
    # Publicacao:', e uma linha de duas celulas com data numa delas e
    # exatamente o que a segunda passada procura.
    # Lida do bloco de ESTRUTURA, nunca de `movimentacoes`: la mora valor de
    # campo, e este relatorio existe justamente para poder ser mostrado. Em
    # 27/10/2026 eu a calculei aqui, percorrendo `movimentacoes`, e a guarda
    # `test_estrutura_nao_abre_navegador_nem_exige_tribunal` barrou. Filtrar
    # cada texto por `sem_dado_de_processo` e a segunda rede, nao a primeira.
    por_origem = estrutura.get("movimentacoes_por_origem") or {}
    linhas.append(f"  MOVIMENTACOES POR ORIGEM ({len(por_origem)}):")
    if not por_origem:
        linhas.append("    (nenhuma)")
    for chave, quantas in sorted(por_origem.items(), key=lambda par: -par[1]):
        linhas.append(f"    x{quantas:<4} {sem_dado_de_processo(str(chave))}")
    linhas.append(f"  DIAGNOSTICO DOS BLOCOS: "
                  f"{estrutura.get('diagnostico_dos_blocos') or '(sem)'}")
    caixas = estrutura.get("caixas_de_movimentacao") or []
    linhas += _linha_de_lista("CAIXAS DE MOVIMENTACAO", caixas, teto=10)
    linhas.append("")
    print("\n".join(linhas))
    return 0


def main(argv: list[str] | None = None) -> int:
    """A linha de comando mora em `cli.py` desde 22/10/2026.

    Este delegado fica porque o ponto de entrada instalado aponta para ca
    (`justica-portal = justica_mcp.portal:main`): troca-lo obrigaria quem ja tem
    o programa instalado a reinstalar, sem ganho nenhum.

    A importacao e DENTRO da funcao de proposito: `cli.py` importa `portal.py`
    no topo dele, e importar de volta no topo daqui fecharia o circulo.
    """
    from .cli import main as _da_linha_de_comando

    return _da_linha_de_comando(argv)


if __name__ == "__main__":
    raise SystemExit(main())


# ==========================================================================
# LER UMA PECA NA TELA, SEM BAIXAR
#
# Porta de entrada da funcionalidade desenhada em 28/11/2026. Mesmo formato da
# consulta estruturada: autentica uma vez, faz o trabalho dentro da sessao
# aberta e devolve dados, sem imprimir nada.
#
# PROVENIENCIA DO DESENHO, informada pelo advogado em 29/11/2026: no portal, a
# copia integral do processo so aparece DEPOIS do preparo da copia, que e
# assincrono; mas CADA DOCUMENTO pode ser selecionado nos andamentos. E por
# isso que ler uma peca nao precisa esperar o preparo, e e essa diferenca que
# torna esta funcao possivel onde o download inteiro levaria horas.
# ==========================================================================




def reconhecer_pasta_digital(tribunal: str, numero_processo: str, *,
                             cofre=None, estado=None, segundos: int = 45) -> dict:
    """Abre a Pasta Digital do e-SAJ e relata a ESTRUTURA dela.

    Existe porque o adaptador do e-SAJ tem uma metade conhecida e uma
    desconhecida, e a desconhecida nao e codigo, e TELA: ninguem gravou a
    arvore de documentos da Pasta Digital. O download sempre marcou "Todas" e
    levou tudo, entao nunca precisou saber como UM documento se chama la.

    Gasta uma tentativa de autenticacao, igual a leitura, e de proposito: o
    retorno e saber, com tela na mao, o que a enumeracao generica achou.
    Escrever um seletor de memoria gastaria a mesma tentativa para falhar na
    tela errada.

    SO ESTRUTURA SAI DAQUI. Contagens, nomes de elemento do portal e por qual
    candidato cada item apareceu. Rotulo de documento e dado do processo e
    fica de fora, porque este relato e feito para ser colado em conversa.
    """
    if not autenticado_habilitado():
        raise PermissionError(
            "Acesso autenticado desligado. Ligar permite que o agente dispare "
            "autenticacao real no tribunal com a credencial do advogado, e isso "
            "e decisao do operador. Para habilitar, defina no .env: "
            "JUSTICA_ACESSO_AUTENTICADO=1"
        )

    identidade = Identidade(tribunal, "esaj")
    config = config_portal(tribunal, "esaj")

    from .core.cnj import parse_numero

    numero = parse_numero(numero_processo)
    endereco = config.url_do_grau(numero.grau)
    if not endereco:
        raise RuntimeError(
            f"O numero informado e de segunda instancia e {config.rotulo} nao "
            f"tem endereco de segundo grau configurado. Para configurar, no "
            f".env: JUSTICA_PORTAL_{tribunal.upper()}_ESAJ_2G_URL=https://...")

    from .telas import ligar_gravacao

    ligar_gravacao()
    guardado: dict = {}

    def capturar(pagina, guarda, estado_local, identidade_viva):
        from .esaj import ConsultaESAJIndisponivel, aba_da_pasta
        from .esaj import buscar as buscar_esaj
        from .esaj import relatar_a_pasta

        try:
            buscar_esaj(pagina, guarda, numero, segundos)
            aba = aba_da_pasta(pagina, guarda, segundos)
        except ConsultaESAJIndisponivel as exc:
            guardado["erro"] = str(exc)
            return 1
        guardado["dados"] = relatar_a_pasta(aba)
        return 0

    saida, erros = io.StringIO(), io.StringIO()
    with redirect_stdout(saida), redirect_stderr(erros):
        codigo = autenticar(
            endereco, tribunal, "esaj", confirmado=True,
            perfil=config.perfil_do_grau(numero.grau),
            oculto=True, cofre=cofre, estado=estado, apos_autenticar=capturar,
        )
    if "dados" not in guardado:
        raise RuntimeError(
            guardado.get("erro")
            or _porque_parou(erros.getvalue(), saida.getvalue(), codigo))
    return guardado["dados"]



def _ler_peca_no_eproc(pagina, guarda, estado_local, identidade, *, numero,
                       peca, solicitante, ocr, segundos, guardado) -> int:
    """O caminho do eproc ate o texto de uma peca.

    O mais curto dos quatro, porque o que importa ja estava medido: a tabela
    de eventos ja traz o endereco proprio de cada documento, e buscar pelo
    endereco nao clica, nao navega e nao muda a pagina.

    NAO ACEITA TERMO e nao abre expediente. A trava avalia o alvo ANTES da
    rede, e barrada nada e buscado.
    """
    from .documentos import DocumentoIndisponivel, ler_peca_dos_eventos

    try:
        pagina, _tela = buscar_no_eproc(pagina, guarda, numero, segundos)
    except Exception as exc:
        guardado["erro"] = f"A busca nao chegou ao processo: {exc}"
        return 1

    try:
        lido = ler_peca_dos_eventos(
            pagina, guarda, peca=peca, estado=estado_local,
            solicitante=solicitante, tribunal=identidade.tribunal,
            numero=numero.formatado, ocr=ocr, segundos=segundos)
    except DocumentoIndisponivel as exc:
        guardado["erro"] = str(exc)
        return 1

    if "erro" in lido:
        guardado["erro"] = lido["erro"]
        guardado["detalhe"] = lido.get("motivo", "")
        return 1
    guardado["dados"] = lido
    return 0

def _ler_peca_no_portal_de_servicos(pagina, guarda, estado_local, identidade, *,
                                    numero, peca, solicitante, ocr, segundos,
                                    guardado, linha: int = 1) -> int:
    """O caminho do Portal de Servicos ate o texto de uma peca.

    Tres passos, cada um ja provado em campo e nenhum escrito aqui de novo:
    busca o processo, abre o Visualizador, que nasce de um clique e tem
    endereco cifrado que nao se monta, e le a peca marcada.

    A PECA SE PEDE PELA PAGINA, e nao pelo identificador: neste portal o
    processo e um documento continuo e o indice da a pagina em que cada uma
    comeca. A traducao, com a recusa explicada, fica em `pagina_pedida`.

    NAO ACEITA TERMO e nao abre expediente: ler peca e ato de leitura, e o
    que dispara ciencia mora em outra tela.
    """
    from .dcp import ConsultaIndisponivel, DownloadIndisponivel
    from .dcp import abrir_visualizador
    from .dcp import buscar as buscar_dcp
    from .dcp import ler_peca_no_visualizador, pagina_pedida

    try:
        pagina_inicial = pagina_pedida(peca)
    except ConsultaIndisponivel as exc:
        # ANTES DE QUALQUER REDE. Pedido que nao da para entender nao vale
        # uma autenticacao da conta do escritorio.
        guardado["erro"] = str(exc)
        return 1

    # O RELATO DA LISTA E PEDIDO, e nao dispensado.
    #
    # Neste portal, havendo recurso, o MESMO numero aparece em mais de uma
    # linha, uma por grau ou serventia, cada uma com acervo proprio. Ler sem
    # dizer quantas havia entregaria a peca de um grau com a cara do outro, e
    # nada na resposta denunciaria isso.
    da_lista: dict = {}
    try:
        buscar_dcp(pagina, guarda, numero, segundos=segundos, linha=linha,
                   relato=da_lista)
        janela = abrir_visualizador(pagina, guarda, segundos)
    except ConsultaIndisponivel as exc:
        guardado["erro"] = str(exc)
        return 1

    try:
        lido = ler_peca_no_visualizador(
            janela, guarda, pagina_inicial=pagina_inicial,
            estado=estado_local, solicitante=solicitante,
            tribunal=identidade.tribunal, numero=numero.formatado, ocr=ocr)
    except (ConsultaIndisponivel, DownloadIndisponivel) as exc:
        guardado["erro"] = str(exc)
        return 1

    if "erro" in lido:
        guardado["erro"] = lido["erro"]
        guardado["detalhe"] = lido.get("motivo", "")
        return 1

    quantas = da_lista.get("linhas") or 0
    lido["linhas_do_resultado"] = quantas
    lido["linha_aberta"] = linha
    if quantas > 1:
        # DITO EM VOZ ALTA, e nao deixado para quem ler adivinhar.
        lido["aviso_das_linhas"] = (
            f"A lista trouxe {quantas} linhas com este numero, e foi aberta a "
            f"de numero {linha}. Processo com recurso aparece uma vez por grau "
            "ou serventia, com acervo proprio em cada. Se a peca nao for a "
            "esperada, repita com outra linha.")
    guardado["dados"] = lido
    return 0

def _ler_peca_no_esaj(pagina, guarda, estado_local, identidade, *, numero,
                      peca, solicitante, ocr, segundos, guardado) -> int:
    """O caminho do e-SAJ ate o texto de uma peca.

    O e-SAJ tem uma particularidade que o PJe nao tem: o conteudo das pecas
    NAO mora na pagina do processo, e sim na Pasta Digital, que e outra
    aplicacao do portal. Entao o adaptador tem um passo a mais, que e
    atravessar para la.

    NAO ACEITA TERMO, e isso nao e esquecimento. A Pasta Digital nao contem o
    botao de ciencia: ele fica na pagina do processo e segue barrado pelo
    termo de risco. Se o portal mostrar aviso de intimacao pendente, o
    programa para e chama o advogado, porque o "Ok" desses avisos fica a um
    passo de dar ciencia, e ciencia dispara prazo.
    """
    from .esaj import ConsultaESAJIndisponivel
    from .esaj import buscar as buscar_esaj
    from .esaj import ler_peca_na_pasta

    try:
        buscar_esaj(pagina, guarda, numero, segundos)
    except ConsultaESAJIndisponivel as exc:
        guardado["erro"] = str(exc)
        return 1

    try:
        lido = ler_peca_na_pasta(
            pagina, guarda, peca=peca, estado=estado_local,
            solicitante=solicitante, tribunal=identidade.tribunal,
            sistema=identidade.sistema, numero=numero.formatado, ocr=ocr,
            segundos=segundos)
    except ConsultaESAJIndisponivel as exc:
        guardado["erro"] = str(exc)
        return 1

    if "erro" in lido:
        guardado["erro"] = lido["erro"]
        guardado["detalhe"] = lido.get("motivo", "")
        # O RELATO DA PASTA VAI JUNTO COM A RECUSA. A autenticacao ja foi
        # paga; sem ele, descobrir por que a peca nao foi achada custaria
        # outra.
        if lido.get("pasta"):
            guardado["pasta"] = lido["pasta"]
        return 1
    guardado["dados"] = lido
    return 0

# UM MIOLO, UM ADAPTADOR POR PORTAL. O que varia de um para outro e so como
# se chega ao documento; a captura, o texto e o reconhecimento optico sao os
# mesmos, e vivem em `captura.py`.
#
# No modulo pelo mesmo motivo de `SISTEMAS_COM_CONSULTA_PUBLICA`: a habilidade
# de cada portal afirma que a leitura de peca existe nele.
ADAPTADORES_DE_LEITURA = ("pje", "esaj", "dcp", "eproc")


def ler_peca_estruturada(
    tribunal: str,
    sistema: str,
    numero_processo: str,
    *,
    peca: str = "",
    aceitar_termo: bool = False,
    cofre: Optional[Cofre] = None,
    estado: Optional[Estado] = None,
    solicitante: Optional[str] = None,
    ocr: bool = True,
    segundos: int = 45,
    linha: int = 1,
) -> dict:
    """Le o TEXTO de uma peca, sem baixar e sem gravar arquivo.

    O endereco e o perfil vem do ambiente, como na consulta: o agente nao deve
    precisar saber o endereco do portal nem ter como apontar a autenticacao
    para outro lugar.

    O AVISO DE RESPONSABILIDADE do PJe (resolucao nº. 121 do Conselho Nacional
    de Justica) so e aceito quando `aceitar_termo` vier verdadeiro, e esse
    aceite e ato do advogado: pede-se a ele em palavras, nunca se decide aqui.
    """
    import io
    from contextlib import redirect_stderr, redirect_stdout

    from .core.acesso import autenticado_habilitado, config_portal

    if not autenticado_habilitado():
        raise PermissionError(
            "Acesso autenticado desligado. Ligar permite que o agente dispare "
            "autenticacao real no tribunal com a credencial do advogado, e isso "
            "e decisao do operador. Para habilitar, defina no .env: "
            "JUSTICA_ACESSO_AUTENTICADO=1"
        )

    identidade = Identidade(tribunal, sistema)
    if identidade.sistema not in ADAPTADORES_DE_LEITURA:
        raise NotImplementedError(
            f"A leitura de peca na tela ainda nao tem adaptador para "
            f"{identidade.sistema!r}. Ha adaptador para "
            f"{', '.join(repr(s) for s in ADAPTADORES_DE_LEITURA)}. Os demais "
            "portais entram pela mesma porta, cada um com o seu adaptador.")

    config = config_portal(tribunal, sistema)

    from .core.cnj import parse_numero

    numero = parse_numero(numero_processo)
    endereco = config.url_do_grau(numero.grau)
    if not endereco:
        raise RuntimeError(
            f"O numero informado e de segunda instancia e {config.rotulo} nao "
            f"tem endereco de segundo grau configurado. Para configurar, no "
            f".env: JUSTICA_PORTAL_{tribunal.upper()}_{sistema.upper()}"
            "_2G_URL=https://...")

    # GRAVA A TELA, pelo mesmo motivo da consulta: uma autenticacao paga sem
    # prova do que havia na tela faz a pergunta seguinte custar outra.
    from .telas import ligar_gravacao

    ligar_gravacao()
    guardado: dict = {}

    def capturar(pagina, guarda, estado_local, identidade_viva):
        if identidade_viva.sistema == "eproc":
            return _ler_peca_no_eproc(
                pagina, guarda, estado_local, identidade_viva,
                numero=numero, peca=peca, solicitante=solicitante, ocr=ocr,
                segundos=segundos, guardado=guardado)

        if identidade_viva.sistema == "dcp":
            return _ler_peca_no_portal_de_servicos(
                pagina, guarda, estado_local, identidade_viva,
                numero=numero, peca=peca, solicitante=solicitante, ocr=ocr,
                segundos=segundos, guardado=guardado, linha=linha)

        if identidade_viva.sistema == "esaj":
            return _ler_peca_no_esaj(
                pagina, guarda, estado_local, identidade_viva,
                numero=numero, peca=peca, solicitante=solicitante, ocr=ocr,
                segundos=segundos, guardado=guardado)

        from .pje import (ConsultaPJeIndisponivel, abrir_processo,
                          buscar_autenticado, ler_peca_dos_autos,
                          parece_aviso_de_responsabilidade)

        try:
            buscar_autenticado(pagina, guarda, numero, endereco, segundos)
        except ConsultaPJeIndisponivel as exc:
            guardado["erro"] = str(exc)
            return 1

        try:
            aba, avisos = abrir_processo(
                pagina, guarda, numero, aceitar_termo=aceitar_termo,
                segundos=segundos)
        except ConsultaPJeIndisponivel as exc:
            guardado["erro"] = str(exc)
            return 1

        if aba is None:
            # O ACEITE E ATO DO ADVOGADO. Devolver o texto do aviso e o que
            # permite a ele decidir; decidir por ele seria praticar o ato.
            de_responsabilidade = [a for a in avisos
                                   if parece_aviso_de_responsabilidade(a)]
            guardado["erro"] = (
                "Os autos nao abriram porque o portal pediu um aceite que nao "
                "foi dado.")
            guardado["avisos"] = avisos
            guardado["aviso_de_responsabilidade"] = bool(de_responsabilidade)
            return 1

        try:
            lido = ler_peca_dos_autos(
                aba, guarda, peca=peca,
                contexto=getattr(pagina, "context", None),
                estado=estado_local, solicitante=solicitante,
                tribunal=identidade_viva.tribunal,
                sistema=identidade_viva.sistema,
                numero=numero.formatado, ocr=ocr)
        except ConsultaPJeIndisponivel as exc:
            guardado["erro"] = str(exc)
            return 1

        if "erro" in lido:
            guardado["erro"] = lido["erro"]
            guardado["detalhe"] = lido.get("motivo", "")
            return 1
        guardado["dados"] = lido
        return 0

    saida, erros = io.StringIO(), io.StringIO()
    with redirect_stdout(saida), redirect_stderr(erros):
        codigo = autenticar(
            endereco, tribunal, sistema, confirmado=True,
            perfil=config.perfil_do_grau(numero.grau),
            oculto=True, cofre=cofre, estado=estado, apos_autenticar=capturar,
        )
    if "dados" not in guardado:
        motivo = (guardado.get("erro")
                  or _porque_parou(erros.getvalue(), saida.getvalue(), codigo))
        # O RELATO DA PASTA SOBE COM A RECUSA. A autenticacao ja foi paga; sem
        # ele, descobrir por que a peca nao foi achada custaria outra. Sao
        # contagens e nomes de elemento do portal, nunca rotulo de documento:
        # `relatar_a_pasta` cuida disso, e um teste confere.
        pasta = guardado.get("pasta")
        if pasta:
            motivo = f"{motivo} A Pasta Digital relatou: {pasta}."
        raise RuntimeError(motivo)
    return guardado["dados"]
