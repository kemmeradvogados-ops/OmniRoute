"""A LINHA DE COMANDO do `justica-portal`.

Separada de `portal.py` em 22/10/2026. O arquivo de origem tinha 7.394 linhas e
fazia tres trabalhos ao mesmo tempo: a linha de comando, as primitivas
compartilhadas de navegador e a orquestracao de cada um dos cinco portais.

A mistura custou dinheiro uma vez, e esta registrada: em 15/10/2026 o commit
`6adaefbd` trocou a area da janela para consertar a gaveta do Visualizador do
Rio de Janeiro, e quebrou a consulta que funcionava desde 13/10 nos cinco
portais. Uma decisao tomada para UMA tela de UM portal foi parar no lugar que
serve a todos.

Esta e a primeira das tres separacoes, e foi escolhida primeiro por ser a de
menor risco: `main` nao e chamada por ninguem a nao ser pelo terminal, e usa de
`portal.py` apenas 22 nomes, todos importados aqui de uma vez.

O ponto de entrada instalado continua sendo `justica_mcp.portal:main`, que
delega para ca. Trocar o ponto de entrada obrigaria quem ja tem o programa
instalado a reinstalar, e nao ha ganho nenhum nisso.
"""

from __future__ import annotations

import argparse
import sys

# O MODULO, e nao os nomes dele. `from .portal import reconhecer` congela a
# referencia no instante da importacao: trocar `portal.reconhecer` depois disso
# nao chega mais aqui, e foi o que quebrou dois testes na primeira tentativa
# desta separacao. Com o modulo, a ligacao continua tardia, como era quando
# tudo morava no mesmo arquivo.
from . import portal


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="justica-portal",
        description="Le a estrutura de uma pagina de portal sem interagir com ela.",
    )
    sub = p.add_subparsers(dest="comando", required=True)
    r = sub.add_parser("reconhecer", help="abre um endereco e relata a estrutura")
    r.add_argument("--url", required=True, help="endereco completo, copiado da barra do navegador")
    r.add_argument("--oculto", action="store_true",
                   help="nao mostra a janela do navegador (o padrao e mostrar)")
    r.add_argument("--segundos", type=int, default=30, help="tempo limite de carregamento")

    ac = sub.add_parser(
        "acompanhar",
        help="VOCE navega e o programa le a tela onde voce parar",
    )
    ac.add_argument("--url", default=None,
                    help="endereco de partida; sem isto, o do portal no .env")
    ac.add_argument("--tribunal", default=None, help="por exemplo TJRJ")
    ac.add_argument("--sistema", default=None, help="por exemplo dcp")
    ac.add_argument("--segundos", type=int, default=30)
    ac.add_argument("--teto", type=int, default=20,
                    help="quantas telas, no maximo, podem ser registradas")

    cpu = sub.add_parser(
        "consulta-publica",
        help="consulta o processo na tela publica do portal, sem login",
    )
    cpu.add_argument("--url", default=None, help=portal.AJUDA_URL)
    cpu.add_argument("--tribunal", required=True)
    cpu.add_argument("--sistema", required=True)
    cpu.add_argument("--processo", default=None)
    cpu.add_argument("--grau", type=int, default=1)
    cpu.add_argument("--oculto", action="store_true")
    cpu.add_argument("--segundos", type=int, default=30)

    sub.add_parser(
        "ambiente",
        help="diz onde o programa procura a configuracao e o que encontrou la",
    )

    sub.add_parser(
        "protocolo",
        help=("cronometra a resposta do servidor a sonda de era do "
              "aplicativo, que concede quatro segundos"),
    )

    rc = sub.add_parser(
        "repor-config",
        help="repoe o .env a partir da copia de seguranca mais recente",
    )
    rc.add_argument("--confirmar", action="store_true",
                    help="sem isto e ensaio: diz qual copia usaria e nao altera nada")
    rc.add_argument("--copia", default=None,
                    help="usar outra copia que nao a mais recente, pelo nome do arquivo")

    ri = sub.add_parser(
        "reindexar",
        help="refaz o indice de folhas de um processo a partir dos arquivos na pasta",
    )
    ri.add_argument("--processo", required=True)
    ri.add_argument("--confirmar", action="store_true",
                    help="sem isto e ensaio: mostra o que faria e nao altera nada")

    ll = sub.add_parser(
        "leituras",
        help="mostra o que ha na pasta de leituras e apaga o que passou do prazo",
    )
    ll.add_argument("--dias", type=int, default=30,
                    help="apagar o que nao e tocado ha mais de N dias. Padrao: 30")
    ll.add_argument("--confirmar", action="store_true",
                    help="sem isto e ensaio: mostra o que faria e nao apaga nada")

    m = sub.add_parser(
        "mapear",
        help="le a tela de entrada de cada portal do .env e grava um mapa por portal",
    )
    m.add_argument("--portal", action="append", dest="alvos", default=None,
                   help="TRIBUNAL/sistema, repetivel; sem isto, todos os do .env")
    m.add_argument("--oculto", action="store_true")
    m.add_argument("--segundos", type=int, default=30)

    av = sub.add_parser(
        "avisos",
        help="indisponibilidade (tjsp) e suspensao de prazos (tjrj), sem login",
    )
    av.add_argument("--tribunal", required=True, dest="tribunal_dos_avisos",
                    help="tjsp ou tjrj")
    av.add_argument("--de", default=None, help="DD/MM/AAAA, so tjsp")
    av.add_argument("--ate", default=None, help="DD/MM/AAAA, so tjsp")
    av.add_argument("--mes", type=int, default=None, help="1 a 12, so tjrj")
    av.add_argument("--ano", type=int, default=None, help="so tjrj")
    av.add_argument("--visivel", action="store_true",
                    help="mostra a janela do navegador (tjrj)")

    mc = sub.add_parser(
        "medir-certificado",
        help="abre cada portal VISIVEL com o certificado digital oferecido e "
             "observa como a pessoa entra; o programa nao clica",
    )
    mc.add_argument("--tribunal", default="", dest="tribunal_do_certificado",
                    help="so este tribunal; sem ele, todos os portais do .env")
    mc.add_argument("--sistema", default="", dest="sistema_do_certificado")
    mc.add_argument("--espera", type=int, default=300, dest="espera_do_certificado",
                    help="segundos para entrar e fechar a janela (padrao 300)")
    mc.add_argument("--confirmo-acesso-com-certificado", action="store_true",
                    dest="confirmo_certificado",
                    help="o acesso fica registrado em nome do titular")

    cu = sub.add_parser(
        "custas",
        help="onde se emite a guia, atos e valores de tabela da pesquisa de "
             "custas, por data; sem abrir portal e sem calcular",
    )
    cu.add_argument("--tribunal", required=True, dest="tribunal_das_custas",
                    help="por exemplo TJRJ, TJSP, TRF2, TRT1, STJ")
    cu.add_argument("--sistema", default="", dest="sistema_das_custas",
                    help="por exemplo eproc ou esaj (Sao Paulo tem os dois)")
    cu.add_argument("--data", default=None, dest="data_das_custas",
                    help="AAAA-MM-DD; sem ela, hoje")

    ca = sub.add_parser(
        "conferir-arquivos",
        help="confere tamanho, formato, PDF/A e nome dos arquivos antes do "
             "protocolo, sem abrir portal",
    )
    ca.add_argument("--tribunal", required=True, dest="tribunal_da_conferencia",
                    help="por exemplo TRF2")
    ca.add_argument("--sistema", required=True, dest="sistema_da_conferencia",
                    help="por exemplo eproc, ou jusbr")
    ca.add_argument("arquivos", nargs="+",
                    help="o primeiro e tratado como o arquivo principal")

    sd = sub.add_parser(
        "saude",
        help="saude da credencial: cofre, semente repetida e relogio contra "
             "cada portal, sem autenticar",
    )
    sd.add_argument("--sem-relogio", action="store_true", dest="sem_relogio",
                    help="so o cofre, sem abrir a tela de entrada dos portais")
    sd.add_argument("--visivel", action="store_true",
                    help="mostra a janela do navegador ao medir o relogio")

    pn = sub.add_parser(
        "portas-nacionais",
        help="diz o que DataJud, Jus.br e o Diario Nacional respondem DAQUI",
    )
    pn.add_argument("--segundos", type=int, default=20)

    mt = sub.add_parser(
        "mapear-tribunais",
        help="abre a TELA PUBLICA de cada tribunal e diz qual sistema esta la",
    )
    mt.add_argument("--tribunal", action="append", dest="siglas", default=None,
                    help="sigla do dominio, por exemplo tjba; repetivel")
    mt.add_argument("--endereco", action="append", dest="enderecos",
                    default=None,
                    help="SIGLA=ENDERECO, repetivel; so https e so o dominio "
                         ".jus.br da propria sigla. Para medir enderecos "
                         "achados na pesquisa de videos")
    mt.add_argument("--grupo", action="append", dest="grupos", default=None,
                    help="tj, trf, jf ou trt; repetivel")
    mt.add_argument("--oculto", action="store_true",
                    help="nao mostra a janela do navegador")
    mt.add_argument("--segundos", type=int, default=25)
    mt.add_argument("--confirmo-varredura", action="store_true",
                    dest="confirmo_varredura",
                    help="exigido acima de cinco tribunais; varredura larga ja "
                         "fez tribunal bloquear o endereco de quem a rodou")
    mt.add_argument("--pausa", type=float, default=2.5,
                    help="segundos entre aberturas; baixar isto ja provocou "
                         "bloqueio num tribunal")

    s = sub.add_parser(
        "sessao",
        help="diz se a sessao guardada ainda vale, sem gastar tentativa nem codigo",
    )
    s.add_argument("--url", default=None, help=portal.AJUDA_URL)
    s.add_argument("--tribunal", required=True)
    s.add_argument("--sistema", required=True)
    s.add_argument("--oculto", action="store_true")
    s.add_argument("--segundos", type=int, default=30)

    e = sub.add_parser(
        "ensaiar-login",
        help="preenche o formulario e confere o efeito, SEM clicar em Entrar",
    )
    e.add_argument("--url", default=None, help=portal.AJUDA_URL)
    e.add_argument("--tribunal", required=True, help="por exemplo TRF2")
    e.add_argument("--sistema", required=True, help="por exemplo eproc")
    e.add_argument("--campo-usuario", default=None)
    e.add_argument("--campo-senha", default=None)
    e.add_argument("--campo-senha-oculto", default=None)
    e.add_argument("--botao-entrar", default=None,
                   help="conferido, NUNCA clicado: o ensaio so relata se ele habilitou")
    e.add_argument("--oculto", action="store_true")
    e.add_argument("--segundos", type=int, default=30)
    e.add_argument("--espera-humana", type=int, default=portal.ESPERA_HUMANA_PADRAO, dest="espera_humana",
                     help="segundos para o operador marcar a caixa do desafio do Cloudflare")

    tl = sub.add_parser(
        "telas", help="lista as telas ja gravadas, da mais recente para a mais antiga")
    tl.add_argument("--teto", type=int, default=40)

    tv = sub.add_parser(
        "tela",
        help="imprime UMA FATIA de uma tela gravada, sem valor de campo, para "
             "poder ser colada numa conversa")
    tv.add_argument("--arquivo", required=True,
                    help="'ultima' para a tela mais recente, o nome do arquivo "
                         "solto, ou o caminho inteiro (ver `justica-portal telas`)")
    tv.add_argument("--parte", default="resumo",
                    help="resumo (padrao), botoes, campos, mensagens, tabelas "
                         "ou nos")
    tv.add_argument("--contem", default="",
                    help="filtra por texto no identificador, na classe, no "
                         "rotulo ou no texto do elemento")
    tv.add_argument("--teto", type=int, default=60,
                    help="quantos nos imprimir em --parte nos")
    tv.add_argument("--de-y", type=int, default=None, dest="de_y",
                    help="em --parte nos, mostra so o que esta a partir desta "
                         "altura na tela. Serve para olhar UMA tabela que nao "
                         "tem id nem classe: a posicao dela sai em "
                         "--parte tabelas")
    tv.add_argument("--ate-y", type=int, default=None, dest="ate_y",
                    help="em --parte nos, mostra so o que esta ate esta "
                         "altura na tela. Usado com --de-y, recorta uma faixa")
    tv.add_argument("--rotulos", action="store_true",
                    help="mostra os rotulos de grupo grande de botoes, que por "
                         "padrao ficam omitidos porque em lista longa o rotulo "
                         "de cada item e conteudo do processo. Mostra no "
                         "maximo cinco, com aviso na propria saida")

    es = sub.add_parser(
        "estrutura",
        help="imprime SO a forma da tela de uma consulta ja gravada, sem valor "
             "de campo, para poder ser colada numa conversa")
    es.add_argument("--arquivo", required=True,
                    help="'ultima' para a consulta mais recente, o nome do "
                         "arquivo solto, ou o caminho inteiro que a consulta "
                         "imprimiu em 'Conteudo completo em:'")

    t = sub.add_parser("entrar", help="envia o login UMA vez e le a tela seguinte")
    t.add_argument("--url", default=None, help=portal.AJUDA_URL)
    t.add_argument("--tribunal", required=True)
    t.add_argument("--sistema", required=True)
    t.add_argument("--confirmo-tentativa-unica", action="store_true", dest="confirmado",
                   help="confirma que autoriza UMA tentativa de login real")
    t.add_argument("--campo-usuario", default=None)
    t.add_argument("--campo-senha", default=None)
    t.add_argument("--campo-senha-oculto", default=None)
    t.add_argument("--botao-entrar", default=None)
    t.add_argument("--oculto", action="store_true")
    t.add_argument("--segundos", type=int, default=45)
    t.add_argument("--espera-humana", type=int, default=portal.ESPERA_HUMANA_PADRAO, dest="espera_humana",
                     help="segundos para o operador marcar a caixa do desafio do Cloudflare")

    a = sub.add_parser("autenticar", help="credencial e segundo fator, numa sessao so")
    a.add_argument("--url", default=None, help=portal.AJUDA_URL)
    a.add_argument("--tribunal", required=True)
    a.add_argument("--sistema", required=True)
    a.add_argument("--confirmo-tentativa-unica", action="store_true", dest="confirmado")
    a.add_argument("--campo-usuario", default=None)
    a.add_argument("--campo-senha", default=None)
    a.add_argument("--campo-senha-oculto", default=None)
    a.add_argument("--botao-entrar", default=None)
    a.add_argument("--campo-codigo", default=None)
    a.add_argument("--botao-validar", default=None)
    a.add_argument("--reconhecer-apos", action="append", default=None,
                   dest="reconhecer_apos",
                   help="apos autenticar, LE a estrutura desta tela interna; pode ser "
                        "repetido para varias telas na mesma autenticacao. Nao clica "
                        "nem preenche nada em nenhuma delas. Com 'inicio', segue o "
                        "link de inicio da propria tela (a#btn-home do eproc)")
    a.add_argument("--perfil", default=None,
                   help="inscricao a usar quando houver mais de um perfil, "
                        "por exemplo RJ000111")
    a.add_argument("--oculto", action="store_true")
    a.add_argument("--segundos", type=int, default=45)
    a.add_argument("--espera-humana", type=int, default=portal.ESPERA_HUMANA_PADRAO, dest="espera_humana",
                     help="segundos para o operador marcar a caixa do desafio do Cloudflare")
    a.add_argument("--reenviar-apos-desafio", action="store_true",
                     dest="reenviar",
                     help="reenvia a credencial na hora se o portal voltar ao login apos o desafio, e so quando nao houver mensagem de erro")

    pc = sub.add_parser("pecas", help="lista as pecas ja gravadas na pasta do processo")
    pc.add_argument("--processo", required=True)
    pc.add_argument("--teto", type=int, default=40,
                    help="quantas pecas listar")

    pl = sub.add_parser("peca", help="le o texto de UMA peca gravada na pasta")
    pl.add_argument("--processo", required=True)
    pl.add_argument("--peca", type=int, required=True,
                    help="pagina em que a peca comeca, a que aparece no indice")
    pl.add_argument("--de", type=int, default=1,
                    help="primeira folha a ler, dentro da peca")
    pl.add_argument("--ate", type=int, default=None,
                    help="ultima folha a ler, dentro da peca")

    sd = sub.add_parser(
        "sondar",
        help="descobre em qual sistema cada processo corre, com UMA "
             "autenticacao por sistema")
    sd.add_argument("--processo", action="append", required=True,
                    help="numero no padrao da numeracao unica. PODE REPETIR, "
                         "e e para isso que este comando existe: a lista "
                         "inteira e procurada dentro de cada sessao ja aberta, "
                         "entao dez processos custam o mesmo que dois")
    sd.add_argument("--tribunal", default=None,
                    help="quando omitido, vem do proprio numero")
    sd.add_argument("--sistema", action="append", default=None,
                    dest="sistemas",
                    help="restringe a varredura a estes sistemas, sem mudar a "
                         "ordem. PODE REPETIR. Quando omitido, varre todos os "
                         "do tribunal que tiverem endereco no .env")
    sd.add_argument("--conferir-segundo-grau", action="store_true",
                    dest="conferir_segundo_grau",
                    help="nao para no primeiro sistema que reconhecer o "
                         "processo. Serve para processo com recurso, em que o "
                         "primeiro e o segundo grau podem estar em sistemas "
                         "diferentes. Custa uma autenticacao por sistema, "
                         "sempre")
    sd.add_argument("--confirmo-tentativa-unica", action="store_true",
                    dest="confirmado",
                    help="confirma que esta corrida AUTENTICA de verdade no "
                         "portal, uma vez por sistema. Mesmo nome dos demais "
                         "comandos de proposito: a confirmacao de login real "
                         "se escreve igual em todo lugar")
    sd.add_argument("--oculto", action="store_true")
    sd.add_argument("--segundos", type=int, default=45)

    lp = sub.add_parser(
        "ler-peca",
        help="le o TEXTO de uma peca na tela do portal, sem baixar")
    lp.add_argument("--tribunal", required=True)
    lp.add_argument("--sistema", required=True)
    lp.add_argument("--processo", required=True,
                    help="numero no padrao da numeracao unica")
    lp.add_argument("--peca", default="",
                    help="identificador do documento na linha do tempo. Em "
                         "branco le a MAIS ANTIGA, que e a inicial na ordem em "
                         "que o portal emite os identificadores")
    lp.add_argument("--aceito-o-termo", action="store_true", dest="aceito_o_termo",
                    help="aceita o aviso de responsabilidade da resolucao "
                         "nº. 121 do Conselho Nacional de Justica. O aceite e "
                         "ato do advogado: so marque com o sim dele")
    lp.add_argument("--linha", type=int, default=1,
                    help="qual linha do resultado abrir, quando o portal "
                         "trouxer mais de uma. No Portal de Servicos, havendo "
                         "recurso, o mesmo numero aparece uma vez por grau ou "
                         "serventia, com acervo proprio em cada")
    lp.add_argument("--sem-ocr", action="store_true", dest="sem_ocr",
                    help="pula o reconhecimento optico. Peca digitalizada "
                         "volta vazia")
    lp.add_argument("--confirmo-tentativa-unica", action="store_true",
                    dest="confirmado",
                    help="confirma que autoriza UMA autenticacao real")

    # O QUE FALTA AO ADAPTADOR DO E-SAJ NAO E CODIGO, E TELA. Ninguem gravou
    # a arvore de documentos da Pasta Digital: o download sempre usou "Todas"
    # e levou tudo, entao nunca precisou saber como UM documento se chama la
    # dentro. Escrever um seletor plausivel e descobrir em campo que ele nao
    # existe custaria uma autenticacao da conta do escritorio para falhar na
    # tela errada, que foi exatamente o preco que a consulta autenticada do
    # e-SAJ se recusou a pagar.
    #
    # Este comando gasta a mesma tentativa, mas de proposito e com retorno:
    # ele abre a pasta e RELATA o que ha nela, em estrutura. Com esse relato
    # na mao, a enumeracao generica vira seletor conferido.
    rp = sub.add_parser(
        "reconhecer-pasta",
        help="abre a Pasta Digital do e-SAJ e relata a estrutura dela")
    rp.add_argument("--tribunal", required=True)
    rp.add_argument("--processo", required=True,
                    help="numero no padrao da numeracao unica")
    rp.add_argument("--confirmo-tentativa-unica", action="store_true",
                    dest="confirmado",
                    help="confirma que autoriza UMA autenticacao real")

    cp = sub.add_parser("consultar", help="autentica e consulta um processo pela busca rapida")
    cp.add_argument("--url", default=None, help=portal.AJUDA_URL)
    cp.add_argument("--tribunal", required=True)
    cp.add_argument("--sistema", required=True)
    cp.add_argument("--grau", type=int, choices=(1, 2), default=1,
                    help="qual processo de teste usar quando --processo e omitido; "
                         "o grau do processo informado e deduzido do proprio numero")
    cp.add_argument("--processo", action="append", default=None,
                    help="numero no padrao da numeracao unica. PODE REPETIR: "
                         "varios processos do mesmo portal correm na MESMA "
                         "sessao, com uma autenticacao so. Quando omitido, vem "
                         "do .env "
                         "(JUSTICA_PORTAL_<TRIBUNAL>_<SISTEMA>_PROCESSO_TESTE)")
    cp.add_argument("--campo-usuario", default=None)
    cp.add_argument("--campo-senha", default=None)
    cp.add_argument("--campo-senha-oculto", default=None)
    cp.add_argument("--botao-entrar", default=None)
    cp.add_argument("--campo-codigo", default=None)
    cp.add_argument("--botao-validar", default=None)
    cp.add_argument("--perfil", default=None,
                    help="qual perfil usar quando o portal pergunta: a inscricao "
                         "no eproc (RJ000111) ou o tipo de usuario no DCP "
                         "(Advogado)")
    cp.add_argument("--segundos-download", type=int, default=None,
                    dest="segundos_download",
                    help="quanto esperar pelo ARQUIVO, que e diferente de "
                         "esperar por tela: o portal GERA o PDF quando se pede. "
                         "Minimo e padrao: 300. Processo muito grande pode "
                         "precisar de mais")
    cp.add_argument("--motivo", default=None,
                    help="justificativa do acesso aos autos, quando o portal a "
                         "pedir. O do Rio de Janeiro pede, no campo 'Motivo', "
                         "antes de abrir o Visualizador. Padrao: 'consulta'")
    cp.add_argument("--esperar-a-integra", type=int, default=0, metavar="MINUTOS",
                    dest="minutos_de_espera",
                    help="SO NO EPROC. Espera, por ate tantos minutos, o portal "
                         "terminar de montar a copia integral, SEM SAIR da "
                         "sessao ja autenticada: nenhuma autenticacao a mais e "
                         "gasta, por mais voltas que a espera de. Zero, o "
                         "padrao, nao espera: pede a montagem e volta, e cabe "
                         "a voce repetir o comando mais tarde. Segurar o "
                         "navegador aberto por horas custa memoria, por isso a "
                         "espera e pedida e nunca automatica. A espera para "
                         "sozinha se a sessao cair, dizendo isso")
    cp.add_argument("--sem-movimentacoes", action="store_true",
                    dest="sem_movimentacoes",
                    help="pula a leitura do historico de movimentacoes, que no "
                         "DCP do Rio de Janeiro abre o historico e percorre "
                         "todas as paginas dele. A capa e as partes continuam "
                         "sendo lidas. Serve para testar o download sem "
                         "esperar o historico inteiro")
    cp.add_argument("--documentos", default="auto",
                    help="'auto' (padrao: um download por documento, que e o "
                         "unico tamanho que o DCP do Rio de Janeiro foi visto "
                         "entregar), "
                         "'integra', 'ultimos:N' ou 'nenhum'. No DCP do Rio de "
                         "Janeiro, para processo grande que nao baixa de uma vez: "
                         "'peca:N' baixa SO o documento que comeca na pagina N "
                         "(o numero que aparece ao lado do nome no indice), e "
                         "'lotes' ou 'lotes:N' baixa o processo inteiro de N em "
                         "N paginas, 300 por padrao, e 'lote:K' baixa SO o "
                         "K-esimo desses lotes, para conferir o caminho ou "
                         "repetir um que falhou. 'um-a-um' baixa o processo "
                         "inteiro com UM download por documento, reabrindo o "
                         "Visualizador a cada um, e pula o que ja estiver em "
                         "disco: e o unico tamanho de selecao que este portal "
                         "entrega em processo grande. 'um-a-um:N' sobe o teto "
                         "de documentos do percurso, que e 200 por padrao")
    cp.add_argument("--pular", default=None,
                    help="paginas iniciais de documento que o percurso deve "
                         "PULAR, separadas por virgula. Serve para passar "
                         "adiante de um documento que derruba o navegador "
                         "inteiro: ele nao entra na pasta, e o `reindexar` "
                         "aponta as paginas que faltam")
    cp.add_argument("--linha", type=int, default=1,
                    help="qual linha do resultado abrir, quando a busca "
                         "devolve mais de uma com o mesmo numero. Cada linha "
                         "costuma ser o processo numa serventia ou num grau "
                         "diferente, com historico proprio. Padrao: 1")
    cp.add_argument("--sem-guardar", action="store_true", dest="sem_guardar",
                    help="le os autos sem guarda-los no acervo da banca. O "
                         "arquivo vai para a pasta de LEITURAS, que e local, "
                         "fica fora do Google Drive e nao e indexada. Serve "
                         "para processo que se consulta uma vez: guardar e o "
                         "certo para processo que o escritorio vai trabalhar, "
                         "porque ai uma autenticacao basta e a equipe inteira "
                         "le de graca depois")
    cp.add_argument("--gravar-telas", action="store_true", dest="gravar_telas",
                    help="grava em disco a FORMA de cada tela que a corrida "
                         "tocar (etiquetas, identificadores, rotulos, geometria "
                         "e mensagens), sem valor de campo nenhum. Serve para "
                         "descobrir o que a tela oferecia sem gastar outra "
                         "autenticacao. Ver `justica-portal telas`")
    cp.add_argument("--confirmo-tentativa-unica", action="store_true", dest="confirmado")
    cp.add_argument("--aceito-o-termo", action="store_true", dest="aceitar_termo",
                    help="aceita o aviso de responsabilidade que o PJe levanta ao abrir "
                         "os autos (resolucao nº. 121 do Conselho Nacional de Justica). "
                         "Sem esta opcao o comando mostra o texto do aviso e para: o "
                         "aceite e ato do advogado, nao do programa")
    cp.add_argument("--oculto", action="store_true")
    cp.add_argument("--segundos", type=int, default=45)
    cp.add_argument("--espera-humana", type=int, default=portal.ESPERA_HUMANA_PADRAO, dest="espera_humana",
                      help="segundos para o operador marcar a caixa do desafio do Cloudflare")
    cp.add_argument("--reenviar-apos-desafio", action="store_true",
                      dest="reenviar",
                      help="reenvia a credencial na hora se o portal voltar ao login apos o desafio, e so quando nao houver mensagem de erro")

    args = p.parse_args(argv)

    # O .env nunca era lido aqui: so o servidor o carregava. Quem configurasse
    # a pasta de copias ou o endereco do portal no arquivo via a linha de
    # comando ignorar tudo, em silencio, e gravar no lugar antigo.
    portal.carregar_env()

    try:
        # `estrutura` le um arquivo ja gravado: nao tem tribunal, nao tem
        # sistema e nao abre navegador nenhum.
        #
        # `ler-peca` esta nesta lista por outro motivo, e vale dize-lo: ele ABRE
        # navegador e autentica. O que ele nao faz e usar `args.url`, porque
        # resolve o endereco sozinho, PELO GRAU do numero. Deixar
        # `_do_ambiente` rodar aqui preencheria `args.url` com o endereco de
        # primeiro grau e criaria uma segunda fonte para a mesma decisao, que e
        # como nascem as divergencias.
        # `mapear-tribunais` entrou nesta lista em 01/12/2026: ele nao tem
        # tribunal nem sistema do `.env`, porque varre tribunais que o
        # escritorio nao configurou, e nao autentica em nenhum.
        if args.comando not in ("reconhecer", "mapear", "mapear-tribunais",
                                "portas-nacionais", "avisos",
                                "conferir-arquivos", "saude", "custas",
                                "medir-certificado",
                                "reindexar", "ambiente",
                                "leituras", "sondar", "protocolo",
                                "repor-config", "estrutura", "telas", "tela",
                                "pecas", "peca", "ler-peca",
                                "reconhecer-pasta"):
            portal._do_ambiente(args)
            portal.completar_seletores(args)
        if args.comando in ("pecas", "peca"):
            # Nao abre navegador, nao autentica, nao gasta tentativa: le a
            # pasta de copias do disco.
            from .core.cnj import parse_numero as _parse
            from .pecas import (ler_peca, pecas_da_pasta, gravar_o_texto,
                                relatar_a_leitura, relatar_as_pecas)
            try:
                _numero = _parse(args.processo)
            except ValueError as exc:
                print(f"Numero de processo invalido: {exc}", file=sys.stderr)
                return 1
            if args.comando == "pecas":
                dados = pecas_da_pasta(_numero.apenas_digitos,
                                       _numero.formatado)
                for linha in relatar_as_pecas(dados, args.teto):
                    print(linha)
                return 0
            lido = ler_peca(_numero.apenas_digitos, _numero.formatado,
                            args.peca, de=args.de, ate=args.ate)
            if "erro" in lido:
                print(f"[PAROU] {lido['erro']}", file=sys.stderr)
                if lido.get("pecas_na_pasta"):
                    print("  Pecas na pasta: "
                          + ", ".join(str(p) for p in lido["pecas_na_pasta"]),
                          file=sys.stderr)
                return 1
            # O TEXTO vai para arquivo. O terminal recebe so o caminho e as
            # contagens: dado de cliente nao se imprime em tela que se cola.
            destino = (gravar_o_texto(_numero.apenas_digitos,
                                      _numero.apenas_digitos, args.peca,
                                      lido["texto"])
                       if lido["texto"] else None)
            for linha in relatar_a_leitura(lido, destino):
                print(f"  {linha}")
            return 0
        if args.comando == "reconhecer":
            return portal.reconhecer(args.url, oculto=args.oculto, segundos=args.segundos)
        if args.comando == "acompanhar":
            if not args.url:
                if not (args.tribunal and args.sistema):
                    print("Informe --url, ou --tribunal e --sistema para usar o "
                          "endereco do .env.", file=sys.stderr)
                    return 1
                portal._do_ambiente(args)
            return portal.acompanhar(args.url, segundos=args.segundos, teto=args.teto)
        if args.comando == "consulta-publica":
            if not args.processo:
                print("Nenhum processo informado. Passe --processo, ou defina "
                      "o de teste no .env.", file=sys.stderr)
                return 1
            return portal.consulta_publica(args.tribunal, args.sistema, args.processo,
                                    args.url, oculto=args.oculto,
                                    segundos=args.segundos)
        if args.comando == "ambiente":
            return portal.mostrar_ambiente()
        if args.comando == "protocolo":
            from .core.protocolo import mostrar as mostrar_protocolo

            return mostrar_protocolo()
        if args.comando == "repor-config":
            return portal.repor_config(confirmar=args.confirmar, copia=args.copia)
        if args.comando == "estrutura":
            return portal.mostrar_estrutura(args.arquivo)
        if args.comando == "telas":
            from .telas import listar_telas

            return listar_telas(args.teto)
        if args.comando == "tela":
            from .telas import mostrar_tela

            return mostrar_tela(args.arquivo, args.parte, args.contem,
                                args.teto, args.rotulos,
                                args.de_y, args.ate_y)
        if args.comando == "leituras":
            return portal.limpar_leituras(dias=args.dias,
                                          confirmar=args.confirmar)
        if args.comando == "reindexar":
            return portal.reindexar(args.processo, confirmar=args.confirmar)
        if args.comando == "sondar":
            return portal.sondar_sistemas(
                args.processo, tribunal=args.tribunal, sistemas=args.sistemas,
                conferir_segundo_grau=args.conferir_segundo_grau,
                confirmado=args.confirmado, oculto=args.oculto,
                segundos=args.segundos)
        if args.comando == "avisos":
            from . import avisos

            return avisos.avisos_do_terminal(
                args.tribunal_dos_avisos, de=args.de, ate=args.ate,
                mes=args.mes, ano=args.ano, oculto=not args.visivel)
        if args.comando == "conferir-arquivos":
            from . import conferencia

            return conferencia.conferir_do_terminal(
                args.tribunal_da_conferencia, args.sistema_da_conferencia,
                args.arquivos)
        if args.comando == "medir-certificado":
            from . import medicao_certificado

            return medicao_certificado.medir_do_terminal(
                tribunal=args.tribunal_do_certificado,
                sistema=args.sistema_do_certificado,
                confirmado=args.confirmo_certificado,
                espera=args.espera_do_certificado)
        if args.comando == "custas":
            from . import custas

            return custas.custas_do_terminal(
                args.tribunal_das_custas, args.sistema_das_custas,
                args.data_das_custas)
        if args.comando == "saude":
            from . import saude

            return saude.saude_do_terminal(com_relogio=not args.sem_relogio,
                                           oculto=not args.visivel)
        if args.comando == "portas-nacionais":
            from . import mapa_nacional

            return mapa_nacional.medir_portas_nacionais(segundos=args.segundos)
        if args.comando == "mapear-tribunais":
            from . import mapa_nacional

            alvos = list(args.siglas or [])
            for grupo in (args.grupos or []):
                do_grupo = mapa_nacional.siglas_do_grupo(grupo)
                if not do_grupo:
                    print(f"  Grupo desconhecido: {grupo!r}. Ha "
                          f"{', '.join(sorted(mapa_nacional.GRUPOS))}.")
                    return 2
                alvos.extend(do_grupo)
            try:
                extras = mapa_nacional.ler_enderecos_extras(args.enderecos)
            except mapa_nacional.EnderecoRecusado as recusa:
                print(f"  Endereco recusado, nada foi aberto. {recusa}")
                return 2
            return mapa_nacional.mapear_tribunais(
                alvos, oculto=args.oculto, segundos=args.segundos,
                pausa=args.pausa, confirmado=args.confirmo_varredura,
                extras=extras)
        if args.comando == "mapear":
            return portal.mapear(args.alvos, oculto=args.oculto, segundos=args.segundos)
        if args.comando == "sessao":
            return portal.conferir_sessao(args.url, args.tribunal, args.sistema,
                                   oculto=args.oculto, segundos=args.segundos)
        if args.comando == "reconhecer-pasta":
            if not args.confirmado:
                print("Este comando AUTENTICA de verdade no portal e consome uma\n"
                      "tentativa da conta do escritorio. Repita com:\n\n"
                      "    --confirmo-tentativa-unica\n", file=sys.stderr)
                return 1
            from .core.cnj import parse_numero as _parse

            numero = _parse(args.processo)
            try:
                relato = portal.reconhecer_pasta_digital(
                    args.tribunal, numero.formatado)
            except NotImplementedError as erro:
                print(f"  {erro}", file=sys.stderr)
                return 1
            except RuntimeError as erro:
                print(f"  [PAROU] {erro}", file=sys.stderr)
                print("  NAO repita o comando antes de conferir o motivo "
                      "acima.", file=sys.stderr)
                return 1
            # SO ESTRUTURA. Este relato e feito para ser colado em conversa, e
            # por isso nao traz rotulo de documento, que e dado do processo.
            print("Pasta Digital, estrutura:")
            for chave in ("itens", "com_identificador", "so_com_texto",
                          "desligados", "por_candidato", "endereco"):
                print(f"  {chave}: {relato.get(chave)}")
            nomes = relato.get("identificadores") or []
            print(f"  identificadores ({len(nomes)}):")
            for nome in nomes:
                print(f"    {nome}")
            return 0

        if args.comando == "ler-peca":
            # O TERMINAL NAO IMPRIME O TEXTO DA PECA. Ele grava num arquivo ao
            # lado das consultas e imprime o caminho, como o comando `peca` ja
            # faz desde 06/10/2026: saida de terminal e colada em conversa, e
            # o texto dos autos e dado do cliente.
            #
            # O DOCUMENTO continua sem tocar o disco. O que se grava aqui e o
            # TEXTO extraido, no mesmo lugar e com a mesma disciplina da
            # leitura de peca ja gravada.
            if not args.confirmado:
                print("Este comando AUTENTICA de verdade no portal e consome uma\n"
                      "tentativa da conta do escritorio. Repita com:\n\n"
                      "    --confirmo-tentativa-unica\n", file=sys.stderr)
                return 1
            from .core.cnj import parse_numero as _parse
            from .pecas import gravar_o_texto, relatar_a_leitura

            numero = _parse(args.processo)
            try:
                lido = portal.ler_peca_estruturada(
                    args.tribunal, args.sistema, numero.formatado,
                    peca=args.peca, aceitar_termo=args.aceito_o_termo,
                    ocr=not args.sem_ocr, linha=args.linha)
            except NotImplementedError as erro:
                print(f"  {erro}", file=sys.stderr)
                return 1
            except RuntimeError as erro:
                print(f"  [PAROU] {erro}", file=sys.stderr)
                print("  NAO repita o comando antes de conferir o motivo "
                      "acima.", file=sys.stderr)
                return 1

            caminho = gravar_o_texto(numero.apenas_digitos,
                                     numero.apenas_digitos,
                                     lido["peca"], lido["texto"])
            cabecalho = [
                f"Peca {lido['peca']} ({lido.get('rotulo') or 'sem rotulo'}), "
                f"lida na tela do portal.",
                f"Endereco do documento: {lido.get('endereco') or '(nao informado)'}",
                f"{lido.get('bytes', 0)} byte(s) recebidos. "
                "O documento NAO foi gravado em disco.",
            ]
            if lido.get("aviso_do_percurso"):
                cabecalho.append(lido["aviso_do_percurso"])
            for linha in relatar_a_leitura(lido, caminho, cabecalho=cabecalho):
                print(f"  {linha}")
            return 0

        if args.comando == "consultar":
            # A gravacao e ligada por variavel de ambiente, e nao passada de mao
            # em mao: ela e lida nas pontas, dentro de `dcp.py`, a sete camadas
            # de chamada daqui, e enfiar um parametro por todas elas so para
            # carregar um sim ou nao sujaria sete assinaturas.
            if getattr(args, "gravar_telas", False):
                from .telas import ligar_gravacao, pasta_das_telas

                ligar_gravacao()
                print(f"Gravando a FORMA de cada tela em {pasta_das_telas()}.")
                print("Nenhum valor de campo e gravado. Ver `justica-portal telas`.")
            # A pasta de destino sai de UMA variavel, lida a cada chamada.
            # Apontar a variavel para a pasta de leituras redireciona tudo, em
            # qualquer portal, sem uma linha por portal. Tem de ser feito antes
            # de a consulta comecar: ela cria a pasta do processo logo no
            # inicio, e nao no instante de gravar o primeiro arquivo.
            if getattr(args, "sem_guardar", False):
                import os as _os

                from .core.acervo import VARIAVEL_PASTA, pasta_de_leituras

                destino = pasta_de_leituras()
                destino.mkdir(parents=True, exist_ok=True)
                _os.environ[VARIAVEL_PASTA] = str(destino)
                print(f"SEM GUARDAR: os autos vao para {destino}")
                print("Essa pasta e local, fica fora do Google Drive e nao e "
                      "indexada no acervo.")
                print("Apagar o que ha nela nao perde nada do escritorio.")
            if not args.processo:
                print(
                    "Nenhum processo informado. Passe --processo, ou defina no .env:\n"
                    f"    JUSTICA_PORTAL_{args.tribunal.upper()}_{args.sistema.upper()}"
                    "_PROCESSO_TESTE=<numero>",
                    file=sys.stderr,
                )
                return 1
            pedidos = (args.processo if isinstance(args.processo, list)
                       else [args.processo])
            return portal.consultar_processo(
                args.url, args.tribunal, args.sistema, pedidos[0],
                processos_adicionais=tuple(pedidos[1:]),
                campo_usuario=args.campo_usuario, campo_senha=args.campo_senha,
                campo_senha_oculto=args.campo_senha_oculto, botao_entrar=args.botao_entrar,
                campo_codigo=args.campo_codigo, botao_validar=args.botao_validar,
                documentos=args.documentos, confirmado=args.confirmado,
                aceitar_termo=args.aceitar_termo, motivo=args.motivo,
                segundos_download=args.segundos_download,
                sem_movimentacoes=args.sem_movimentacoes,
                minutos_de_espera=args.minutos_de_espera,
                linha_do_resultado=args.linha,
                paginas_a_pular=portal._paginas_pedidas(args.pular),
                perfil=args.perfil, oculto=args.oculto, segundos=args.segundos,
                espera_humana=args.espera_humana, reenviar=args.reenviar,
            )
        if args.comando == "autenticar":
            return portal.autenticar(
                args.url, args.tribunal, args.sistema, confirmado=args.confirmado,
                campo_usuario=args.campo_usuario, campo_senha=args.campo_senha,
                campo_senha_oculto=args.campo_senha_oculto, botao_entrar=args.botao_entrar,
                campo_codigo=args.campo_codigo, botao_validar=args.botao_validar,
                perfil=args.perfil, oculto=args.oculto, segundos=args.segundos,
                espera_humana=args.espera_humana, reenviar=args.reenviar,
                reconhecer_apos=args.reconhecer_apos,
            )
        if args.comando == "entrar":
            return portal.entrar(
                args.url, args.tribunal, args.sistema, confirmado=args.confirmado,
                campo_usuario=args.campo_usuario, campo_senha=args.campo_senha,
                campo_senha_oculto=args.campo_senha_oculto, botao_entrar=args.botao_entrar,
                oculto=args.oculto, segundos=args.segundos,
                espera_humana=args.espera_humana,
            )
        if args.comando == "ensaiar-login":
            return portal.ensaiar_login(
                args.url, args.tribunal, args.sistema,
                campo_usuario=args.campo_usuario,
                campo_senha=args.campo_senha,
                campo_senha_oculto=args.campo_senha_oculto,
                botao_entrar=args.botao_entrar,
                oculto=args.oculto, segundos=args.segundos,
                espera_humana=args.espera_humana,
            )
    except (portal.PortalIndisponivel, portal.PortalNaoConfigurado) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        # Rede de seguranca so para UM caso, e nao para erro em geral: a janela
        # do navegador fechada. Ela e fechada pelo operador, e em 30/09/2026
        # isso subiu como traceback de Playwright no meio de uma autenticacao
        # que tinha dado certo, o que parece defeito grave e nao e. Qualquer
        # outro erro continua subindo inteiro: esconde-lo seria pior.
        if portal.leitura_perdida_para_navegacao(exc):
            # Segundo caso, e pelo mesmo motivo do primeiro: nao e defeito
            # grave e chegava como traceback de Playwright. Conferido em campo
            # em 07/10/2026, com a autenticacao ja concluida: a aba de origem
            # voltava para a pagina publica do tribunal enquanto era lida.
            # A leitura morre, a sessao nao: por isso o recado diz que repetir
            # o comando nao gasta credencial nova.
            print("\n  [PARADO] A tela mudou de endereco enquanto era lida.",
                  file=sys.stderr)
            print("  Isto e defeito deste programa, nao do portal, e a sessao",
                  file=sys.stderr)
            print("  continua aberta neste navegador: repetir o comando nao",
                  file=sys.stderr)
            print("  recomeca a autenticacao do zero.", file=sys.stderr)
            return 1
        if "has been closed" not in str(exc):
            raise
        print("\n  [PARADO] A janela do navegador nao esta mais aberta.", file=sys.stderr)
        print("  Se foi voce que a fechou, ou que concluiu o login por la, nada",
              file=sys.stderr)
        print("  se perdeu: a sessao fica guardada no perfil do navegador.",
              file=sys.stderr)
        print("  Confira sem gastar tentativa nenhuma com o comando 'sessao'.",
              file=sys.stderr)
        return 1
    return 2


# EXECUTAVEL DE VERDADE, e por que isto estava faltando.
#
# Em 04/11/2026 o advogado rodou `python -m justica_mcp.cli ambiente` e o
# prompt voltou VAZIO, com codigo de sucesso. Sem esta guarda, o modulo e
# importado, `main` e definida e nada a chama: para quem roda, e
# indistinguivel de um comando que funcionou e nao tinha o que mostrar. Foi
# essa a leitura dele, e era a leitura razoavel.
#
# Programa que cala onde devia falar e o mesmo defeito que a auditoria de
# 30/10/2026 apontou em outro canto do codigo. Duas linhas resolvem.
if __name__ == "__main__":
    raise SystemExit(main())
