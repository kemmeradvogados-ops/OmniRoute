"""O relogio deste computador contra o relogio do tribunal, antes do codigo.

Nasceu em 01/12/2026, do lote 1 da pesquisa de videos. Um video oficial da
Justica Federal de Santa Catarina mostra que codigo de autenticador recusado
costuma ser relogio errado. Aqui o caso pesa mais que para quem digita o codigo
do celular: o codigo sai do cofre, calculado pelo relogio DESTE computador, e
relogio adiantado ou atrasado vira codigo que o portal recusa. Recusa custa
tentativa da credencial do escritorio, que e uma so.

`justica-credenciais testar` ja mostrava o horario e os codigos vizinhos, mas
quem comparava era a pessoa, e so quando lembrava de rodar. Esta conferencia
roda sozinha, antes da senha ser digitada, quando nada ainda foi gasto.

DE ONDE VEM A HORA CERTA: do proprio servidor do tribunal, pelo cabecalho
`Date` da resposta. E o relogio que vai julgar o codigo, entao e contra ele que
importa medir. A pergunta sai de dentro da pagina ja aberta, para a raiz do
mesmo endereco e com HEAD, que nao executa acao nenhuma: perguntar ao endereco
da propria tela poderia repetir uma acao do portal so para ler a hora.

SEM MEDIDA NAO SE PARA. Se o servidor nao manda o cabecalho, ou a pergunta
falha, o login segue como seguia antes desta conferencia existir. Parar por
falta de medida trocaria um risco por um bloqueio, e a ausencia de medida nao
prova relogio errado. O que esta conferencia NAO faz e dizer que o relogio esta
certo quando nao mediu.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Optional

# O codigo muda a cada 30 segundos. Com o relogio uma janela inteira fora, o
# codigo gerado ja e o da janela vizinha, e so passa se o portal aceitar a
# vizinha. Quantas janelas cada portal aceita nao foi medido [Nao verificado]:
# por isso a recusa vem em uma janela, e nao em duas.
LIMITE_PARA_RECUSAR = 30

# Abaixo disto a diferenca e ruido: o cabecalho tem precisao de um segundo, e a
# viagem da resposta soma mais um pouco. Acima, ainda funciona, mas ja e hora de
# acertar o relogio antes que piore.
LIMITE_PARA_AVISAR = 10

# Dentro da pagina: a hora do servidor e a hora local NO MESMO INSTANTE em que a
# resposta chegou. Medir a hora local depois, no Python, somaria a volta do
# navegador ao desvio.
_PERGUNTAR_A_HORA = """async () => {
  try {
    const r = await fetch(location.origin + '/', {
      method: 'HEAD', cache: 'no-store', credentials: 'same-origin'});
    return {data: r.headers.get('date'), local: Date.now()};
  } catch (e) {
    return null;
  }
}"""


@dataclass(frozen=True)
class Conferencia:
    """O resultado, com o desvio em segundos (servidor menos local).

    Desvio positivo: o relogio deste computador esta ATRASADO.
    """

    situacao: str  # "sem_medida", "certo", "aviso" ou "recusa"
    desvio: Optional[float] = None

    @property
    def impede(self) -> bool:
        return self.situacao == "recusa"


def desvio_em_segundos(data_do_servidor: Optional[str],
                       local: datetime) -> Optional[float]:
    """Servidor menos local, ou None se o cabecalho nao for uma data."""
    if not data_do_servidor:
        return None
    try:
        servidor = parsedate_to_datetime(data_do_servidor)
    except (TypeError, ValueError, IndexError):
        return None
    if servidor is None:
        return None
    if servidor.tzinfo is None:
        servidor = servidor.replace(tzinfo=timezone.utc)
    if local.tzinfo is None:
        local = local.replace(tzinfo=timezone.utc)
    return (servidor - local).total_seconds()


def classificar(desvio: Optional[float]) -> Conferencia:
    if desvio is None:
        return Conferencia("sem_medida")
    if abs(desvio) >= LIMITE_PARA_RECUSAR:
        return Conferencia("recusa", desvio)
    if abs(desvio) >= LIMITE_PARA_AVISAR:
        return Conferencia("aviso", desvio)
    return Conferencia("certo", desvio)


def perguntar_ao_servidor(pagina: Any) -> Conferencia:
    """Mede pela pagina aberta. Qualquer falha vira `sem_medida`."""
    try:
        resposta = pagina.evaluate(_PERGUNTAR_A_HORA)
    except Exception:
        return Conferencia("sem_medida")
    if not isinstance(resposta, dict):
        return Conferencia("sem_medida")
    local_ms = resposta.get("local")
    if not isinstance(local_ms, (int, float)):
        return Conferencia("sem_medida")
    local = datetime.fromtimestamp(local_ms / 1000, tz=timezone.utc)
    return classificar(desvio_em_segundos(resposta.get("data"), local))


def descrever(conferencia: Conferencia) -> str:
    """Uma linha para o operador: quanto, e para que lado."""
    if conferencia.desvio is None:
        return "nao foi possivel medir o relogio contra o servidor do tribunal"
    segundos = round(abs(conferencia.desvio))
    if segundos == 0:
        # "0s adiantado" foi o que a primeira medicao em campo imprimiu, em
        # 01/12/2026: verdade, e confuso. Abaixo de um segundo, bate.
        return ("o relogio deste computador bate com o do servidor do tribunal "
                "(diferenca abaixo de 1s)")
    lado = "atrasado" if conferencia.desvio > 0 else "adiantado"
    return (f"o relogio deste computador esta {segundos}s {lado} em relacao "
            f"ao servidor do tribunal")


ACERTAR_O_RELOGIO = (
    "  Acerte o horario do Windows e repita o comando. No Windows 10 e 11 o",
    "  caminho e Configuracoes, Hora e idioma, Data e hora, botao",
    "  'Sincronizar agora' [nomes da tela nao conferidos nesta maquina].",
)
