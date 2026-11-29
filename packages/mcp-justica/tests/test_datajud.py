

# ==========================================================================
# A CHAVE DO .ENV PRECISA CHEGAR, MESMO QUE O ADAPTADOR NASCA ANTES DELE.
#
# Relatado em campo em 29/11/2026: a extensao dizia que `DATAJUD_API_KEY` nao
# estava definida, com a chave gravada no `.env`, identica a correta.
#
# A causa: `tools.py` constroi `_datajud` no NIVEL DO MODULO, e esse modulo e
# importado por `server.py` na linha de import, ANTES de `construir()` chamar
# `carregar_env()`. O adaptador lia o ambiente no nascimento, quando o
# arquivo ainda nao tinha sido lido, e guardava vazio para sempre.
#
# Corrigir a ORDEM em `server.py` tambem resolveria, e e o que foi feito na
# maquina do operador. Mas depender de ordem de import e fragil: qualquer
# reordenacao futura, inclusive automatica por ferramenta de formatacao,
# traria o defeito de volta em silencio. A chave passa a ser lida na HORA DO
# USO, e ai a ordem deixa de importar.

def test_a_chave_gravada_depois_do_nascimento_do_adaptador_e_usada(monkeypatch):
    from justica_mcp.adapters.datajud import AdaptadorDataJud

    monkeypatch.delenv("DATAJUD_API_KEY", raising=False)
    adaptador = AdaptadorDataJud()
    assert adaptador.configurado is False

    # E o que `carregar_env()` faz, depois que o modulo ja foi importado.
    monkeypatch.setenv("DATAJUD_API_KEY", "x" * 60)
    assert adaptador.configurado is True, (
        "a chave do .env nao chegou: o adaptador a leu so no nascimento")


def test_chave_vazia_de_proposito_continua_sendo_sem_chave(monkeypatch):
    """`None` quer dizer "leia do ambiente"; `""` quer dizer "sem chave".

    Confundi-los faria quem passa configuracao vazia usar, em silencio, a
    chave que estivesse no ambiente.
    """
    from justica_mcp.adapters.datajud import AdaptadorDataJud

    monkeypatch.setenv("DATAJUD_API_KEY", "x" * 60)
    assert AdaptadorDataJud(chave="").configurado is False
    assert AdaptadorDataJud().configurado is True


def test_chave_passada_vence_o_ambiente(monkeypatch):
    from justica_mcp.adapters.datajud import AdaptadorDataJud

    monkeypatch.setenv("DATAJUD_API_KEY", "a" * 60)
    adaptador = AdaptadorDataJud(chave="b" * 60)
    assert adaptador._chave == "b" * 60
