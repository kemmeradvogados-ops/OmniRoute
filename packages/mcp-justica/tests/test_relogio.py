"""Conferencia do relogio contra o servidor do tribunal (core/relogio.py)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from justica_mcp.core import relogio

# Formato real do cabecalho Date, como o servidor do eproc do Rio respondeu em
# 01/12/2026 (a hora e da medicao feita nesta sessao).
DATA_DO_SERVIDOR = "Tue, 01 Dec 2026 17:02:13 GMT"
INSTANTE = datetime(2026, 12, 1, 17, 2, 13, tzinfo=timezone.utc)


def _ms(segundos_de_diferenca: float) -> float:
    """Hora local em milissegundos, `segundos_de_diferenca` DEPOIS do servidor."""
    return (INSTANTE.timestamp() + segundos_de_diferenca) * 1000


class _Pagina:
    def __init__(self, resposta=None, erro=None):
        self.resposta, self.erro, self.perguntas = resposta, erro, []

    def evaluate(self, script):
        self.perguntas.append(script)
        if self.erro:
            raise self.erro
        return self.resposta


def test_le_o_cabecalho_real():
    assert relogio.desvio_em_segundos(DATA_DO_SERVIDOR, INSTANTE) == 0


def test_sinal_do_desvio_diz_o_lado():
    # Local 40s a frente do servidor: adiantado, desvio negativo.
    local = datetime.fromtimestamp(_ms(40) / 1000, tz=timezone.utc)
    desvio = relogio.desvio_em_segundos(DATA_DO_SERVIDOR, local)
    assert desvio == -40
    assert "adiantado" in relogio.descrever(relogio.classificar(desvio))
    assert "atrasado" in relogio.descrever(relogio.classificar(40))


@pytest.mark.parametrize("bruto", [None, "", "ontem a tarde", "Tue, 99 Xyz"])
def test_cabecalho_ilegivel_nao_vira_medida(bruto):
    assert relogio.desvio_em_segundos(bruto, INSTANTE) is None
    assert relogio.classificar(None).situacao == "sem_medida"


@pytest.mark.parametrize("desvio,situacao", [
    (0, "certo"), (9.9, "certo"), (-9.9, "certo"),
    (10, "aviso"), (-29, "aviso"),
    (30, "recusa"), (-30, "recusa"), (125, "recusa"),
])
def test_limites(desvio, situacao):
    assert relogio.classificar(desvio).situacao == situacao
    assert relogio.classificar(desvio).impede is (situacao == "recusa")


def test_mede_pela_pagina_com_a_hora_local_do_mesmo_instante():
    pagina = _Pagina({"data": DATA_DO_SERVIDOR, "local": _ms(-75)})
    conferencia = relogio.perguntar_ao_servidor(pagina)
    assert conferencia.situacao == "recusa"
    assert conferencia.desvio == 75  # local atrasado 75s


def test_a_pergunta_vai_a_raiz_com_head_e_nao_ao_endereco_da_tela():
    """Perguntar ao endereco da tela poderia repetir uma acao do portal (o
    eproc poe a acao no endereco) so para ler a hora."""
    pagina = _Pagina({"data": DATA_DO_SERVIDOR, "local": _ms(0)})
    relogio.perguntar_ao_servidor(pagina)
    script = pagina.perguntas[0]
    assert "location.origin + '/'" in script
    assert "method: 'HEAD'" in script
    assert "location.href" not in script


@pytest.mark.parametrize("pagina", [
    _Pagina(erro=RuntimeError("pagina fechada")),
    _Pagina(None),
    _Pagina({"data": None, "local": _ms(0)}),
    _Pagina({"data": DATA_DO_SERVIDOR}),
    _Pagina("texto"),
])
def test_sem_medida_nao_impede(pagina):
    """A ausencia de medida nao prova relogio errado."""
    conferencia = relogio.perguntar_ao_servidor(pagina)
    assert conferencia.situacao == "sem_medida"
    assert not conferencia.impede


class _Estado:
    def __init__(self):
        self.registros = []

    def registrar(self, **kw):
        self.registros.append(kw)


class _Identidade:
    tribunal, sistema, rotulo = "TJRJ", "eproc", "TJRJ / eproc"


def test_portal_para_e_registra_quando_o_relogio_esta_fora(capsys):
    from justica_mcp.portal import _relogio_impede_o_codigo

    estado = _Estado()
    pagina = _Pagina({"data": DATA_DO_SERVIDOR, "local": _ms(90)})
    assert _relogio_impede_o_codigo(pagina, _Identidade(), estado) is True
    saida = capsys.readouterr().out
    assert "90s adiantado" in saida
    assert "nenhuma tentativa foi gasta" in saida
    assert "Sincronizar agora" in saida
    assert estado.registros == [{
        "acao": "login_conferencia_do_relogio", "tribunal": "TJRJ",
        "sistema": "eproc", "resultado": "relogio_fora_de_hora"}]


def test_portal_avisa_e_segue_com_desvio_pequeno(capsys):
    from justica_mcp.portal import _relogio_impede_o_codigo

    estado = _Estado()
    pagina = _Pagina({"data": DATA_DO_SERVIDOR, "local": _ms(-15)})
    assert _relogio_impede_o_codigo(pagina, _Identidade(), estado) is False
    assert "AVISO" in capsys.readouterr().out
    assert estado.registros == []


def test_portal_segue_calado_com_relogio_certo_ou_sem_medida(capsys):
    from justica_mcp.portal import _relogio_impede_o_codigo

    for pagina in (_Pagina({"data": DATA_DO_SERVIDOR, "local": _ms(2)}),
                   _Pagina(erro=RuntimeError("x"))):
        assert _relogio_impede_o_codigo(pagina, _Identidade(), _Estado()) is False
    assert capsys.readouterr().out == ""


# --------------------------------------------------------------------------
# O login inteiro, ate a conferencia. Sem isto, apagar a chamada no login
# passava com a suite verde: nenhum teste executava `autenticar` ate ali.
# --------------------------------------------------------------------------


class _Navegador:
    pages = []

    def close(self):
        pass


class _PaginaDeLogin(_Pagina):
    url = "https://eproc1g.tjrj.jus.br/eproc/"

    def fill(self, *a, **kw):  # pragma: no cover - se chegar aqui, falhou
        raise AssertionError("a senha foi digitada")

    def type(self, *a, **kw):  # pragma: no cover
        raise AssertionError("a senha foi digitada")


class _CampoIntocavel:
    def __getattr__(self, nome):
        raise AssertionError(f"a credencial comecou a ser digitada ({nome})")


class _Cofre:
    def _login(self, identidade):
        return "login-ficticio"

    def _senha(self, identidade):
        return "senha-ficticia"

    def tem_semente(self, identidade):
        return True


class _EstadoDoLogin(_Estado):
    def portal_pede_segundo_fator(self, tribunal, sistema):
        return True


def _login_ate_a_conferencia(monkeypatch, local_ms):
    import contextlib

    import playwright.sync_api

    from justica_mcp import portal

    pagina = _PaginaDeLogin({"data": DATA_DO_SERVIDOR, "local": local_ms})
    estado = _EstadoDoLogin()

    class _Limite:
        @classmethod
        def do_ambiente(cls, estado):
            return cls()

        def exigir_folga(self):
            pass

    monkeypatch.setattr(playwright.sync_api, "sync_playwright",
                        lambda: contextlib.nullcontext(object()))
    monkeypatch.setattr(portal, "LimiteTentativas", _Limite)
    monkeypatch.setattr(portal, "abrir_navegador",
                        lambda p, oculto, executavel: (_Navegador(), pagina))
    monkeypatch.setattr(portal, "_ir_para", lambda *a, **kw: None)
    monkeypatch.setattr(portal, "_aguardar_desafio_humano", lambda *a, **kw: True)
    monkeypatch.setattr(portal, "_sessao_ja_aberta", lambda *a, **kw: False)
    # O campo de usuario "existe": a tela nao e trocada por outra familia. E
    # nao pode ser tocado: tocar nele e comecar a digitar a credencial.
    monkeypatch.setattr(portal, "elemento_visivel",
                        lambda *a, **kw: _CampoIntocavel())
    codigo = portal.autenticar(
        "https://eproc1g.tjrj.jus.br/eproc/", "TJRJ", "eproc", confirmado=True,
        oculto=True, cofre=_Cofre(), estado=estado)
    return codigo, estado, pagina


def test_login_para_antes_da_senha_com_relogio_fora(monkeypatch, capsys):
    codigo, estado, pagina = _login_ate_a_conferencia(monkeypatch, _ms(-120))
    assert codigo == 1
    assert [r["resultado"] for r in estado.registros] == ["relogio_fora_de_hora"]
    assert len(pagina.perguntas) == 1
    assert "120s atrasado" in capsys.readouterr().out
