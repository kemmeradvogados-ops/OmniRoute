"""Comando que baixa os manuais da fase 6 na maquina do escritorio."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import baixar_manuais as bm  # noqa: E402

# Trecho com o mesmo formato do arquivo da fase 6 (enderecos publicos reais).
TRECHO = """
## Conselho Nacional de Justiça (sistemas nacionais)

### Conselho Nacional de Justiça

#### Sistema: Domicílio Judicial Eletrônico

- **Domicílio Judicial Eletrônico - Manual do Usuário, 3ª edição**
  - Formato: PDF
  - Data: fevereiro de 2025
  - Endereço: <https://www.cnj.jus.br/wp-content/uploads/2025/02/manual-domicilio-ed3-2025-1.pdf>
  - Situação: localizado por busca; não aberto

### 2ª Região

#### Sistema: eproc

- **Tutorial de autenticação em dois fatores**
  - Data: sem data
  - Endereço: <https://oabrj.org.br/sites/default/files/tutorial2fa_jf2r_1.pdf>
- **Endereço sem seguranca, para o teste**
  - Endereço: <http://exemplo.jus.br/manual.pdf>
"""


def test_numera_na_ordem_com_tribunal_e_sistema():
    itens = bm.ler_lista(TRECHO)
    assert [i["n"] for i in itens] == [1, 2, 3]
    assert itens[0]["sistema"] == "Domicílio Judicial Eletrônico"
    assert itens[1]["tribunal"] == "2ª Região"
    assert itens[1]["url"].endswith("tutorial2fa_jf2r_1.pdf")


def test_numeros_com_intervalo():
    assert bm.ler_numeros("1,3,10-12, 3") == [1, 3, 10, 11, 12]
    assert bm.ler_numeros("") == []


def test_so_https():
    assert bm.endereco_recusado("http://exemplo.jus.br/manual.pdf") == "so https"
    assert bm.endereco_recusado("https://www.cnj.jus.br/x.pdf") == ""


def test_arquivo_ausente_explica(tmp_path, capsys):
    assert bm.main([str(tmp_path / "manuais-tribunais.md")]) == 2
    assert "Nao achei o arquivo" in capsys.readouterr().out


def test_origem_agrupa_por_servidor():
    assert bm.origem("https://www.tjrj.jus.br/documents/d/guest/x") == \
        "https://www.tjrj.jus.br"
