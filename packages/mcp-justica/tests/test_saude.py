"""Saude da credencial (src/justica_mcp/saude.py). Executa o caminho inteiro,
trocando so o cofre e o navegador."""

from __future__ import annotations

from types import SimpleNamespace

from justica_mcp import saude
from justica_mcp.core.cofre import Identidade

DATA = "Tue, 01 Dec 2026 17:02:13 GMT"
SERVIDOR_MS = 1796144533000  # 01/12/2026 17:02:13 UTC


class _Cofre:
    """Presenca por par, e sementes iguais entre TRF2 e TJRJ (o defeito)."""

    def __init__(self, faltando=(), iguais=()):
        self.faltando = set(faltando)
        self.iguais = set(iguais)

    def situacao(self, identidade):
        pronta = identidade.rotulo not in self.faltando
        return {"login_guardado": pronta, "senha_guardada": pronta,
                "semente_guardada": identidade.sistema == "eproc",
                "pronta_para_uso": pronta}

    def onde_mais_esta_esta_semente(self, identidade, candidatas):
        if identidade.rotulo not in self.iguais:
            return []
        return [c.rotulo for c in candidatas
                if c.rotulo in self.iguais and c.rotulo != identidade.rotulo]


PARES = [Identidade("TRF2", "eproc"), Identidade("TJRJ", "eproc"),
         Identidade("TJRJ", "dcp")]


class _Pagina:
    def __init__(self, local_ms_por_url):
        self.local = local_ms_por_url
        self.url = None
        self.visitas = []

    def goto(self, url, **kw):
        self.visitas.append(url)
        self.url = url
        if url.endswith("/caiu"):
            raise TimeoutError("sem resposta")

    def evaluate(self, script):
        return {"data": DATA, "local": self.local[self.url]}


def _abrir_com(pagina, fechados):
    def abrir(oculto):
        return (lambda: fechados.append(True)), pagina
    return abrir


CONFIGS = [
    SimpleNamespace(tribunal="TRF2", sistema="eproc", url="https://eproc.exemplo/a"),
    SimpleNamespace(tribunal="TJRJ", sistema="eproc", url="https://eproc.exemplo/b"),
    SimpleNamespace(tribunal="TJSP", sistema="esaj", url="https://esaj.exemplo/caiu"),
]


def test_cofre_aponta_par_incompleto_e_semente_repetida():
    linhas = saude.avaliar_cofre(_Cofre(faltando={"TJRJ / dcp"},
                                        iguais={"TRF2 / eproc", "TJRJ / eproc"}), PARES)
    por_par = {l["par"]: l for l in linhas}
    assert por_par["TJRJ / dcp"]["pronta"] is False
    assert por_par["TRF2 / eproc"]["semente_igual_a"] == ["TJRJ / eproc"]
    assert por_par["TJRJ / dcp"]["semente_igual_a"] == []


def test_relogio_de_cada_portal_e_o_que_nao_respondeu():
    pagina = _Pagina({"https://eproc.exemplo/a": SERVIDOR_MS + 1000,
                      "https://eproc.exemplo/b": SERVIDOR_MS + 90_000})
    fechados = []
    medidas = saude.medir_relogios(CONFIGS, abrir=_abrir_com(pagina, fechados))
    assert [m["situacao"] for m in medidas] == ["certo", "recusa", "sem_medida"]
    assert medidas[2]["motivo"] == "TimeoutError"
    assert fechados == [True], "o navegador descartavel tem de ser fechado"


def test_terminal_relata_e_devolve_um_quando_ha_problema(capsys):
    pagina = _Pagina({"https://eproc.exemplo/a": SERVIDOR_MS,
                      "https://eproc.exemplo/b": SERVIDOR_MS + 90_000})
    codigo = saude.saude_do_terminal(
        cofre=_Cofre(faltando={"TJRJ / dcp"}, iguais={"TRF2 / eproc", "TJRJ / eproc"}),
        pares=PARES, configs=CONFIGS, abrir=_abrir_com(pagina, []))
    saida = capsys.readouterr().out
    assert codigo == 1
    assert "Nenhuma autenticacao" in saida
    assert "[FALTA] TJRJ / dcp" in saida
    assert "semente IGUAL a de TJRJ / eproc" in saida
    assert "FORA DE HORA" in saida and "90s adiantado" in saida
    assert "não deu para medir" in saida
    assert "Sincronizar agora" in saida


def test_tudo_certo_devolve_zero_e_sem_relogio_nao_abre_navegador(capsys):
    def abrir(oculto):  # pragma: no cover - se for chamado, falhou
        raise AssertionError("abriu navegador com --sem-relogio")

    codigo = saude.saude_do_terminal(cofre=_Cofre(), pares=PARES, configs=CONFIGS,
                                     com_relogio=False, abrir=abrir)
    assert codigo == 0
    assert "nada a corrigir" in capsys.readouterr().out


def test_o_comando_existe_e_chega_ao_modulo(monkeypatch):
    from justica_mcp import portal

    chamadas = []
    monkeypatch.setattr(saude, "saude_do_terminal",
                        lambda **kw: chamadas.append(kw) or 0)
    assert portal.main(["saude", "--sem-relogio"]) == 0
    assert chamadas == [{"com_relogio": False, "oculto": True}]


def test_so_o_relogio_fora_ja_e_problema(capsys):
    """Cada problema conta sozinho: com varios ao mesmo tempo, esquecer de
    contar um deles nao mudava o resultado, e o teste passava calado."""
    pagina = _Pagina({"https://eproc.exemplo/a": SERVIDOR_MS + 90_000})
    codigo = saude.saude_do_terminal(cofre=_Cofre(), pares=PARES,
                                     configs=CONFIGS[:1], abrir=_abrir_com(pagina, []))
    assert codigo == 1


def test_so_o_par_incompleto_ja_e_problema(capsys):
    codigo = saude.saude_do_terminal(cofre=_Cofre(faltando={"TJRJ / dcp"}),
                                     pares=PARES, configs=[], com_relogio=False)
    assert codigo == 1


def test_so_a_semente_repetida_ja_e_problema(capsys):
    codigo = saude.saude_do_terminal(
        cofre=_Cofre(iguais={"TRF2 / eproc", "TJRJ / eproc"}),
        pares=PARES, configs=[], com_relogio=False)
    assert codigo == 1


def test_com_relogio_certo_nao_manda_acertar_o_horario(capsys):
    """Primeira medicao em campo, 01/12/2026: relogios certos e, mesmo assim,
    a instrucao de acertar o horario impressa no fim."""
    pagina = _Pagina({"https://eproc.exemplo/a": SERVIDOR_MS + 300})
    codigo = saude.saude_do_terminal(cofre=_Cofre(), pares=PARES,
                                     configs=CONFIGS[:1], abrir=_abrir_com(pagina, []))
    saida = capsys.readouterr().out
    assert codigo == 0
    assert "Sincronizar agora" not in saida
    assert "bate com o do servidor" in saida
    assert "0s adiantado" not in saida
