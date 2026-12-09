"""Certificado digital A1: cofre, validade e a medicao em campo.

O certificado do teste e gerado aqui, autoassinado, com titular ficticio. Nenhum
certificado real entra no repositorio, que e publico.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from justica_mcp import medicao_certificado as mc
from justica_mcp.core import certificado as ct

SENHA = "senha-de-teste"
NUMERO = "00000000000"


def _pfx(caminho, dias=200, comecou=-1, senha=SENHA, antigo=False):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID

    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    agora = datetime.now(timezone.utc)
    titular = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,
                                            f"FULANO DE TAL:{NUMERO}")])
    emissor = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,
                                            "AUTORIDADE DE TESTE")])
    cert = (x509.CertificateBuilder().subject_name(titular).issuer_name(emissor)
            .public_key(chave.public_key()).serial_number(1)
            .not_valid_before(agora + timedelta(days=comecou))
            .not_valid_after(agora + timedelta(days=dias))
            .sign(chave, hashes.SHA256()))
    if antigo:
        # O padrao antigo que o certificado do escritorio trouxe: 3DES e SHA-1.
        protecao = (serialization.PrivateFormat.PKCS12.encryption_builder()
                    .key_cert_algorithm(pkcs12.PBES.PBESv1SHA1And3KeyTripleDESCBC)
                    .hmac_hash(hashes.SHA1()).build(senha.encode()))
    else:
        protecao = serialization.BestAvailableEncryption(senha.encode())
    caminho.write_bytes(pkcs12.serialize_key_and_certificates(
        b"teste", chave, cert, None, protecao))
    return caminho


class _Cofre:
    """Backend do keyring em memoria."""

    def __init__(self):
        self.dados = {}

    def get_password(self, servico, chave):
        return self.dados.get((servico, chave))

    def set_password(self, servico, chave, valor):
        self.dados[(servico, chave)] = valor

    def delete_password(self, servico, chave):
        self.dados.pop((servico, chave), None)


# ------------------------------------------------------------ leitura do arquivo

def test_le_titular_sem_o_numero_e_a_validade(tmp_path):
    d = ct.ler(_pfx(tmp_path / "c.pfx"), SENHA)
    assert d.titular == "FULANO DE TAL"
    assert d.emissor == "AUTORIDADE DE TESTE"
    assert not d.vencido()


def test_senha_errada_e_arquivo_ausente(tmp_path):
    with pytest.raises(ct.CertificadoInvalido, match="não abriu com essa senha"):
        ct.ler(_pfx(tmp_path / "c.pfx"), "outra")
    with pytest.raises(ct.CertificadoInvalido, match="não encontrado"):
        ct.ler(tmp_path / "nao-existe.pfx", SENHA)


# ------------------------------------------------------------ cofre

def test_guarda_caminho_e_senha_so_depois_de_conferir(tmp_path):
    cofre = _Cofre()
    g = ct.GuardaDoCertificado(cofre)
    with pytest.raises(ct.CertificadoInvalido):
        g.guardar(_pfx(tmp_path / "c.pfx"), "errada")
    assert cofre.dados == {}
    g.guardar(tmp_path / "c.pfx", SENHA)
    assert cofre.get_password(ct.SERVICO_CERTIFICADO_SENHA, ct.CHAVE) == SENHA
    assert cofre.get_password(ct.SERVICO_CERTIFICADO_ARQUIVO, ct.CHAVE).endswith("c.pfx")


def test_certificado_vencido_nao_entra(tmp_path):
    cofre = _Cofre()
    vencido = _pfx(tmp_path / "v.pfx", dias=-1, comecou=-10)
    with pytest.raises(ct.CertificadoInvalido, match="fora da validade"):
        ct.GuardaDoCertificado(cofre).guardar(vencido, SENHA)
    assert cofre.dados == {}


def test_situacao_nunca_mostra_senha_nem_numero(tmp_path):
    g = ct.GuardaDoCertificado(_Cofre())
    assert g.situacao()["guardado"] is False
    g.guardar(_pfx(tmp_path / "c.pfx", dias=10), SENHA)
    s = g.situacao()
    assert s["pronto"] is True and s["titular"] == "FULANO DE TAL"
    assert "vence em" in s["aviso"]
    texto = json.dumps(s)
    assert SENHA not in texto and NUMERO not in texto


def test_arquivo_movido_aparece_como_nao_pronto(tmp_path):
    g = ct.GuardaDoCertificado(_Cofre())
    arquivo = _pfx(tmp_path / "c.pfx")
    g.guardar(arquivo, SENHA)
    arquivo.unlink()
    s = g.situacao()
    assert s["guardado"] is True and s["pronto"] is False
    assert g.para_o_navegador(["https://eproc.jfrj.jus.br/eproc/"]) == []


def test_para_o_navegador_so_https_uma_vez_por_origem(tmp_path):
    g = ct.GuardaDoCertificado(_Cofre())
    assert g.para_o_navegador(["https://eproc.jfrj.jus.br"]) == []
    g.guardar(_pfx(tmp_path / "c.pfx"), SENHA)
    r = g.para_o_navegador(["https://eproc.jfrj.jus.br/eproc/x?y=1",
                            "https://EPROC.jfrj.jus.br/outra",
                            "http://inseguro.jus.br/", "lixo"])
    assert [c["origin"] for c in r] == ["https://eproc.jfrj.jus.br"]
    assert r[0]["passphrase"] == SENHA
    assert "pfxPath" not in r[0]
    assert repr(g) == "GuardaDoCertificado(<cofre do sistema>)"


# Identificadores do PBES2 e do AES-256-CBC, como aparecem no arquivo.
_PBES2 = bytes.fromhex("2a864886f70d01050d")
_AES256 = bytes.fromhex("60864801650304012a")
_3DES_SHA1 = bytes.fromhex("2a864886f70d010c0103")


def test_certificado_antigo_vai_ao_navegador_regravado_e_o_arquivo_fica_igual(tmp_path):
    """Primeira medicao em campo, 09/12/2026: 'Unsupported TLS certificate'."""
    arquivo = _pfx(tmp_path / "antigo.pfx", antigo=True)
    original = arquivo.read_bytes()
    assert _3DES_SHA1 in original
    g = ct.GuardaDoCertificado(_Cofre())
    g.guardar(arquivo, SENHA)
    entrega = g.para_o_navegador(["https://eproc.jfrj.jus.br"])[0]["pfx"]
    assert _PBES2 in entrega and _AES256 in entrega
    assert _3DES_SHA1 not in entrega
    assert arquivo.read_bytes() == original
    assert ct.ler(arquivo, SENHA).titular == "FULANO DE TAL"
    from cryptography.hazmat.primitives.serialization import pkcs12
    _, cert, _ = pkcs12.load_key_and_certificates(entrega, SENHA.encode())
    assert ct._nome_sem_numero(ct._nome_comum(cert.subject)) == "FULANO DE TAL"


# ------------------------------------------------------------ comando de guardar

def test_comando_de_guardar_nao_imprime_senha_nem_numero(tmp_path, capsys):
    from justica_mcp import credenciais

    cofre = _Cofre()
    codigo = credenciais.cmd_certificado_guardar(
        str(_pfx(tmp_path / "c.pfx")), False, backend=cofre,
        pedir=lambda *a, **k: SENHA)
    saida = capsys.readouterr().out
    assert codigo == 0
    assert "Titular: FULANO DE TAL" in saida
    assert "nao assina, nao protocola" in saida
    assert SENHA not in saida and NUMERO not in saida
    codigo = credenciais.cmd_certificado_guardar(
        str(tmp_path / "c.pfx"), False, backend=_Cofre(), pedir=lambda *a, **k: "x")
    assert codigo == 1 and "Nada foi gravado" in capsys.readouterr().out


# ------------------------------------------------------------ medicao em campo

class _Quadro:
    def __init__(self, url=""):
        self.url = url


class _Mensagem:
    def __init__(self, texto):
        self.text = texto


class _Requisicao:
    def __init__(self, url, failure=None):
        self.url = url
        self.failure = failure


class _Pagina:
    def __init__(self, contexto, roteiro):
        self.contexto = contexto
        self.roteiro = roteiro
        self.main_frame = _Quadro()
        self.ao = {}
        self.fechada = False
        self.url = ""

    def on(self, evento, funcao):
        self.ao[evento] = funcao

    def goto(self, url, **_):
        self.url = url
        self.main_frame.url = url
        self.ao["framenavigated"](self.main_frame)
        for evento, objeto in self.roteiro:
            self.contexto.ao[evento](objeto)

    def evaluate(self, _):
        return False

    def wait_for_timeout(self, _):
        self.fechada = True  # a pessoa fechou a janela

    def is_closed(self):
        return self.fechada


class _Contexto:
    def __init__(self):
        self.ao = {}
        self.scripts = []
        self.pages = []

    def add_init_script(self, script):
        self.scripts.append(script)

    def on(self, evento, funcao):
        self.ao[evento] = funcao


class _Navegador:
    def is_connected(self):
        return True


class _Config:
    def __init__(self, tribunal="TRF2", sistema="eproc",
                 url="https://eproc.jfrj.jus.br/eproc/"):
        self.tribunal, self.sistema, self.url = tribunal, sistema, url


def _abridor(roteiro, entregues):
    def abrir(certificados):
        entregues.append(certificados)
        contexto = _Contexto()
        pagina = _Pagina(contexto, roteiro)
        contexto.pages.append(pagina)
        return _Navegador(), contexto, pagina, lambda: None
    return abrir


CLIQUE = _Mensagem('__justica_clique__{"tag":"a","id":"btnCertificado",'
                   '"texto":"Certificado Digital","href":"/eproc/login?x=1"}')


@pytest.fixture
def guarda(tmp_path):
    g = ct.GuardaDoCertificado(_Cofre())
    g.guardar(_pfx(tmp_path / "c.pfx"), SENHA)
    return g


def test_observa_programa_local_e_clique(guarda, tmp_path):
    entregues = []
    roteiro = [("console", CLIQUE),
               ("request", _Requisicao("https://localhost:8800/pjeOffice/requisicao/"))]
    r = mc.medir_um(_Config(), guarda, abrir=_abridor(roteiro, entregues),
                    perguntar=lambda _: "s", medicoes=[])
    assert r["entrou_segundo_a_pessoa"] is True
    assert r["mecanismo"].startswith("programa local de assinatura (localhost:8800")
    assert r["cliques"][0]["id"] == "btnCertificado"
    assert r["cliques"][0]["href"] == "/eproc/login"
    assert "https://eproc.jfrj.jus.br" in r["origens_com_certificado"]
    assert entregues[0][0]["passphrase"] == SENHA
    assert isinstance(entregues[0][0]["pfx"], bytes)


def test_origem_que_pede_sem_ter_entra_na_proxima_rodada(guarda, tmp_path):
    entregues = []
    roteiro = [("requestfailed", _Requisicao(
        "https://sso.exemplo.jus.br/auth?x", "net::ERR_BAD_SSL_CLIENT_AUTH_CERT"))]
    r = mc.medir_um(_Config(), guarda, abrir=_abridor(roteiro, entregues),
                    perguntar=lambda _: "n", medicoes=[])
    assert r["origens_que_pediram_sem_ter"] == ["https://sso.exemplo.jus.br"]
    assert r["entrou_segundo_a_pessoa"] is False
    assert r["pediu_segundo_fator"] is False
    mc.medir_um(_Config(), guarda, abrir=_abridor([], entregues),
                perguntar=lambda _: "n", medicoes=[r])
    assert "https://sso.exemplo.jus.br" in [c["origin"] for c in entregues[1]]


def test_gov_br_e_identificado(guarda):
    pagina_gov = _Quadro("https://sso.acesso.gov.br/login?client_id=1")
    obs = mc.Observador()
    obs.navegou(pagina_gov.url)
    assert obs.mecanismo() == "gov.br"
    assert obs.enderecos == ["https://sso.acesso.gov.br/login"]


def test_sem_confirmacao_nao_abre_nada(guarda, capsys):
    aberto = []
    assert mc.medir_do_terminal(configs=[_Config()], guarda=guarda,
                                abrir=_abridor([], aberto)) == 1
    assert aberto == []
    assert "--confirmo-acesso-com-certificado" in capsys.readouterr().out


def test_sem_certificado_pronto_nao_abre_nada(capsys):
    aberto = []
    codigo = mc.medir_do_terminal(configs=[_Config()], confirmado=True,
                                  guarda=ct.GuardaDoCertificado(_Cofre()),
                                  abrir=_abridor([], aberto))
    assert codigo == 2 and aberto == []
    assert "certificado-guardar" in capsys.readouterr().out


def test_medicao_completa_grava_sem_senha_nem_numero(guarda, tmp_path, capsys):
    arquivo = tmp_path / "medicoes.json"
    codigo = mc.medir_do_terminal(
        configs=[_Config(), _Config("TRT1", "pje", "https://pje.trt1.jus.br/primeirograu/")],
        tribunal="trf2", confirmado=True, guarda=guarda,
        abrir=_abridor([("console", CLIQUE)], []), perguntar=lambda _: "s",
        arquivo=arquivo)
    saida = capsys.readouterr().out
    assert codigo == 0
    gravado = arquivo.read_text(encoding="utf-8")
    assert SENHA not in gravado and NUMERO not in gravado and SENHA not in saida
    medicoes = json.loads(gravado)
    assert [(m["tribunal"], m["sistema"]) for m in medicoes] == [("TRF2", "eproc")]
    assert "Nao abra intimacao" in saida
    assert "TRF2   eproc    ENTROU +2FA" in saida
    assert medicoes[0]["pediu_segundo_fator"] is True
    assert "Nao usar o 2FA neste dispositivo" in saida


def test_comando_do_terminal_exige_confirmacao(capsys):
    from justica_mcp import portal

    assert portal.main(["medir-certificado", "--tribunal", "TRF2"]) == 1
    assert "--confirmo-acesso-com-certificado" in capsys.readouterr().out


# ------------------------------------------------------------ saude

def test_saude_mostra_o_certificado_e_avisa_o_vencimento(tmp_path, capsys):
    from justica_mcp import saude

    g = ct.GuardaDoCertificado(_Cofre())
    g.guardar(_pfx(tmp_path / "c.pfx", dias=5), SENHA)

    class _CofreVazio:
        def situacao(self, _):
            return {}

    codigo = saude.saude_do_terminal(cofre=_CofreVazio(), pares=[], configs=[],
                                     com_relogio=False, certificado=g)
    saida = capsys.readouterr().out
    assert codigo == 1
    assert "[ATENCAO] FULANO DE TAL" in saida and "vence em" in saida
    sem = saude.saude_do_terminal(cofre=_CofreVazio(), pares=[], configs=[],
                                  com_relogio=False,
                                  certificado=ct.GuardaDoCertificado(_Cofre()))
    assert sem == 0
    assert "nenhum guardado" in capsys.readouterr().out
