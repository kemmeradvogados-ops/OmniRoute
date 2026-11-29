"""De onde vem o documento: arquivo em disco ou bytes que nunca foram gravados.

Nasceu em 28/11/2026, para a leitura de peca SEM baixar. Toda a maquinaria de
texto e de reconhecimento optico foi escrita contra `Path`, e a peca lida na
tela nao tem caminho nenhum: ela existe so em memoria, de proposito.

A tentacao era escrever um segundo caminho, em memoria, ao lado do que ja
funciona. Esta semana mostrou tres vezes o preco disso: tres listas de
seletores de recado em que a unica que conhecia a classe certa nao era a que
imprimia, dois caminhos de login em que so um sabia reconhecer a tela, e duas
listas de aviso que divergiram. Caminho duplicado nao fica duplicado: fica
divergente.

Entao a fonte e UMA, e quem sabe a diferenca entre disco e memoria e este
arquivo, em quatro funcoes curtas.

NADA AQUI GRAVA. A peca em memoria existe para nao tocar o disco, e o unico
arquivo que o reconhecimento optico ainda escreve e a imagem da folha, numa
pasta temporaria que ele mesmo apaga. O documento em si nunca chega la.
"""

from __future__ import annotations

import hashlib
import io
from pathlib import Path
from typing import Any, Union


class PecaEmMemoria:
    """Bytes de um documento que veio da tela e nao foi gravado.

    O `rotulo` e para mensagem ao advogado, nunca para abrir arquivo nenhum:
    nao e caminho, e nao deve virar um.
    """

    __slots__ = ("conteudo", "rotulo", "_digest")

    def __init__(self, conteudo: bytes, rotulo: str = "peca lida na tela") -> None:
        if not isinstance(conteudo, (bytes, bytearray)):
            raise TypeError("PecaEmMemoria recebe bytes, e nao caminho.")
        self.conteudo = bytes(conteudo)
        self.rotulo = rotulo
        self._digest = ""

    @property
    def digest(self) -> str:
        """Resumo do conteudo, calculado UMA vez.

        O cache do reconhecimento optico e por folha, e sem chave estavel ele
        reconheceria a mesma folha de novo a cada chamada. Para arquivo em
        disco a chave sai de nome, tamanho e data, e o comentario de la explica
        por que nao se hasheia o conteudo: vinte e cinco megabytes por leitura
        custariam mais que o proprio reconhecimento. Aqui o caso e outro, os
        bytes ja estao na mao e o resumo sai uma vez so por peca.
        """
        if not self._digest:
            self._digest = hashlib.sha256(self.conteudo).hexdigest()[:32]
        return self._digest

    @property
    def tamanho(self) -> int:
        return len(self.conteudo)

    def __repr__(self) -> str:  # pragma: no cover - conveniencia de depuracao
        return f"PecaEmMemoria({self.rotulo!r}, {self.tamanho} bytes)"


Fonte = Union[Path, PecaEmMemoria]


def em_memoria(fonte: Any) -> bool:
    return isinstance(fonte, PecaEmMemoria)


def entrada_pypdf(fonte: Fonte) -> Any:
    """O que o `PdfReader` aceita: caminho em texto ou objeto de leitura.

    Conferido em 28/11/2026 contra pypdf 6.17: `PdfReader(io.BytesIO(...))`
    abre normalmente.
    """
    if em_memoria(fonte):
        return io.BytesIO(fonte.conteudo)
    return str(fonte)


def entrada_pdfium(fonte: Fonte) -> Any:
    """O que o `PdfDocument` aceita: caminho em texto ou os proprios bytes.

    Conferido em 28/11/2026: `PdfDocument(bytes)` abre e desenha a folha.
    """
    if em_memoria(fonte):
        return fonte.conteudo
    return str(fonte)


def identidade(fonte: Fonte) -> str:
    """Texto estavel que identifica a fonte, para a chave do cache.

    Em disco: nome, tamanho e data de modificacao, como sempre foi. Regravar o
    arquivo muda tamanho ou data, e a chave muda junto.

    Em memoria: o resumo do conteudo. Conteudo igual da chave igual, que e
    melhor do que a regra do disco, e nao pior.
    """
    if em_memoria(fonte):
        return f"memoria|{fonte.digest}"
    caminho = Path(fonte)
    info = caminho.stat()
    return f"{caminho.name}|{info.st_size}|{int(info.st_mtime)}"


def nome(fonte: Fonte) -> str:
    """Como a fonte se chama numa mensagem. Nunca um caminho de verdade."""
    if em_memoria(fonte):
        return fonte.rotulo
    return Path(fonte).name
