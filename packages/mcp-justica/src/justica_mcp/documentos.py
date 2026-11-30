"""Copia de documentos do processo.

DECISAO CENTRAL: os documentos sao buscados pelo ENDERECO, reaproveitando a
sessao autenticada, e nao clicando nos links da tela.

Clicar seria o caminho obvio, e e o pior. Um clique pode abrir aba, disparar
script, cair em elemento vizinho ou levar a tela que nao se pretendia visitar,
e este projeto existe porque um clique errado no portal custa caro. Buscar pelo
endereco nao clica em nada, nao navega, nao muda a pagina: usa os mesmos
cookies da sessao para pedir o arquivo e pronto.

O que este modulo NAO faz: nao toca no painel de expedientes e nao abre
intimacao pendente. Os documentos vem da lista de eventos, que sao os autos.

[Nao verificado] Se baixar documento do proprio processo produz algum registro
de ciencia no eproc. A leitura do artigo 5º, §3º, da lei nº. 11.419/06 e que a
ciencia se da pela consulta ao teor da COMUNICACAO, no painel de expedientes,
e nao pela leitura dos autos. Ainda assim, a primeira execucao merece
conferencia do advogado no proprio portal.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urljoin

# NO NIVEL DO MODULO, de proposito: a leitura precisa dele como
# atributo deste modulo. `extracao` nao importa `documentos`, entao
# nao ha ciclo.
from .extracao import extrair_eventos

# Eventos cuja descricao sugere comunicacao processual. Nao sao bloqueados,
# porque documento de evento e parte dos autos, mas vao sinalizados no relato
# para o advogado conferir o que foi copiado.
_PISTAS_COMUNICACAO = ("intimacao", "citacao", "expedient", "comunicacao eletronica")

_INVALIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _sem_acento(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )


def _e_documento(corpo: Any) -> bool:
    """O que chegou e peca de processo, ou e pagina?

    Duas formas valem: PDF, que e o normal, e arquivo compactado, que alguns
    portais entregam. Qualquer outra coisa e tela, e tela com nome de peca
    engana quem le a pasta depois.

    A mesma pergunta ja era feita no caminho do PJe, por `parece_pdf`. Aqui
    faltava, e o zip entra porque este caminho tambem o recebe.
    """
    from .navegador import parece_pdf

    if not corpo:
        return False
    return parece_pdf(corpo) or bytes(corpo[:4]) == b"PK\x03\x04"


def nome_de_arquivo(evento: str, rotulo: str, extensao: str) -> str:
    """Nome previsivel e ordenavel, seguro em qualquer sistema de arquivos."""
    limpo = _INVALIDOS.sub("-", _sem_acento(rotulo)).strip(" .-") or "documento"
    return f"ev{str(evento).zfill(4)}-{limpo[:60]}{extensao}"


def _extensao(resposta: Any, endereco: str) -> str:
    tipo = (resposta.headers.get("content-type") or "").split(";")[0].strip().lower()
    por_tipo = {
        "application/pdf": ".pdf", "text/html": ".html", "image/jpeg": ".jpg",
        "image/png": ".png", "application/zip": ".zip",
        "application/octet-stream": ".bin",
    }
    if tipo in por_tipo:
        return por_tipo[tipo]
    achado = re.search(r"\.(pdf|html?|jpe?g|png|zip|docx?|rtf)(?:$|\?)", endereco, re.I)
    return f".{achado.group(1).lower()}" if achado else ".bin"


def parece_comunicacao(descricao: str) -> bool:
    texto = _sem_acento((descricao or "").lower())
    return any(p in texto for p in _PISTAS_COMUNICACAO)


@dataclass
class Copia:
    evento: str
    rotulo: str
    arquivo: Optional[str] = None
    bytes_gravados: int = 0
    de_comunicacao: bool = False
    erro: Optional[str] = None


@dataclass
class Resultado:
    pasta: Path
    copias: list[Copia] = field(default_factory=list)
    eventos_sem_documento: int = 0

    @property
    def gravadas(self) -> list[Copia]:
        return [c for c in self.copias if c.arquivo]

    @property
    def falhas(self) -> list[Copia]:
        return [c for c in self.copias if c.erro]

    def resumo(self) -> list[str]:
        linhas = [
            f"copiados: {len(self.gravadas)}   falhas: {len(self.falhas)}   "
            f"eventos sem documento: {self.eventos_sem_documento}",
        ]
        comunicacoes = [c for c in self.gravadas if c.de_comunicacao]
        if comunicacoes:
            linhas.append(
                f"{len(comunicacoes)} documento(s) vieram de evento de comunicacao "
                f"processual; confira no portal se era o esperado."
            )
        for c in self.falhas[:5]:
            linhas.append(f"  falhou ev{c.evento} {c.rotulo}: {c.erro}")
        return linhas


def baixar_documentos_dos_eventos(
    pagina: Any,
    guarda: Any,
    eventos: list[dict],
    destino: Path,
    *,
    quantos_eventos: int,
) -> Resultado:
    """Copia os documentos dos N eventos mais recentes.

    A lista de eventos ja vem do mais recente para o mais antigo, como o portal
    a apresenta.
    """
    from .core.guarda_navegacao import Acao

    destino.mkdir(parents=True, exist_ok=True)
    resultado = Resultado(pasta=destino)

    for evento in eventos[:quantos_eventos]:
        documentos = evento.get("documentos") or []
        if not documentos:
            resultado.eventos_sem_documento += 1
            continue
        de_comunicacao = parece_comunicacao(evento.get("descricao", ""))

        for documento in documentos:
            copia = Copia(
                evento=evento.get("evento", "?"),
                rotulo=documento.get("rotulo", "documento"),
                de_comunicacao=de_comunicacao,
            )
            endereco = documento.get("endereco") or ""
            if not endereco or endereco.lower().startswith("javascript:"):
                copia.erro = "sem endereco direto; o link depende de script da pagina"
                resultado.copias.append(copia)
                continue

            absoluto = urljoin(pagina.url, endereco)
            decisao = guarda.avaliar(Acao.BAIXAR, absoluto, url=absoluto)
            if not decisao.permitido:
                copia.erro = decisao.motivo
                resultado.copias.append(copia)
                continue

            try:
                # Pelo endereco, com os cookies da sessao. Nao clica, nao
                # navega, nao muda a pagina.
                resposta = pagina.context.request.get(absoluto, timeout=60000)
                if not resposta.ok:
                    copia.erro = f"HTTP {resposta.status}"
                    resultado.copias.append(copia)
                    continue
                conteudo = resposta.body()
                arquivo = destino / nome_de_arquivo(
                    copia.evento, copia.rotulo, _extensao(resposta, absoluto)
                )
                if not _e_documento(conteudo):
                    # PAGINA NAO E PECA, e anotar uma como a outra e pior que
                    # falhar, porque falha se ve.
                    #
                    # Item 9 da auditoria de 30/10/2026: este caminho gravou
                    # `ev0105-CERT1.html` e outras duas em vez dos PDFs, e
                    # anotou as tres como copias bem sucedidas, com bytes
                    # gravados. O indice passou a dizer que as pecas estavam
                    # copiadas. A auditoria resumiu o dano numa frase exata: "o
                    # documento parece baixado, mas nao esta".
                    #
                    # O que costuma vir assim e sessao expirada, tela de erro
                    # ou moldura de visualizador. Nenhuma delas e o documento.
                    recusado = arquivo.with_suffix(
                        arquivo.suffix + ".recusado" + arquivo.suffix)
                    try:
                        # GUARDADO, e nao descartado: e a prova do que o portal
                        # devolveu, e joga-la fora obrigaria outra autenticacao
                        # para descobrir o que houve.
                        recusado.write_bytes(conteudo)
                    except OSError:
                        pass
                    copia.erro = (
                        f"o que veio nao e PDF nem arquivo compactado "
                        f"({len(conteudo)} byte(s), comeca com "
                        f"{conteudo[:20]!r}). Costuma ser sessao expirada ou "
                        f"tela de erro. Guardado em {recusado.name} para "
                        f"conferencia; a peca NAO foi copiada.")
                    resultado.copias.append(copia)
                    continue
                arquivo.write_bytes(conteudo)
                copia.arquivo = str(arquivo)
                copia.bytes_gravados = len(conteudo)
            except Exception as exc:
                copia.erro = f"{type(exc).__name__}: {exc}"
            resultado.copias.append(copia)

    return resultado


# ==========================================================================
# LER PECA SEM GRAVAR, NO EPROC
#
# Dos tres portais, este e o mais simples, e nao por sorte: o que importa ja
# estava medido aqui desde outubro.
#
#   - `extrair_eventos` le a tabela `tblEventos`, e cada documento do evento
#     ja vem com ROTULO e ENDERECO PROPRIO;
#   - `baixar_documentos_dos_eventos` ja busca pelo endereco, com os cookies
#     da sessao, sem clicar e sem navegar;
#   - e ja confere se o que chegou e documento, depois de a auditoria de
#     30/10/2026 flagrar tres telas gravadas como se fossem pecas.
#
# Entao aqui nao ha interceptacao de rede, como no PJe, nem blob, como no
# Portal de Servicos. Ha uma busca por endereco cujos bytes PARAM NA MEMORIA.


class DocumentoIndisponivel(RuntimeError):
    """A peca nao foi obtida, e nada foi gravado."""


def escolher_documento_do_evento(eventos: list, pedido: str = "") -> dict:
    """O UNICO documento que o pedido identifica, ou uma recusa que lista.

    O pedido casa com o NUMERO DO EVENTO, quando aquele evento tem um
    documento so, ou com o ROTULO do documento. Evento com mais de um
    documento recusa e lista os rotulos: pegar o errado seria pior que nao
    pegar, porque o advogado leria outra peca sem ter como perceber.

    Em branco RECUSA, como no e-SAJ e no Portal de Servicos. So o PJe escolhe
    sozinho, e la porque a ordem da linha do tempo foi conferida em campo.
    """
    disponiveis = [
        {"evento": e.get("evento", "?"), "descricao": e.get("descricao", ""),
         **d}
        for e in eventos for d in (e.get("documentos") or [])
    ]
    rotulos = ", ".join(d.get("rotulo") or "?" for d in disponiveis) or "nenhum"

    # A INTEGRA, ANTES DE DIZER QUE NAO HA.
    #
    # Dica do advogado em 30/11/2026: o eproc abre o processo mas NAO libera
    # os documentos ate se clicar em "Acesso integra do processo", no quadro
    # Acoes. Enquanto isso nao acontece, os eventos aparecem sem ligacao, com
    # parte dos anexos, ou sem documento nenhum.
    #
    # A extensao ja sabe clicar nesse link, em `portal._acesso_a_integra`, mas
    # so o caminho do download o usa. A leitura nao o conhecia, e diria "nao
    # achei" onde a resposta certa e "os documentos ainda nao foram
    # liberados". Lida como ausencia, o advogado para de procurar uma peca que
    # existe.
    #
    # EVENTOS SIM, DOCUMENTOS NENHUM e o sinal. Com qualquer documento na
    # tabela a integra esta liberada, e mencioná-la ali mandaria o advogado
    # gastar uma autenticacao a toa.
    if eventos and not disponiveis:
        raise DocumentoIndisponivel(
            "A tabela de eventos tem "
            f"{len(eventos)} evento(s) e NENHUM documento. No eproc isso "
            "costuma ser falta de acesso aos autos, e nao falta da peca: o "
            "portal so libera os documentos depois do clique em \"Acesso "
            "integra do processo\", no quadro Acoes, que pede o codigo do "
            "autenticador ao advogado. Nada foi lido, e isto NAO diz que o "
            "processo esta sem pecas.")

    procurado = (pedido or "").strip()
    if not procurado:
        raise DocumentoIndisponivel(
            "Preciso saber QUAL peca ler: informe o numero do evento, quando "
            f"ele tiver um documento so, ou o rotulo. Ha: {rotulos}.")

    # EVENTO E ROTULO JUNTOS, que e o que a recusa de rotulo repetido manda
    # fazer. Medido em 30/11/2026, no proprio arquivo dos autos do processo de
    # referencia: os rotulos SE REPETEM entre eventos, e `CERT1` aparece em
    # tres deles. A recusa ja mandava informar o evento junto, e o codigo nao
    # aceitava: mensagem que manda fazer o impossivel e pior que mensagem
    # muda, porque o advogado tenta, falha e nao entende.
    partido = re.split(r"[:/\s]+", procurado, maxsplit=1)
    if len(partido) == 2 and partido[0].isdigit() and partido[1]:
        evento_pedido, rotulo_pedido = partido[0], partido[1].strip()
        exatos = [d for d in disponiveis
                  if d["evento"] == evento_pedido
                  and (d.get("rotulo") or "").strip() == rotulo_pedido]
        if len(exatos) == 1:
            return _conferir_o_endereco(exatos[0])
        if len(exatos) > 1:
            raise DocumentoIndisponivel(
                f"O evento {evento_pedido} tem {len(exatos)} documentos "
                f"chamados {rotulo_pedido!r}. Nada foi lido.")
        raise DocumentoIndisponivel(
            f"O evento {evento_pedido} nao tem {rotulo_pedido!r}. Ha: "
            f"{rotulos}.")

    por_rotulo = [d for d in disponiveis
                  if (d.get("rotulo") or "").strip() == procurado]
    if len(por_rotulo) == 1:
        return _conferir_o_endereco(por_rotulo[0])
    if len(por_rotulo) > 1:
        onde = ", ".join(sorted({d["evento"] for d in por_rotulo}, key=str))
        exemplo = sorted({d["evento"] for d in por_rotulo}, key=str)[0]
        # ENSINA A FORMA CERTA, com exemplo pronto. Dizer o que fazer, e nao
        # so que deu errado.
        raise DocumentoIndisponivel(
            f"{procurado!r} aparece em {len(por_rotulo)} eventos: {onde}. "
            f"Informe evento:rotulo, por exemplo {exemplo}:{procurado}. "
            "Nada foi lido.")

    do_evento = [d for d in disponiveis if d["evento"] == procurado]
    if not do_evento:
        raise DocumentoIndisponivel(
            f"Nao achei {procurado!r} nos eventos. Ha: {rotulos}.")
    if len(do_evento) > 1:
        quais = ", ".join(d.get("rotulo") or "?" for d in do_evento)
        raise DocumentoIndisponivel(
            f"O evento {procurado} tem {len(do_evento)} documentos: {quais}. "
            "Peca pelo rotulo. Nada foi lido.")
    return _conferir_o_endereco(do_evento[0])


def _conferir_o_endereco(documento: dict) -> dict:
    """Endereco que nao da para buscar nao vira peca.

    `javascript:` nao e endereco: o link depende de script da pagina, e o
    caminho do download ja recusava esse caso. A leitura usa a MESMA regra,
    porque duas regras para a mesma coisa divergem.
    """
    endereco = (documento.get("endereco") or "").strip()
    if not endereco:
        raise DocumentoIndisponivel(
            f"O documento {documento.get('rotulo') or '?'} nao tem endereco. "
            "Nada foi lido.")
    if endereco.lower().startswith("javascript:"):
        raise DocumentoIndisponivel(
            f"O documento {documento.get('rotulo') or '?'} nao tem endereco "
            "direto: o link depende de script da pagina. Nada foi lido.")
    return documento


def bytes_do_documento(pagina: Any, guarda: Any, endereco: str,
                       segundos: int = 60) -> bytes:
    """Busca o documento pelo endereco e devolve os bytes, SEM gravar.

    Pelo endereco, com os cookies da sessao: nao clica, nao navega e nao muda
    a pagina, que e o padrao do projeto desde a Fase 2.

    A TRAVA AVALIA ANTES DA REDE. Barrada, nada e buscado: o alvo pode ser
    expediente, e abrir expediente dispara a ciencia e inicia o prazo, por
    forca da lei nº. 11.419/06, artigo 5º, § 3º.
    """
    from .core.guarda_navegacao import Acao

    absoluto = urljoin(getattr(pagina, "url", "") or "", endereco)
    decisao = guarda.avaliar(Acao.VISUALIZAR, absoluto, url=absoluto)
    if not decisao.permitido:
        raise DocumentoIndisponivel(
            f"A trava barrou a leitura: {decisao.motivo}. Nada foi buscado.")

    resposta = pagina.context.request.get(absoluto, timeout=segundos * 1000)
    if not resposta.ok:
        raise DocumentoIndisponivel(
            f"O portal respondeu HTTP {resposta.status} ao pedido do "
            "documento. Nada foi lido.")
    conteudo = resposta.body()
    if not _e_documento(conteudo):
        # PAGINA NAO E PECA. Item 9 da auditoria de 30/10/2026: tres telas
        # foram gravadas como se fossem pecas e anotadas como copias bem
        # sucedidas. O que costuma vir assim e sessao expirada, tela de erro
        # ou moldura de visualizador.
        raise DocumentoIndisponivel(
            f"O que o portal devolveu nao e documento ({len(conteudo or b'')} "
            "byte(s)): costuma ser sessao expirada, tela de erro ou moldura "
            "de visualizador. Nada foi lido.")
    return conteudo


def _registrar_leitura(*, estado: Any = None, solicitante: Any = None,
                       tribunal: str = "", numero: str = "", peca: str = "",
                       resultado: str = "") -> None:
    """Anota que alguem LEU uma peca, e nunca derruba a leitura.

    Delega ao mesmo registro dos outros portais: auditoria em dois lugares
    responderia a mesma pergunta de dois jeitos.
    """
    try:
        from .captura import _registrar

        _registrar(estado, solicitante, tribunal, "eproc", numero, peca,
                   resultado)
    except Exception:
        # A peca ja foi obtida e a autenticacao ja foi paga; perder tudo por
        # falha de anotacao seria trocar o que importa pelo que apoia.
        pass


def ler_peca_dos_eventos(pagina: Any, guarda: Any, *, peca: str = "",
                         estado: Any = None, solicitante: Optional[str] = None,
                         tribunal: str = "", numero: str = "",
                         ocr: bool = True, segundos: int = 60) -> dict:
    """Le UMA peca do eproc, sem gravar arquivo nenhum.

    Recebe a pagina do PROCESSO ja aberto: nao autentica e nao busca. O que
    ela faz e escolher o documento entre os que a tabela de eventos ja lista,
    buscar pelo endereco e parar na memoria.

    Nao ha interceptacao de rede nem blob aqui: neste portal o endereco do
    documento ja vem na propria tabela, e busca por endereco nao clica, nao
    navega e nao muda a pagina.
    """
    from .fonte import PecaEmMemoria
    from .pecas import texto_das_folhas

    eventos = extrair_eventos(pagina)
    if not eventos:
        # AUSENCIA DE TABELA NAO E PROCESSO SEM PECAS. A autenticacao ja foi
        # paga, e confundir as duas faria o advogado parar de procurar.
        raise DocumentoIndisponivel(
            "A tabela de eventos nao foi encontrada na tela, entao nao da "
            "para saber que pecas existem. Isto NAO diz que o processo nao "
            "tem pecas. Nada foi lido.")

    escolhido = escolher_documento_do_evento(eventos, peca)
    try:
        dados = bytes_do_documento(pagina, guarda, escolhido["endereco"],
                                   segundos)
    except DocumentoIndisponivel as exc:
        _registrar_leitura(estado=estado, solicitante=solicitante,
                           tribunal=tribunal, numero=numero,
                           peca=escolhido.get("rotulo") or "?",
                           resultado=f"peca nao veio: {exc}")
        raise

    em_memoria = PecaEmMemoria(
        dados, rotulo=f"peca {escolhido.get('rotulo')} do evento "
                      f"{escolhido.get('evento')}")
    lido = texto_das_folhas(em_memoria, 1, None, ocr=ocr)
    lido["peca"] = escolhido.get("rotulo") or "?"
    lido["evento"] = escolhido.get("evento") or "?"
    lido["rotulo"] = escolhido.get("descricao") or ""
    lido["bytes"] = len(dados)
    # DITO EM VOZ ALTA, e nao presumido por quem le a resposta.
    lido["gravado_em_disco"] = False
    _registrar_leitura(
        estado=estado, solicitante=solicitante, tribunal=tribunal,
        numero=numero, peca=lido["peca"],
        resultado=("peca lida na memoria, sem gravar" if "erro" not in lido
                   else f"peca obtida e ilegivel: {lido['erro']}"))
    return lido
