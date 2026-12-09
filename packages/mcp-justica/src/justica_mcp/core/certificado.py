"""Certificado digital A1 do escritorio, guardado para entrar nos portais.

Nasceu em 09/12/2026. O advogado instalou um certificado A1 de um socio, com
autorizacao dele, para "entrar e ler andamentos e o processo". Limites dados
pelo advogado, e que este modulo nao relaxa:

  - SO ENTRAR E LER. Nao assina, nao protocola, nao recebe intimacao. O
    certificado identifica o TITULAR: todo acesso com ele fica registrado no
    tribunal como acesso dele. A trava de navegacao continua barrando
    "assinar", "protocolar" e os atos de ciencia, com ou sem certificado.
  - O ARQUIVO E A SENHA NAO SAEM DO COMPUTADOR. O caminho do .pfx e a senha
    ficam no cofre do sistema (Gerenciador de Credenciais, no Windows), como as
    outras credenciais. Nenhuma funcao daqui devolve a senha para ser impressa;
    so `para_o_navegador` a entrega, ao proprio navegador, no lancamento.
  - O NUMERO DE CADASTRO DE PESSOA FISICA NAO APARECE. O nome do titular de um
    certificado da ICP-Brasil vem como "NOME:NUMERO". Aqui sai so o nome.

COMO O NAVEGADOR USA: o Playwright entrega o certificado quando um servidor o
pede no aperto de mao do TLS (`client_certificates`, por origem). Isso cobre
o portal que pede o certificado direto ao navegador. NAO cobre o portal que
usa programa local de assinatura (PJeOffice, Web Signer): ali quem fala com o
certificado e o programa, e a medicao em campo e que diz qual e o caso de cada
tribunal [Nao verificado ate a medicao].
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

SERVICO_CERTIFICADO_ARQUIVO = "justica-mcp:certificado-arquivo"
SERVICO_CERTIFICADO_SENHA = "justica-mcp:certificado-senha"
CHAVE = "escritorio"

# Abaixo disto, avisa. O certificado A1 vale em regra um ano [Nao verificado
# para este certificado: a validade real e lida do proprio arquivo].
DIAS_PARA_AVISAR = 30


class CertificadoInvalido(ValueError):
    """Arquivo que nao abre, senha errada, ou certificado vencido."""


@dataclass(frozen=True)
class Dados:
    titular: str
    emissor: str
    valido_de: datetime
    valido_ate: datetime

    def dias_restantes(self, agora: Optional[datetime] = None) -> int:
        agora = agora or datetime.now(timezone.utc)
        return (self.valido_ate - agora).days

    def vencido(self, agora: Optional[datetime] = None) -> bool:
        agora = agora or datetime.now(timezone.utc)
        return agora > self.valido_ate or agora < self.valido_de


def _nome_sem_numero(nome_comum: str) -> str:
    """'FULANO DE TAL:12345678900' vira 'FULANO DE TAL'."""
    return (nome_comum or "").split(":", 1)[0].strip()


def _nome_comum(nome) -> str:
    from cryptography.x509.oid import NameOID

    atributos = nome.get_attributes_for_oid(NameOID.COMMON_NAME)
    return atributos[0].value if atributos else ""


def _abrir(caminho: str | Path, senha: str) -> tuple:
    """(chave, certificado, cadeia) do .pfx.

    Primeira medicao em campo, 09/12/2026: o certificado do escritorio veio
    gravado no padrao antigo (codificacao BER), e a biblioteca avisa, em
    ingles, que um dia pode recusar. O aviso nao e erro e confundia quem le
    a tela; fica silenciado so aqui, so para essa mensagem.
    """
    import warnings

    from cryptography.hazmat.primitives.serialization import pkcs12

    arquivo = Path(caminho)
    if not arquivo.is_file():
        raise CertificadoInvalido("arquivo do certificado não encontrado")
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*could not be parsed as DER.*")
        return pkcs12.load_key_and_certificates(
            arquivo.read_bytes(), (senha or "").encode("utf-8"))


def modernizado(caminho: str | Path, senha: str) -> bytes:
    """O mesmo certificado, regravado EM MEMORIA com protecao atual.

    Primeira medicao em campo, 09/12/2026: o navegador recusou o arquivo do
    escritorio com "Unsupported TLS certificate ... deprecated by OpenSSL".
    Certificado exportado pelo Windows ou pela autoridade certificadora costuma
    vir protegido por algoritmo antigo, que a versao atual do OpenSSL nao abre.
    Aqui ele e regravado com AES-256 e PBKDF2, com a MESMA senha, e so em
    memoria: nenhuma copia nova vai para o disco, e o arquivo original nao e
    tocado.
    """
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.serialization import PrivateFormat, pkcs12

    chave, certificado, cadeia = _abrir(caminho, senha)
    protecao = (PrivateFormat.PKCS12.encryption_builder()
                .kdf_rounds(100000)
                .key_cert_algorithm(pkcs12.PBES.PBESv2SHA256AndAES256CBC)
                .hmac_hash(hashes.SHA256())
                .build((senha or "").encode("utf-8")))
    return pkcs12.serialize_key_and_certificates(
        None, chave, certificado, cadeia or None, protecao)


def ler(caminho: str | Path, senha: str) -> Dados:
    """Abre o .pfx com a senha e devolve o que se pode mostrar."""
    try:
        chave, certificado, _ = _abrir(caminho, senha)
    except CertificadoInvalido:
        raise
    except ValueError as exc:
        # A biblioteca nao separa senha errada de arquivo estragado; dizer so
        # "senha errada" mandaria a pessoa redigitar um arquivo que nao abre.
        raise CertificadoInvalido(
            "o arquivo não abriu com essa senha (senha errada, ou arquivo que "
            "não é um certificado .pfx)") from exc
    if certificado is None or chave is None:
        raise CertificadoInvalido("o arquivo não tem certificado com chave privada")
    return Dados(
        titular=_nome_sem_numero(_nome_comum(certificado.subject)),
        emissor=_nome_sem_numero(_nome_comum(certificado.issuer)),
        valido_de=certificado.not_valid_before_utc,
        valido_ate=certificado.not_valid_after_utc,
    )


class GuardaDoCertificado:
    """O certificado do escritorio no cofre do sistema."""

    def __init__(self, backend=None) -> None:
        if backend is None:
            import keyring

            backend = keyring.get_keyring()
        self._backend = backend

    def guardar(self, caminho: str | Path, senha: str,
                agora: Optional[datetime] = None) -> Dados:
        """Confere ANTES de gravar: senha errada ou certificado vencido nao
        entram no cofre."""
        caminho = str(Path(caminho).resolve())
        dados = ler(caminho, senha)
        if dados.vencido(agora):
            raise CertificadoInvalido(
                f"certificado fora da validade ({dados.valido_de:%d/%m/%Y} a "
                f"{dados.valido_ate:%d/%m/%Y})")
        self._backend.set_password(SERVICO_CERTIFICADO_ARQUIVO, CHAVE, caminho)
        self._backend.set_password(SERVICO_CERTIFICADO_SENHA, CHAVE, senha)
        return dados

    def remover(self) -> list:
        apagados = []
        for servico in (SERVICO_CERTIFICADO_ARQUIVO, SERVICO_CERTIFICADO_SENHA):
            try:
                if self._backend.get_password(servico, CHAVE) is not None:
                    self._backend.delete_password(servico, CHAVE)
                    apagados.append(servico.split(":", 1)[1])
            except Exception:
                continue
        return apagados

    def _caminho_e_senha(self) -> tuple:
        caminho = self._backend.get_password(SERVICO_CERTIFICADO_ARQUIVO, CHAVE)
        senha = self._backend.get_password(SERVICO_CERTIFICADO_SENHA, CHAVE)
        return caminho, senha

    def situacao(self, agora: Optional[datetime] = None) -> dict:
        """Presenca, validade e titular. Nunca a senha, nunca o numero."""
        caminho, senha = self._caminho_e_senha()
        if not caminho or senha is None:
            return {"guardado": False, "pronto": False,
                    "motivo": "nenhum certificado guardado no cofre"}
        try:
            dados = ler(caminho, senha)
        except CertificadoInvalido as exc:
            return {"guardado": True, "pronto": False, "motivo": str(exc),
                    "arquivo": Path(caminho).name}
        dias = dados.dias_restantes(agora)
        vencido = dados.vencido(agora)
        return {
            "guardado": True,
            "pronto": not vencido,
            "arquivo": Path(caminho).name,
            "titular": dados.titular,
            "emissor": dados.emissor,
            "valido_ate": dados.valido_ate.date().isoformat(),
            "dias_restantes": dias,
            "aviso": ("vencido" if vencido else
                      f"vence em {dias} dia(s)" if dias <= DIAS_PARA_AVISAR else ""),
        }

    def para_o_navegador(self, origens, agora: Optional[datetime] = None) -> list:
        """O valor de `client_certificates` do Playwright, uma entrada por
        origem. Vazio quando nao ha certificado pronto: quem chama segue sem
        ele, e nao inventa outro."""
        caminho, senha = self._caminho_e_senha()
        if not caminho or senha is None:
            return []
        try:
            if ler(caminho, senha).vencido(agora):
                return []
        except CertificadoInvalido:
            return []
        try:
            pfx = modernizado(caminho, senha)
        except (CertificadoInvalido, ValueError):
            return []
        vistas, saida = set(), []
        for origem in origens:
            origem = origem_de(origem)
            if origem and origem not in vistas:
                vistas.add(origem)
                saida.append({"origin": origem, "pfx": pfx,
                              "passphrase": senha})
        return saida

    def __repr__(self) -> str:
        return "GuardaDoCertificado(<cofre do sistema>)"


def origem_de(url: str) -> str:
    """'https://eproc.jfrj.jus.br/eproc/x?y' vira 'https://eproc.jfrj.jus.br'.
    So https: o certificado nunca vai para conexao sem criptografia."""
    from urllib.parse import urlsplit

    p = urlsplit((url or "").strip())
    if p.scheme != "https" or not p.hostname:
        return ""
    porta = f":{p.port}" if p.port and p.port != 443 else ""
    return f"https://{p.hostname.lower()}{porta}"
