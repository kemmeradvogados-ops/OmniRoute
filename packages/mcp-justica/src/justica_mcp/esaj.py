"""Consulta de processo no e-SAJ do Tribunal de Justica de Sao Paulo.

Conferido em campo em 21 de setembro de 2026, com a sessao autenticada.

O e-SAJ nao tem a barra de busca rapida do eproc. Tem duas telas de consulta,
uma por grau, e elas pedem o numero PARTIDO em dois campos, como os proprios
rotulos dizem: "Informe os treze primeiros digitos" e "Informe os quatro
ultimos digitos". Os treze primeiros sao sequencial, digito verificador e ano;
os quatro ultimos sao a unidade de origem. O trecho `J.TR` fica num campo
desabilitado, porque o portal ja sabe que tribunal e.

Qual das duas telas usar sai do proprio numero, pelo grau (origem `0000` e
segundo grau). Consultar no grau errado devolve "nao encontrado", que se
confunde com processo inexistente.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional

from .core.cnj import NumeroCNJ


@dataclass(frozen=True)
class TelaConsulta:
    grau: int
    url: str
    campo_numero: str
    campo_origem: str
    radio_unificado: str
    botao_consultar: str
    formulario: str


# Os dois graus tem formulario e botao com nomes diferentes, e so isso: os
# campos do numero se chamam igual nos dois.
PRIMEIRO_GRAU = TelaConsulta(
    grau=1,
    url="https://esaj.tjsp.jus.br/cpopg/open.do",
    campo_numero="#numeroDigitoAnoUnificado",
    campo_origem="#foroNumeroUnificado",
    radio_unificado="#radioNumeroUnificado",
    botao_consultar="#botaoConsultarProcessos",
    formulario="formConsulta",
)

SEGUNDO_GRAU = TelaConsulta(
    grau=2,
    url="https://esaj.tjsp.jus.br/cposg/open.do",
    campo_numero="#numeroDigitoAnoUnificado",
    campo_origem="#foroNumeroUnificado",
    radio_unificado="#radioNumeroUnificado",
    botao_consultar="#pbConsultar",
    formulario="formularioConsulta",
)


def tela_para(numero: NumeroCNJ) -> TelaConsulta:
    """A tela sai do grau, e o grau sai do numero. Ninguem precisa informar."""
    return SEGUNDO_GRAU if numero.grau == 2 else PRIMEIRO_GRAU


def partes_do_numero(numero: NumeroCNJ) -> tuple[str, str]:
    """Devolve (treze primeiros, quatro ultimos), no formato que o campo mostra.

    O campo tem mascara. Preencher com digitos crus deixaria o valor sem os
    separadores que a mascara produziria, e o portal recusa ou busca errado.
    Por isso vai formatado, e quem chama confere o que ficou no campo.
    """
    treze = f"{numero.sequencial}-{numero.digito_verificador}.{numero.ano}"
    return treze, numero.origem


class ConsultaESAJIndisponivel(RuntimeError):
    pass


def buscar(pagina: Any, guarda: Any, numero: NumeroCNJ, segundos: int) -> TelaConsulta:
    """Abre a tela do grau certo, preenche o numero e consulta.

    Toda a autorizacao e estreita de proposito: vale para a tela de consulta
    daquele grau, libera os dois campos do numero e o botao Consultar, e nada
    mais. A tela tem links de peticionamento e de certidao ao lado; nenhum
    deles entra na lista.
    """
    from .core.guarda_navegacao import Acao, Permissao
    from .portal import (
        _assentar, elemento_visivel, permissao_de_origem, permissao_efemera,
    )

    tela = tela_para(numero)
    treze, quatro = partes_do_numero(numero)

    # A tela de consulta e outro caminho do MESMO portal onde a sessao foi
    # aberta. Sem esta autorizacao a trava barra a navegacao, e barra com razao:
    # o padrao e negar. A de origem libera navegar dentro do portal e NADA mais,
    # nenhum clique, nenhum preenchimento; esses vem da permissao estreita
    # acrescentada depois, ja na tela certa.
    guarda.permissoes.append(permissao_de_origem(
        pagina.url, "telas de consulta do mesmo portal"
    ))
    guarda.avaliar(Acao.NAVEGAR, tela.url, url=tela.url).exigir()
    pagina.goto(tela.url, timeout=segundos * 1000, wait_until="domcontentloaded")
    _assentar(pagina, segundos)

    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao=f"consulta de processo no e-SAJ, {tela.grau}o grau",
        conferido_em="execucao atual",
        seletores_clicaveis=(tela.botao_consultar,),
        seletores_preenchiveis=(tela.campo_numero, tela.campo_origem),
    ))

    for seletor, valor, rotulo in (
        (tela.campo_numero, treze, "treze primeiros digitos"),
        (tela.campo_origem, quatro, "quatro ultimos digitos"),
    ):
        campo = elemento_visivel(pagina, seletor)
        if campo is None:
            raise ConsultaESAJIndisponivel(
                f"Campo de {rotulo} nao encontrado ({seletor}). A tela mudou; "
                "rode o reconhecimento de novo antes de insistir."
            )
        guarda.pode_executar(Acao.PREENCHER, seletor, url=pagina.url)
        campo.click()
        campo.fill(valor)
        # O campo tem mascara: preencher nao garante que o valor ficou. Conferir
        # evita consultar numero diferente do pedido, que devolveria o processo
        # errado sem nada indicar o engano.
        ficou = campo.evaluate("e => e.value || ''")
        if ficou.replace(" ", "") != valor.replace(" ", ""):
            raise ConsultaESAJIndisponivel(
                f"O campo de {rotulo} ficou com {ficou!r} em vez de {valor!r}. "
                "Nada foi consultado, para nao buscar processo errado."
            )

    guarda.pode_executar(Acao.CLICAR, tela.botao_consultar, url=pagina.url)
    botao = elemento_visivel(pagina, tela.botao_consultar)
    if botao is None:
        raise ConsultaESAJIndisponivel(
            f"Botao Consultar nao encontrado ({tela.botao_consultar})."
        )
    botao.click()
    try:
        pagina.wait_for_load_state("networkidle", timeout=segundos * 1000)
    except Exception:
        pass
    _assentar(pagina, segundos)
    return tela


# Identificadores conferidos em campo em 22 de setembro de 2026, na pagina do
# processo do primeiro grau. Cada um foi visto no relato de estrutura, nenhum
# foi suposto.
DADOS_PRINCIPAIS = {
    "numero": "#numeroProcesso",
    "classe": "#classeProcesso",
    "assunto": "#assuntoProcesso",
    "foro": "#foroProcesso",
    "vara": "#varaProcesso",
    "juiz": "#juizProcesso",
    "distribuicao": "#dataHoraDistribuicaoProcesso",
    "controle": "#numeroControleProcesso",
    "area": "#areaProcesso",
    "valor_da_acao": "#valorAcaoProcesso",
}

TABELA_TODAS_PARTES = "#tableTodasPartes"
TABELA_PARTES_PRINCIPAIS = "#tablePartesPrincipais"
CONTAINER_MOVIMENTACOES = "#containerMovimentacoes"
LINK_EXPANDIR_MOVIMENTACOES = "#btnExibirMovimentacoes"

# O operador informou em 22 de setembro de 2026: na secao de andamentos e
# preciso clicar na palavra "mais". O identificador conhecido some depois de uma
# expansao e o historico continuava parando em cinco linhas, entao ele nao e o
# unico controle. A palavra e o que o operador ve; o identificador e o que a
# pagina declara. Tentar os dois, nesta ordem, cobre os dois mundos sem supor
# qual deles o portal usa em cada tela.
CANDIDATOS_EXPANDIR = (
    LINK_EXPANDIR_MOVIMENTACOES,
)

# Fotografado pelo operador em 22 de setembro de 2026, e e o que explica a
# instabilidade: a pagina tem VARIOS "Mais". Um no cabecalho, um em PARTES DO
# PROCESSO, e o de MOVIMENTACOES, que so aparece abaixo da lista. Pegar o
# primeiro que casasse podia clicar em qualquer um dos outros, e por isso a
# mesma consulta trouxe 50, 48, 20 e 5.
#
# O de movimentacoes e reconhecido pela POSICAO: e o que esta abaixo da secao de
# movimentacoes. Posicao e verificavel; "o primeiro" nao era.
TEXTO_MAIS = 'text="Mais"'
TEXTO_RECOLHER = 'text="Recolher"'


def _abaixo_da_secao(pagina: Any, seletor_texto: str, ancora: str) -> Optional[Any]:
    """O elemento com esse texto que esta ABAIXO da ancora na tela."""
    try:
        referencia = pagina.query_selector(ancora)
        caixa_ref = referencia.bounding_box() if referencia is not None else None
    except Exception:
        caixa_ref = None
    if caixa_ref is None:
        return None
    limite = caixa_ref["y"]
    melhor = None
    melhor_y = None
    try:
        candidatos = pagina.query_selector_all(seletor_texto)
    except Exception:
        return None
    for el in candidatos:
        try:
            if not el.is_visible():
                continue
            caixa = el.bounding_box()
        except Exception:
            continue
        if caixa is None or caixa["y"] <= limite:
            continue
        # O mais PROXIMO abaixo: secoes seguintes, como PETICOES DIVERSAS, tem
        # os seus proprios "Mais", e eles ficam ainda mais abaixo.
        if melhor_y is None or caixa["y"] < melhor_y:
            melhor, melhor_y = el, caixa["y"]
    return melhor


def movimentacoes_totalmente_expandidas(pagina: Any) -> bool:
    """Verdadeiro quando o "Mais" das movimentacoes virou "Recolher".

    Condicao de parada informada pelo operador e visivel na terceira foto. Nao
    e o botao sumir: e a palavra trocar. Esperar o sumico fazia o laco continuar
    clicando noutros "Mais" da pagina.
    """
    return _abaixo_da_secao(pagina, TEXTO_RECOLHER, CONTAINER_MOVIMENTACOES) is not None
LINK_PASTA_DIGITAL = "#linkPasta"


def _texto(pagina: Any, seletor: str) -> Optional[str]:
    """Texto de um elemento, ou None. Nunca levanta: pagina de processo varia.

    Processo de execucao fiscal tem tabela de certidao de divida ativa que
    processo de conhecimento nao tem; processo sem juiz designado nao tem o
    campo do juiz. Faltar e normal, e faltar nao pode derrubar a extracao do
    resto.
    """
    try:
        el = pagina.query_selector(seletor)
        if el is None:
            return None
        return " ".join((el.inner_text() or "").split()) or None
    except Exception:
        return None


def extrair_dados_principais(pagina: Any) -> dict[str, Optional[str]]:
    return {nome: _texto(pagina, seletor) for nome, seletor in DADOS_PRINCIPAIS.items()}


def extrair_partes(pagina: Any) -> list[dict[str, str]]:
    """Partes do processo, da tabela completa quando ela existe.

    O e-SAJ mostra duas: as principais e todas. A completa e superconjunto da
    outra, entao usa-la evita perder o polo passivo de processo com varias
    partes. Sem ela, cai na de principais em vez de devolver nada.

    Cada linha tem duas colunas: o polo e o nome, e o nome vem com os
    advogados no mesmo bloco, separados por quebra de linha.
    """
    for seletor in (TABELA_TODAS_PARTES, TABELA_PARTES_PRINCIPAIS):
        try:
            tabela = pagina.query_selector(seletor)
        except Exception:
            tabela = None
        if tabela is None:
            continue
        partes: list[dict[str, str]] = []
        try:
            linhas = tabela.query_selector_all("tr")
        except Exception:
            continue
        for linha in linhas:
            try:
                celulas = linha.query_selector_all("td")
            except Exception:
                continue
            if len(celulas) < 2:
                continue
            polo = " ".join((celulas[0].inner_text() or "").split()).rstrip(":")
            bruto = (celulas[1].inner_text() or "").strip()
            if not bruto:
                continue
            pedacos = [p.strip() for p in bruto.splitlines() if p.strip()]
            partes.append({
                "polo": polo,
                "nome": pedacos[0] if pedacos else "",
                # Advogados vem no mesmo bloco, depois do nome. Guardar cru
                # evita inventar estrutura que a pagina nao declara.
                "representantes": pedacos[1:],
            })
        if partes:
            return partes
    return []


DATA_BRASILEIRA = re.compile(r"^\s*\d{2}/\d{2}/\d{4}\s*$")


def _linhas_com_cara_de_movimentacao(elemento: Any) -> list[dict[str, str]]:
    """Le as linhas cuja PRIMEIRA celula e uma data no formato brasileiro.

    Reconhecer pelo formato do dado, e nao por identificador, e o que permite
    achar a tabela de movimentacoes do e-SAJ sem inventar seletor: ela nao tem
    identificador proprio, e o container que tem esta vazio ate alguem acionar
    "exibir mais". Uma data na primeira celula e evidencia; um seletor
    adivinhado nao e.
    """
    achadas: list[dict[str, str]] = []
    try:
        linhas = elemento.query_selector_all("tr")
    except Exception:
        return achadas
    for linha in linhas:
        try:
            celulas = linha.query_selector_all("td")
        except Exception:
            continue
        if len(celulas) < 2:
            continue
        data = " ".join((celulas[0].inner_text() or "").split())
        if not DATA_BRASILEIRA.match(data):
            continue
        descricao = " ".join((celulas[-1].inner_text() or "").split())
        if not descricao:
            continue
        achadas.append({"data": data, "descricao": descricao})
    return achadas


def extrair_movimentacoes_com_origem(pagina: Any) -> tuple[list[dict[str, str]], str]:
    """Devolve o MAIOR conjunto de linhas com data, e de onde ele veio.

    Pegar o primeiro conjunto que aparecesse era instavel, e a instabilidade
    apareceu em campo: a mesma consulta trouxe 50, depois 48, depois 5. O
    `div#containerMovimentacoes` guarda so as ultimas, e a lista completa nasce
    noutra tabela quando a pessoa expande. Parando no primeiro, o laco de
    expansao via o numero travado em cinco e concluia "parou de crescer" com
    quarenta e tantas linhas ja na tela.

    O maior conjunto e o historico: a pagina tem outras tabelas com data
    (peticoes, incidentes, audiencias) e todas sao pequenas. A origem continua
    sendo relatada, porque "o maior" e uma boa aposta e nao uma declaracao da
    pagina.
    """
    candidatos: list[tuple[list[dict[str, str]], str]] = []

    try:
        container = pagina.query_selector(CONTAINER_MOVIMENTACOES)
    except Exception:
        container = None
    if container is not None:
        do_container = _linhas_com_cara_de_movimentacao(container)
        if do_container:
            candidatos.append((do_container, "container"))

    try:
        tabelas = pagina.query_selector_all("table")
    except Exception:
        tabelas = []
    for tabela in tabelas:
        achadas = _linhas_com_cara_de_movimentacao(tabela)
        if achadas:
            candidatos.append((achadas, "varredura"))

    if not candidatos:
        return [], "nenhuma"
    # Empate fica com o container, que e o lugar declarado.
    candidatos.sort(key=lambda par: (len(par[0]), par[1] == "container"), reverse=True)
    return candidatos[0]


def extrair_movimentacoes(pagina: Any) -> list[dict[str, str]]:
    return extrair_movimentacoes_com_origem(pagina)[0]


def lista_de_movimentacoes_esta_completa(pagina: Any) -> bool:
    """Falso quando a pagina ainda oferece "exibir mais movimentacoes".

    O e-SAJ mostra so as ultimas e guarda o resto atras de um link. Entregar a
    lista parcial como se fosse completa faria o advogado concluir que nao ha
    andamento anterior, que e pior que nao entregar nada.
    """
    try:
        return pagina.query_selector(LINK_EXPANDIR_MOVIMENTACOES) is None
    except Exception:
        return True


def link_da_pasta_digital(pagina: Any) -> Optional[str]:
    """Endereco da integra. Ao contrario do eproc, aqui ela tem endereco
    proprio, entao a copia nao precisa de clique."""
    try:
        el = pagina.query_selector(LINK_PASTA_DIGITAL)
        return el.get_attribute("href") if el is not None else None
    except Exception:
        return None


def extrair(pagina: Any) -> dict[str, Any]:
    movimentacoes, origem = extrair_movimentacoes_com_origem(pagina)
    return {
        "principais": extrair_dados_principais(pagina),
        "partes": extrair_partes(pagina),
        "movimentacoes": movimentacoes,
        "movimentacoes_origem": origem,
        "movimentacoes_completas": lista_de_movimentacoes_esta_completa(pagina),
        "pasta_digital": link_da_pasta_digital(pagina),
        "totais": {
            "partes": len(extrair_partes(pagina)),
            "movimentacoes": len(movimentacoes),
        },
    }


# Teto do laco de expansao. Nao e desconfianca do portal: e a diferenca entre
# parar e ficar clicando para sempre se o botao nao sumir por algum motivo que
# nao previmos. Trinta cobre processo longo com folga.
MAXIMO_DE_EXPANSOES = 30


def expandir_movimentacoes_ate_o_fim(
    pagina: Any, guarda: Any, segundos: int, contar=None
) -> dict[str, Any]:
    """Aciona "exibir mais movimentacoes" ATE a opcao sumir.

    Uma expansao so trazia um pedaco: conferido em campo em 22 de setembro de
    2026, o processo tinha mais historico do que uma rodada revelava, e entregar
    o pedaco como se fosse o todo faria o advogado concluir que nao ha andamento
    anterior.

    Para por tres motivos, e os tres importam:

    - o botao sumiu, que e o fim normal;
    - o numero de linhas parou de crescer, o que significa que clicar de novo
      nao traz nada e so gasta tempo;
    - o teto foi atingido, que e a protecao contra um laco sem fim.
    """
    expansoes = 0
    antes_do_laco = contar(pagina) if contar else None
    while expansoes < MAXIMO_DE_EXPANSOES:
        if not expandir_movimentacoes(pagina, guarda, segundos):
            return {"expansoes": expansoes, "motivo": "botao sumiu"}
        expansoes += 1
        if contar is not None:
            # A pagina monta as linhas novas depois de a rede sossegar, entao
            # contar imediatamente via o numero antigo e o laco concluia "parou
            # de crescer" cedo demais. Em campo isso deixou o historico em cinco
            # linhas quando havia quase cinquenta.
            try:
                pagina.wait_for_timeout(1500)
            except Exception:
                pass
            agora = contar(pagina)
            if antes_do_laco is not None and agora <= antes_do_laco:
                # Uma rodada sem crescer pode ser lentidao. Duas seguidas e o
                # fim de verdade.
                try:
                    pagina.wait_for_timeout(2500)
                except Exception:
                    pass
                if contar(pagina) <= antes_do_laco:
                    return {"expansoes": expansoes, "motivo": "parou de crescer"}
            antes_do_laco = max(agora, contar(pagina))
    return {"expansoes": expansoes, "motivo": "teto de expansoes atingido"}


def expandir_movimentacoes(pagina: Any, guarda: Any, segundos: int) -> bool:
    """Aciona "exibir mais movimentacoes". Autorizado pelo operador em 22/09/2026.

    O historico verdadeiro do e-SAJ so existe depois deste clique: o container
    nomeado vem vazio e o portal so o preenche aqui. Sem isso a consulta entrega
    o que achar numa tabela anonima, e o advogado le como historico o que talvez
    nao seja.

    A autorizacao e nominal e efemera, do mesmo feitio da copia integral do
    eproc: vale para ESTE seletor, nesta tela, nesta execucao. Nao alarga nada,
    e em especial nao alcanca `#botaoConfirmarRebebimentoIntimacao`, que mora na
    mesma pagina e continua barrado pelo termo de risco, que e conferido antes
    de qualquer lista.

    Devolve True quando clicou.
    """
    from .core.guarda_navegacao import Acao, Permissao
    from .portal import _assentar, elemento_visivel, permissao_efemera

    if movimentacoes_totalmente_expandidas(pagina):
        return False

    seletor = None
    botao = None
    for candidato in CANDIDATOS_EXPANDIR:
        botao = elemento_visivel(pagina, candidato)
        if botao is not None:
            seletor = candidato
            break
    if botao is None:
        # O "Mais" das movimentacoes, reconhecido pela posicao. Nao ha
        # identificador conhecido para ele, e o texto sozinho pega o do
        # cabecalho ou o das partes.
        botao = _abaixo_da_secao(pagina, TEXTO_MAIS, CONTAINER_MOVIMENTACOES)
        seletor = f'{TEXTO_MAIS} (abaixo de {CONTAINER_MOVIMENTACOES})'
    if botao is None:
        return False
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao=f"exibir mais movimentacoes ({seletor}), autorizado pelo operador",
        conferido_em="execucao atual",
        seletores_clicaveis=(seletor,),
    ))
    guarda.pode_executar(Acao.CLICAR, seletor, url=pagina.url)
    botao.click()
    try:
        pagina.wait_for_load_state("networkidle", timeout=segundos * 1000)
    except Exception:
        pass
    _assentar(pagina, segundos)
    return True


def _pistas_do_visualizador(corpo: bytes, teto: int = 14) -> list[str]:
    """Enderecos e nomes de formulario achados numa pagina de passagem.

    O padrao mais util e o ultimo: QUALQUER endereco entre aspas. A primeira
    versao procurava `action`, `src`, `href` e `location`, e nao achou nada na
    pagina real do e-SAJ, porque ela usa `window.open`, que nao casa com nenhum
    deles. Procurar pela forma do endereco, e nao pelo nome do atributo que o
    carrega, cobre `window.open`, `document.location`, `top.location` e o que
    mais o portal inventar.

    So estrutura: endereco, nome de campo, nome de formulario. Nao devolve
    texto livre, porque o relato e colado em conversa e a promessa do projeto e
    que nenhum dado de processo apareca nele.
    """
    try:
        texto = corpo.decode("utf-8", errors="replace")
    except Exception:
        return []
    achados: list[str] = []
    padroes = (
        (r'action=["\']([^"\']+)', "action"),
        (r'name=["\']([^"\']+)', "campo"),
        (r'["\']((?:https?://|/)[^"\'\s]{1,200})["\']', "endereco"),
    )
    for padrao, rotulo in padroes:
        try:
            encontrados = re.findall(padrao, texto)
        except Exception:
            continue
        for achado in encontrados[:teto]:
            linha = f"{rotulo}: {achado[:130]}"
            if linha not in achados:
                achados.append(linha)
    return achados[:teto * 2]


def copiar_pasta_digital(pagina: Any, guarda: Any, destino: Any, chave: str,
                         segundos: int) -> dict[str, Any]:
    """Tenta copiar a integra pelo endereco da pasta digital.

    Diferenca importante em relacao ao eproc: aqui a integra TEM endereco
    proprio (`/cpopg/abrirPastaDigital.do?processo.codigo=...`), entao a copia
    nao precisa de clique. Buscar pelo endereco nao clica, nao navega e nao muda
    a pagina, que e o padrao deste projeto desde a Fase 2.

    A pasta digital e outra aplicacao do portal (`/pastadigital/`), e o que ela
    devolve nunca foi visto. Por isso este passo tem dois desfechos honestos:
    ou vem arquivo e ele e gravado, ou nao vem e o comando RELATA o que
    encontrou, para o download real ser escrito depois de conferido. Nao ha
    terceiro desfecho em que se finge que deu certo.
    """
    from pathlib import Path

    from .core.guarda_navegacao import Acao
    from .portal import permissao_de_origem

    endereco = link_da_pasta_digital(pagina)
    if not endereco:
        return {"situacao": "sem_link", "detalhe": "A pagina nao traz link de pasta digital."}

    absoluto = endereco if endereco.startswith("http") else (
        f"{pagina.url.split('/cpopg')[0]}{endereco}"
        if endereco.startswith("/") else endereco
    )

    guarda.permissoes.append(permissao_de_origem(
        pagina.url, "pasta digital, mesma origem do portal"
    ))
    decisao = guarda.avaliar(Acao.BAIXAR, absoluto, url=absoluto)
    if not decisao.permitido:
        return {"situacao": "barrado", "detalhe": decisao.motivo}

    try:
        resposta = pagina.context.request.get(absoluto, timeout=segundos * 1000)
    except Exception as exc:
        return {"situacao": "falhou", "detalhe": f"{type(exc).__name__}: {exc}"}

    try:
        tipo = (resposta.headers or {}).get("content-type", "")
        corpo = resposta.body()
    except Exception as exc:
        return {"situacao": "falhou", "detalhe": f"{type(exc).__name__}: {exc}"}

    if "pdf" not in tipo.lower():
        # Nao e arquivo: e a tela do visualizador. Conferido em campo em 22 de
        # setembro de 2026: `text/html`, 948 bytes. Esse tamanho nao comporta
        # uma tela de verdade, entao e pagina de passagem, que redireciona ou
        # monta o visualizador por script.
        #
        # O corpo e pequeno e NAO contem dado de processo: e andaime. Relatar
        # os enderecos que ele carrega e o que permite escrever o download real
        # sem adivinhar, e e a mesma disciplina do resto do projeto.
        return {
            "situacao": "nao_e_arquivo",
            "detalhe": f"content-type {tipo!r}, {len(corpo)} bytes. "
                       "Tela de passagem, nao o PDF.",
            "endereco": absoluto,
            "pistas": _pistas_do_visualizador(corpo),
        }

    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    arquivo = destino / f"integra-{chave}.pdf"
    arquivo.write_bytes(corpo)
    return {"situacao": "gravada", "arquivo": str(arquivo), "bytes": len(corpo)}


# A pagina de passagem carrega o endereco real da pasta, com um `ticket` que so
# o portal emite, por sessao e por processo. Montar esse endereco e impossivel
# por definicao, e por isso ele e LIDO de onde o portal o pos.
CAMINHO_DA_PASTA = "/pastadigital/"


def endereco_real_da_pasta(corpo: bytes) -> Optional[str]:
    """Extrai, da pagina de passagem, o endereco que ela abriria.

    O operador perguntou em 22 de setembro de 2026 como resolver o endereco
    variar por processo. Nao se resolve construindo: ele traz um `ticket` de
    sessao que so o portal emite. Resolve-se LENDO, porque a pagina de passagem
    existe exatamente para carrega-lo.
    """
    for pista in _pistas_do_visualizador(corpo, teto=40):
        rotulo, _, valor = pista.partition(": ")
        if rotulo == "endereco" and CAMINHO_DA_PASTA in valor:
            return valor
    return None


def abrir_pasta_digital(pagina: Any, guarda: Any, segundos: int) -> list[Any]:
    """Abre a janela dos autos e devolve TODAS as abas que sobraram abertas.

    Conferido em campo em 22 de setembro de 2026: a aba que eu abro MORRE. O
    endereco da pasta digital devolve 954 bytes de `text/html`, que e pagina de
    passagem: ela abre outra janela e se encerra. Ler a aba que eu abri dava
    `TargetClosedError`, e o relato vinha vazio.

    Por isso o que interessa nao e a aba aberta aqui, e sim as que existirem
    depois. Sao coletadas por diferenca com as de antes, e as fechadas ficam de
    fora. Devolver lista, e nao uma aba, evita supor que ela abre exatamente
    uma.
    """
    from .core.guarda_navegacao import Acao
    from .portal import _assentar, permissao_de_origem

    endereco = link_da_pasta_digital(pagina)
    if not endereco:
        return []
    absoluto = endereco if endereco.startswith("http") else (
        f"{pagina.url.split('/cpopg')[0]}{endereco}"
        if endereco.startswith("/") else endereco
    )
    guarda.permissoes.append(permissao_de_origem(
        pagina.url, "janela dos autos, mesma origem do portal"
    ))
    guarda.avaliar(Acao.NAVEGAR, absoluto, url=absoluto).exigir()

    contexto = pagina.context
    try:
        antes = set(contexto.pages)
    except Exception:
        antes = {pagina}

    # Le a pagina de passagem e pega dela o endereco real, com o ticket. Abrir
    # a de passagem e torcer para o script rodar deixava a aba vazia: conferido
    # em campo, titulo vazio e zero elementos.
    destino = absoluto
    try:
        resposta = contexto.request.get(absoluto, timeout=segundos * 1000)
        # O endereco real aparece de dois jeitos, e o primeiro so foi percebido
        # em campo em 22 de setembro de 2026: a pagina de passagem REDIRECIONA,
        # e a requisicao segue o redirecionamento sozinha. O corpo que chega ja
        # e o do destino, e por isso procurar o endereco dentro dele nao achava
        # nada. Quem sabe onde parou e a RESPOSTA.
        achado = None
        try:
            parou_em = getattr(resposta, "url", "") or ""
            if CAMINHO_DA_PASTA in parou_em:
                achado = parou_em
        except Exception:
            pass
        if achado is None:
            achado = endereco_real_da_pasta(resposta.body())
        if achado:
            destino = achado if achado.startswith("http") else (
                f"{pagina.url.split('/cpopg')[0]}{achado}"
            )
            guarda.avaliar(Acao.NAVEGAR, destino, url=destino).exigir()
    except Exception:
        # Sem o endereco real, segue com o de passagem: e pior, mas nao e nada.
        pass

    aba = contexto.new_page()
    try:
        aba.goto(destino, timeout=segundos * 1000, wait_until="domcontentloaded")
    except Exception:
        # A propria navegacao pode morrer se a pagina se encerrar durante ela.
        pass
    # A janela filha nao nasce instantaneamente: sem esta pausa a coleta
    # acontece antes de ela existir e o relato volta vazio de novo.
    try:
        pagina.wait_for_timeout(3000)
    except Exception:
        pass

    novas: list[Any] = []
    try:
        for p in contexto.pages:
            if p in antes or p is pagina:
                continue
            try:
                if p.is_closed():
                    continue
            except Exception:
                continue
            novas.append(p)
    except Exception:
        return []

    for p in novas:
        try:
            _assentar(p, segundos)
        except Exception:
            continue
    return novas


# Sequencia descrita pelo operador em 22 de setembro de 2026, com as telas
# fotografadas: "Visualizar autos" abre a Pasta Digital; la se marca "Todas",
# clica em "Baixar PDF", escolhe "Arquivo unico" e confirma em "Continuar".
#
# Os alvos sao TEXTOS, e nao identificadores, porque foi o texto que o operador
# viu e informou. O mesmo caminho resolveu a palavra "Mais" nas movimentacoes,
# depois de o identificador conhecido falhar.
BOTAO_VISUALIZAR_AUTOS = "#linkPasta"

# O BOTAO DOS AUTOS MUDA DE GRAU PARA GRAU, e isso so apareceu em 30/11/2026,
# medindo a pagina publica de segundo grau: la o botao "Visualizar autos" e
# `#pbVisualizarAutos`, e `#linkPasta` NAO EXISTE.
#
# O codigo conhecia so `#linkPasta`, visto no primeiro grau em setembro.
# Procurar um identificador que a tela nao tem explica, sem nenhuma suposicao
# adicional, por que a Pasta Digital nunca foi alcancada no segundo grau.
#
# Mesmo arranjo que a barra da Pasta Digital ja usa desde 22/09/2026: o
# identificador declarado primeiro, o texto como rede. E o texto fica por
# ultimo porque ele e o menos preciso, nao o mais.
CANDIDATOS_DOS_AUTOS = (
    "#linkPasta",            # primeiro grau, conferido em 22/09/2026
    "#pbVisualizarAutos",    # segundo grau, medido em 30/11/2026
    'text="Visualizar autos"',
)

# Conferido em campo em 22 de setembro de 2026, no relato da propria Pasta
# Digital. Os botoes da barra inferior NAO tem texto: sao icones, e o relato os
# mostrou com `texto=''`. Por isso os seletores por texto nao achavam nada,
# embora o operador visse as palavras na tela: o que ele le e a legenda ao lado
# do icone, nao o conteudo do botao.
#
# Cada passo aceita varios candidatos, com o identificador primeiro. E o mesmo
# arranjo que resolveu a palavra "Mais": o declarado tem precedencia, e o texto
# fica como rede, para o caso de o portal mudar os identificadores.
MARCAR_TODAS = ("#selecionarButton", 'text="Todas"')
BAIXAR_PDF = ("#salvarButton", 'text="Baixar PDF"')
ARQUIVO_UNICO = ('text="Arquivo único"', 'text="Arquivo unico"')
CONFIRMAR_DOWNLOAD = ('text="Continuar"', "#btnContinuar")

# Conferido em campo em 22 de setembro de 2026, no relato da Pasta Digital
# apos o "Continuar": o portal NAO entrega o arquivo na hora. Ele abre o
# `#popupGerarDocumento`, monta o PDF em segundo plano e so entao mostra
# "Salvar o documento". Numa execucao anterior o arquivo veio direto, porque o
# portal ja o tinha montado: por isso o codigo precisa aceitar os dois casos.
ESCOLHER_AGUARDAR = ("#radioAguardar",)
CONFIRMAR_AGUARDAR = ("#btnAguardarProcessamento",)
# LIBERADO PELO OPERADOR em 22 de setembro de 2026, reiterado no mesmo dia
# ("liberar o clique na opcao SALVAR DOCUMENTO"). A autorizacao fica aqui, onde
# a regra mora, e nao so no historico do repositorio.
#
# Por que este clique e seguro: ele baixa um arquivo ja gerado e nao altera
# nada no processo. Nao da ciencia, nao junta peca, nao move prazo. O botao
# vive na Pasta Digital, que nao contem o botao de ciencia: esse fica na pagina
# do processo e segue barrado pelo termo de risco.
#
# O texto entra como segundo candidato, atras do identificador: se o portal
# trocar o `id`, a copia continua achando o botao pela palavra que o operador
# le na tela. Conferido: a guarda permite os dois.
SALVAR_DOCUMENTO = ("#btnDownloadDocumento", 'text="Salvar o documento"')

# NUNCA clicados, e por motivos diferentes:
#   #radioEmail / #btnConfirmarEnvioEmail mandariam os autos do cliente para
#   fora por e-mail, que e ato externo e ninguem autorizou;
#   #btnCancelarProcessamento jogaria fora o documento ja em producao.
NUNCA_CLICAR = ("#radioEmail", "#btnConfirmarEnvioEmail", "#btnCancelarProcessamento")

# Avisos de intimacao pendente. Se aparecerem, o programa PARA e chama o
# operador: o "Ok" desses avisos fica a um passo de dar ciencia, e ciencia
# dispara prazo. Um prazo aberto por engano e dano que nenhum automatismo
# repara, entao a escolha e do advogado, nunca do programa.
AVISOS_DE_INTIMACAO = ("#divMensagemIntimacaoPendente",
                       "#divMensagemIntimacaoSomentePendente")

# Montar a integra de um processo grande leva minutos e nao ha como saber
# quantos de antemao. Teto generoso de proposito: desistir cedo custa a
# tentativa inteira, com o codigo ja lido no celular e o advogado parado.
TETO_DE_GERACAO = 600

# Nada e clicado na primeira leitura em que aparece. Tela montada por script
# desenha o popup inteiro e so depois esconde o que nao vale ainda, e foi nesse
# piscar que o clique em "Salvar o documento" caiu no vazio, em 22/09/2026.
LEITURAS_PARA_CONFIRMAR = 2
INTERVALO_DE_LEITURA = 0.5

# Um clique pode cair no meio do redesenho do popup e nao disparar nada. Vale
# insistir, com folga entre as tentativas, mas nao para sempre: se o botao esta
# la e nenhum download comeca, o problema e outro e o operador precisa saber.
ESPERA_ENTRE_CLIQUES_EM_SALVAR = 30
MAXIMO_DE_CLIQUES_EM_SALVAR = 4

# O padrao do Playwright e 30 segundos. Dentro do laco isso cega o programa:
# ele deixa de ver o botao que importa enquanto insiste num que nao responde.
TETO_DO_CLIQUE_MS = 5000

# O campo onde o portal guarda o endereco do arquivo que acabou de montar.
# Conferido no relato da propria Pasta Digital em 22/09/2026: ele vive no
# `form#popupGerarDocumento`, ao lado da mensagem de "gerando".
#
# Por que este caminho importa: o clique em "Salvar o documento" abre uma aba
# que baixa e se fecha sozinha, e o Chromium fecha essa aba por conta propria
# quando a navegacao vira download. Com a aba morta, o canal do Playwright
# morre junto e o arquivo se perde, por mais rapido que se tente grava-lo.
# Buscar o endereco pela sessao do navegador nao depende de aba nenhuma.
CAMPO_DO_ENDERECO_GERADO = "#urlAcessoArquivo"
MAXIMO_DE_TENTATIVAS_PELO_ENDERECO = 3


def _habilitado(alvo: Any) -> bool:
    """Botao desenhado mas desligado nao e alvo.

    Conferido em campo em 22/09/2026: o "Confirmar a espera" estava na tela e
    desabilitado. O clique ficou 30 segundos batendo nele ("element is not
    enabled") e terminou em TimeoutError, que derrubou a copia inteira.
    """
    pergunta = getattr(alvo, "is_enabled", None)
    if pergunta is None:
        return True
    try:
        return bool(pergunta())
    except Exception:
        return True


def _primeiro_visivel(janela: Any, candidatos) -> Optional[tuple[Any, str]]:
    from .portal import elemento_visivel

    for candidato in candidatos:
        alvo = elemento_visivel(janela, candidato)
        if alvo is not None and _habilitado(alvo):
            return alvo, candidato
    return None


def _clicar_na_pasta(
    janela: Any, guarda: Any, candidatos, rotulo: str, silencioso: bool = False,
    tempo_ms: Optional[int] = None,
) -> bool:
    """Clica um alvo da Pasta Digital, sob autorizacao nominal.

    Cada alvo entra na lista de permissao por si, no momento de usa-lo. Uma
    permissao ampla para a janela inteira seria mais simples e e justamente o
    que nao se faz aqui: a lista estreita e o que impede um clique fora do
    previsto quando a tela mudar.
    """
    from .core.guarda_navegacao import Acao, Permissao
    from .portal import permissao_efemera

    proibidos = [c for c in candidatos if c in NUNCA_CLICAR]
    if proibidos:
        # Trava de bancada: uma lista de candidatos montada errado nao pode
        # virar um e-mail com os autos do cliente nem um cancelamento.
        raise AssertionError(
            f"Alvo proibido na Pasta Digital: {', '.join(proibidos)}")

    achado = _primeiro_visivel(janela, candidatos)
    if achado is None:
        if not silencioso:
            print(f"    [PAROU] Nao encontrei {rotulo} na Pasta Digital.")
            print(f"            Tentados: {', '.join(candidatos)}")
        return False
    alvo, seletor = achado
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(janela.url).padrao_url,
        descricao=f"Pasta Digital: {rotulo}, autorizado pelo operador",
        conferido_em="execucao atual",
        seletores_clicaveis=(seletor,),
    ))
    guarda.pode_executar(Acao.CLICAR, seletor, url=janela.url)
    try:
        if tempo_ms is None:
            alvo.click()
        else:
            # Teto proprio, curto. O padrao do Playwright e 30 segundos, e uma
            # espera dessas dentro do laco cega o programa: ele deixa de ver o
            # botao que importa enquanto insiste num que nao responde.
            alvo.click(timeout=tempo_ms)
    except Exception as exc:
        # Clique que falha nao pode derrubar a copia. Em campo o TimeoutError
        # subiu ate a raiz e encerrou o programa com a sessao ja autenticada,
        # o codigo ja lido no celular e o PDF ja em producao no portal.
        if not silencioso:
            print(f"    [PAROU] Nao consegui clicar em {rotulo}: "
                  f"{type(exc).__name__}.")
        return False
    print(f"    {rotulo}: clicado.")
    return True


def _esperar_arquivo_parar_de_crescer(caminho: Any, segundos: int = 20) -> int:
    """Espera o tamanho repetir duas leituras seguidas e devolve o tamanho.

    O navegador anuncia o download quando ele COMECA, nao quando termina. Copiar
    no meio da escrita produziria um PDF truncado, que e pior que nenhum: ele
    abre, parece a integra e esconde as ultimas folhas.
    """
    import time

    anterior = -1
    for _ in range(max(segundos, 1) * 2):
        try:
            atual = caminho.stat().st_size
        except OSError:
            atual = -1
        if atual > 0 and atual == anterior:
            return atual
        anterior = atual
        time.sleep(0.5)
    try:
        return caminho.stat().st_size
    except OSError:
        return 0


def _arquivo_baixado_no_disco(pasta: Any, desde: float) -> Any:
    """Acha, na pasta de descargas, o arquivo mais novo escrito nesta copia.

    `desde` e o instante anterior ao clique: sem ele, um arquivo de execucao
    passada poderia ser entregue como se fosse a integra deste processo, que e
    exatamente o tipo de invencao que este projeto nao pode cometer.
    """
    from pathlib import Path as _P

    if pasta is None:
        return None
    pasta = _P(pasta)
    if not pasta.is_dir():
        return None
    candidatos = []
    for item in pasta.rglob("*"):
        if not item.is_file() or item.name.endswith(".crdownload"):
            continue
        try:
            marca = item.stat().st_mtime
        except OSError:
            continue
        # A margem cobre relogio de sistema de arquivos com resolucao de
        # segundo, que pode datar o arquivo um instante antes do clique.
        if marca + 2 < desde:
            continue
        candidatos.append((marca, item))
    if not candidatos:
        return None
    candidatos.sort()
    return candidatos[-1][1]


def _gravar_baixado(
    baixado: Any, arquivo: Any, pasta_descargas: Any = None, desde: float = 0.0
) -> Optional[str]:
    """Grava o arquivo baixado, por tres caminhos, e devolve o erro ou None.

    A Pasta Digital se fecha sozinha depois de entregar o arquivo, e fechar a
    janela mata o canal de `save_as` no meio da gravacao. Em campo isso
    aconteceu numa execucao e nao na anterior: e corrida de tempo, nao erro de
    logica, e por isso precisa de mais de um caminho.

    O segundo caminho existe porque o arquivo JA ESTA em disco quando o
    navegador anuncia o download: `path()` diz onde, e copiar dali nao depende
    da janela continuar viva. Perder um arquivo ja baixado por causa da janela
    que o entregou seria o pior desperdicio possivel, porque custou uma
    tentativa e um codigo lido no celular.

    O terceiro caminho existe porque o segundo se mostrou insuficiente: `path()`
    tambem pergunta ao navegador, entao morre pelo mesmo motivo que `save_as`.
    Por isso o navegador passou a escrever numa pasta conhecida
    (`pasta_de_descargas`), que pode ser lida como disco comum, sem canal.
    """
    import shutil

    try:
        baixado.save_as(str(arquivo))
        return None
    except Exception as primeiro:
        # O nome vai para uma variavel comum: Python apaga a da excecao ao
        # sair do `except`, e usa-la depois dava UnboundLocalError, que
        # esconderia a causa real atras de um erro meu.
        falha_do_save = type(primeiro).__name__

    origem = None
    falha_do_path = None
    try:
        origem = baixado.path()
    except Exception as segundo:
        falha_do_path = f"{type(segundo).__name__}: {segundo}"

    if not origem:
        # Terceiro caminho: o disco. `path()` tambem viaja pelo canal do
        # navegador, entao morre junto com a janela; a pasta de descargas nao
        # depende de canal nenhum. Em campo, em 22/09/2026, os dois primeiros
        # caminhos falharam com TargetClosedError com o arquivo JA gravado.
        achado = _arquivo_baixado_no_disco(pasta_descargas, desde)
        if achado is None:
            motivo = falha_do_path or "o navegador nao informou o caminho"
            return (f"save_as falhou ({falha_do_save}) e nao deu para localizar "
                    f"o arquivo baixado ({motivo}).")
        origem = achado

    from pathlib import Path as _P

    origem = _P(str(origem))
    tamanho = _esperar_arquivo_parar_de_crescer(origem)
    if tamanho <= 0:
        return (f"save_as falhou ({falha_do_save}) e o arquivo encontrado em "
                f"disco esta vazio.")
    try:
        shutil.copyfile(str(origem), str(arquivo))
    except Exception as terceiro:
        return (f"save_as falhou ({falha_do_save}) e a copia do arquivo "
                f"baixado tambem ({type(terceiro).__name__}: {terceiro}).")
    return None


def _endereco_do_arquivo_gerado(janela: Any) -> Optional[str]:
    """Le, da tela, o endereco do arquivo que o portal acabou de montar."""
    try:
        alvo = janela.query_selector(CAMPO_DO_ENDERECO_GERADO)
        if alvo is None:
            return None
        valor = (alvo.get_attribute("value") or "").strip()
    except Exception:
        return None
    return valor or None


def _gravar_pelo_endereco(
    janela: Any, guarda: Any, endereco: str, arquivo: Any, segundos: int
) -> Optional[str]:
    """Busca o arquivo pela sessao do navegador. None quando gravou.

    E o mesmo caminho ja usado para a pasta digital: a sessao e a do operador,
    aberta por ele, e a requisicao sai com os cookies dela. Nao ha aba para
    morrer no meio.
    """
    from .core.guarda_navegacao import Acao
    from .portal import permissao_de_origem

    absoluto = endereco if endereco.startswith("http") else (
        f"{janela.url.split('/pastadigital')[0]}{endereco}"
        if endereco.startswith("/") else endereco
    )
    guarda.permissoes.append(permissao_de_origem(
        janela.url, "arquivo gerado pela Pasta Digital, mesma origem do portal"
    ))
    decisao = guarda.avaliar(Acao.BAIXAR, absoluto, url=absoluto)
    if not decisao.permitido:
        return f"barrado pela guarda: {decisao.motivo}"

    try:
        resposta = janela.context.request.get(absoluto, timeout=max(segundos, 60) * 1000)
        tipo = (resposta.headers or {}).get("content-type", "")
        corpo = resposta.body()
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"

    if "pdf" not in tipo.lower() and not corpo[:5].startswith(b"%PDF"):
        # Gravar HTML como se fosse a integra e pior que nao gravar: o arquivo
        # abre, parece a copia e nao e.
        return f"o endereco devolveu {tipo!r}, {len(corpo)} bytes, e nao um PDF"
    if not corpo:
        return "o endereco devolveu um arquivo vazio"

    from pathlib import Path as _P

    _P(arquivo).write_bytes(corpo)
    return None


def _escutar_descargas(janela: Any, capturados: list, gravar: Any) -> None:
    """Ouve os downloads da janela e das abas que ela abrir, e GRAVA na hora.

    Gravar aqui dentro, e nao depois de o laco perceber, e o que salva o
    arquivo: em campo, em 22/09/2026, a Pasta Digital se fechou entre o aviso
    de download e a gravacao, e meio segundo de atraso custou a copia inteira.
    """

    def guardar(baixado: Any) -> None:
        registro: dict[str, Any] = {"baixado": baixado, "arquivo": None, "erro": None}
        capturados.append(registro)
        try:
            registro["arquivo"] = gravar(baixado)
        except Exception as exc:
            registro["erro"] = f"{type(exc).__name__}: {exc}"

    janela.on("download", guardar)
    try:
        janela.context.on("page", lambda outra: outra.on("download", guardar))
    except Exception:
        # Sem acesso ao contexto, a janela principal ainda esta sendo ouvida:
        # e menos cobertura, nao um erro que justifique parar a copia.
        pass


def _esperar_o_documento_ficar_pronto(
    janela: Any, guarda: Any, capturados: list, segundos: int,
    pelo_endereco: Any = None,
) -> Optional[dict[str, Any]]:
    """Acompanha a geracao do PDF ate o arquivo chegar. None quando chegou.

    Duas licoes de campo, das duas execucoes de 22/09/2026, estao aqui dentro.

    A primeira: o portal NAO entrega o arquivo no "Continuar". Ele abre
    `#popupGerarDocumento`, monta o PDF em segundo plano e so entao mostra
    "Salvar o documento". A espera de 120s morreu em TimeoutError com o portal
    trabalhando normalmente.

    A segunda: o botao apareceu e sumiu entre o teste e o clique. O programa viu
    "Salvar o documento" na tela, foi clicar e nao achou mais. E o piscar
    conhecido de tela montada por script: o portal desenha o popup inteiro e so
    depois esconde os estados que nao valem ainda. Por isso nada e clicado na
    primeira vez que aparece, e sim quando continua la na leitura seguinte, e
    por isso um clique que falha NAO derruba a copia: a volta seguinte tenta de
    novo. Desistir no primeiro tropeco custava a tentativa inteira, com o codigo
    ja lido no celular.
    """
    import time

    limite = time.time() + max(segundos * 3, TETO_DE_GERACAO)
    vistas = {"salvar": 0, "aguardar": 0, "confirmar": 0, "aviso": 0}
    pedi_para_aguardar = False
    confirmei_a_espera = False
    cliques_em_salvar = 0
    ultimo_salvar = 0.0
    proximo_aviso = time.time() + 20

    while time.time() < limite:
        if capturados:
            return None

        aviso = _primeiro_visivel(janela, AVISOS_DE_INTIMACAO)
        for chave, presente in (
            ("aviso", aviso is not None),
            ("salvar", _primeiro_visivel(janela, SALVAR_DOCUMENTO) is not None),
            ("aguardar", _primeiro_visivel(janela, ESCOLHER_AGUARDAR) is not None),
            ("confirmar", _primeiro_visivel(janela, CONFIRMAR_AGUARDAR) is not None),
        ):
            vistas[chave] = vistas[chave] + 1 if presente else 0

        if vistas["aviso"] >= LEITURAS_PARA_CONFIRMAR:
            return {"situacao": "aviso_de_intimacao", "detalhe": (
                "O portal mostrou aviso de intimacao pendente. O programa parou "
                "aqui de proposito: confirmar esse aviso fica a um passo de dar "
                "ciencia, e ciencia abre prazo. Veja a janela e decida.")}

        agora = time.time()
        if vistas["salvar"] >= LEITURAS_PARA_CONFIRMAR and pelo_endereco is not None:
            # O botao na tela significa que o PDF ficou pronto, e e nesse
            # momento que o portal escreve o endereco do arquivo. Buscar por
            # ele dispensa o clique que abre a aba que morre.
            arquivo = pelo_endereco()
            if arquivo:
                capturados.append({"baixado": None, "arquivo": arquivo, "erro": None})
                return None

        pode_reclicar = agora - ultimo_salvar >= ESPERA_ENTRE_CLIQUES_EM_SALVAR
        if vistas["salvar"] >= LEITURAS_PARA_CONFIRMAR and pode_reclicar:
            if cliques_em_salvar >= MAXIMO_DE_CLIQUES_EM_SALVAR:
                return {"situacao": "sem_arquivo", "detalhe": (
                    f"Cliquei {cliques_em_salvar}x em 'Salvar o documento' e o "
                    "navegador nao anunciou download nenhum. O botao esta na "
                    "tela, entao o PDF ficou pronto: o que falhou foi a entrega.")}
            if _clicar_na_pasta(janela, guarda, SALVAR_DOCUMENTO,
                                "Salvar o documento", silencioso=True,
                                tempo_ms=TETO_DO_CLIQUE_MS):
                cliques_em_salvar += 1
                ultimo_salvar = agora
                proximo_aviso = agora + 20
        elif vistas["aguardar"] >= LEITURAS_PARA_CONFIRMAR and not pedi_para_aguardar:
            # "Aguardar" e escolhido explicitamente para NAO cair no envio por
            # e-mail, que mandaria os autos do cliente para fora.
            if _clicar_na_pasta(janela, guarda, ESCOLHER_AGUARDAR,
                                "Aguardar nesta tela", silencioso=True,
                                tempo_ms=TETO_DO_CLIQUE_MS):
                pedi_para_aguardar = True
                proximo_aviso = agora + 20
        elif vistas["confirmar"] >= LEITURAS_PARA_CONFIRMAR and not confirmei_a_espera:
            # Passo proprio, e nao emenda do anterior: o botao de confirmar
            # nasce desabilitado e pode nem chegar a valer, porque o portal
            # tambem segue sozinho. Clicar so quando ele esta habilitado e o
            # que impede a espera de 30 segundos que derrubou a copia.
            if _clicar_na_pasta(janela, guarda, CONFIRMAR_AGUARDAR,
                                "Confirmar a espera", silencioso=True,
                                tempo_ms=TETO_DO_CLIQUE_MS):
                confirmei_a_espera = True
                proximo_aviso = agora + 20

        if agora >= proximo_aviso:
            falta = int(limite - agora)
            print(f"    O portal ainda esta montando o PDF... ({falta}s de margem)")
            proximo_aviso = agora + 20

        time.sleep(INTERVALO_DE_LEITURA)

    if capturados:
        return None
    return {"situacao": "sem_arquivo", "detalhe": (
        "O portal nao entregou o arquivo dentro do tempo. Ele estava montando o "
        "PDF; processos grandes demoram. Vale repetir com --segundos maior.")}



def achar_o_botao_dos_autos(pagina: Any) -> Optional[Any]:
    """O botao "Visualizar autos", em qualquer dos graus, ou nada.

    Procura os candidatos NA ORDEM: o identificador do primeiro grau, o do
    segundo e, por ultimo, o texto. O texto fica por ultimo porque e o menos
    preciso, e nao o mais: a pagina pode ter a palavra noutro lugar.
    """
    from .portal import elemento_visivel

    for candidato in CANDIDATOS_DOS_AUTOS:
        achado = elemento_visivel(pagina, candidato)
        if achado is not None:
            return achado
    return None


def copiar_autos_pelo_visualizador(
    pagina: Any, guarda: Any, destino: Any, chave: str, segundos: int
) -> dict[str, Any]:
    """Copia a integra pelo caminho que o operador descreveu e fotografou.

    Por que o clique, se este projeto prefere o endereco: a Pasta Digital SO
    nasce do clique. Conferido em campo por tres caminhos, todos falhos: buscar
    o endereco devolve pagina de passagem de menos de mil bytes; segui-la por
    requisicao nao redireciona; abrir essa pagina numa aba deixa a aba vazia. O
    endereco real traz um `ticket` que o portal monta no instante do clique.

    O clique aqui e aceitavel porque o alvo e conhecido, nominalmente
    autorizado, e a Pasta Digital nao contem o botao de ciencia, que mora na
    pagina do processo e continua barrado pelo termo de risco.
    """
    from pathlib import Path

    from .portal import _assentar, elemento_visivel

    botao = achar_o_botao_dos_autos(pagina)
    if botao is None:
        return {"situacao": "sem_botao",
                "detalhe": "Nao ha botao de Visualizar autos na pagina do "
                           "processo. Procurados: "
                           + ", ".join(CANDIDATOS_DOS_AUTOS) + "."}

    from .core.guarda_navegacao import Acao, Permissao
    from .portal import permissao_efemera

    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao="Visualizar autos, autorizado pelo operador",
        conferido_em="execucao atual",
        # TODOS OS CANDIDATOS, porque a trava confere o seletor clicado e
        # nomear so um faria o clique no outro grau ser barrado.
        seletores_clicaveis=CANDIDATOS_DOS_AUTOS,
    ))
    guarda.pode_executar(Acao.CLICAR, BOTAO_VISUALIZAR_AUTOS, url=pagina.url)

    print("    Visualizar autos: clicando e aguardando a janela...")
    try:
        with pagina.expect_popup(timeout=segundos * 1000) as info:
            botao.click()
        janela = info.value
    except Exception as exc:
        return {"situacao": "sem_janela",
                "detalhe": f"A janela nao apareceu: {type(exc).__name__}: {exc}"}

    try:
        janela.wait_for_load_state("domcontentloaded", timeout=segundos * 1000)
    except Exception:
        pass
    _assentar(janela, segundos)
    from .portal import endereco_sem_dado

    print(f"    Pasta Digital aberta: {endereco_sem_dado(janela.url, 90)}")

    # A janela e NOSSA: foi este programa que a abriu, com um clique
    # autorizado. Ela se fecha sozinha depois de entregar o arquivo, e fechar a
    # janela mata o canal no meio da gravacao, que foi como duas copias se
    # perderam em 22/09/2026. Suspender o fechamento automatico ate a gravacao
    # terminar nao contorna controle nenhum do portal: a janela e fechada logo
    # em seguida, por este programa, no lugar certo do fluxo.
    try:
        janela.evaluate("window.close = function () {}")
    except Exception:
        # Sem isso a copia ainda funciona, com os outros caminhos de gravacao.
        pass

    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)

    passos = (
        (MARCAR_TODAS, "Todas"),
        (BAIXAR_PDF, "Baixar PDF"),
    )
    for seletor, rotulo in passos:
        if not _clicar_na_pasta(janela, guarda, seletor, rotulo):
            return {"situacao": "parou_no_passo", "passo": rotulo, "janela": janela}
        _assentar(janela, segundos)

    # "Arquivo unico" ja vem marcado na tela fotografada. Clicar assim mesmo e
    # barato e protege do caso de o portal mudar o padrao; nao achar nao e erro.
    _clicar_na_pasta(janela, guarda, ARQUIVO_UNICO, "Arquivo unico")

    achado = _primeiro_visivel(janela, CONFIRMAR_DOWNLOAD)
    if achado is None:
        return {"situacao": "parou_no_passo", "passo": "Continuar", "janela": janela}
    alvo, seletor = achado

    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(janela.url).padrao_url,
        descricao="Pasta Digital: Continuar, autorizado pelo operador",
        conferido_em="execucao atual",
        seletores_clicaveis=(seletor,),
    ))
    guarda.pode_executar(Acao.CLICAR, seletor, url=janela.url)
    print("    Continuar: clicado, aguardando o arquivo...")
    # Marcado ANTES do clique: e a fronteira que separa o arquivo desta copia
    # de qualquer arquivo de execucao anterior que ainda esteja na pasta.
    import time

    from .navegador import pasta_de_descargas

    desde = time.time()
    try:
        descargas = pasta_de_descargas()
    except Exception:
        descargas = None

    # O ouvinte entra ANTES do clique. `expect_download` esperava um evento
    # numa janela so, e o arquivo podia chegar antes ou depois dela; o ouvinte
    # guarda o download a qualquer momento, inclusive numa aba que o portal
    # abra no meio do caminho.
    capturados: list[Any] = []

    def gravar_na_hora(baixado: Any) -> str:
        sugerido = baixado.suggested_filename or f"{chave}-integra.pdf"
        arquivo = destino / f"integra-{sugerido}"
        baixado.save_as(str(arquivo))
        return str(arquivo)

    _escutar_descargas(janela, capturados, gravar_na_hora)

    tentativas_pelo_endereco = []

    def gravar_pelo_endereco() -> Optional[str]:
        if len(tentativas_pelo_endereco) >= MAXIMO_DE_TENTATIVAS_PELO_ENDERECO:
            return None
        endereco = _endereco_do_arquivo_gerado(janela)
        if not endereco:
            return None
        tentativas_pelo_endereco.append(endereco)
        arquivo = destino / f"integra-{chave}.pdf"
        erro = _gravar_pelo_endereco(janela, guarda, endereco, arquivo, segundos)
        if erro is not None:
            print(f"    O endereco do arquivo gerado nao serviu: {erro}")
            return None
        print(f"    Arquivo buscado pelo endereco, sem depender da aba: "
              f"{endereco[:60]}")
        return str(arquivo)

    alvo.click()

    parada = _esperar_o_documento_ficar_pronto(
        janela, guarda, capturados, segundos, pelo_endereco=gravar_pelo_endereco
    )
    if parada is not None:
        parada["janela"] = janela
        return parada

    registro = capturados[0]
    if registro["arquivo"]:
        return {"situacao": "gravada", "arquivo": registro["arquivo"], "janela": janela}
    baixado = registro["baixado"]

    sugerido = baixado.suggested_filename or f"{chave}-integra.pdf"
    arquivo = destino / f"integra-{sugerido}"
    erro = _gravar_baixado(baixado, arquivo, descargas, desde)
    if erro is not None:
        if registro["erro"]:
            erro = f"{erro} A gravacao imediata falhou antes: {registro['erro']}."
        return {"situacao": "download_perdido", "detalhe": erro, "janela": janela}
    return {"situacao": "gravada", "arquivo": str(arquivo), "janela": janela}


# ==========================================================================
# LER PECA SEM BAIXAR, NO E-SAJ
#
# O miolo da leitura e comum a todos os portais e vive em `captura.py`. O que
# muda aqui e so como se chega ao documento, e o e-SAJ tem uma particularidade
# que decide o desenho inteiro:
#
# O CONTEUDO DAS PECAS NAO MORA NA PAGINA DO PROCESSO. Mora na Pasta Digital,
# que e OUTRA aplicacao do portal (`/pastadigital/`), aberta por uma pagina de
# passagem que carrega um `ticket` de sessao. Abrir essa pasta ja esta provado
# em campo, em 22/09/2026, e e o que `abrir_pasta_digital` faz.
#
# O QUE NAO ESTA PROVADO, e por isso nao e inventado aqui: como UM documento e
# listado e escolhido dentro da Pasta Digital. Nao ha tela gravada da arvore de
# documentos dela. O download usa "Todas" e leva tudo, entao nunca precisou
# saber disso.
#
# A tentacao seria escrever um seletor plausivel e descobrir em campo que ele
# nao existe, gastando uma autenticacao da conta do escritorio para falhar na
# tela errada. Foi exatamente o preco que a consulta autenticada do e-SAJ se
# recusou a pagar, e a recusa dela esta documentada como deliberada.
#
# Entao a escolha aqui NAO vem de seletor escrito de memoria: vem dos itens que
# a tela de verdade apresenta, enumerados na hora, e o pedido do advogado casa
# com o que estiver la. Item sem identificador e sem texto unico nao vira
# clique: posicao na lista nao e seletor. Isso e o mesmo limite que o projeto
# acordou para a relocalizacao automatica de elemento, e vale aqui pelo mesmo
# motivo: numa tela de tribunal, clicar no que ninguem conferiu pode dar
# ciencia.
# ==========================================================================

# Candidatos a item de documento. Lista aberta de proposito: ela nao afirma
# como a Pasta Digital desenha a arvore, ela PROCURA o que for clicavel e
# deixa o relato dizer o que apareceu. O reconhecimento de campo e que vai
# estreitar isto, com tela na mao.
CANDIDATOS_A_ITEM = (
    "a[href]",
    "[onclick]",
    "li[id]",
    "[role='treeitem']",
    "[role='link']",
)

# Teto de itens enumerados. Processo grande tem centenas de pecas, e ler todas
# para escolher uma e barato; o teto existe so para a corrida nao ficar presa
# numa tela que desenha milhares de nos.
TETO_DE_ITENS = 600


def seletor_do_item(item: dict) -> str:
    """O seletor de UM item da Pasta Digital, ou nada.

    Ordem: identificador declarado pelo portal primeiro, texto exato depois.

    NAO HA TERCEIRA OPCAO, e a ausencia dela e a regra, nao um buraco. Um
    seletor por posicao (`nth=2`) casaria com qualquer coisa que estivesse
    naquele lugar depois que a tela mudasse, e o clique cairia no que ninguem
    conferiu.
    """
    identificador = (item.get("identificador") or "").strip()
    if identificador:
        return f"#{identificador}"
    rotulo = (item.get("rotulo") or "").strip()
    if rotulo:
        return f'text="{rotulo}"'
    raise ValueError(
        "Item da Pasta Digital sem identificador e sem texto: nao da para "
        "nomear um alvo que a trava consiga conferir. Rode o reconhecimento "
        "da Pasta Digital e me diga o que a tela mostra.")


def alvo_na_pasta(itens: list, pedido: str = "") -> dict:
    """Escolhe UM documento entre os que a Pasta Digital realmente apresenta.

    Diferenca deliberada em relacao ao PJe: la, pedido em branco quer dizer "a
    mais antiga", porque a linha do tempo tem ordem conhecida e conferida em
    campo. A Pasta Digital NAO tem ordem conhecida, e inventar uma faria o
    programa escolher sozinho a peca que o advogado vai ler. Em branco,
    recusa.
    """
    if not itens:
        raise ConsultaESAJIndisponivel(
            "A Pasta Digital abriu e nenhum item clicavel foi reconhecido "
            "nela. Rode o reconhecimento da Pasta Digital para eu saber como "
            "esta tela se chama por dentro.")

    disponiveis = [i for i in itens if i.get("habilitado", True)]
    rotulos = [
        (i.get("identificador") or i.get("rotulo") or "").strip()
        for i in disponiveis
    ]
    lista = ", ".join(r for r in rotulos if r) or "nenhum com nome legivel"

    procurado = (pedido or "").strip()
    if not procurado:
        raise ConsultaESAJIndisponivel(
            "No e-SAJ preciso saber QUAL peca ler: a Pasta Digital nao tem "
            f"ordem conhecida para eu escolher sozinho. Ha: {lista}.")

    for item in disponiveis:
        if procurado in (
            (item.get("identificador") or "").strip(),
            (item.get("rotulo") or "").strip(),
        ):
            # A lista de proibidos e a MESMA do download, e nao uma copia.
            # Copia diverge: tres listas de seletor de recado divergiram nesta
            # semana, e a unica que sabia a classe certa nao era a que
            # imprimia.
            seletor = seletor_do_item(item)
            if seletor in NUNCA_CLICAR or f"#{procurado}" in NUNCA_CLICAR:
                raise ConsultaESAJIndisponivel(
                    f"{seletor} esta na lista de alvos que este programa nunca "
                    "clica, e a leitura usa a mesma lista do download.")
            escolhido = dict(item)
            escolhido["seletor"] = seletor
            return escolhido

    raise ConsultaESAJIndisponivel(
        f"Nao achei {procurado!r} na Pasta Digital. Ha: {lista}.")


def _rotulo_do_item(alvo: Any) -> str:
    """O texto que o advogado le no item, ou o nome acessivel dele.

    Por que nao so `inner_text`: o relato de campo de 22/09/2026 mostrou que
    os botoes da barra da Pasta Digital nao tem texto nenhum, sao icones, e os
    seletores por texto nao achavam nada embora o operador visse as palavras
    na tela. O que ele le e a legenda, que mora no nome acessivel.
    """
    for leitura in ("inner_text", None):
        try:
            if leitura:
                texto = (alvo.inner_text() or "").strip()
            else:
                texto = (alvo.get_attribute("aria-label")
                         or alvo.get_attribute("title") or "").strip()
        except Exception:
            continue
        if texto:
            return " ".join(texto.split())[:120]
    return ""


def _desligado(alvo: Any) -> bool:
    for atributo in ("disabled", "aria-disabled"):
        try:
            valor = alvo.get_attribute(atributo)
        except Exception:
            continue
        if valor is not None and valor.lower() not in ("false", "0"):
            return True
    try:
        return not alvo.is_enabled()
    except Exception:
        return False


def itens_da_pasta(pagina: Any, teto: int = TETO_DE_ITENS) -> list[dict]:
    """Enumera os itens clicaveis da Pasta Digital, lendo a tela aberta.

    NAO AFIRMA como a Pasta Digital se desenha: procura os candidatos e relata
    o que achou. O identificador vem do proprio item ou do primeiro ancestral
    que tenha um, porque a arvore costuma pendurar o `id` no `li` e o clique
    no `a` de dentro.

    Item sem identificador e sem texto fica na lista do mesmo jeito: omiti-lo
    faria o relato mentir sobre o que ha na tela. Ele so nao vira alvo, e quem
    barra isso e `seletor_do_item`.
    """
    vistos: list[dict] = []
    conhecidos: set[tuple] = set()
    for candidato in CANDIDATOS_A_ITEM:
        try:
            alvos = pagina.locator(candidato)
            quantos = min(alvos.count(), teto)
        except Exception:
            continue
        for posicao in range(quantos):
            alvo = alvos.nth(posicao)
            try:
                identificador = (alvo.get_attribute("id") or "").strip()
                if not identificador:
                    # O `id` costuma ficar no ancestral que embrulha a linha.
                    try:
                        identificador = (alvo.evaluate(
                            "n => { const p = n.closest('[id]');"
                            " return p ? p.id : ''; }") or "").strip()
                    except Exception:
                        identificador = ""
                rotulo = _rotulo_do_item(alvo)
            except Exception:
                continue
            chave = (identificador, rotulo)
            if chave == ("", "") or chave in conhecidos:
                continue
            conhecidos.add(chave)
            vistos.append({
                "indice": len(vistos),
                "identificador": identificador,
                "rotulo": rotulo,
                "habilitado": not _desligado(alvo),
                "achado_por": candidato,
            })
            if len(vistos) >= teto:
                return vistos
    return vistos


def relatar_a_pasta(pagina: Any, teto: int = TETO_DE_ITENS) -> dict:
    """O reconhecimento da Pasta Digital, para colar em conversa.

    ESTRUTURA, E NAO CONTEUDO. Ele conta itens, diz por qual candidato cada um
    apareceu e lista os identificadores, que sao nomes de elemento do portal.
    O ROTULO FICA DE FORA: rotulo de documento e dado do processo, e o relato
    e feito para ser colado em conversa.

    E este relato que vai dizer, com tela na mao, como a arvore da Pasta
    Digital se chama por dentro. Enquanto ele nao rodar em campo, o adaptador
    enumera generico de proposito, e recusa o que nao puder nomear.
    """
    from .portal import endereco_sem_dado

    itens = itens_da_pasta(pagina, teto=teto)
    por_candidato: dict[str, int] = {}
    for item in itens:
        por_candidato[item["achado_por"]] = por_candidato.get(
            item["achado_por"], 0) + 1
    return {
        "itens": len(itens),
        "com_identificador": sum(1 for i in itens if i["identificador"]),
        "so_com_texto": sum(1 for i in itens
                            if not i["identificador"] and i["rotulo"]),
        "desligados": sum(1 for i in itens if not i["habilitado"]),
        "por_candidato": por_candidato,
        "identificadores": [i["identificador"] for i in itens
                            if i["identificador"]][:80],
        "endereco": endereco_sem_dado(getattr(pagina, "url", "") or "", 90),
    }


def aba_da_pasta(pagina: Any, guarda: Any, segundos: int = 30) -> Any:
    """A aba da Pasta Digital, ou uma recusa que diz o que apareceu.

    `abrir_pasta_digital` devolve LISTA, de proposito: a aba que ele abre
    morre, e as que sobram sao colhidas por diferenca. Supor que sobra
    exatamente uma seria voltar a supor. Aqui a suposicao vira conferencia.
    """
    abas = abrir_pasta_digital(pagina, guarda, segundos)
    if not abas:
        raise ConsultaESAJIndisponivel(
            "A Pasta Digital nao abriu. Sem ela o e-SAJ nao da acesso ao "
            "conteudo das pecas: elas nao moram na pagina do processo.")
    if len(abas) > 1:
        raise ConsultaESAJIndisponivel(
            f"A Pasta Digital abriu {len(abas)} janelas, e eu nao sei qual e a "
            "dos autos. Rode o reconhecimento antes de gastar outra tentativa.")
    return abas[0]


def ler_peca_na_pasta(pagina: Any, guarda: Any, *, peca: str = "",
                      estado: Any = None, solicitante: Optional[str] = None,
                      tribunal: str = "", sistema: str = "esaj",
                      numero: str = "", ocr: bool = True,
                      segundos: int = 30) -> dict:
    """Le UMA peca na Pasta Digital, sem baixar e sem gravar arquivo.

    Recebe a pagina do PROCESSO, ja autenticada e ja encontrada: nao autentica
    e nao busca. O que ela faz e o que so o e-SAJ precisa, que e atravessar
    para a Pasta Digital, porque e la que o conteudo mora.

    Devolve, junto com o texto, o relato da pasta. Mesmo quando dah certo: e
    esse relato que vai permitir estreitar a enumeracao generica, com tela na
    mao, em vez de eu escrever um seletor de memoria.
    """
    from .captura import ler_peca_na_tela
    from .core.guarda_navegacao import Permissao

    aba = aba_da_pasta(pagina, guarda, segundos)
    relato = relatar_a_pasta(aba)
    itens = itens_da_pasta(aba)

    try:
        alvo = alvo_na_pasta(itens, peca)
    except ConsultaESAJIndisponivel as exc:
        # A RECUSA LEVA O RELATO JUNTO. A autenticacao ja foi paga; mandar o
        # advogado adivinhar faria a pergunta seguinte custar outra.
        return {"erro": str(exc), "pasta": relato}

    endereco = getattr(aba, "url", "") or ""
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_da_pasta(endereco),
        descricao=f"leitura da peca {alvo['identificador'] or alvo['rotulo']} "
                  "na Pasta Digital",
        conferido_em="execucao atual",
        seletores_clicaveis=(alvo["seletor"],),
    ))

    lido = ler_peca_na_tela(
        aba, guarda, clicar=lambda: aba.click(alvo["seletor"]),
        onde=getattr(aba, "context", None), estado=estado,
        solicitante=solicitante, tribunal=tribunal, sistema=sistema,
        numero=numero, peca=alvo["identificador"] or alvo["rotulo"],
        ocr=ocr, segundos=segundos)

    lido["peca"] = alvo["identificador"] or alvo["rotulo"]
    lido["rotulo"] = alvo["rotulo"]
    lido["pasta"] = relato
    return lido


def permissao_da_pasta(endereco: str) -> str:
    """O padrao que casa SO a Pasta Digital aberta, e nao o portal inteiro.

    Sem ancora, uma permissao de documento casaria qualquer endereco do e-SAJ
    e liberaria clique que ninguem conferiu, inclusive na pagina do processo,
    que e onde mora o botao de ciencia.
    """
    limpo = (endereco or "").split("?")[0].strip()
    if not limpo:
        raise ValueError(
            "Sem endereco nao da para ancorar a permissao, e permissao sem "
            "ancora vale para o portal inteiro.")
    return f"^{re.escape(limpo)}"


# ==========================================================================
# CONSULTA PUBLICA, SEM LOGIN
#
# Medido em 30/11/2026, com navegador de verdade e sem autenticar:
# `cposg/open.do?servico=190201` abre o formulario de consulta de SEGUNDO
# GRAU sem pedir senha, com os campos exatamente como este arquivo ja os
# conhece desde setembro. O mesmo vale para `cpopg` no primeiro grau.
#
# Ou seja, a consulta do e-SAJ nunca precisou de login, e a parte dificil ja
# estava escrita: `buscar` abre a tela do grau certo, confere o que entrou no
# campo mascarado e consulta. A consulta publica REAPROVEITA essa funcao
# inteira; copia-la seria o quinto caso de informacao duplicada da semana.
#
# A unica diferenca e o comeco, e ela e real: `buscar` ancora a permissao de
# origem em `pagina.url`, e numa aba recem aberta isso e `about:blank`, que
# nao ancora nada.

# Onde o portal escreve o numero do processo na pagina dele. Conferido em
# campo em 22 de setembro de 2026, junto com os demais dados principais.
CAMPO_DO_NUMERO_NA_PAGINA = "#numeroProcesso"


def conferir_o_processo(pagina: Any, numero: NumeroCNJ) -> None:
    """A pagina que voltou e a do processo pedido?

    O portal pode cair noutro feito, ou devolver a lista, ou um recado. Ler
    sem conferir entregaria o processo errado com a cara do certo, e ninguem
    teria como perceber.

    Ausencia do numero tambem recusa: nao achar o numero nao prova que a tela
    e a certa.

    Compara DIGITOS, e nao texto: a tela pode exibir com ou sem separadores.
    """
    alvo = None
    try:
        alvo = pagina.query_selector(CAMPO_DO_NUMERO_NA_PAGINA)
    except Exception:
        alvo = None
    if alvo is None:
        raise ConsultaESAJIndisponivel(
            f"A tela nao mostra {CAMPO_DO_NUMERO_NA_PAGINA}, entao nao da "
            f"para afirmar que ela e a pagina de {numero.formatado}. Pode ser "
            "a lista de resultado, um recado do portal ou a propria tela de "
            "busca. Nada foi lido.")
    try:
        texto = alvo.inner_text() or ""
    except Exception:
        texto = ""
    digitos = re.sub(r"\D", "", texto)
    pedido = re.sub(r"\D", "", numero.formatado)
    if digitos != pedido:
        raise ConsultaESAJIndisponivel(
            f"A pagina aberta nao e a de {numero.formatado}: a tela mostra "
            f"{texto.strip() or '(vazio)'}. Nada foi lido.")


def buscar_publico(pagina: Any, guarda: Any, numero: NumeroCNJ,
                   segundos: int = 45) -> str:
    """Consulta o processo na tela publica do grau certo. Sem login.

    Devolve o endereco em que parou. Nao abre documento, nao baixa nada e nao
    encosta em expediente.

    NAO LE O `.env`: as telas sao fixas no codigo e publicas, e exigir chave
    aqui faria a consulta gratuita depender de configuracao que ela nao usa.
    """
    from .portal import _assentar, permissao_de_origem

    from .core.guarda_navegacao import Acao

    tela = tela_para(numero)
    # A ORIGEM PRIMEIRO. `buscar` ancora a permissao em `pagina.url`, e numa
    # aba recem aberta isso e `about:blank`: a permissao nasceria sem ancora,
    # e a trava barraria a navegacao seguinte, com razao.
    guarda.permissoes.append(permissao_de_origem(
        tela.url, "tela publica de consulta do e-SAJ"))
    guarda.avaliar(Acao.NAVEGAR, tela.url, url=tela.url).exigir()
    pagina.goto(tela.url, timeout=segundos * 1000,
                wait_until="domcontentloaded")
    _assentar(pagina, segundos)

    buscar(pagina, guarda, numero, segundos)
    # A LISTA VEM ANTES DA TELA, no segundo grau. Medido em 30/11/2026: a
    # busca cai num modal "SELECIONE O PROCESSO". Sem modal, isto nao faz
    # nada, que e o caso comum do primeiro grau.
    escolher_no_modal(pagina, guarda, numero, segundos)
    return getattr(pagina, "url", "") or tela.url


# ==========================================================================
# O MODAL "SELECIONE O PROCESSO", do segundo grau
#
# Medido em 30/11/2026, sem login, no processo de referencia deste portal.
#
# No segundo grau a busca NAO cai na pagina do processo: cai num modal com um
# radio `name=processoSelecionado` por opcao e o botao `#pbConsultar` para
# confirmar. E o mesmo padrao do Portal de Servicos, onde a lista vem antes
# da tela, e e por isso que `conferir_o_processo` recusou na primeira corrida
# de campo: ela estava certa, e a tela e que era outra.
#
# A medicao trouxe TRES radios: um visivel, cujo cabecalho carrega o numero
# pedido, e dois ocultos, que sao INCIDENTES do processo e so aparecem ao
# expandir `#btnExpand`. Os incidentes nao trazem numero no item.
#
# Dai a regra: escolhe-se pelo NUMERO no cabecalho, nunca por posicao. O
# primeiro radio ser o principal foi o que ESTA tela mostrou, e nao uma lei
# do portal; amanha a ordem pode mudar, e posicao nao e identidade.

RADIO_DA_ESCOLHA = "input[name=processoSelecionado]"
ITEM_DA_ESCOLHA = "[class*=modal__lista-processos__item]"

# O BOTAO DO MODAL, e nao o do formulario atras dele.
#
# A primeira medicao achou `#pbConsultar` com o texto "Consultar" e eu o tomei
# pelo botao da lista. A corrida de campo desmentiu na hora, e com a mensagem
# exata: "<div id=modalIncidentes> intercepts pointer events". Ou seja, o
# `#pbConsultar` e o botao do formulario de busca, que ficou ATRAS do modal.
#
# Medido dentro de `#modalIncidentes`: o que confirma a escolha e
# `#botaoEnviarIncidente`, de texto "Selecionar".
BOTAO_DO_MODAL = "#botaoEnviarIncidente"

# NUNCA CLICADOS, e por motivos diferentes: os dois primeiros fecham a lista
# e jogam fora a busca ja feita; o terceiro revela incidentes, que sao outros
# feitos e nao o processo pedido.
NUNCA_CLICAR_NO_MODAL = ("#botaoFecharPopup", "#botaoFecharPopupIncidentes",
                         "#btnExpand")

_NUMERO_NA_TELA = re.compile(r"\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}")


def radio_do_processo(entradas: list, numero: NumeroCNJ) -> str:
    """O valor do radio cujo item traz o numero PEDIDO, ou uma recusa.

    Compara digitos, porque a tela pode exibir com ou sem separadores.

    Incidente nao tem numero no item, entao nunca e escolhido por aqui, e
    isso e deliberado: incidente e outro feito, e abrir um no lugar do
    pedido entregaria o processo errado com a cara do certo.
    """
    pedido = re.sub(r"\D", "", numero.formatado)
    casam = [e for e in entradas
             if re.sub(r"\D", "", e.get("numero_no_item") or "") == pedido]
    if len(casam) == 1:
        return casam[0]["valor"]
    if len(casam) > 1:
        raise ConsultaESAJIndisponivel(
            f"{len(casam)} opcoes da lista trazem {numero.formatado}. Abrir a "
            "errada seria pior que nao abrir. Nada foi aberto.")

    havia = [e.get("numero_no_item") for e in entradas
             if (e.get("numero_no_item") or "").strip()]
    if havia:
        raise ConsultaESAJIndisponivel(
            f"Nenhuma opcao da lista e {numero.formatado}. A tela oferece: "
            + ", ".join(sorted(set(havia))) + ". Nada foi aberto.")
    raise ConsultaESAJIndisponivel(
        f"A lista nao mostra numero de processo nenhum, entao nao da para "
        f"achar {numero.formatado} nela. As opcoes sem numero sao incidentes, "
        "que sao outros feitos. Nada foi aberto.")


def entradas_da_escolha(pagina: Any) -> list:
    """Os radios do modal, cada um com o numero que o item dele exibe.

    So estrutura e numero de processo: nada do teor entra aqui.
    """
    try:
        return pagina.evaluate(
            """() => [...document.querySelectorAll(
                   'input[name=processoSelecionado]')].map(r => {
                 const item = r.closest('[class*=modal__lista-processos__item]')
                           || r.closest('li') || r.parentElement;
                 const texto = (item ? item.innerText : '') || '';
                 const achado = texto.match(
                     /\\d{7}-\\d{2}\\.\\d{4}\\.\\d\\.\\d{2}\\.\\d{4}/);
                 return {valor: r.value, visivel: !!r.offsetParent,
                         numero_no_item: achado ? achado[0] : ''};
               })""")
    except Exception:
        return []


def escolher_no_modal(pagina: Any, guarda: Any, numero: NumeroCNJ,
                      segundos: int) -> bool:
    """Escolhe o processo no modal, quando ele aparecer. Devolve se escolheu.

    Sem modal, devolve falso e nao faz nada: no primeiro grau a busca costuma
    cair direto na pagina do processo, e inventar um passo que a tela nao tem
    quebraria o caminho que ja funciona.
    """
    from .core.guarda_navegacao import Acao, Permissao
    from .portal import _assentar, elemento_visivel, permissao_efemera

    entradas = entradas_da_escolha(pagina)
    if not entradas:
        return False

    escolhido = radio_do_processo(entradas, numero)
    guarda.permissoes.append(Permissao(
        padrao_url=permissao_efemera(pagina.url).padrao_url,
        descricao=f"escolha do processo {numero.formatado} na lista do e-SAJ",
        conferido_em="execucao atual",
        seletores_clicaveis=(f'{RADIO_DA_ESCOLHA}[value="{escolhido}"]',
                             BOTAO_DO_MODAL),
    ))
    alvo = f'{RADIO_DA_ESCOLHA}[value="{escolhido}"]'
    guarda.pode_executar(Acao.CLICAR, alvo, url=pagina.url)
    pagina.check(alvo)

    guarda.pode_executar(Acao.CLICAR, BOTAO_DO_MODAL, url=pagina.url)
    botao = elemento_visivel(pagina, BOTAO_DO_MODAL)
    if botao is None:
        raise ConsultaESAJIndisponivel(
            f"O botao {BOTAO_DO_MODAL} nao esta na lista. O processo foi "
            "marcado e nada foi aberto.")
    botao.click()
    try:
        pagina.wait_for_load_state("networkidle", timeout=segundos * 1000)
    except Exception:
        pass
    _assentar(pagina, segundos)
    return True
