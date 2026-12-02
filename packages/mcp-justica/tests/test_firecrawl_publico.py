"""Leitura de paginas publicas pelo Firecrawl, com as regras do escritorio.

Nenhum pedido sai daqui: o cliente HTTP e trocado por um falso que guarda o que
seria mandado. O que se confere e o que de fato iria para fora da maquina.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import firecrawl_publico as fc  # noqa: E402

MANUAL = "https://www.cnj.jus.br/wp-content/uploads/2025/02/manual-domicilio-ed3-2025-1.pdf"


class _Resposta:
    def __init__(self, dados, status=200):
        self._dados = dados
        self.status_code = status

    def json(self):
        return self._dados


class _Cliente:
    """Guarda cada pedido e devolve as respostas na ordem."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.pedidos = []

    def post(self, url, json=None, headers=None):
        self.pedidos.append({"url": url, "corpo": json, "cabecalhos": headers})
        return _Resposta(self.respostas.pop(0))


def _ok(markdown="# Manual\n\nTexto do manual.", raw="<html><body>ok</body></html>",
        **meta):
    return {"success": True, "data": {"markdown": markdown, "rawHtml": raw,
                                      "metadata": meta}}


# ------------------------------------------------------ enderecos aceitos

@pytest.mark.parametrize("url", [
    MANUAL,
    "https://www.trf2.jus.br/trf2/consulta-e-pesquisa/manuais",
    "https://oabrj.org.br/sites/default/files/tutorial2fa_jf2r_1.pdf",
    "https://www.oab.org.br/servicos/manuais",
    "https://www.gov.br/governodigital/pt-br/assinatura-eletronica",
    # Arquivo com nome de autenticacao e manual, nao tela de entrada.
    "https://www.tjrj.jus.br/documents/manual-de-autenticacao-e-senha.pdf",
])
def test_endereco_publico_oficial_passa(url):
    assert fc.endereco_recusado(url) == ""


# ------------------------------------------------------ enderecos recusados

@pytest.mark.parametrize("url, motivo", [
    ("http://www.tjrj.jus.br/manual.pdf", "so https"),
    ("https://exemplo.com.br/manual.pdf", "servidor fora da lista"),
    ("https://jus.br.exemplo.com/manual.pdf", "servidor fora da lista"),
    ("https://oabrj.org.br.exemplo.com/x.pdf", "servidor fora da lista"),
    ("https://usuario:segredo@www.tjrj.jus.br/x", "usuario ou senha embutidos"),
    ("https://www.tjrj.jus.br:8443/x", "porta fora do padrao"),
    # Numero de processo, com e sem pontuacao, e no formato antigo.
    ("https://www3.tjrj.jus.br/consultaprocessual/#/consultapublica?numProcessoCNJ="
     "0000001-88.2019.8.19.0001", "numero de processo"),
    ("https://eproc.jfrj.jus.br/x?num=00000019920264025101", "numero de processo"),
    ("https://www.tjrj.jus.br/x/2000.001.000001-0", "numero de processo"),
    ("https://pje.trt1.jus.br/consultaprocessual/detalhe-processo?id=1",
     "numero de processo"),
    ("https://www.tjrj.jus.br/busca?numeroProcesso=abc", "numero de processo"),
    # Sigilo e segredo no endereco.
    ("https://www.tjrj.jus.br/processos-em-segredo/lista", "segredo ou sigilo"),
    ("https://www.tjrj.jus.br/documentos-sigilosos", "segredo ou sigilo"),
    # Telas de entrada dos sistemas.
    ("https://pje.trt1.jus.br/primeirograu/login.seam", "cara de tela de login"),
    ("https://eproc.jfrj.jus.br/eproc/externo_controlador.php?acao=principal",
     "cara de tela de login"),
    ("https://sso.cloud.pje.jus.br/auth/realms/pje/protocol/openid-connect/auth",
     "cara de tela de login"),
    ("https://esaj.tjsp.jus.br/sajcas/login", "cara de tela de login"),
    ("https://www.stj.jus.br/area-restrita/inicio", "cara de tela de login"),
    ("https://portal.tjrj.jus.br/autenticacao/entrar", "cara de tela de login"),
])
def test_endereco_fora_das_regras_e_recusado(url, motivo):
    assert motivo in fc.endereco_recusado(url), url


def test_pagina_sobre_processo_eletronico_sem_codigo_passa():
    """A palavra processo na pasta, sem codigo nenhum, e pagina institucional."""
    url = "https://www.tjrj.jus.br/web/guest/processo-eletronico/manuais"
    assert fc.endereco_recusado(url) == ""


# ------------------------------------------------------ o pedido que sai

def test_o_pedido_e_sempre_basico_pelo_brasil_e_nunca_stealth():
    corpo = fc.corpo_do_pedido(MANUAL)
    assert corpo["proxy"] == "basic"
    assert corpo["location"]["country"] == "BR"
    assert corpo["proxy"] not in ("stealth", "enhanced", "auto")
    assert corpo["url"] == MANUAL


def test_o_modo_nao_e_configuravel(monkeypatch):
    """Trocar a constante para stealth faz o pedido falhar, e nao sair."""
    monkeypatch.setattr(fc, "PROXY_PERMITIDO", "stealth")
    with pytest.raises(AssertionError):
        fc.corpo_do_pedido(MANUAL)


def test_a_chave_vai_no_cabecalho_e_nunca_aparece_na_tela(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "chave-de-teste-123")
    cliente = _Cliente(_ok())
    codigo = fc.main([MANUAL, "--saida", str(tmp_path)], cliente=cliente,
                     dormir=lambda s: None)
    saida = capsys.readouterr().out
    assert codigo == 0
    assert cliente.pedidos[0]["url"] == "https://api.firecrawl.dev/v2/scrape"
    assert cliente.pedidos[0]["cabecalhos"]["Authorization"] == "Bearer chave-de-teste-123"
    assert "chave-de-teste-123" not in saida
    registro = (tmp_path / "registro.json").read_text(encoding="utf-8")
    assert "chave-de-teste-123" not in registro


# ------------------------------------------------------ o que volta

def test_pagina_boa_e_gravada(tmp_path, monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "x")
    cliente = _Cliente(_ok(url=MANUAL, statusCode=200))
    fc.main([MANUAL, "--saida", str(tmp_path)], cliente=cliente, dormir=lambda s: None)
    texto = (tmp_path / "001.md").read_text(encoding="utf-8")
    assert "Texto do manual." in texto and MANUAL in texto
    registro = json.loads((tmp_path / "registro.json").read_text(encoding="utf-8"))
    assert registro[0]["situacao"] == "ok"


@pytest.mark.parametrize("resposta, motivo", [
    (_ok(raw='<form><input name="s" type="password"></form>'), "campo de senha"),
    (_ok(raw="<input type=PASSWORD>"), "campo de senha"),
    (_ok(raw='<div class="cf-turnstile"></div>'), "verificacao humana"),
    (_ok(raw='<script src="https://www.google.com/recaptcha/api.js"></script>'
         '<div class="g-recaptcha"></div>'), "verificacao humana"),
    (_ok(markdown="Confirme que é humano"), "verificacao humana"),
    (_ok(url="https://pje.trt1.jus.br/primeirograu/login.seam"), "outro endereco"),
    (_ok(markdown="Processo 0000001-88.2019.8.19.0001. Segredo de Justiça: sim"),
     "segredo ou sigilo"),
])
def test_pagina_problematica_e_descartada_sem_gravar(resposta, motivo, tmp_path,
                                                     monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "x")
    fc.main([MANUAL, "--saida", str(tmp_path)], cliente=_Cliente(resposta),
            dormir=lambda s: None)
    assert not (tmp_path / "001.md").exists()
    registro = json.loads((tmp_path / "registro.json").read_text(encoding="utf-8"))
    assert registro[0]["situacao"] == "descartado"
    assert motivo in registro[0]["motivo"]


def test_manual_que_mostra_a_mascara_do_numero_e_fala_em_sigilo_passa():
    """Manual explica o campo '0000000-00.0000.0.00.0000' e o que e sigilo:
    nao e processo nenhum."""
    r = fc.avaliar_resposta(_ok(markdown="Digite 0000000-00.0000.0.00.0000. "
                                         "Documentos em sigilo nao aparecem."), MANUAL)
    assert r["situacao"] == "ok"


def test_erro_do_firecrawl_e_do_tribunal(tmp_path):
    r = fc.avaliar_resposta({"success": False, "code": "SCRAPE_TIMEOUT",
                             "error": "Request timed out"}, MANUAL)
    assert r["situacao"] == "erro" and "SCRAPE_TIMEOUT" in r["motivo"]
    r = fc.avaliar_resposta(_ok(statusCode=403), MANUAL)
    assert r["situacao"] == "erro" and "403" in r["motivo"]


# ------------------------------------------------------ antes de gastar

def test_endereco_recusado_nao_gera_pedido(monkeypatch, tmp_path):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "x")
    cliente = _Cliente()
    codigo = fc.main(["https://pje.trt1.jus.br/primeirograu/login.seam",
                      "--saida", str(tmp_path)], cliente=cliente, dormir=lambda s: None)
    assert codigo == 1
    assert cliente.pedidos == []


def test_simular_nao_pede_nada_nem_exige_chave(monkeypatch, capsys):
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    cliente = _Cliente()
    assert fc.main(["--simular", MANUAL], cliente=cliente) == 0
    assert cliente.pedidos == []
    assert "nenhum credito gasto" in capsys.readouterr().out


def test_sem_chave_nao_pede(monkeypatch, capsys):
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    cliente = _Cliente()
    assert fc.main([MANUAL], cliente=cliente) == 2
    assert cliente.pedidos == []
    assert "FIRECRAWL_API_KEY" in capsys.readouterr().out


def test_lote_grande_pede_confirmacao(monkeypatch, tmp_path):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "x")
    urls = [f"https://www.cnj.jus.br/manual-{i}.pdf" for i in range(11)]
    cliente = _Cliente(*[_ok() for _ in urls])
    assert fc.main([*urls, "--saida", str(tmp_path)], cliente=cliente,
                   dormir=lambda s: None) == 2
    assert cliente.pedidos == []
    pausas = []
    assert fc.main([*urls, "--saida", str(tmp_path), "--confirmo-lote"],
                   cliente=cliente, dormir=pausas.append) == 0
    assert len(cliente.pedidos) == 11
    assert pausas == [fc.PAUSA_ENTRE_PEDIDOS] * 10


def test_le_a_lista_de_manuais_pelos_numeros(tmp_path, monkeypatch, capsys):
    lista = tmp_path / "manuais.md"
    lista.write_text(
        "### Conselho Nacional de Justiça\n\n#### Sistema: Domicílio\n\n"
        "- **Manual**\n  - Endereço: <" + MANUAL + ">\n"
        "- **Entrada**\n  - Endereço: <https://pje.trt1.jus.br/x/login.seam>\n",
        encoding="utf-8")
    assert fc.main(["--simular", "--lista", str(lista), "--numeros", "1-2"]) == 0
    saida = capsys.readouterr().out
    assert "001 seria pedido" in saida
    assert "002 RECUSADO antes do pedido: endereco com cara de tela de login" in saida
