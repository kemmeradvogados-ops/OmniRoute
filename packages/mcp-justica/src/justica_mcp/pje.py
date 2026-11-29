"""Adaptador do PJe, comecando pela consulta publica.

Por que a consulta publica vem primeiro: ela NAO exige login. A sessao do PJe
nao sobrevive ao fechamento do navegador, ao contrario da do e-SAJ, entao cada
consulta autenticada custa uma tentativa do teto da conta e um codigo lido no
aplicativo. A consulta publica custa zero, e para processo que nao corre em
segredo ela responde a mesma pergunta: em que pe esta.

O que ela NAO responde: o que depende de habilitacao nos autos. Para isso ha a
consulta autenticada, na segunda metade deste arquivo.

PROVENIENCIA DOS SELETORES, que nesta casa vale mais que o codigo:

  Consulta publica. TODOS os seletores foram lidos da tela real do PJe do Rio,
  em 30/09/2026. Nenhum foi deduzido: identificador com dois pontos e sintaxe
  do JSF, e adivinhar um deles falha em silencio.

  Consulta autenticada. O operador fotografou o caminho inteiro em 30/09/2026 e
  dele vem o que esta afirmado aqui: o endereco da tela
  (`/1g/Processo/ConsultaProcesso/listView.seam`), o numero partido em SEIS
  campos, o aviso de responsabilidade em caixa do proprio navegador ao clicar
  no numero, e a abertura do processo em ABA NOVA. Os identificadores desses
  campos NAO apareceram nas fotos, entao nenhum foi escrito aqui: o codigo
  procura os campos pela forma e confere o que digitou antes de pesquisar. Se a
  forma nao bater, ele para e relata a tela, em vez de clicar as cegas.
"""

from __future__ import annotations

import re
from typing import Any, Optional


class ConsultaPJeIndisponivel(RuntimeError):
    """A tela da consulta publica nao apareceu como esperado."""


# Os identificadores do PJe trazem dois pontos, que em CSS separam
# pseudoclasse. Por isso a busca e por atributo, e nao por `#`: escapar o
# caractere funciona, mas uma barra invertida perdida numa edicao futura viraria
# um seletor que nao casa com nada e falha sem dizer por que.
CAMPO_NUMERO = ('input[id="fPP:numProcesso-inputNumeroProcessoDecoration:'
                'numProcesso-inputNumeroProcesso"]')
BOTAO_PESQUISAR = 'input[id="fPP:searchProcessos"]'
TABELA_RESULTADOS = 'table[id="fPP:processosTable"]'

# Caminho da consulta publica dentro do portal. Derivado do endereco de login
# que ja esta no .env, e nao escrito a mao: um endereco fixo aqui apontaria
# para o Rio de Janeiro para sempre, e o mesmo PJe atende dezenas de tribunais.
SUFIXO_CONSULTA_PUBLICA = "/ConsultaPublica/listView.seam"


def endereco_da_consulta_publica(url_de_login: str) -> str:
    """Monta o endereco da consulta publica a partir do endereco de login.

    O de login termina em `/login.seam`; a consulta publica mora ao lado, na
    mesma instancia. Conferido em campo: `/1g/login.seam` leva a
    `/1g/ConsultaPublica/listView.seam`, que o proprio portal redireciona.
    """
    base = (url_de_login or "").split("?")[0].split("#")[0].rstrip("/")
    if base.endswith(".seam"):
        base = base.rsplit("/", 1)[0]
    if not base:
        raise ConsultaPJeIndisponivel(
            "Sem endereco de login configurado, nao da para achar a consulta publica.")
    return f"{base}{SUFIXO_CONSULTA_PUBLICA}"


def conferir_redirecionamento(partida: str, chegada: str,
                              sufixo: str = SUFIXO_CONSULTA_PUBLICA) -> None:
    """Aceita o redirecionamento do portal, e so ele.

    Duas condicoes, as duas necessarias: mesma origem, porque um portal que
    joga a consulta para outro dominio nao esta mais sob a autorizacao dada; e
    mesmo nome de tela, porque chegar a uma tela diferente da pedida e
    exatamente o caso em que preencher e clicar as cegas faria estrago.
    """
    from urllib.parse import urlparse

    de, para = urlparse(partida), urlparse(chegada)
    if de.netloc != para.netloc:
        raise ConsultaPJeIndisponivel(
            f"O portal levou a consulta para outro dominio ({para.netloc or chegada}). "
            "Nada foi preenchido.")
    if not para.path.endswith(sufixo):
        raise ConsultaPJeIndisponivel(
            f"O portal levou a outra tela ({para.path}), e nao a que foi pedida "
            f"({sufixo}). Nada foi preenchido.")



def abrir_a_tela(pagina: Any, destino: str, segundos: int, *,
                 ja_autenticou: bool = False) -> None:
    """Abre uma tela do PJe e, se o portal demorar, DIZ ISSO.

    Em 29/11/2026, em campo, a tela publica do Tribunal de Justica do Rio de
    Janeiro estourou o teto de 30 segundos e o comando terminou com trinta
    linhas de rastreamento do Playwright. Medido do lado de fora na
    sequencia: a pagina final levou 55 segundos para responder. Nao era
    endereco errado, nao era configuracao, nao era defeito de codigo. O
    portal e lento.

    O defeito era a MENSAGEM. Quem le `Page.goto: Timeout 30000ms exceeded`
    nao tem como deduzir que a resposta e dar mais tempo, e e justamente quem
    usa a ferramenta sem ler codigo que precisa dessa frase.

    DUAS COISAS QUE A FRASE NUNCA PODE CONFUNDIR. Demora do portal nao e
    ausencia do processo: lidas como ausencia, o advogado para de procurar.
    E depois de autenticar, a tentativa da conta do escritorio JA FOI PAGA,
    entao quem repetir sem saber disso gasta outra, e e assim que a conta se
    bloqueia.

    Um ajudante so, chamado pelas duas buscas. Dois trechos iguais nao ficam
    iguais: ficam divergentes.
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
        raise ConsultaPJeIndisponivel(
            f"A tela do portal nao respondeu em {segundos} segundos. "
            f"{custo}"
            "O portal esta lento, nao ausente: isto NAO diz que o processo "
            "nao existe. Repita dando mais tempo, com --segundos 120, e se "
            "insistir, tente mais tarde."
        ) from None


def buscar_publico(pagina: Any, guarda: Any, numero: Any, url_de_login: str,
                   segundos: int = 30) -> str:
    """Abre a consulta publica, preenche o numero e pesquisa. Somente leitura.

    Devolve o endereco em que parou. Nao abre documento, nao baixa nada e nao
    encosta em expediente: a tela tem um formulario de busca e nada mais.
    """
    from .core.guarda_navegacao import Acao, Permissao
    from .portal import _assentar, elemento_visivel, permissao_efemera

    destino = endereco_da_consulta_publica(url_de_login)

    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(destino).padrao_url,
        descricao="consulta publica do PJe, somente leitura",
        conferido_em="execucao atual",
        seletores_clicaveis=(BOTAO_PESQUISAR,),
        seletores_preenchiveis=(CAMPO_NUMERO,),
    ))
    guarda.pode_executar(Acao.NAVEGAR, destino, url=destino)
    abrir_a_tela(pagina, destino, segundos)
    _assentar(pagina, segundos)

    # O PJe redireciona `/1g/ConsultaPublica/...` para `/pje/ConsultaPublica/...`,
    # conferido em campo em 30/09/2026. A trava barrou o preenchimento, e estava
    # CERTA: a permissao valia para a tela de partida, e quem chega a outro
    # endereco nao tem autorizacao nenhuma ali. A correcao nao e afrouxar a
    # trava; e conferir que o destino ainda e a mesma tela do mesmo portal, e so
    # entao autoriza-la nominalmente.
    final = pagina.url
    if final != destino:
        conferir_redirecionamento(destino, final)
        guarda.permissoes.append(Permissao(
            padrao_url=permissao_efemera(final).padrao_url,
            descricao="consulta publica do PJe apos redirecionamento do portal",
            conferido_em="execucao atual",
            seletores_clicaveis=(BOTAO_PESQUISAR,),
            seletores_preenchiveis=(CAMPO_NUMERO,),
        ))

    campo = elemento_visivel(pagina, CAMPO_NUMERO)
    if campo is None:
        raise ConsultaPJeIndisponivel(
            f"O campo do numero nao apareceu em {pagina.url}. A tela mudou, ou o "
            "portal esta fora do ar.")

    guarda.pode_executar(Acao.PREENCHER, CAMPO_NUMERO, url=pagina.url)
    campo.click()
    campo.fill(numero.formatado)
    # Confere o que entrou ANTES de pesquisar. O campo do PJe tem mascara, e
    # mascara que rejeita o formato deixa o campo vazio sem reclamar: a busca
    # entao volta "nada encontrado", e o operador conclui que o processo nao
    # existe quando o que falhou foi a digitacao.
    entrou = campo.evaluate("e => (e.value || '').replace(/\\D/g, '').length")
    if entrou < 20:
        raise ConsultaPJeIndisponivel(
            f"O numero nao entrou inteiro no campo ({entrou} de 20 digitos). "
            "Nada foi pesquisado.")

    botao = elemento_visivel(pagina, BOTAO_PESQUISAR)
    if botao is None:
        raise ConsultaPJeIndisponivel("O botao Pesquisar nao esta na tela.")
    guarda.pode_executar(Acao.CLICAR, BOTAO_PESQUISAR, url=pagina.url)
    botao.click()
    _assentar(pagina, segundos)
    return pagina.url


def linhas_do_resultado(pagina: Any) -> int:
    """Quantas linhas a tabela de resultados traz. Conta, nao le conteudo.

    A contagem serve para o programa dizer se achou algo sem imprimir dado de
    processo: o teor sai para arquivo, como no e-SAJ, e nunca para a tela.
    """
    try:
        tabela = pagina.query_selector(TABELA_RESULTADOS)
        if tabela is None:
            return 0
        return len(tabela.query_selector_all("tbody tr"))
    except Exception:
        return 0


# ===========================================================================
# Consulta autenticada
# ===========================================================================
#
# Tres coisas separam esta tela da consulta publica, e as tres foram vistas nas
# fotos de 30/09/2026. Nenhuma delas se resolve reaproveitando o codigo de cima:
#
#   1. o numero nao vai num campo so. Vai em SEIS, um por parte da numeracao da
#      resolucao nº. 65/2008 (NNNNNNN, DD, AAAA, J, TR, OOOO);
#   2. clicar no numero do processo levanta uma caixa do PROPRIO NAVEGADOR, com
#      o aviso de responsabilidade da resolucao nº. 121 do Conselho Nacional de
#      Justica. O Playwright dispensa essas caixas sozinho, por padrao, sem
#      contar a ninguem: quem nao a trata explicitamente ve o clique "nao
#      funcionar" e nunca fica sabendo que houve um aviso;
#   3. o processo abre em ABA NOVA, e nao na mesma.


SUFIXO_CONSULTA_AUTENTICADA = "/Processo/ConsultaProcesso/listView.seam"

# Os seis campos, na ordem em que aparecem na tela, com o tamanho de cada parte.
TAMANHOS_DAS_PARTES = (7, 2, 4, 1, 2, 4)

# Procura pela FORMA, nao pelo identificador. O identificador do JSF muda de
# versao para versao e nao foi lido em tela real; o trecho "umeroProcesso"
# aparece nos dois jeitos de escrever (`numeroProcesso` e `NumeroProcesso`) e
# nao depende de casar maiuscula.
SELETOR_CANDIDATO_DO_NUMERO = 'input[id*="umeroProcesso"]'

# O aviso da resolucao nº. 121 fala em responsabilizacao civil, administrativa e
# criminal de quem acessa autos de processo em que nao atua. Estas marcas servem
# para RECONHECE-LO, nunca para aceita-lo: aceitar e ato do advogado.
MARCAS_DO_AVISO = ("responsabiliza", "121", "sigilo", "acesso")


class AvisoDeResponsabilidade(RuntimeError):
    """O portal pediu aceite de responsabilidade e ninguem o deu."""


def endereco_da_consulta_autenticada(url_de_login: str) -> str:
    """Endereco da consulta autenticada, derivado do endereco de login.

    Mesma razao da consulta publica: escrever o endereco do Rio aqui o fixaria
    para sempre, e o mesmo PJe atende dezenas de tribunais.
    """
    base = (url_de_login or "").split("?")[0].split("#")[0].rstrip("/")
    if base.endswith(".seam"):
        base = base.rsplit("/", 1)[0]
    if not base:
        raise ConsultaPJeIndisponivel(
            "Sem endereco de login configurado, nao da para achar a consulta.")
    return f"{base}{SUFIXO_CONSULTA_AUTENTICADA}"


def partes_do_numero(numero: Any) -> tuple[str, ...]:
    """As seis partes do numero, na ordem dos seis campos da tela."""
    return (numero.sequencial, numero.digito_verificador, numero.ano,
            str(numero.segmento), numero.tribunal, numero.origem)


def campos_do_numero(pagina: Any) -> list:
    """Os campos do numero que estao de fato na tela, na ordem do documento.

    Devolve o que achou, sem julgar quantos sao: quem julga e
    `conferir_forma_dos_campos`, que separa "achei seis" de "achei outra coisa"
    com uma mensagem que diz o que achou.
    """
    achados = []
    for elemento in pagina.query_selector_all(SELETOR_CANDIDATO_DO_NUMERO):
        try:
            if (elemento.get_attribute("type") or "text").lower() == "hidden":
                continue
            if elemento.get_attribute("readonly") is not None:
                continue
            if elemento.get_attribute("disabled") is not None:
                continue
            if not elemento.is_visible():
                continue
        except Exception:
            continue
        achados.append(elemento)
    return achados


def campos_de_texto_a_vista(pagina: Any, teto: int = 12) -> list[str]:
    """Descricao dos campos de texto visiveis: identificador, nome e tamanho.

    So a FORMA, nunca o conteudo. Numa tela de busca os campos estao vazios, e
    ainda assim a regra vale: o que se imprime daqui e estrutura.

    Existe porque `SELETOR_CANDIDATO_DO_NUMERO` foi escrito por deducao, e nao
    lido em tela real. Quando ele nao acha nada, a hipotese mais provavel e que
    o palpite errou, e nao que a tela mudou. Sem este relato cada tentativa
    frustrada gasta um login e nao ensina nada, e o proximo palpite sai tao no
    escuro quanto o primeiro.
    """
    saida: list[str] = []
    try:
        elementos = pagina.query_selector_all("input")
    except Exception:
        return saida
    for elemento in elementos:
        if len(saida) >= teto:
            break
        try:
            if (elemento.get_attribute("type") or "text").lower() in (
                    "hidden", "submit", "button", "image", "checkbox", "radio"):
                continue
            if not elemento.is_visible():
                continue
            pecas = []
            for atributo in ("id", "name", "maxlength"):
                valor = elemento.get_attribute(atributo)
                if valor:
                    pecas.append(f"{atributo}={valor}")
        except Exception:
            continue
        if pecas:
            saida.append(" ".join(pecas))
    return saida


def conferir_forma_dos_campos(campos: list, pagina: Any = None) -> None:
    """Recusa a tela que nao tem a forma fotografada. Antes de digitar nada.

    Duas conferencias. A contagem, porque digitar seis partes em cinco campos
    espalha o numero errado por uma busca que ninguem pediu. E o tamanho maximo
    de cada campo, quando a tela o declara, porque campo na ordem trocada aceita
    o que se digita e devolve "nada encontrado": o advogado leria isso como
    processo inexistente, que e o pior erro que esta consulta pode cometer.
    """
    if len(campos) != len(TAMANHOS_DAS_PARTES):
        recado = (
            f"A tela da consulta tem {len(campos)} campo(s) de numero achado(s) por "
            f"{SELETOR_CANDIDATO_DO_NUMERO}, e o caminho fotografado tem "
            f"{len(TAMANHOS_DAS_PARTES)}. Nada foi digitado.")
        if not campos:
            # Ordem das hipoteses pela probabilidade, nao pela gravidade: este
            # seletor foi DEDUZIDO, e e o suspeito numero um de nao achar nada.
            recado += (
                " Achar zero campo quer dizer, antes de tudo, que este seletor foi"
                " deduzido e errou o alvo; depois, que a autenticacao parou antes"
                " desta tela; por ultimo, que a tela mudou.")
        if pagina is not None:
            a_vista = campos_de_texto_a_vista(pagina)
            if a_vista:
                recado += " Campos de texto que a tela mostra: " + "; ".join(a_vista)
        raise ConsultaPJeIndisponivel(recado)
    for posicao, (campo, tamanho) in enumerate(zip(campos, TAMANHOS_DAS_PARTES), 1):
        try:
            declarado = campo.get_attribute("maxlength")
        except Exception:
            declarado = None
        if declarado and declarado.isdigit() and int(declarado) != tamanho:
            raise ConsultaPJeIndisponivel(
                f"O {posicao}º campo do numero aceita {declarado} digito(s), e a "
                f"{posicao}ª parte da numeracao tem {tamanho}. A ordem dos campos "
                "nao e a conferida em campo. Nada foi digitado.")


def buscar_autenticado(pagina: Any, guarda: Any, numero: Any, url_de_login: str,
                       segundos: int = 45) -> str:
    """Abre a consulta autenticada, preenche as seis partes e pesquisa.

    Somente leitura: preenche busca e clica em pesquisar. Nao abre processo,
    nao aceita aviso nenhum e nao baixa nada. Abrir o processo e um segundo
    passo, deliberadamente separado, porque ele esbarra no aviso de
    responsabilidade.
    """
    from .core.guarda_navegacao import Acao, Permissao
    from .portal import _assentar, permissao_efemera, preencher_conferindo

    destino = endereco_da_consulta_autenticada(url_de_login)
    # A tela da consulta nao e a mesma do login, e a trava nega por padrao. A
    # autorizacao e nominal e vale so para este endereco: navegar ate ela e
    # tudo o que ela concede, e os campos so entram depois de a forma bater.
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(destino).padrao_url,
        descricao="consulta autenticada do PJe, tela de busca",
        conferido_em="execucao atual",
    ))
    guarda.pode_executar(Acao.NAVEGAR, destino, url=destino)
    abrir_a_tela(pagina, destino, segundos, ja_autenticou=True)
    _assentar(pagina, segundos)

    final = pagina.url
    if final != destino:
        conferir_redirecionamento(destino, final, SUFIXO_CONSULTA_AUTENTICADA)

    campos = campos_do_numero(pagina)
    conferir_forma_dos_campos(campos, pagina)

    # A autorizacao so e escrita DEPOIS de a forma bater, e nomeia os
    # identificadores que a propria tela declarou. Liberar antes seria liberar
    # o que ainda nao se sabe o que e.
    identificadores = tuple(
        f'input[id="{campo.get_attribute("id")}"]' for campo in campos)
    botao_pesquisar = achar_botao_pesquisar(pagina)
    if botao_pesquisar is None:
        raise ConsultaPJeIndisponivel(
            f"O botao de pesquisar nao esta na tela ({pagina.url}). Nada foi digitado.")
    seletor_do_botao = seletor_do_elemento(botao_pesquisar, "pesquisar")
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao="consulta autenticada do PJe, somente a busca",
        conferido_em="execucao atual",
        seletores_clicaveis=(seletor_do_botao,),
        seletores_preenchiveis=identificadores,
    ))

    for posicao, (campo, seletor, parte) in enumerate(
            zip(campos, identificadores, partes_do_numero(numero)), 1):
        guarda.pode_executar(Acao.PREENCHER, seletor, url=pagina.url)
        # `fill` sozinho desiste em silencio em campo controlado por framework,
        # e aqui desistir custa o login inteiro: a conferencia abaixo acusaria
        # o numero incompleto e o comando pararia, com a sessao ja gasta.
        preencher_conferindo(campo, parte, f"{posicao}ª parte do numero")

    # Confere o que entrou ANTES de pesquisar, remontando o numero a partir da
    # tela. Campo com mascara que rejeita o formato fica vazio sem reclamar, e a
    # busca volta "nada encontrado" por defeito nosso, nao por falta do processo.
    digitado = "".join(
        campo.evaluate("e => (e.value || '').replace(/\\D/g, '')") for campo in campos)
    if digitado != numero.apenas_digitos:
        raise ConsultaPJeIndisponivel(
            f"O numero na tela ficou com {len(digitado)} digito(s) e nao confere com "
            "o pedido. Nada foi pesquisado.")

    guarda.pode_executar(Acao.CLICAR, seletor_do_botao, url=pagina.url)
    botao_pesquisar.click()
    _assentar(pagina, segundos)
    return pagina.url


def seletor_do_elemento(elemento: Any, apelido: str) -> str:
    """O seletor que NOMEIA este elemento para a trava de navegacao.

    Montava-se `input[id="..."]` com o identificador do elemento, o que
    assumia duas coisas: que ele e um `input` e que ele tem identificador. A
    primeira deixou de valer quando a busca passou a aceitar quatro tipos de
    botao; a segunda nunca valeu para `<button>` sem id, e ali o seletor saia
    como `input[id="None"]`, que a trava autorizaria sem nomear nada.

    A trava precisa de um nome que case com o elemento de verdade: autorizacao
    que nao casa e autorizacao que nao protege.
    """
    try:
        etiqueta = (elemento.evaluate("e => e.tagName") or "").lower() or "*"
        identificador = elemento.get_attribute("id")
    except Exception:
        return f'texto={apelido}'
    if identificador:
        return f'{etiqueta}[id="{identificador}"]'
    return f'{etiqueta}:{apelido}'


# Lido da tela real em 23/10/2026, na corrida que autenticou no PJe do Rio de
# Janeiro. Ate entao este identificador nao era conhecido, e por isso a busca
# era so por texto. Agora ele esta conferido, e entra como primeiro caminho.
BOTAO_PESQUISAR_AUTENTICADO = 'input[id="fPP:searchProcessos"]'

# Os quatro tipos, e nao dois. O RichFaces, que desenha o PJe, renderiza botao
# de comando como `input[type=button]`, que a versao anterior desta funcao NAO
# procurava: ela olhava so `input[type=submit], button`. O proprio projeto ja
# tem a lista certa em `portal.ALVOS_CLICAVEIS`, e esta funcao nao a usava.
TIPOS_DE_BOTAO = "button, input[type=submit], input[type=button], input[type=image]"


def achar_botao_pesquisar(pagina: Any) -> Optional[Any]:
    """O botao de pesquisar: pelo identificador conferido, depois pelo texto.

    A corrida de 23/10/2026 autenticou no PJe do Rio de Janeiro e parou aqui,
    dizendo que o botao nao estava na tela. Ele estava: o relato da propria
    tela trazia `input#fPP:searchProcessos`, e a captura mostrou "PESQUISAR" no
    fim do painel da esquerda, abaixo da dobra.

    Duas coisas mudaram, e as duas vieram daquela tela:

    O IDENTIFICADOR agora e conhecido. A versao anterior procurava so por
    texto, e o comentario dizia por que: o identificador do JSF nunca tinha
    sido lido em tela real. Agora foi, entao ele vira o primeiro caminho. A
    busca por texto continua como segunda, porque identificador de JSF muda com
    a versao do portal e a palavra no botao e mais estavel.

    OS TIPOS DE BOTAO passaram de dois para quatro. RichFaces renderiza botao
    de comando como `input[type=button]`, que nao estava na lista.

    A posicao NAO entra aqui. Abaixo da dobra nao e escondido, e quem decide se
    da para clicar e o proprio Playwright, que rola sozinho e reclama alto se
    nao alcancar. Recusar por posicao foi o que parou quatro corridas no Portal
    de Servicos em outubro.
    """
    direto = pagina.query_selector(BOTAO_PESQUISAR_AUTENTICADO)
    if direto is not None:
        return direto
    for candidato in pagina.query_selector_all(TIPOS_DE_BOTAO):
        try:
            rotulo = (candidato.get_attribute("value")
                      or candidato.inner_text() or "").strip().lower()
        except Exception:
            continue
        if rotulo.startswith("pesquisar"):
            return candidato
    return None


def achar_link_do_processo(pagina: Any, numero: Any) -> Optional[Any]:
    """O link do numero do processo na tabela de resultados.

    Casa pelos digitos do numero que se pediu, e nao pela posicao na tabela:
    clicar na primeira linha seria clicar no que a tela ofereceu, e nao no que
    se procurou.
    """
    alvo = numero.apenas_digitos
    for link in pagina.query_selector_all("a"):
        try:
            texto = "".join(c for c in (link.inner_text() or "") if c.isdigit())
        except Exception:
            continue
        if texto == alvo:
            return link
    return None


def ler_aviso(pagina: Any, aceitar: bool, registro: list) -> None:
    """Trata a caixa de aviso do navegador, e por padrao NAO a aceita.

    O Playwright dispensa dialogo sozinho quando ninguem escuta, em silencio. O
    efeito pratico e o pior possivel para esta tela: o aviso da resolucao nº. 121
    do Conselho Nacional de Justica some sem ninguem ler, o clique parece ter
    falhado, e o programa teria acabado de decidir, sozinho, uma questao de
    responsabilizacao civil, administrativa e criminal do advogado.

    Por isso o padrao aqui e dispensar E GUARDAR O TEXTO, para mostra-lo a quem
    de direito. Aceitar so acontece com `aceitar=True`, que vem de um pedido
    explicito do operador, nunca de uma decisao do codigo.
    """

    def tratar(dialogo):
        try:
            registro.append(dialogo.message)
        except Exception:
            registro.append("(aviso sem texto legivel)")
        try:
            dialogo.accept() if aceitar else dialogo.dismiss()
        except Exception:
            pass

    pagina.on("dialog", tratar)


def parece_aviso_de_responsabilidade(texto: str) -> bool:
    """Se o texto guardado tem cara do aviso da resolucao nº. 121."""
    baixo = (texto or "").lower()
    return any(marca in baixo for marca in MARCAS_DO_AVISO)


def abrir_processo(pagina: Any, guarda: Any, numero: Any, *, aceitar_termo: bool,
                   segundos: int = 45) -> tuple[Optional[Any], list]:
    """Clica no numero do processo e devolve a ABA NOVA que o portal abre.

    Devolve `(aba, avisos)`. Sem aceite, `aba` e `None` e `avisos` traz o texto
    que o portal mostrou: e o que o advogado precisa ler antes de decidir.
    """
    from .core.guarda_navegacao import Acao, Permissao
    from .portal import permissao_efemera

    link = achar_link_do_processo(pagina, numero)
    if link is None:
        raise ConsultaPJeIndisponivel(
            f"O numero {numero.formatado} nao aparece como link na tabela de "
            "resultados. Nada foi aberto.")

    seletor = f'a[href*="{numero.apenas_digitos[:7]}"]'
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao="abrir os autos a partir do resultado da consulta",
        conferido_em="execucao atual",
        seletores_clicaveis=(seletor,),
    ))
    guarda.pode_executar(Acao.CLICAR, seletor, url=pagina.url)

    avisos: list = []
    ler_aviso(pagina, aceitar_termo, avisos)

    if not aceitar_termo:
        # Clica mesmo assim, de proposito: e o clique que faz o aviso aparecer,
        # e sem o texto do aviso o advogado nao tem o que decidir. A caixa e
        # dispensada, entao nada e aberto.
        link.click()
        pagina.wait_for_timeout(1500)
        return None, avisos

    try:
        with pagina.context.expect_page(timeout=segundos * 1000) as nova:
            link.click()
        aba = nova.value
    except Exception as exc:
        raise ConsultaPJeIndisponivel(
            f"O aceite foi dado e a aba do processo nao abriu em {segundos}s "
            f"({type(exc).__name__}). Nada foi lido.") from None
    try:
        aba.wait_for_load_state("domcontentloaded", timeout=segundos * 1000)
    except Exception:
        pass
    return aba, avisos


# ==========================================================================
# A LINHA DO TEMPO DOS AUTOS
#
# PROVENIENCIA, que nesta casa vale mais que o codigo. Tudo abaixo vem da tela
# real dos autos do PJe do Rio de Janeiro, aberta em 23/10/2026 no endereco
# `/1g/Processo/ConsultaProcesso/Detalhe/listProcessoCompletoAdvogado.seam`.
#
# O QUE A TELA DECLAROU, e e o que esta escrito aqui:
#
#   form#divTimeLine                        o formulario da linha do tempo
#   div#divTimeLine:divEventosTimeLine      o conteiner dos eventos
#   div#divTimeLine:eventosTimeLineElement
#   input#totalPaginas  input#paginaAtual   a paginacao
#   input#divTimeLine:chkExibirDocumentos   mostrar documentos
#   input#divTimeLine:chkExibirMovimentos   mostrar movimentos
#   a#divTimeLine:btnPesquisar  a#divTimeLine:btnAtualizar
#
# O QUE NAO ENTRA AQUI, de proposito: os identificadores dos ITENS, que a tela
# traz na forma `divTimeLine:j_id410:0:j_id412:1:j_id423`. Esses `j_id` sao
# gerados pelo JavaServer Faces e mudam a cada versao do portal. Escrever
# contra eles e escrever contra areia: funcionaria hoje e falharia na proxima
# atualizacao, em silencio, devolvendo zero eventos como se o processo nao
# tivesse nenhum.
#
# Entao a leitura e ESTRUTURAL: parte do conteiner, que tem nome estavel, e
# desce pelos filhos.
# ==========================================================================

CONTEINER_DA_LINHA_DO_TEMPO = 'div[id="divTimeLine:divEventosTimeLine"]'
TOTAL_DE_PAGINAS = 'input[id="totalPaginas"]'
PAGINA_ATUAL = 'input[id="paginaAtual"]'

# O identificador do documento, como aparece no inicio do rotulo de cada item:
# "128507266 - Peticao Inicial", "312678280 - Notificacao". E por ele que o
# painel de download pede a faixa, entao e o dado que mais importa extrair.
_IDENTIFICADOR_DO_DOCUMENTO = re.compile(r"^\s*(\d{6,})\s*-\s*(.+?)\s*$")

# A data que encabeca cada grupo, na forma que a tela usa: "15 out 2026".
_DATA_DO_GRUPO = re.compile(
    r"^\s*(\d{1,2})\s+(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)\w*\s+(\d{4})\s*$",
    re.IGNORECASE)

_MESES = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
          "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}


def data_do_grupo(texto: str) -> Optional[str]:
    """`15 out 2026` vira `2026-10-15`. Texto que nao for data devolve None."""
    casou = _DATA_DO_GRUPO.match(texto or "")
    if not casou:
        return None
    dia, mes, ano = casou.groups()
    numero_do_mes = _MESES.get(mes[:3].lower())
    if not numero_do_mes:
        return None
    return f"{ano}-{numero_do_mes:02d}-{int(dia):02d}"


def partir_o_rotulo(texto: str) -> tuple:
    """Devolve (identificador, descricao) de um item da linha do tempo.

    Item de DOCUMENTO comeca pelo identificador: "128507266 - Peticao Inicial".
    Item de MOVIMENTO nao tem identificador, so o texto do movimento, e sai
    como (None, texto). Distinguir os dois importa: so documento entra na faixa
    do download, e pedir o download de um movimento devolveria nada.
    """
    limpo = " ".join((texto or "").split())
    casou = _IDENTIFICADOR_DO_DOCUMENTO.match(limpo)
    if casou:
        return casou.group(1), casou.group(2)
    return None, limpo


# O JavaScript que LE a linha do tempo. Roda no navegador porque a travessia
# elemento a elemento pelo canal do Playwright custa uma viagem por no, e esta
# tela tem centenas: a corrida de 23/10/2026 contou 472 elementos com
# identificador so na pagina, antes de abrir grupo nenhum.
#
# Ele devolve a FORMA, nao o conteudo dos autos: rotulo de item e data de
# grupo. Rotulo de documento no PJe e tipo de peca ("Peticao Inicial",
# "Notificacao"), nao o texto dela.
JS_DA_LINHA_DO_TEMPO = r"""() => {
  const conteiner = document.querySelector(
    'div[id="divTimeLine:divEventosTimeLine"]');
  if (!conteiner) return null;

  // O texto PROPRIO do no: o dos filhos nao entra. Sem isto o primeiro no
  // devolveria a linha do tempo inteira numa string so, que foi exatamente o
  // defeito que o indice do Visualizador teve em 21/10/2026.
  const textoProprio = (no) => {
    let saida = '';
    for (const filho of no.childNodes) {
      if (filho.nodeType === 3) saida += filho.nodeValue;
    }
    return saida.trim();
  };

  const itens = [];
  // Ancoras sao documentos e movimentos clicaveis; divs sem ancora dentro
  // costumam ser movimentos puros. Os dois entram, marcados.
  for (const no of conteiner.querySelectorAll('a, div, span')) {
    const proprio = textoProprio(no);
    if (!proprio) continue;
    // Um no cujo texto proprio repete o de um ancestral ja recolhido seria
    // item duplicado; a profundidade separa pai de filho na hora de montar.
    let profundidade = 0;
    for (let p = no.parentElement; p && p !== conteiner; p = p.parentElement) {
      profundidade += 1;
    }
    itens.push({
      etiqueta: no.tagName.toLowerCase(),
      texto: proprio.slice(0, 300),
      clicavel: no.tagName.toLowerCase() === 'a',
      endereco: (no.getAttribute && no.getAttribute('href')) || '',
      profundidade: profundidade,
    });
  }

  const numero = (seletor) => {
    const campo = document.querySelector(seletor);
    const bruto = campo ? (campo.value || '') : '';
    const lido = parseInt(bruto, 10);
    return Number.isNaN(lido) ? null : lido;
  };

  return {
    itens: itens,
    total_de_paginas: numero('input[id="totalPaginas"]'),
    pagina_atual: numero('input[id="paginaAtual"]'),
  };
}"""


def ler_a_linha_do_tempo(pagina: Any) -> dict:
    """A linha do tempo dos autos: eventos, documentos e a paginacao.

    Devolve `{"eventos": [...], "paginas": n, "pagina": n, "aviso": str}`.
    Cada evento traz `data`, `identificador` (do documento, ou None quando for
    movimento), `descricao` e `endereco`.

    NAO devolve conteudo de peca. O rotulo do PJe e o TIPO do documento, e e
    isso que vai no indice; o texto da peca sai do PDF, depois do download.

    Quando o conteiner nao existe, devolve o aviso em vez de lista vazia:
    "nenhum evento" e "nao achei a linha do tempo" sao conclusoes diferentes, e
    confundi-las faria o advogado achar que o processo nao tem movimento.
    """
    try:
        lido = pagina.evaluate(JS_DA_LINHA_DO_TEMPO)
    except Exception as erro:
        return {"eventos": [], "paginas": None, "pagina": None,
                "aviso": f"A leitura da linha do tempo falhou ({type(erro).__name__})."}
    if not isinstance(lido, dict):
        return {"eventos": [], "paginas": None, "pagina": None,
                "aviso": ("A linha do tempo nao foi encontrada nesta tela "
                          "(div[id=\"divTimeLine:divEventosTimeLine\"]). Isso NAO "
                          "quer dizer que o processo nao tem movimento.")}

    eventos: list = []
    data_corrente: Optional[str] = None
    vistos: set = set()
    for item in lido.get("itens") or []:
        texto = (item.get("texto") or "").strip()
        if not texto:
            continue
        virada = data_do_grupo(texto)
        if virada:
            data_corrente = virada
            continue
        identificador, descricao = partir_o_rotulo(texto)
        chave = (identificador, descricao)
        if chave in vistos:
            continue
        vistos.add(chave)
        eventos.append({
            "data": data_corrente,
            "identificador": identificador,
            "descricao": descricao,
            "e_documento": identificador is not None,
            "endereco": item.get("endereco") or "",
        })
    return {
        "eventos": eventos,
        "paginas": lido.get("total_de_paginas"),
        "pagina": lido.get("pagina_atual"),
        "aviso": "",
    }


def faixa_de_identificadores(eventos: list) -> tuple:
    """O menor e o maior identificador de documento, para o painel de download.

    O painel pede "ID a partir de" e "Ate", e o advogado explicou em
    23/10/2026 como ele e usado: cronologia crescente, do documento mais antigo
    ao mais novo. O menor identificador e o mais antigo porque o PJe os emite
    em ordem; `(None, None)` quando nao ha documento nenhum na lista.
    """
    numeros = [int(e["identificador"]) for e in eventos
               if e.get("identificador") and str(e["identificador"]).isdigit()]
    if not numeros:
        return (None, None)
    return (min(numeros), max(numeros))


# ==========================================================================
# O DOWNLOAD DOS AUTOS
#
# PROVENIENCIA: o advogado descreveu o procedimento em 23/10/2026, com
# capturas, e os identificadores vem da mesma tela real dos autos:
#
#   1. clicar no icone de seta para baixo, no alto a direita, ao lado do
#      icone de expedientes (uma carta). O relato da tela o traz como botao
#      com rotulo acessivel 'Download autos do processo';
#   2. o painel abre a direita, com 'Tipo de documento', 'ID a partir de',
#      'Ate', 'Periodo de', 'Ate', 'Cronologia', 'Incluir expediente' e
#      'Incluir movimentos';
#   3. escolher cronologia CRESCENTE e informar a faixa de identificadores;
#   4. clicar em DOWNLOAD.
#
#   #navbar:cbTipoDocumento   #navbar:idDe   #navbar:idAte
#   #navbar:dtInicioInputDate #navbar:dtFimInputDate
#   #navbar:cbCronologia      #navbar:cbExpediente   #navbar:cbMovimentos
#   #navbar:botoesDownload    (conteiner dos botoes de enviar)
#
# O BOTAO DE ENVIAR nao entra por identificador: a tela o trouxe como
# `input#navbar:j_id246`, e `j_id` e gerado pelo JavaServer Faces, muda a cada
# versao do portal e aparecia OCULTO antes de o painel abrir. Ele e achado
# pelo texto, dentro do conteiner, que tem nome estavel.
# ==========================================================================

# O rotulo do botao que abre o painel, como a tela o declara. NAO e um
# seletor: ele e procurado em `aria-label` E em `title`, porque a corrida de
# 23/10/2026 parou aqui justamente por isso. O relato da tela dizia
# `rotulo='Download autos do processo'` e o seletor `[aria-label="..."]` nao
# casava: o gravador de telas tenta `aria-label`, depois `title`, depois
# `placeholder`, e naquele botao o rotulo vem de `title`.
ROTULO_DO_PAINEL_DE_DOWNLOAD = "download autos do processo"

# PALAVRA OBRIGATORIA, e ela evita baixar a coisa errada. A mesma tela tem
# TRES icones de download, e os rotulos sao parecidos:
#
#   'Download autos do processo'  o que se quer
#   'Download do documento'       baixa UM documento so
#   'Download favoritos'          baixa os marcados
#
# Casar por "download" pegaria o primeiro que aparecesse, e o advogado
# receberia uma peca onde esperava os autos. "autos" e o que separa.
PALAVRA_QUE_SEPARA_OS_DOWNLOADS = "autos"
CONTEINER_DOS_BOTOES_DE_DOWNLOAD = 'div[id="navbar:botoesDownload"]'
CAMPO_IDENTIFICADOR_INICIAL = 'input[id="navbar:idDe"]'
CAMPO_IDENTIFICADOR_FINAL = 'input[id="navbar:idAte"]'
ESCOLHA_DA_CRONOLOGIA = 'select[id="navbar:cbCronologia"]'
ESCOLHA_DO_EXPEDIENTE = 'select[id="navbar:cbExpediente"]'
ESCOLHA_DOS_MOVIMENTOS = 'select[id="navbar:cbMovimentos"]'

CRESCENTE = "crescente"


class DownloadDoPJeIndisponivel(RuntimeError):
    """O painel de download nao apareceu como esperado. Nada foi pedido."""


def escolher_por_rotulo(pagina: Any, seletor: str, procurado: str) -> Optional[str]:
    """Escolhe a opcao cujo TEXTO contem `procurado`. Devolve o valor usado.

    Pelo texto, e nao pelo valor: o valor de uma lista do JavaServer Faces e
    um indice interno, e escrever `value="1"` aqui seria apostar que
    'Crescente' e a segunda opcao para sempre. O texto e o que o portal mostra
    e o que o advogado leu na tela.
    """
    lista = pagina.query_selector(seletor)
    if lista is None:
        return None
    alvo = sem_acento_simples(procurado)
    opcoes: list = []
    for opcao in lista.query_selector_all("option"):
        try:
            opcoes.append((sem_acento_simples(opcao.inner_text() or ""),
                           opcao.get_attribute("value")))
        except Exception:
            continue

    # IGUALDADE primeiro, e isso nao e preciosismo: um teste pegou que
    # "decrescente" CONTEM "crescente". Procurar por conteudo escolheria a
    # ordem invertida justamente ao pedir a crescente, que e o erro que esta
    # funcao existe para evitar. O rotulo da tela e exatamente "Crescente".
    for texto, valor in opcoes:
        if texto == alvo:
            lista.select_option(value=valor)
            return valor
    # Depois, palavra inteira. `\b` nao casa dentro de "decrescente", porque
    # ali nao ha fronteira de palavra antes de "crescente".
    padrao = re.compile(r"\b" + re.escape(alvo) + r"\b")
    for texto, valor in opcoes:
        if padrao.search(texto):
            lista.select_option(value=valor)
            return valor
    return None


def sem_acento_simples(texto: str) -> str:
    """Minusculas e sem acento, para comparar rotulo de tela com constante."""
    import unicodedata

    cru = unicodedata.normalize("NFD", (texto or "").strip().lower())
    return "".join(c for c in cru if unicodedata.category(c) != "Mn")


def achar_botao_de_enviar_o_download(pagina: Any) -> Optional[Any]:
    """O botao DOWNLOAD do painel, achado pelo texto dentro do conteiner.

    Nao por identificador: a tela o trouxe como `input#navbar:j_id246`, que o
    JavaServer Faces gera e renumera a cada versao do portal. E ele aparecia
    OCULTO no relato, porque o painel estava fechado: procura-lo antes de abrir
    o painel nao acharia nada.
    """
    conteiner = pagina.query_selector(CONTEINER_DOS_BOTOES_DE_DOWNLOAD)
    onde = conteiner or pagina
    for candidato in onde.query_selector_all(TIPOS_DE_BOTAO):
        try:
            rotulo = sem_acento_simples(
                candidato.get_attribute("value") or candidato.inner_text() or "")
        except Exception:
            continue
        if rotulo.startswith("download"):
            return candidato
    return None


def rotulo_acessivel(elemento: Any) -> str:
    """O rotulo do elemento, de onde quer que ele venha, em forma comparavel.

    `aria-label` e `title`, nessa ordem, que sao as duas fontes que o gravador
    de telas tambem consulta. Ler so uma delas foi o que parou a corrida de
    23/10/2026: o rotulo estava em `title`.
    """
    for atributo in ("aria-label", "title"):
        try:
            valor = elemento.get_attribute(atributo)
        except Exception:
            continue
        if valor and valor.strip():
            return sem_acento_simples(valor)
    return ""


def achar_o_abridor_do_painel(pagina: Any) -> Optional[Any]:
    """O botao que abre o painel de download dos AUTOS, e nao outro download.

    Igualdade do rotulo primeiro; depois, rotulo que tenha "download" E
    "autos". A segunda palavra nao e enfeite: a mesma tela tem tres icones de
    download, e dois deles ("Download do documento", "Download favoritos")
    trariam uma peca onde o advogado espera o processo.
    """
    candidatos = list(pagina.query_selector_all("a, button"))
    rotulados = [(rotulo_acessivel(c), c) for c in candidatos]
    for rotulo, elemento in rotulados:
        if rotulo == ROTULO_DO_PAINEL_DE_DOWNLOAD:
            return elemento
    for rotulo, elemento in rotulados:
        if "download" in rotulo and PALAVRA_QUE_SEPARA_OS_DOWNLOADS in rotulo:
            return elemento
    return None


def pedir_o_download_dos_autos(
    pagina: Any, guarda: Any, *, de: int, ate: int,
    incluir_movimentos: bool = False, segundos: int = 120,
) -> dict:
    """Abre o painel, preenche a faixa e pede o download. Devolve o que fez.

    NAO decide a faixa: ela vem de quem chama, e sai da linha do tempo. Decidir
    aqui seria o programa escolher o que o advogado baixa.

    A cronologia e CRESCENTE, como o advogado descreveu: do documento mais
    antigo para o mais novo. Isso importa alem do gosto, porque o acervo numera
    as folhas na ordem em que elas entram, e ordem invertida produziria um
    indice em que "fls. 1" e a ultima peca.

    Cada passo confere o proprio efeito antes do seguinte. Painel que nao abre,
    campo que nao aceita o numero e lista sem a opcao pedida param o
    procedimento ANTES do clique final: pedir um download com a faixa errada
    gera um arquivo errado, e descobrir isso custa a espera inteira da geracao.
    """
    from .core.guarda_navegacao import Acao, Permissao
    from .portal import permissao_efemera

    feito: dict = {"faixa": [de, ate], "cronologia": CRESCENTE}

    abridor = achar_o_abridor_do_painel(pagina)
    if abridor is None:
        raise DownloadDoPJeIndisponivel(
            "O botao que abre o painel de download nao esta na tela: nenhum "
            f"clicavel com rotulo {ROTULO_DO_PAINEL_DE_DOWNLOAD!r} em "
            "`aria-label` ou `title`. Nada foi pedido.")

    seletor_do_abridor = seletor_do_elemento(abridor, "abrir-painel-de-download")
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao="painel de download dos autos do PJe, somente leitura",
        conferido_em="execucao atual",
        seletores_clicaveis=(seletor_do_abridor,),
        seletores_preenchiveis=(CAMPO_IDENTIFICADOR_INICIAL,
                                CAMPO_IDENTIFICADOR_FINAL),
    ))
    guarda.pode_executar(Acao.CLICAR, seletor_do_abridor, url=pagina.url)
    abridor.click()
    try:
        pagina.wait_for_selector(CAMPO_IDENTIFICADOR_INICIAL,
                                 timeout=segundos * 1000)
    except Exception:
        raise DownloadDoPJeIndisponivel(
            "O painel abriu sem o campo 'ID a partir de'. Nada foi pedido."
        ) from None

    for seletor, valor, nome in (
            (CAMPO_IDENTIFICADOR_INICIAL, str(de), "ID a partir de"),
            (CAMPO_IDENTIFICADOR_FINAL, str(ate), "Ate")):
        campo = pagina.query_selector(seletor)
        if campo is None:
            raise DownloadDoPJeIndisponivel(
                f"O campo {nome!r} sumiu do painel. Nada foi pedido.")
        guarda.pode_executar(Acao.PREENCHER, seletor, url=pagina.url)
        campo.fill(valor)
        # Conferir o que entrou, e nao supor que entrou. Campo com mascara
        # rejeita o formato EM SILENCIO, e o download sairia com faixa vazia.
        escrito = campo.evaluate("e => (e.value || '').replace(/\\D/g, '')")
        if escrito != valor:
            raise DownloadDoPJeIndisponivel(
                f"O campo {nome!r} ficou com {escrito!r} e nao com {valor!r}. "
                "Nada foi pedido.")

    cronologia = escolher_por_rotulo(pagina, ESCOLHA_DA_CRONOLOGIA, CRESCENTE)
    if cronologia is None:
        raise DownloadDoPJeIndisponivel(
            "A lista 'Cronologia' nao tem a opcao 'Crescente'. Nada foi "
            "pedido: ordem invertida produz um indice em que 'fls. 1' e a "
            "ultima peca.")
    feito["valor_da_cronologia"] = cronologia

    if incluir_movimentos:
        feito["movimentos"] = escolher_por_rotulo(
            pagina, ESCOLHA_DOS_MOVIMENTOS, "sim")

    botao = achar_botao_de_enviar_o_download(pagina)
    if botao is None:
        raise DownloadDoPJeIndisponivel(
            "O botao DOWNLOAD nao foi achado no painel. A faixa ficou "
            "preenchida na tela e nada foi enviado.")
    seletor_do_envio = seletor_do_elemento(botao, "download")
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao="pedir o download dos autos, faixa confirmada",
        conferido_em="execucao atual",
        seletores_clicaveis=(seletor_do_envio,),
    ))
    guarda.pode_executar(Acao.CLICAR, seletor_do_envio, url=pagina.url)
    feito["enviado"] = True
    feito["botao"] = seletor_do_envio
    botao.click()
    return feito


# ==========================================================================
# PERCORRER A LINHA DO TEMPO INTEIRA
#
# A corrida de 23/10/2026 leu 53 eventos e avisou: "pagina 1 de 3". Faltavam
# duas. A tela gravada respondeu COMO se chega a elas, e a resposta nao e
# botao:
#
#   - o conteiner tem a classe `scroll-y`:
#       div#divTimeLine:divEventosTimeLine classe="eventos-timeline scroll-y"
#   - entre os 109 clicaveis da tela NAO ha controle de pagina nenhum. Ha
#     filtro, lupa, atualizar e "Inverter ordenacao", e mais nada;
#   - os itens vao de y=125 a y=6719 dentro de uma janela de 720, e no fim do
#     conteiner ha um `div.col-sm-12 text-center`, que e a marca de
#     carregamento.
#
# Entao a linha do tempo carrega por ROLAGEM, e `paginaAtual` sobe conforme se
# desce. Isso era especulacao minha antes da tela gravada; agora e medida.
# ==========================================================================

# Quantas rolagens no maximo. Teto existe porque a alternativa e um laco que
# nao termina quando o portal muda: tres paginas pediram tres rolagens, e 40
# cobre processo muito maior sem virar espera infinita.
TETO_DE_ROLAGENS = 40

# Quanto esperar o portal trazer a proxima leva, em milissegundos.
ESPERA_DA_PROXIMA_LEVA = 1200

JS_DE_ROLAR_A_LINHA_DO_TEMPO = r"""() => {
  const conteiner = document.querySelector(
    'div[id="divTimeLine:divEventosTimeLine"]');
  if (!conteiner) return null;
  conteiner.scrollTop = conteiner.scrollHeight;
  const numero = (seletor) => {
    const campo = document.querySelector(seletor);
    const lido = parseInt(campo ? (campo.value || '') : '', 10);
    return Number.isNaN(lido) ? null : lido;
  };
  return {
    altura: conteiner.scrollHeight,
    itens: conteiner.querySelectorAll('a').length,
    pagina: numero('input[id="paginaAtual"]'),
    paginas: numero('input[id="totalPaginas"]'),
  };
}"""


def percorrer_a_linha_do_tempo(pagina: Any, *, teto: int = TETO_DE_ROLAGENS,
                               espera: int = ESPERA_DA_PROXIMA_LEVA) -> dict:
    """Rola a linha do tempo ate o fim e devolve o que conseguiu alcancar.

    Devolve `{"paginas", "pagina", "rolagens", "itens", "completa", "aviso"}`.

    `completa` e a resposta que importa, e ela e dita em voz alta: ler SO a
    primeira pagina e achar que se leu o processo e o erro que este percurso
    existe para evitar. Na corrida de 23/10/2026 a primeira pagina trazia 24
    documentos com identificadores de 211055786 a 301359755, e a peticao
    inicial, de identificador 128507266, estava numa pagina seguinte: pedir o
    download com aquela faixa traria os autos pela metade.

    Para quando a pagina atual chega a ultima, ou quando duas rolagens
    seguidas nao trazem item novo. A segunda condicao existe porque
    `paginaAtual` pode nao subir num portal alterado, e sem ela o laco rodaria
    o teto inteiro a cada consulta.
    """
    rolagens = 0
    itens_antes = -1
    ultimo: Optional[dict] = None
    parado = 0
    while rolagens < teto:
        try:
            lido = pagina.evaluate(JS_DE_ROLAR_A_LINHA_DO_TEMPO)
        except Exception as erro:
            return {"paginas": None, "pagina": None, "rolagens": rolagens,
                    "itens": None, "completa": False,
                    "aviso": (f"A rolagem da linha do tempo falhou "
                              f"({type(erro).__name__}). O que foi lido pode "
                              "ser so parte do processo.")}
        if not isinstance(lido, dict):
            return {"paginas": None, "pagina": None, "rolagens": rolagens,
                    "itens": None, "completa": False,
                    "aviso": ("A linha do tempo nao foi encontrada. Isso NAO "
                              "quer dizer que o processo nao tem movimento.")}
        ultimo = lido
        rolagens += 1
        paginas, atual = lido.get("paginas"), lido.get("pagina")
        if paginas and atual and atual >= paginas:
            break
        if lido.get("itens") == itens_antes:
            parado += 1
            if parado >= 2:
                break
        else:
            parado = 0
        itens_antes = lido.get("itens")
        try:
            pagina.wait_for_timeout(espera)
        except Exception:
            pass

    lido = ultimo or {}
    paginas, atual = lido.get("paginas"), lido.get("pagina")
    completa = bool(paginas and atual and atual >= paginas)
    aviso = ""
    if not completa:
        aviso = (f"A rolagem parou na pagina {atual} de {paginas} depois de "
                 f"{rolagens} rolagem(ns). O que foi lido e SO ate ali, e a "
                 "faixa de identificadores NAO cobre o processo inteiro.")
    return {"paginas": paginas, "pagina": atual, "rolagens": rolagens,
            "itens": lido.get("itens"), "completa": completa, "aviso": aviso}


# ==========================================================================
# A LEITURA DE UMA PECA NA TELA, SEM BAIXAR
#
# O adaptador do PJe para o miolo de `captura.py`. Ele responde quatro
# perguntas, e so elas: como chegar a lista de documentos, como achar a peca
# pedida, qual elemento clicar e como saber que abriu. O que vem depois do
# clique e igual em todos os portais e nao mora aqui.
#
# O SELETOR NAO PODE SAIR DO IDENTIFICADOR DO ELEMENTO. A tela traz os itens
# como `divTimeLine:j_id410:0:j_id412:1:j_id423`, e `j_id` e gerado pelo
# JavaServer Faces: muda a cada versao do portal. Clicar por ele funcionaria
# hoje e falharia na proxima atualizacao. O que e estavel e o IDENTIFICADOR DO
# DOCUMENTO, que o portal emite e que aparece tanto no rotulo quanto no
# endereco do link.
# ==========================================================================


def seletor_do_documento(identificador: str, endereco: str = "") -> str:
    """O seletor do link daquele documento, ancorado na linha do tempo.

    Pelo ENDERECO quando ele traz o identificador, que e o caso observado na
    tela de 23/10/2026 (`/1g/doc/312678280`): casar por endereco e mais
    estreito que casar por texto, porque texto de rotulo pode repetir entre
    documentos de mesmo tipo.

    Pelo TEXTO quando nao ha endereco. O rotulo comeca pelo identificador, e
    ele e unico dentro do processo.
    """
    alvo = str(identificador or "").strip()
    if not alvo:
        raise ValueError("Documento sem identificador nao tem seletor.")
    if alvo in (endereco or ""):
        return f'{CONTEINER_DA_LINHA_DO_TEMPO} a[href*="{alvo}"]'
    return f'{CONTEINER_DA_LINHA_DO_TEMPO} a:has-text("{alvo}")'


def escolher_documento(eventos: list, pedido: str = "") -> Optional[dict]:
    """Qual evento da linha do tempo e a peca pedida.

    `pedido` vazio quer dizer o documento MAIS ANTIGO, que e a peticao
    inicial na ordem em que o portal emite os identificadores. Vazio NAO
    significa "qualquer um": significa o primeiro dos autos, que e o que o
    advogado pede quando nao diz qual.

    Tambem aceita o identificador exato. Nao aceita posicao na lista de
    proposito: a lista muda a cada movimento novo, e "o terceiro" de ontem
    nao e o "terceiro" de hoje.
    """
    documentos = [e for e in eventos or [] if e.get("e_documento")
                  and str(e.get("identificador") or "").isdigit()]
    if not documentos:
        return None

    alvo = str(pedido or "").strip()
    if not alvo:
        return min(documentos, key=lambda e: int(e["identificador"]))
    for evento in documentos:
        if str(evento["identificador"]) == alvo:
            return evento
    return None


def alvo_da_peca(eventos: list, pedido: str = "") -> dict:
    """O que o miolo precisa para clicar: seletor, rotulo e identificador.

    Levanta `ConsultaPJeIndisponivel` com o que HA na tela quando o pedido nao
    casa. Recusa muda sem a lista do que existe manda o advogado adivinhar, e
    adivinhar aqui custa outra autenticacao.
    """
    escolhido = escolher_documento(eventos, pedido)
    if escolhido is None:
        havia = [str(e.get("identificador")) for e in eventos or []
                 if e.get("e_documento")][:12]
        if not havia:
            raise ConsultaPJeIndisponivel(
                "A linha do tempo nao trouxe documento nenhum para ler.")
        raise ConsultaPJeIndisponivel(
            f"Nao ha documento {pedido!r} nesta linha do tempo. "
            f"Ha, entre outros: {', '.join(havia)}.")
    return {
        "identificador": str(escolhido["identificador"]),
        "rotulo": escolhido.get("descricao") or "",
        "data": escolhido.get("data"),
        "seletor": seletor_do_documento(escolhido["identificador"],
                                        escolhido.get("endereco") or ""),
    }


def ler_peca_dos_autos(aba: Any, guarda: Any, *, peca: str = "",
                       contexto: Any = None, estado: Any = None,
                       solicitante: Optional[str] = None,
                       tribunal: str = "", sistema: str = "pje",
                       numero: str = "", ocr: bool = True,
                       segundos: int = 20) -> dict:
    """Le UMA peca dos autos ja abertos, sem baixar e sem gravar arquivo.

    Recebe a ABA DOS AUTOS, que `abrir_processo` devolve depois do aceite
    expresso do aviso de responsabilidade. Nao autentica, nao busca processo e
    nao aceita termo nenhum: tudo isso aconteceu antes, por ato do advogado.

    `contexto` e o contexto do navegador. No PJe a peca pode abrir em OUTRA
    aba, e a interceptacao instalada so na aba atual nasceria sem valer onde
    importa. Quando vier, e nele que o miolo escuta.

    ROLA ANTES DE ESCOLHER. A linha do tempo carrega por rolagem, e a peticao
    inicial costuma estar nas levas seguintes: na corrida de 23/10/2026 a
    primeira pagina trazia de 211055786 a 301359755, e a inicial, 128507266,
    estava depois. Escolher sem rolar pegaria "a mais antiga" de uma lista
    incompleta, que e pior que recusar.
    """
    from .captura import ler_peca_na_tela
    from .core.guarda_navegacao import Permissao

    percurso = percorrer_a_linha_do_tempo(aba)
    linha = ler_a_linha_do_tempo(aba)
    if linha.get("aviso"):
        return {"erro": linha["aviso"]}

    alvo = alvo_da_peca(linha.get("eventos") or [], peca)

    # A TRAVA PRECISA NOMEAR O ALVO. Sem esta permissao o clique e recusado, e
    # com razao: o padrao e negar, e so passa o seletor que uma tela conferida
    # nomeou. Ela e estreita de proposito, valendo para esta tela e para este
    # documento, e nao para a lista inteira.
    endereco_da_aba = getattr(aba, "url", "") or ""
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_do_endereco(endereco_da_aba),
        descricao=f"leitura da peca {alvo['identificador']} na tela",
        conferido_em="execucao atual",
        seletores_clicaveis=(alvo["seletor"],),
    ))

    lido = ler_peca_na_tela(
        aba, guarda, clicar=lambda: aba.click(alvo["seletor"]),
        onde=contexto, estado=estado, solicitante=solicitante,
        tribunal=tribunal, sistema=sistema, numero=numero,
        peca=alvo["identificador"], ocr=ocr, segundos=segundos)

    lido["peca"] = alvo["identificador"]
    lido["rotulo"] = alvo["rotulo"]
    lido["data"] = alvo.get("data")
    lido["linha_do_tempo_completa"] = bool(percurso.get("completa"))
    if not percurso.get("completa"):
        # DITO EM VOZ ALTA. Lista incompleta muda o significado de "a mais
        # antiga", e quem le precisa saber que a escolha saiu de uma parte.
        lido["aviso_do_percurso"] = (
            "A linha do tempo nao foi percorrida ate o fim: "
            f"{percurso.get('aviso') or 'o portal parou de trazer levas novas'}.")
    return lido


def permissao_do_endereco(endereco: str) -> str:
    """O padrao que casa SO esta tela, e nao o portal inteiro.

    Sem ancora, uma permissao de documento casaria qualquer endereco do portal
    e liberaria clique que ninguem conferiu.
    """
    if not endereco:
        # Sem endereco nao da para ancorar, e um padrao que casa tudo seria o
        # oposto do que esta funcao existe para fazer.
        raise ConsultaPJeIndisponivel(
            "A aba dos autos nao informou endereco, entao nao da para "
            "autorizar o clique so nela.")
    base = endereco.split("?")[0]
    return f"^{re.escape(base)}"
