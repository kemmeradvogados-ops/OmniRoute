"""Guarda em memoria o documento que a propria tela do portal foi buscar.

Terceiro pedaco da leitura de peca sem baixar. Os dois primeiros foram a acao
`visualizar` na trava e a fonte unica de `fonte.py`; este e o que fica com os
bytes.

A IDEIA. O visualizador do portal ja pede o documento ao servidor para
desenha-lo na tela. Ficando com essa resposta, o programa tem o mesmo conteudo
sem acionar o download do sistema e SEM PEDIR NADA A MAIS ao tribunal. Nada e
gravado: os bytes viram uma `PecaEmMemoria`.

POR QUE ROTA, E NAO ESCUTA DE RESPOSTA. A primeira versao escutava o evento de
resposta e lia o corpo ali. Medido em 29/11/2026 contra um navegador de
verdade: NAO FUNCIONA para documento aberto por navegacao. O proprio navegador
responde "Response body is not available for a response that was navigated
away from", e o que voltava era o HTML da pagina anterior, SEM ERRO NENHUM. A
peca teria saido silenciosamente errada, que e o pior desfecho possivel.

Interceptando a requisicao, o corpo e lido antes de a pagina navegar, e o
desfecho e exato. Medido na mesma bancada: os bytes capturados sao iguais aos
servidos, e o servidor recebe UM pedido, nao dois. Isso importa num portal de
tribunal, onde pedido a mais e rastro a mais.

A TRAVA DECIDE, e nao o tipo do arquivo. Todo candidato passa por
`Acao.VISUALIZAR`, que tem o mesmo rigor de `baixar`: precisa de permissao que
nomeie aquela tela, e e barrada por termo de risco. Sem isso a funcao viraria
exatamente o atalho que a acao foi criada para nao ser.

O QUE CHEGA PRECISA SER O QUE FOI ANUNCIADO. Conferir a assinatura do conteudo
e barato e foi o que teria pegado o engano acima no mesmo dia: um "PDF" que
comeca em `<!doctype` nao e peca nenhuma.

NUNCA LEVANTA, E SEMPRE DESFECHA A ROTA. Excecao em tratador de rota deixa a
requisicao pendurada e a tela congela esperando algo que nao vem. Todo caminho
daqui termina em `fulfill` ou em `fallback`.
"""

from __future__ import annotations

from typing import Any, Optional

from .core.guarda_navegacao import Acao
from .fonte import PecaEmMemoria

# Tipos que valem como documento de processo. Lista curta de proposito.
TIPOS_DE_DOCUMENTO = (
    "application/pdf",
    "application/x-pdf",
)

# A assinatura que o conteudo precisa ter para o tipo anunciado valer.
ASSINATURAS = {
    "application/pdf": b"%PDF",
    "application/x-pdf": b"%PDF",
}

# O que nunca e documento de processo. Deixar passar sem interceptar poupa
# trabalho em tela pesada, que pede dezenas desses.
NAO_SAO_DOCUMENTO = frozenset({
    "stylesheet", "script", "image", "font", "media", "websocket",
    "eventsource", "manifest",
})

# Teto do que se guarda em memoria. Uma peca avulsa tem alguns megabytes; os
# autos inteiros tem centenas, e para eles existe o download, que grava em
# disco e e o caminho certo.
TETO_EM_MEMORIA = 60 * 1024 * 1024

PADRAO_DE_ROTA = "**/*"


def tipo_principal(tipo: str) -> str:
    """So a parte antes do ponto e virgula, em minusculas.

    O cabecalho costuma vir como `application/pdf; charset=binary`, e comparar
    a linha inteira nao casaria.
    """
    return (tipo or "").split(";")[0].strip().lower()


def tipo_de_documento(tipo: str, tipos=TIPOS_DE_DOCUMENTO) -> bool:
    return tipo_principal(tipo) in tipos


def assinatura_confere(tipo: str, conteudo: bytes) -> bool:
    """Se o conteudo comeca como o tipo anunciado manda.

    Tipo sem assinatura conhecida passa: a conferencia existe para pegar o
    engano grosseiro, e nao para inventar regra sobre formato que ninguem leu.
    """
    esperada = ASSINATURAS.get(tipo_principal(tipo))
    if esperada is None:
        return True
    return bool(conteudo) and conteudo.startswith(esperada)


class CapturaDeDocumento:
    """Intercepta as requisicoes da pagina e fica com a primeira que for
    documento.

    A PRIMEIRA, e nao a maior: o clique foi num documento so, e a primeira
    depois dele e a dele. Ficar com a maior pareceria mais esperto e seria
    adivinhacao.
    """

    def __init__(self, pagina: Any, guarda: Any, *,
                 tipos=TIPOS_DE_DOCUMENTO,
                 teto: int = TETO_EM_MEMORIA,
                 rotulo: str = "peca lida na tela") -> None:
        self._pagina = pagina
        self._guarda = guarda
        self._tipos = tipos
        self._teto = teto
        self._rotulo = rotulo
        self.peca: Optional[PecaEmMemoria] = None
        self.endereco: str = ""
        self.recusas: list[str] = []
        # QUAIS TIPOS A TELA BUSCOU, e quantas vezes cada um. Serve para
        # descobrir COMO um portal novo entrega a peca sem adivinhar: se o
        # visualizador trouxer imagem por folha em vez de documento, isso
        # aparece aqui na primeira corrida, e o adaptador nasce sabendo.
        #
        # SO O TIPO, nunca o endereco. Endereco de documento carrega
        # identificador e as vezes o proprio numero do processo, e este
        # relato e feito para ser colado numa conversa.
        self.tipos_vistos: dict = {}
        self._interceptando = False

    # ----------------------------- ciclo -----------------------------

    def __enter__(self) -> "CapturaDeDocumento":
        self._pagina.route(PADRAO_DE_ROTA, self._rotear)
        self._interceptando = True
        return self

    def __exit__(self, *_) -> None:
        try:
            self._pagina.unroute(PADRAO_DE_ROTA, self._rotear)
        except Exception:
            pass
        self._interceptando = False

    @property
    def interceptando(self) -> bool:
        return self._interceptando

    # ----------------------------- rota -----------------------------

    def _rotear(self, rota: Any) -> None:
        try:
            self._atender(rota)
        except Exception as erro:
            self.recusas.append(
                f"uma requisicao nao pode ser examinada ({type(erro).__name__})")
            self._soltar(rota)

    @staticmethod
    def _soltar(rota: Any) -> None:
        """Devolve a requisicao ao navegador, aconteca o que acontecer.

        Rota sem desfecho deixa a tela pendurada, e um documento perdido e
        muito melhor que uma tela travada esperando para sempre.
        """
        try:
            rota.fallback()
        except Exception:
            pass

    def _atender(self, rota: Any) -> None:
        pedido = rota.request
        if getattr(pedido, "resource_type", "") in NAO_SAO_DOCUMENTO:
            return self._soltar(rota)

        if self.peca is not None:
            return self._soltar(rota)  # ja temos o documento

        resposta = rota.fetch()
        cabecalhos = {k.lower(): v for k, v in (resposta.headers or {}).items()}
        tipo = cabecalhos.get("content-type", "")

        principal = tipo_principal(tipo) or "(sem tipo)"
        self.tipos_vistos[principal] = self.tipos_vistos.get(principal, 0) + 1

        if not tipo_de_documento(tipo, self._tipos):
            return rota.fulfill(response=resposta)

        endereco = getattr(pedido, "url", "") or ""

        # A TRAVA ANTES DOS BYTES. Decidir depois de ja ter o conteudo na mao
        # tornaria a conferencia decorativa.
        decisao = self._guarda.avaliar(Acao.VISUALIZAR, endereco)
        if not decisao.permitido:
            self.recusas.append(f"a trava recusou: {decisao.motivo}")
            return rota.fulfill(response=resposta)

        anunciado = cabecalhos.get("content-length", "")
        if anunciado.isdigit() and int(anunciado) > self._teto:
            self.recusas.append(
                f"o documento tem {int(anunciado)} bytes e o teto em memoria e "
                f"{self._teto}. Para peca desse porte, use o download.")
            return rota.fulfill(response=resposta)

        conteudo = resposta.body()
        if not conteudo:
            self.recusas.append("a resposta veio sem conteudo")
            return rota.fulfill(response=resposta)
        if len(conteudo) > self._teto:
            self.recusas.append(
                f"o documento tem {len(conteudo)} bytes e o teto em memoria e "
                f"{self._teto}. Para peca desse porte, use o download.")
            return rota.fulfill(response=resposta, body=conteudo)
        if not assinatura_confere(tipo, conteudo):
            self.recusas.append(
                f"a resposta anunciou {tipo_principal(tipo)!r} e o conteudo nao "
                "comeca como tal. Nada foi guardado, porque peca errada em "
                "silencio e pior que peca nenhuma.")
            return rota.fulfill(response=resposta, body=conteudo)

        self.peca = PecaEmMemoria(conteudo, rotulo=self._rotulo)
        self.endereco = endereco
        return rota.fulfill(response=resposta, body=conteudo)


def porque_nao_veio(captura: "CapturaDeDocumento") -> str:
    """Uma frase para o advogado quando nada foi capturado.

    Silencio e o pior desfecho possivel num relato: "nao deu" nao diz se o
    clique errou o alvo, se a trava barrou ou se o documento era grande demais.
    """
    if captura.peca is not None:
        return ""
    if captura.recusas:
        return "; ".join(captura.recusas[:3])
    frase = ("nenhuma requisicao da tela trouxe documento. O clique pode ter "
             "aberto outra coisa, ou o portal pode entregar a peca por um "
             "caminho que ainda nao foi lido nesta tela.")
    if captura.tipos_vistos:
        # O QUE A TELA BUSCOU responde a pergunta seguinte antes de ela ser
        # feita: num portal que entrega imagem por folha, por exemplo, a
        # contagem mostra isso e o adaptador nasce sabendo.
        contagem = ", ".join(
            f"{tipo} ({quantas})"
            for tipo, quantas in sorted(captura.tipos_vistos.items(),
                                        key=lambda par: -par[1])[:8])
        frase += f" A tela buscou: {contagem}."
    return frase


# ==========================================================================
# A MONTAGEM: capturar, conferir, extrair o texto e registrar.
#
# Daqui para baixo nao ha nada que saiba de portal. O adaptador de cada portal
# responde quatro perguntas, e so elas: como chegar a lista de documentos, como
# achar a peca pedida, qual elemento clicar e como saber que abriu. O que vem
# depois do clique e identico em todos, e e isto.
# ==========================================================================

# Quanto esperar o documento depois do clique. Nao e o tempo do download: o
# portal ja esta buscando a peca para desenhar na tela, e o que se espera e a
# resposta chegar.
ESPERA_APOS_O_CLIQUE = 20


def ler_peca_na_tela(pagina: Any, guarda: Any, *, clicar: Any,
                     onde: Any = None,
                     estado: Any = None, solicitante: Optional[str] = None,
                     tribunal: str = "", sistema: str = "", numero: str = "",
                     peca: str = "",
                     teto: int = TETO_EM_MEMORIA,
                     segundos: int = ESPERA_APOS_O_CLIQUE,
                     ocr: bool = True) -> dict:
    """Clica no documento e devolve o TEXTO dele, sem gravar arquivo.

    `clicar` e do adaptador: uma funcao sem argumentos que aciona o documento
    naquele portal. O miolo nao sabe qual seletor e, e nao deve saber; quem
    sabe e quem conferiu a tela, e e por isso que a trava consegue nomear o
    alvo.

    `onde` e a pagina OU o contexto do navegador. No PJe a peca abre em ABA
    NOVA, e interceptacao instalada so na aba atual nasceria sem valer na aba
    que importa. Os dois objetos tem `route` e `unroute`, entao o miolo aceita
    qualquer um e quem escolhe e o adaptador.

    Devolve `{"texto", "folhas", "endereco", "bytes", ...}` ou `{"erro"}`.
    Nunca devolve caminho de arquivo, porque nao ha arquivo.
    """
    from .pecas import texto_das_folhas

    alvo = onde if onde is not None else pagina

    with CapturaDeDocumento(alvo, guarda, teto=teto,
                            rotulo=peca or "peca lida na tela") as captura:
        clicar()
        try:
            pagina.wait_for_timeout(segundos * 1000)
        except Exception:
            pass

    if captura.peca is None:
        motivo = porque_nao_veio(captura)
        _registrar(estado, solicitante, tribunal, sistema, numero, peca,
                   f"sem documento: {motivo}")
        return {"erro": "O documento nao foi obtido.", "motivo": motivo}

    lido = texto_das_folhas(captura.peca, 1, None, ocr=ocr)
    if "erro" in lido:
        _registrar(estado, solicitante, tribunal, sistema, numero, peca,
                   f"documento obtido e ilegivel: {lido['erro']}")
        # O TAMANHO VAI JUNTO. Sem ele, "nao deu para abrir" nao distingue
        # resposta vazia de arquivo cifrado, e as duas pedem coisas opostas.
        return {"erro": lido["erro"], "bytes": captura.peca.tamanho,
                "endereco": captura.endereco}

    lido["endereco"] = captura.endereco
    lido["bytes"] = captura.peca.tamanho
    lido["gravado"] = False
    _registrar(estado, solicitante, tribunal, sistema, numero, peca,
               f"{lido.get('folhas_na_peca', 0)} folha(s), "
               f"{captura.peca.tamanho} byte(s), sem gravar")
    return lido


def _registrar(estado: Any, solicitante, tribunal, sistema, numero, peca,
               resultado: str) -> None:
    """A auditoria sabe quem VIU, e nao so quem baixou.

    Com credencial compartilhada, o portal do tribunal nao distingue quem
    acessou, e a unica resposta possivel a "quem leu esta peca" esta aqui.
    Falhar no registro nao derruba a leitura: o advogado ja tem o texto, e
    perde-lo por causa do diario seria o pior dos dois mundos.
    """
    if estado is None:
        return
    try:
        estado.registrar(
            acao="leitura_de_peca_no_portal", solicitante=solicitante,
            tribunal=tribunal, sistema=sistema, numero=numero,
            resultado=f"peca {peca}: {resultado}" if peca else resultado,
        )
    except Exception:
        pass
