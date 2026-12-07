"""Custas e guias dos tribunais: o que a pesquisa da fase 7 achou, por data.

Nasceu em 07/12/2026, da pesquisa "Custas e guias dos tribunais brasileiros",
versao 3.2 (feita em 02/12/2026 e revista em 07/12/2026). Nenhum sistema foi
aberto com login e nenhuma guia foi gerada na pesquisa.

O QUE ESTE MODULO FAZ: diz, para um tribunal e uma data, onde a guia se emite,
se ela nasce dentro do processo, se o sistema confirma o pagamento sozinho, se
e preciso juntar o comprovante, quais atos de custas valem naquela data e os
valores de tabela que a pesquisa leu, cada um com a marca de como a informacao
chegou e o endereco oficial.

O QUE ELE NAO FAZ, DE PROPOSITO:

  - NAO CALCULA CUSTAS. A politica do escritorio e que valor se calcula na
    habilidade de calculos juridicos, com a tabela vigente na mao. Aqui sai o
    item da tabela, nunca a conta. Percentual nao vira reais.
  - NAO EMITE GUIA. Gerar guia, em alguns sistemas, lanca evento no processo
    (eproc de Sao Paulo: "Juntada - Guia Gerada"; eproc da Justica Federal: a
    guia da inicial e "juntada automaticamente"). Os termos desses botoes
    estao na trava de navegacao.
  - NAO INVENTA VIGENCIA. Valor com fim de vigencia conhecido sai da resposta
    depois desse dia, com aviso; regime que comeca depois da data consultada
    aparece separado, como "a partir de".

MARCAS (as mesmas da pesquisa):

  texto lido          o texto integral oficial foi lido;
  leitura automatica  uma ferramenta leu e resumiu; pela regra estrita do
                      escritorio, vale como nao verificado;
  nao verificado      so trecho de busca de pagina oficial, ou deducao;
  fonte particular    imprensa, escritorio ou sitio nao oficial;
  inferencia          conta ou deducao feita na pesquisa;
  informado           informacao do advogado do escritorio, sem ato oficial.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional

PESQUISA = date(2026, 12, 7)
VERSAO_DA_PESQUISA = "3.2"

TEXTO_LIDO = "texto lido"
LEITURA_AUTOMATICA = "leitura automática"
NAO_VERIFICADO = "não verificado"
PARTICULAR = "fonte particular"
INFERENCIA = "inferência"
INFORMADO = "informado pelo advogado do escritório, sem ato oficial achado"

MARCAS = (TEXTO_LIDO, LEITURA_AUTOMATICA, NAO_VERIFICADO, PARTICULAR,
          INFERENCIA, INFORMADO)

# Marcas que, pela regra do escritorio, NAO sustentam afirmacao como fato.
MARCAS_FRACAS = (LEITURA_AUTOMATICA, NAO_VERIFICADO, PARTICULAR, INFERENCIA,
                 INFORMADO)


@dataclass(frozen=True)
class Fato:
    texto: str
    marca: str


@dataclass(frozen=True)
class Caminho:
    """Como a guia anda em um sistema do tribunal."""

    sistema: str
    emissor: Fato
    nasce_no_processo: Fato
    confirma_sozinho: Fato
    juntar_comprovante: Fato
    vencimento: Fato = Fato("não encontrado", NAO_VERIFICADO)
    cuidados: tuple = ()


@dataclass(frozen=True)
class Ato:
    nome: str
    marca: str
    endereco: str = ""
    inicio: Optional[date] = None
    fim: Optional[date] = None
    observacao: str = ""


@dataclass(frozen=True)
class Valor:
    ato: str
    valor: str
    onde: str
    marca: str
    inicio: Optional[date] = None
    fim: Optional[date] = None


@dataclass(frozen=True)
class Ficha:
    tribunal: str
    nome: str
    prioridade: int
    caminhos: tuple
    atos: tuple = ()
    valores: tuple = ()
    gratuidade: tuple = ()
    pendencias: tuple = ()


_F = Fato
_NAO_ENCONTRADO = Fato("não encontrado", NAO_VERIFICADO)

RJ_517 = "https://www.tjrj.jus.br/documents/d/cgj/portaria_cgj_n_517-2026"
_RJ_INICIO, _RJ_FIM = date(2026, 3, 9), date(2026, 12, 31)


def _rj(ato: str, valor: str, onde: str) -> Valor:
    return Valor(ato, valor, f"Portaria nº. 517/2026, {onde}", TEXTO_LIDO,
                 _RJ_INICIO, _RJ_FIM)


_SP_INICIO, _SP_FIM = date(2026, 1, 1), date(2026, 12, 31)


def _sp(ato: str, valor: str, onde: str, marca: str = TEXTO_LIDO) -> Valor:
    return Valor(ato, valor, onde, marca, _SP_INICIO, _SP_FIM)


_JF_ANTIGA_FIM = date(2026, 12, 31)
_JF_NOVA = date(2027, 1, 1)
_LEI_15498 = "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/lei/l15498.htm"


def _jf_nova(ato: str, valor: str) -> Valor:
    return Valor(ato, valor, "lei nº. 15.498/2026, Anexo I", LEITURA_AUTOMATICA,
                 _JF_NOVA, None)


# ------------------------------------------------------------ prioridade 1

FICHAS: dict = {}


def _registrar(ficha: Ficha) -> Ficha:
    FICHAS[ficha.tribunal] = ficha
    return ficha


_registrar(Ficha(
    tribunal="TJRJ",
    nome="Tribunal de Justiça do Estado do Rio de Janeiro",
    prioridade=1,
    caminhos=(
        Caminho(
            sistema="GRERJ Eletrônica (vale para PJe e eproc)",
            emissor=_F("GRERJ Eletrônica, https://www3.tjrj.jus.br/grerjweb/, "
                       "aberta sem login; nenhuma verificação humana na abertura "
                       "das telas (ao clicar em Confirmar: não verificado)",
                       TEXTO_LIDO),
            nasce_no_processo=_F("não; a guia é utilizada e vinculada ao processo "
                                 "no momento do pagamento (Aviso TJ nº. 196/2023, "
                                 "desde 02/01/2024)", TEXTO_LIDO),
            confirma_sozinho=_F("sim, o pagamento vincula a guia; os recolhimentos "
                                "são certificados nos autos (Manual da Portaria "
                                "nº. 517/2026, item II, f)", TEXTO_LIDO),
            juntar_comprovante=_F("o número da GRERJ deve constar em negrito na "
                                  "margem superior direita da petição (art. 6º do "
                                  "Ato Normativo TJ nº. 8/2009); juntada do "
                                  "comprovante: não encontrado", TEXTO_LIDO),
            vencimento=_F("14 dias corridos", INFORMADO),
            cuidados=(
                _F("Petição intercorrente exige GRERJ do tipo intercorrente; a "
                   "inicial também pode servir a intercorrentes. Para o "
                   "processamento vale a data do protocolo, não a da vinculação "
                   "(Aviso TJ nº. 196/2023).", TEXTO_LIDO),
                _F("Pagar por UMA só forma (Bradesco, Nubank ou PIX pelo QR Code), "
                   "sem repetir por outra.", TEXTO_LIDO),
                _F("Guia com erro não se corrige: gera-se outra, com novo número. "
                   "A guia impressa não é recebida nos distribuidores.",
                   TEXTO_LIDO),
                _F("Revalidação repete a guia original inteira; os valores podem "
                   "não ser os devidos na data do pagamento, e a conferência é do "
                   "usuário.", TEXTO_LIDO),
                _F("Preparo insuficiente: intimação para complementar em cinco "
                   "dias, de forma simples; o dobro só incide se o preparo faltar "
                   "por inteiro (Anexo III, observação 5).", TEXTO_LIDO),
                _F("Fora do ar de 30/12/2026, a partir das 18h, até 01/01/2027; "
                   "horário normal das 00h00 às 22h50.", TEXTO_LIDO),
            ),
        ),
    ),
    atos=(
        Ato("Portaria da Corregedoria Geral da Justiça nº. 517/2026", TEXTO_LIDO,
            RJ_517, _RJ_INICIO, _RJ_FIM,
            "custas corrigidas sempre em 1º de janeiro (Manual, item XV)"),
        Ato("Portaria da Corregedoria Geral da Justiça nº. 2.678/2025",
            NAO_VERIFICADO,
            "https://www.tjrj.jus.br/documents/d/cgj/portaria_cgj_n_2678-2025",
            date(2026, 1, 1), date(2026, 3, 8)),
        Ato("Aviso TJ nº. 196/2023 (vinculação da GRERJ no pagamento)",
            TEXTO_LIDO, "https://www.tjrj.jus.br/web/guest/servicos/grerj-eletronica",
            date(2024, 1, 2), None),
        Ato("Página de tabelas por período", NAO_VERIFICADO,
            "https://www.tjrj.jus.br/web/cgj/tabelas-de-custas"),
    ),
    valores=(
        _rj("Procedimento comum", "R$ 600,07", "Tabela 01, II, 1"),
        _rj("Procedimentos especiais (consignação, possessórias, monitória, "
            "usucapião, embargos de terceiro)", "R$ 451,21", "Tabela 01, II, 4, a"),
        _rj("Execução de título extrajudicial ou judicial distribuída",
            "R$ 325,61", "Tabela 01, II, 8, e Anexo I"),
        _rj("Cumprimento de sentença", "sem custas de escrivão", "Anexo I, 3"),
        _rj("Liquidação, impugnação ao cumprimento, embargos à execução",
            "R$ 443,45", "Tabela 01, II, 10, d"),
        _rj("Busca e apreensão em alienação fiduciária", "R$ 497,73",
            "Tabela 01, II, 9, f"),
        _rj("Despejo, renovatória, revisional de aluguel, adjudicação compulsória",
            "R$ 598,52", "Tabela 01, II, 9, o"),
        _rj("Mandado de segurança", "R$ 358,17, mais R$ 75,96 por impetrante "
            "excedente", "Tabela 01, II, 9, e"),
        _rj("Apelação (processo eletrônico)", "R$ 992,38, código 1101-5",
            "Anexo III, A"),
        _rj("Agravo de Instrumento", "R$ 1.090,54 (R$ 992,38 mais três ofícios "
            "eletrônicos de R$ 32,72)", "Anexo III, D"),
        _rj("Recurso inominado (processo eletrônico)", "R$ 889,61 (código 1103-1) "
            "mais R$ 41,22 (código 1110-6), distribuidor R$ 190,53, R$ 32,72 "
            "(código 2212-9) e taxa judiciária", "Anexo V, 1.2"),
        _rj("Citação, intimação ou notificação por oficial de justiça",
            "R$ 45,86 por ato", "Tabela 03, I, 1"),
        _rj("Penhora, arresto, sequestro", "R$ 57,35 por endereço",
            "Tabela 03, I, 4"),
        _rj("Busca e apreensão, imissão, reintegração, despejo (diligência)",
            "R$ 126,29 por endereço", "Tabela 03, I, 2"),
        _rj("Ato postal", "R$ 41,22", "Tabela 01, II, 11, f"),
        _rj("Envio eletrônico de citação ou intimação", "R$ 32,72", "Tabela 04, 8"),
        _rj("Requisição eletrônica para penhora ou dados da parte", "R$ 28,58",
            "Tabela 04, 9"),
        _rj("Desarquivamento", "R$ 69,43", "Tabela 01, II, 11, d"),
        _rj("Certidão", "R$ 34,09, mais R$ 6,79 por folha excedente",
            "Tabela 01, II, 11, b"),
        _rj("Conta de custas", "R$ 80,31", "Tabela 03, III, 1"),
        _rj("Registro e baixa no distribuidor", "R$ 188,94 (R$ 62,98 cada ato), "
            "mais R$ 1,59 por nome a partir do terceiro", "Manual, VIII"),
        _rj("Taxa judiciária", "3% do pedido, mínimo R$ 446,43 e máximo "
            "R$ 84.326,80; 2% se houve tentativa prévia no Centro Judiciário de "
            "Solução de Conflitos ou em plataforma oficial", "Manual, X"),
        _rj("Acréscimos legais sobre as custas", "FUNPERJ 8,5%, FUNDPERJ 8,5%, "
            "FUNARPEN 6%, FUNDAC-PGUERJ 1%, FUNPGT 1% e FUNPGALERJ 1%, calculados "
            "pela própria GRERJ", "Manual, XVII"),
        _rj("Agravo contra inadmissão de recurso especial ou extraordinário",
            "sem custas", "Tabela 01, I, 4"),
    ),
    gratuidade=(
        _F("A isenção de custas não alcança a taxa judiciária; o pedido é feito "
           "ao juiz.", LEITURA_AUTOMATICA),
        _F("Isentos: beneficiário da gratuidade, embargos de declaração, "
           "cumprimento de sentença, entes públicos e maiores de 60 anos com até "
           "10 salários mínimos (Manual, II, g).", TEXTO_LIDO),
        _F("A distribuição é cancelada se o feito não for preparado em 15 dias "
           "(Manual, XXIII).", TEXTO_LIDO),
        _F("O juiz pode diferir ou parcelar, com pagamento integral antes da "
           "sentença (Manual, XVI).", TEXTO_LIDO),
    ),
    pendencias=(
        "ato oficial que fixe a validade de 14 dias corridos da GRERJ",
        "se há verificação humana ao clicar em Confirmar",
    ),
))

_registrar(Ficha(
    tribunal="TJSP",
    nome="Tribunal de Justiça do Estado de São Paulo",
    prioridade=1,
    caminhos=(
        Caminho(
            sistema="eproc",
            emissor=_F("Módulo de Custas do eproc, dentro do processo (com login)",
                       LEITURA_AUTOMATICA),
            nasce_no_processo=_F("sim; gerar a guia lança os eventos 'Link para "
                                 "pagamento' e, na inicial, 'Juntada - Guia "
                                 "Gerada'", LEITURA_AUTOMATICA),
            confirma_sozinho=_F("sim, por integração bancária: evento 'Juntada - "
                                "Registro de pagamento' minutos depois do crédito "
                                "(Provimento Conjunto nº. 374/2026, Anexo II)",
                                TEXTO_LIDO),
            juntar_comprovante=_F("em regra não; só em pedido urgente ou falha de "
                                  "comunicação (Anexo II)", TEXTO_LIDO),
            vencimento=_F("cinco dias, contados da emissão (Anexo II, 5.1); guia "
                          "vencida pode ser paga com correção automática, sem "
                          "nova guia", TEXTO_LIDO),
            cuidados=(
                _F("Gerar guia no eproc é ato com efeito no processo: pede "
                   "confirmação do advogado.", LEITURA_AUTOMATICA),
                _F("Só valem boletos emitidos no próprio eproc; guia do Portal de "
                   "Custas não é aceita em processo do eproc (o caminho é pedir "
                   "restituição).", TEXTO_LIDO),
                _F("Pagamento agendado não vale como comprovação (art. 17, § 1º).",
                   TEXTO_LIDO),
                _F("Justiça gratuita 'Requerida': os itens são registrados, mas o "
                   "boleto não é gerado.", LEITURA_AUTOMATICA),
            ),
        ),
        Caminho(
            sistema="esaj",
            emissor=_F("taxa judiciária por DARE-SP no Portal de Custas "
                       "(https://www.tjsp.jus.br/PortalCustas); despesas no "
                       "formulário do fundo (FEDTJ) do Banco do Brasil; "
                       "diligências na guia GRD", LEITURA_AUTOMATICA),
            nasce_no_processo=_F("não; emitida fora do processo", LEITURA_AUTOMATICA),
            confirma_sozinho=_F("não; o número do DARE informado no peticionamento "
                                "faz a 'queima automática da guia' (Anexo III, "
                                "3.1)", TEXTO_LIDO),
            juntar_comprovante=_F("sim, é obrigatória a juntada das guias e "
                                  "comprovantes (Anexo III)", TEXTO_LIDO),
            vencimento=_F("cinco dias, prorrogado para o dia útil seguinte "
                          "(Anexo III, 2.3)", TEXTO_LIDO),
            cuidados=(
                _F("Informar o número de uma guia no peticionamento a consome: "
                   "confira com o advogado que é a guia certa para aquela petição.",
                   TEXTO_LIDO),
                _F("Pagamento agendado não vale como comprovação (art. 17, § 1º).",
                   TEXTO_LIDO),
            ),
        ),
    ),
    atos=(
        Ato("Provimento Conjunto nº. 374/2026 (cobrança e recolhimento)",
            TEXTO_LIDO, "https://esaj.tjsp.jus.br/gcn-frontend-vue/legislacao/find/243208",
            date(2026, 6, 16), None, "publicado no Diário de 16/06/2026"),
        Ato("lei estadual nº. 11.608/2003, com a redação da lei nº. 17.785/2023",
            TEXTO_LIDO),
        Ato("Página da taxa judiciária", TEXTO_LIDO,
            "https://www.tjsp.jus.br/IndicesTaxasJudiciarias/DespesasProcessuais/TaxaJudiciaria",
            observacao="UFESP de 2026: R$ 38,42 (valor da página do tribunal)"),
    ),
    valores=(
        _sp("Petição inicial, reconvenção, embargos", "1,5% do valor da causa, "
            "mínimo 5 e máximo 3.000 UFESPs; DARE-SP 230-6", "página Taxa Judiciária"),
        _sp("Execução de título extrajudicial", "2% sobre dívida e encargos, "
            "inclusive honorários de 10%; DARE-SP 230-6", "página Taxa Judiciária"),
        _sp("Apelação e recurso adesivo (preparo)", "4% do valor da causa "
            "atualizado ou da condenação líquida; DARE-SP 230-6",
            "página Taxa Judiciária"),
        _sp("Cumprimento de sentença", "2% do crédito a satisfazer; DARE-SP 230-6",
            "página Taxa Judiciária"),
        _sp("Agravo de Instrumento", "15 UFESPs; DARE-SP 234-3",
            "página Taxa Judiciária"),
        _sp("Cartas de ordem, arbitrais e precatórias", "10 UFESPs; DARE-SP 233-1",
            "página Taxa Judiciária"),
        _sp("Litisconsórcio ativo voluntário", "mais 10 UFESPs por grupo de 10 "
            "autores", "página Taxa Judiciária"),
        _sp("UFESP de 2026", "R$ 38,42", "páginas de custas do tribunal"),
        _sp("Diligência de oficial de justiça com deslocamento", "3 UFESPs; GRD",
            "página de despesas"),
        _sp("Diligência remota ou na sede do juízo", "1 UFESP; GRD",
            "página de despesas"),
        _sp("Carta registrada com AR digital", "R$ 35,75; FEDTJ 120-1",
            "Provimento CSM nº. 2.833/2026"),
        _sp("Desarquivamento", "1,212 UFESP (empresa terceirizada ou digital) ou "
            "0,661 UFESP (ofícios judiciais); FEDTJ 206-2", "página de despesas",
            NAO_VERIFICADO),
        _sp("Pesquisa Sisbajud, Infojud ou Renajud", "1 UFESP por pesquisa; "
            "FEDTJ 434-1", "página de despesas", NAO_VERIFICADO),
        _sp("Citação ou intimação por portal eletrônico", "R$ 32,75, cobrança "
            "suspensa para fatos posteriores a 05/09/2025; FEDTJ 121-0",
            "página de despesas", NAO_VERIFICADO),
    ),
    gratuidade=(
        _F("Gratuidade não afasta a condenação nas custas, que ficam suspensas "
           "por cinco anos (art. 20).", TEXTO_LIDO),
        _F("Parcelamento por pedido ao juiz; a falta de uma parcela vence as "
           "demais (art. 18).", TEXTO_LIDO),
        _F("Não se devolve a taxa em indeferimento da inicial, desistência ou "
           "preparo de recurso não conhecido (art. 24).", TEXTO_LIDO),
    ),
    pendencias=("conferir as tabelas do Diário de 16/06/2026, p. 9 a 12",),
))

_registrar(Ficha(
    tribunal="TRF2",
    nome="Justiça Federal da 2ª Região",
    prioridade=1,
    caminhos=(
        Caminho(
            sistema="eproc",
            emissor=_F("dentro do eproc (na inicial, 'Gerar GRU'; depois, ação "
                       "'Custas' e 'Nova GRU'); fora dele, PagTesouro. O tribunal "
                       "recomenda o eproc 'prioritariamente'", LEITURA_AUTOMATICA),
            nasce_no_processo=_F("sim, na petição inicial a guia é 'juntada "
                                 "automaticamente ao processo'; depois da "
                                 "distribuição: não encontrado", LEITURA_AUTOMATICA),
            confirma_sozinho=_F("sim, em até três dias úteis ('Aguardando "
                                "Confirmação' passa a 'Paga')", LEITURA_AUTOMATICA),
            juntar_comprovante=_F("não, pela página da Seção Judiciária do Rio de "
                                  "Janeiro modificada em 14/04/2026",
                                  LEITURA_AUTOMATICA),
            cuidados=(
                _F("Pagamento por PIX, cartão de crédito, ou guia paga só na "
                   "Caixa Econômica Federal.", LEITURA_AUTOMATICA),
                _F("Depósito judicial não é Guia de Recolhimento da União: sai no "
                   "sítio da Caixa.", LEITURA_AUTOMATICA),
                _F("Guia fora do eproc: o campo 'Número de referência' leva o "
                   "número do processo.", LEITURA_AUTOMATICA),
            ),
        ),
    ),
    atos=(
        Ato("lei nº. 9.289/1996 (tabela atual)", LEITURA_AUTOMATICA,
            "https://www.trf2.jus.br/trf2/artigo/saj/custas-judiciais-no-trf2",
            None, _JF_ANTIGA_FIM),
        Ato("lei nº. 15.498/2026 (tabelas novas, art. 6º, I)", LEITURA_AUTOMATICA,
            _LEI_15498, _JF_NOVA, None),
    ),
    valores=(
        Valor("Regra geral", "1% do valor da causa, mínimo R$ 10,64 e máximo "
              "R$ 1.915,38; metade no ajuizamento e metade na apelação",
              "página do tribunal (lei nº. 9.289/1996)", LEITURA_AUTOMATICA,
              None, _JF_ANTIGA_FIM),
        Valor("Agravo de Instrumento", "sem ato normativo na 2ª Região que exija "
              "preparo", "página do tribunal", LEITURA_AUTOMATICA, None,
              _JF_ANTIGA_FIM),
        _jf_nova("Ações cíveis em geral", "2% até R$ 5.000,00; 2,25% até "
                 "R$ 25.000,00; 2,5% até R$ 50.000,00; 2,75% até R$ 100.000,00; "
                 "3% acima; mínimo R$ 193,20 e máximo R$ 107.332,80"),
        _jf_nova("Execução de título extrajudicial", "2%, mesmo mínimo e máximo"),
        _jf_nova("Apelação, recurso inominado, cumprimento de sentença, embargos "
                 "à execução", "1%, mesmo mínimo e máximo"),
        _jf_nova("Agravo de Instrumento", "R$ 225,00"),
        _jf_nova("Jurisdição voluntária", "1%, mínimo R$ 75,00 e máximo "
                 "R$ 41.600,00"),
        _jf_nova("Juizados Especiais Federais", "1%, mínimo R$ 75,00"),
        _jf_nova("Desarquivamento", "R$ 20,00"),
        _jf_nova("Certidão processual; certidão narrativa", "R$ 10,00; R$ 30,00"),
    ),
    gratuidade=(
        _F("Sem custas até 31/12/2026: embargos à execução, habeas corpus, "
           "habeas data, ação popular, Agravo de Instrumento e Juizado Especial "
           "Federal em primeiro grau.", LEITURA_AUTOMATICA),
        _F("Embargos à execução a partir de 2027: a tabela nova prevê 1%, e o "
           "art. 7º da lei nº. 9.289/1996 não foi revogado expressamente; o "
           "conflito foi visto só em fontes particulares.", PARTICULAR),
    ),
    pendencias=("regulamentação do Conselho da Justiça Federal com a tabela "
                "operacional e as guias de 2027",),
))

_TRT_CAMINHO = Caminho(
    sistema="pje",
    emissor=_F("Guia de Recolhimento da União da Justiça do Trabalho, só em "
               "https://gru.jt.jus.br/gru (desde 03/04/2026, Ato nº. 158/TST.GP) "
               "ou pelo PJe quando houver integração", TEXTO_LIDO),
    nasce_no_processo=_NAO_ENCONTRADO,
    confirma_sozinho=_NAO_ENCONTRADO,
    juntar_comprovante=_F("sim: a Instrução Normativa nº. 20/2002 do Tribunal "
                          "Superior do Trabalho põe na parte o ônus de pedir a "
                          "juntada, e nenhum ato lido a dispensa", NAO_VERIFICADO),
    cuidados=(
        _F("Custas e emolumentos só por PIX ou cartão de crédito a partir de "
           "19/10/2026; o boleto foi descontinuado para custas.", TEXTO_LIDO),
        _F("Depósito recursal e judicial não são GRU: guia de depósito judicial "
           "da Caixa ou do Banco do Brasil (Instrução Normativa nº. 36).",
           TEXTO_LIDO),
        _F("É ônus da parte preencher corretamente a guia (Ato Conjunto nº. "
           "21/2010).", TEXTO_LIDO),
    ),
)

_TRT_VALORES = (
    Valor("Recurso ordinário", "2% do valor da condenação, mínimo R$ 10,64",
          "Consolidação das Leis do Trabalho, art. 789", TEXTO_LIDO),
    Valor("Recurso de revista", "2%, descontado o que já foi pago",
          "Consolidação das Leis do Trabalho, art. 789", TEXTO_LIDO),
    Valor("Ação rescisória", "2% do valor da causa, mais depósito prévio de 20% "
          "(art. 836)", "Consolidação das Leis do Trabalho", TEXTO_LIDO),
    Valor("Agravo de instrumento, agravo de petição e embargos na execução",
          "R$ 44,26", "Consolidação das Leis do Trabalho, art. 789-A",
          TEXTO_LIDO),
    Valor("Recurso de revista e impugnação à sentença de liquidação, na "
          "execução", "R$ 55,35", "Consolidação das Leis do Trabalho, art. 789-A",
          TEXTO_LIDO),
    Valor("Depósito recursal, recurso ordinário", "R$ 14.411,57",
          "Ato SEGJUD.GP nº. 381/2026", LEITURA_AUTOMATICA, date(2026, 8, 1)),
    Valor("Depósito recursal, recurso de revista, embargos e recurso em ação "
          "rescisória", "R$ 28.823,14", "Ato SEGJUD.GP nº. 381/2026",
          LEITURA_AUTOMATICA, date(2026, 8, 1)),
)

_TRT_ATOS = (
    Ato("Ato nº. 158/TST.GP/2026 (guia nova)", TEXTO_LIDO,
        "https://juslaboris.tst.jus.br/handle/20.500.12178/262506",
        date(2026, 4, 3), None),
    Ato("Ato SEGJUD.GP nº. 381/2026 (limites do depósito recursal)",
        LEITURA_AUTOMATICA,
        "https://juslaboris.tst.jus.br/handle/20.500.12178/267666",
        date(2026, 8, 1), None,
        "os limites mudam todo ano, em regra com vigência em 1º de agosto"),
    Ato("Consolidação das Leis do Trabalho, arts. 789, 789-A e 789-B",
        TEXTO_LIDO),
)

_registrar(Ficha(
    tribunal="TRT1",
    nome="Tribunal Regional do Trabalho da 1ª Região",
    prioridade=1,
    caminhos=(_TRT_CAMINHO,),
    atos=_TRT_ATOS + (
        Ato("Página de guias do tribunal", TEXTO_LIDO,
            "https://www.trt1.jus.br/depositos-judiciais/recursais-e-custas/emolumentos-gru"),
    ),
    valores=_TRT_VALORES + (
        Valor("Certidão", "R$ 5,53 por folha; Certidão Negativa de Débitos "
              "Trabalhistas isenta", "página do tribunal", TEXTO_LIDO),
        Valor("Diligência de oficial de justiça na execução", "R$ 11,06 urbana; "
              "R$ 22,13 rural", "página do tribunal", TEXTO_LIDO),
        Valor("Desarquivamento", "sem custas", "página do tribunal", TEXTO_LIDO),
    ),
    gratuidade=(
        _F("Depósito prévio da ação rescisória dispensado com prova de "
           "miserabilidade jurídica do autor.", TEXTO_LIDO),
    ),
))

_registrar(Ficha(
    tribunal="TRT",
    nome="Justiça do Trabalho (qualquer tribunal regional)",
    prioridade=2,
    caminhos=(_TRT_CAMINHO,),
    atos=_TRT_ATOS,
    valores=_TRT_VALORES,
    pendencias=("páginas próprias dos regionais 5ª, 7ª, 8ª, 10ª, 11ª, 13ª, 14ª e "
                "16ª a 24ª não pesquisadas",),
))

_STJ_ANTIGO_FIM = date(2026, 12, 31)
_STJ_NOVO = date(2027, 1, 1)

_registrar(Ficha(
    tribunal="STJ",
    nome="Superior Tribunal de Justiça",
    prioridade=1,
    caminhos=(
        Caminho(
            sistema="custas",
            emissor=_F("https://custas.web.stj.jus.br/gru/ (GRU Cobrança ou "
                       "PagTesouro, por PIX ou cartão)", LEITURA_AUTOMATICA),
            nasce_no_processo=_F("não; emitida fora do processo", LEITURA_AUTOMATICA),
            confirma_sozinho=_NAO_ENCONTRADO,
            juntar_comprovante=_F("sim: guia e comprovante no protocolo da "
                                  "originária, ou no tribunal de origem na "
                                  "interposição do recurso; agendamento bancário "
                                  "não serve; comprovante do PagTesouro dispensa "
                                  "a guia", LEITURA_AUTOMATICA),
            vencimento=_F("o vencimento da guia tem efeito só bancário; o "
                          "recolhimento segue o prazo legal (art. 9º, § 2º)",
                          LEITURA_AUTOMATICA),
        ),
    ),
    atos=(
        Ato("Resolução STJ/GP nº. 7/2025", LEITURA_AUTOMATICA,
            "https://www.stj.jus.br/sites/portalp/SiteAssets/documentos/noticias/Resolucao_STJ_GP_7%2031012025.pdf",
            date(2025, 2, 3), _STJ_ANTIGO_FIM),
        Ato("Instrução Normativa STJ/GP nº. 13/2026 (valores de 2026)",
            NAO_VERIFICADO,
            "https://www.stj.jus.br/sites/portalp/Paginas/Comunicacao/Noticias/2026/28012026-Tribunal-atualiza-tabela-de-custas-a-partir-de-2-de-fevereiro.aspx",
            date(2026, 2, 2), _STJ_ANTIGO_FIM),
        Ato("Resolução STJ/GP nº. 52/2026 (regulamenta a lei nº. 15.498/2026)",
            TEXTO_LIDO,
            "https://www.stj.jus.br/sites/portalp/Paginas/Comunicacao/Noticias/2026/25092026-STJ-estabelece-novos-criterios-para-cobranca-de-custas-judiciais.aspx",
            _STJ_NOVO, None,
            "lida a notícia oficial; o inteiro teor está atrás de verificação "
            "humana e não foi aberto"),
    ),
    valores=(
        Valor("Recurso especial", "R$ 270,12", "notícia do tribunal de 25/09/2026",
              NAO_VERIFICADO, date(2026, 2, 2), _STJ_ANTIGO_FIM),
        Valor("Recurso especial, recurso em mandado de segurança e recurso "
              "ordinário", "2% do valor atualizado da causa, piso R$ 1.325,45 e "
              "teto R$ 107.332,80", "notícia oficial de 25/09/2026", TEXTO_LIDO,
              _STJ_NOVO, None),
        Valor("Mandado de segurança originário", "2%, mais R$ 668,56 por "
              "impetrante excedente", "notícia oficial de 25/09/2026",
              TEXTO_LIDO, _STJ_NOVO, None),
        Valor("Ação rescisória e reclamação", "4%, com piso e teto",
              "notícia oficial de 25/09/2026", TEXTO_LIDO, _STJ_NOVO, None),
        Valor("Agravo em recurso especial, agravo interno, embargos de "
              "declaração", "sem custas", "central de ajuda do tribunal",
              NAO_VERIFICADO, None, _STJ_ANTIGO_FIM),
    ),
    gratuidade=(
        _F("Isentos de preparo (art. 6º da Resolução nº. 7/2025): habeas corpus, "
           "habeas data, processos criminais salvo ação penal privada, Ministério "
           "Público e entes públicos.", LEITURA_AUTOMATICA),
        _F("A partir de 2027, a gratuidade da ação principal se presume estendida "
           "às exceções de suspeição e impedimento e aos embargos de divergência.",
           TEXTO_LIDO),
    ),
    pendencias=("inteiro teor da Resolução nº. 52/2026 e tabela completa da "
                "Instrução Normativa nº. 13/2026",),
))

_registrar(Ficha(
    tribunal="STF",
    nome="Supremo Tribunal Federal",
    prioridade=1,
    caminhos=(
        Caminho(
            sistema="custas",
            emissor=_F("portal.stf.jus.br/recolhimentoDeCustas (GRU Cobrança ou "
                       "PagTesouro)", LEITURA_AUTOMATICA),
            nasce_no_processo=_F("não; emitida fora do processo", LEITURA_AUTOMATICA),
            confirma_sozinho=_NAO_ENCONTRADO,
            juntar_comprovante=_F("sim, 'juntando-se os comprovantes aos autos' "
                                  "(art. 4º da Resolução nº. 833/2024)",
                                  LEITURA_AUTOMATICA),
            vencimento=_F("30 dias da emissão; depois o boleto é cancelado",
                          LEITURA_AUTOMATICA),
        ),
    ),
    atos=(
        Ato("Resolução nº. 833/2024, com anexo alterado pela Resolução nº. 914",
            LEITURA_AUTOMATICA,
            "https://www.stf.jus.br/arquivo/cms/custaProcessual/anexo/Resolucao833A.pdf",
            observacao="a data da Resolução nº. 914 tem inconsistência no "
                       "próprio documento"),
    ),
    valores=(
        Valor("Recurso extraordinário e recurso em mandado de segurança",
              "R$ 1.325,45", "Resolução nº. 914", LEITURA_AUTOMATICA),
        Valor("Ação rescisória e ação civil originária", "R$ 2.665,69",
              "Resolução nº. 914", LEITURA_AUTOMATICA),
        Valor("Mandado de segurança", "R$ 1.325,45, mais R$ 668,56 por impetrante "
              "excedente", "Resolução nº. 914", LEITURA_AUTOMATICA),
        Valor("Reclamação e embargos de divergência", "R$ 668,56",
              "Resolução nº. 914", LEITURA_AUTOMATICA),
    ),
    gratuidade=(
        _F("Isentos: processos criminais salvo os privados, eleitorais, ações "
           "civis públicas e populares salvo má-fé, e beneficiários da "
           "gratuidade; gratuidade de outra instância se comprova com cópia da "
           "decisão.", LEITURA_AUTOMATICA),
    ),
    pendencias=("data da Resolução nº. 914",),
))


# ------------------------------------------------------------ prioridade 2
# Tudo [Nao verificado]: trechos de busca de paginas oficiais. Uma linha por
# tribunal: emissor, ato, endereco oficial e o cuidado que a pesquisa achou.

def _p2(tribunal, nome, emissor, ato, endereco, cuidado="", pendencia=""):
    _registrar(Ficha(
        tribunal=tribunal, nome=nome, prioridade=2,
        caminhos=(Caminho(
            sistema="(conforme o tribunal)",
            emissor=_F(emissor, NAO_VERIFICADO),
            nasce_no_processo=_NAO_ENCONTRADO,
            confirma_sozinho=_NAO_ENCONTRADO,
            juntar_comprovante=_NAO_ENCONTRADO,
            cuidados=(_F(cuidado, NAO_VERIFICADO),) if cuidado else (),
        ),),
        atos=(Ato(ato, NAO_VERIFICADO, endereco),),
        pendencias=(pendencia,) if pendencia else (),
    ))


_p2("TJAC", "Tribunal de Justiça do Acre",
    "dentro do eproc ('Gerar custas' ou 'Nova custa'); desde 01/07/2026, custas "
    "de processos do e-SAJ também no eproc, menu 'Custas SAJ'",
    "ato nº. 15/2025 (custas de 2026, pelo INPC)",
    "https://www.tjac.jus.br/servicos/tabela-de-custas/",
    "Comprovante só se junta nos processos do e-SAJ.")
_p2("TJAL", "Tribunal de Justiça de Alagoas",
    "guia do e-SAJ, ficha de compensação do fundo FUNJURIS; cálculo em "
    "https://www2.tjal.jus.br/ccpweb/",
    "lei estadual nº. 9.567/2025 (custas judiciais)",
    "https://funjuris.tjal.jus.br/?pag=tabelas",
    "Comprovante juntado antes da prática do ato; sem custas iniciais não há "
    "distribuição (art. 8º).",
    "texto no Diário Oficial, tabelas anexas e ato anual de 2026")
_p2("TJAP", "Tribunal de Justiça do Amapá",
    "Tucujuris; processo com número único usa sempre 'Custas Incidentais'",
    "lei estadual nº. 3.285/2025, questionada na Ação Direta de "
    "Inconstitucionalidade nº. 7961",
    "https://old.tjap.jus.br/portal/publicacoes/noticias/20-tjap/portal/publicacoes/custas-em-geral.html",
    "O endereço achado do emissor é de ambiente de teste e não deve ser usado.",
    "texto oficial da lei nº. 3.285/2025 e tabela")
_p2("TJAM", "Tribunal de Justiça do Amazonas",
    "Guias de Arrecadação Judicial (Projudi, só processos distribuídos) ou "
    "e-SAJ na capital", "lei estadual nº. 7.492/2025",
    "https://www.tjam.jus.br/index.php/custas-judiciais/201-sistemas/custas-judiciais/consulta-de-custas-judiciais/922-custas-e-indices-judiciais",
    "Custas complementares e parceladas só pelas contadorias.")
_p2("TJBA", "Tribunal de Justiça da Bahia",
    "Documento de Arrecadação Judicial e Extrajudicial (DAJE) eletrônico",
    "Decreto Judiciário nº. 1.075/2025 (tabela desde 01/01/2026)",
    "https://www.tjba.jus.br/tabeladecustas/tabela_custa.pdf",
    "DAJE 02 para custas processuais; DAJE 05 para porte e remessa.")
_p2("TJCE", "Tribunal de Justiça do Ceará",
    "Sistema de Gestão de Arrecadação, https://sga.tjce.jus.br/guias",
    "lei estadual nº. 16.132/2016, tabela de 2026",
    "https://www.tjce.jus.br/fermoju/custas-judiciais/",
    "A guia se desdobra em documentos do fundo do Judiciário, da Defensoria e "
    "do Ministério Público.")
_p2("TJDFT", "Tribunal de Justiça do Distrito Federal e dos Territórios",
    "PagCustas, interligado ao PagTesouro; a ação precisa estar distribuída",
    "Resolução nº. 4/2024 do Conselho da Magistratura, tabela de 2026",
    "https://www.tjdft.jus.br/servicos/custas-judiciais/saiba-sobre/tabelas-de-custas",
    "Custas pagas só servem no ano da geração (art. 194, § 5º, do Provimento "
    "Geral da Corregedoria); Agravo de Instrumento recolhido logo depois da "
    "distribuição, sob pena de dobro ou deserção.")
_p2("TJES", "Tribunal de Justiça do Espírito Santo",
    "cálculo eletrônico e emissão automática de guias da Corregedoria",
    "lei estadual nº. 12.695/2025; Atos da Corregedoria nº. 03/2026 e nº. 05/2026",
    "https://www.tjes.jus.br/corregedoria/tabela-de-custas/",
    "Os valores novos se aplicam desde 23/09/2026, segundo notícia do Supremo "
    "Tribunal Federal.")
_p2("TJGO", "Tribunal de Justiça de Goiás",
    "dentro do Projudi, ícone '$', 'Guia Inicial - 1º ou 2º Grau'",
    "Provimento nº. 137/2024 (Regimento de Custas)",
    "https://docs.tjgo.jus.br/institucional/departamentos/financeira/ProvimentoN137_2024_Regimento_Custas_Emolumentos.pdf",
    "Todo processo autuado tem de ter guia de custas iniciais vinculada "
    "(Resolução nº. 81/2017).")
_p2("TJMA", "Tribunal de Justiça do Maranhão",
    "guia do fundo FERJ, pelo 'Gerador de Custas'",
    "Resolução-GP nº. 144/2025 (tabelas desde 01/01/2026)",
    "https://www.tjma.jus.br/institucional/tj/ferj/titulo-ferj/149/408838")
_p2("TJMT", "Tribunal de Justiça de Mato Grosso",
    "https://arrecadacao.tjmt.jus.br/ e https://portalemissaodeguias.tjmt.jus.br",
    "Provimento da Corregedoria nº. 28/2026",
    "https://corregedoria-mc.tjmt.jus.br/corregedoria-arquivos-prod/cms/Provimento_n_28_2026_CGJ_33458b409d.pdf",
    "Pago no cartão, o PJe emite e junta sozinho a Certidão de Quitação.")
_p2("TJMS", "Tribunal de Justiça de Mato Grosso do Sul",
    "e-SAJ, área 'Recolhimento de Custas'",
    "lei estadual nº. 3.779/2009, valores em UFERMS",
    "https://esaj.tjms.jus.br/esaj/portal.do?servico=690100",
    pendencia="valor da UFERMS de 2026")
_p2("TJMG", "Tribunal de Justiça de Minas Gerais",
    "guia de custas no sítio do tribunal",
    "tabelas de 2026 da primeira e da segunda instância",
    "https://www.tjmg.jus.br/portal-tjmg/processos/custas-emolumentos/tabela-de-custas-2-instancia-2026.htm",
    "Agravo em recurso especial ou extraordinário sem custas.")
_p2("TJPA", "Tribunal de Justiça do Pará",
    "https://apps.tjpa.jus.br/custas/, só boleto bancário",
    "lei estadual nº. 8.328/2015, tabela de 2026",
    "https://www.tjpa.jus.br/PortalExterno/institucional/Tabela-de-Custas-Judiciais/370-Tabela-de-Custas-Judiciais.xhtml",
    "Em cobrança publicada no Diário, o prazo de quitação é de 15 dias e não se "
    "confunde com o vencimento do boleto.",
    "número da portaria de dezembro de 2025 em fonte oficial")
_p2("TJPB", "Tribunal de Justiça da Paraíba",
    "Custas Judiciais Online, https://app.tjpb.jus.br/custasonline/",
    "lei estadual nº. 5.672/1992, valores em UFR-PB mensal",
    "https://corregedoria.tjpb.jus.br/legislacao/codigo-de-normas-cgjpb-judicial",
    "Desde 01/10/2025 o código de barras só no Banco de Brasília; nos demais "
    "bancos, pelo PIX do boleto.", "valor da UFR-PB de 2026")
_p2("TJPR", "Tribunal de Justiça do Paraná",
    "sítio do tribunal, 'Serviços', 'Guias de Recolhimento', 'Custas Processuais'",
    "lei estadual nº. 22.956/2025 (desde 18/03/2026)",
    "https://www.tjpr.jus.br/custas-judiciais-e-taxa-judiciaria")
_p2("TJPE", "Tribunal de Justiça de Pernambuco",
    "SICAJUD, https://www.tjpe.jus.br/custasjudiciais (guia DARJ)",
    "Ato nº. 1.555/2025 (lei nº. 17.116/2020), valores de 2026",
    "https://portal.tjpe.jus.br/-/tjpe-atualiza-valores-de-custas-processuais-taxas-judici%C3%A1rias-e-emolumentos-cartor%C3%A1rios-para-2026",
    "O sistema vincula o número do processo à guia; custas finais só pela "
    "unidade ou contadoria.")
_p2("TJPI", "Tribunal de Justiça do Piauí",
    "Cobjud, https://www.tjpi.jus.br/cobjud/",
    "Provimento Conjunto nº. 168/2026",
    "https://corregedoria.tjpi.jus.br/portaltjpi/corregedoria/provimentos/",
    "Depois da distribuição, a guia fica vinculada ao processo (Resolução "
    "nº. 485/2025, art. 8º).")
_p2("TJRN", "Tribunal de Justiça do Rio Grande do Norte",
    "E-Guia; no PJe, opção depois do protocolo",
    "Portaria da Presidência nº. 1.984/2022",
    "https://atos.tjrn.jus.br/atos/detalhar/2722",
    "A página diz vigência desde 30/12/2022 e a portaria diz 09/01/2023.",
    "reajustes de 2024 a 2026, previstos no art. 87 da lei nº. 11.038/2021")
_p2("TJRS", "Tribunal de Justiça do Rio Grande do Sul",
    "no eproc, cálculo automático da taxa única; fora dele, 'Emissão de Guia de "
    "Pagamento de Despesas'",
    "lei estadual nº. 14.634/2014, valores em URC",
    "https://www.tjrs.jus.br/novo/processos-e-servicos/custas-e-despesas/custas-processuais/",
    pendencia="valor da URC de 2026 e regra atual de juntada no eproc")
_p2("TJRO", "Tribunal de Justiça de Rondônia", "não encontrado",
    "lei estadual nº. 3.896/2016, tabela de 2026",
    "https://atos.tjro.jus.br/detalhar/6234",
    "Distribuição em primeiro grau de 2%, com 1% adiado para até cinco dias "
    "depois da audiência de conciliação sem acordo.")
_p2("TJRR", "Tribunal de Justiça de Roraima",
    "Sistema de Geração de Guias do tribunal",
    "lei estadual nº. 1.900/2023",
    "https://www.tjrr.jus.br/guia-arrecadacao/pages/publico/tabela-custas?o=public")
_p2("TJSC", "Tribunal de Justiça de Santa Catarina",
    "eproc (custas iniciais geradas depois da distribuição)",
    "Resolução do Conselho da Magistratura nº. 3/2019; cartilha de 18/08/2026",
    "https://www.tjsc.jus.br/web/corregedoria-geral-da-justica/normas-e-orientacoes/regimento-de-custas")
_p2("TJSE", "Tribunal de Justiça de Sergipe",
    "portal do tribunal, 'Despesas Processuais'",
    "Resolução nº. 5/2026 (lei nº. 8.943/2021)",
    "https://www.tjse.jus.br/tjnet/publicacoes/visualizar_publicacao.wsp?tmp.idPublicacao=91652")
_p2("TJTO", "Tribunal de Justiça do Tocantins",
    "guia de arrecadação no sítio do tribunal (fundo FUNJURIS)",
    "lei estadual nº. 4.240/2023; valores de 2026 no Diário nº. 6024",
    "https://wwa.tjto.jus.br/diario/diariopublicado/5140.pdf",
    "Guia de depósito judicial gerada dentro dos autos, em 'Depósito Judicial'.")

for _n, _emissor, _ato, _end in (
    ("1", "sistema de cálculo de custas da 1ª Região e PagTesouro",
     "Portaria PRESI nº. 181/2026",
     "https://www.trf1.jus.br/sjdf/processual/calculos-custas-e-despesas-processuais"),
    ("3", "sistema de emissão de guia da 3ª Região, ou Tesouro Nacional",
     "Resolução PRES nº. 138/2017, alterada pela nº. 790/2025",
     "https://www.trf3.jus.br/carta-servicos/custas-judiciais"),
    ("4", "exclusivamente no eproc (Resolução nº. 98/2014)",
     "Portaria nº. 619/2012",
     "https://www.trf4.jus.br/trf4/upload/editor/2012/cle_619-2012Republicada.pdf"),
    ("5", "https://custas.trf5.jus.br/custasinternet/", "Ato nº. 642/2010",
     "https://custas.trf5.jus.br/custasinternet/"),
    ("6", "PagTesouro, com roteiros de cálculo do tribunal",
     "Portaria Presi nº. 32/2022, consolidada",
     "https://sjmg.trf6.jus.br/calculo-de-custas/custas-processuais/"),
):
    _p2(f"TRF{_n}", f"Justiça Federal da {_n}ª Região", _emissor, _ato, _end,
        "Até 31/12/2026 vale a lei nº. 9.289/1996; tabelas novas da lei "
        "nº. 15.498/2026 a partir de 01/01/2027.")


# ------------------------------------------------------------ consulta

APELIDOS = {
    "JFRJ": "TRF2", "JFES": "TRF2", "TJDF": "TJDFT", "TRF02": "TRF2",
}


def ficha_de(tribunal: str) -> Optional[Ficha]:
    chave = (tribunal or "").strip().upper().replace(" ", "")
    chave = APELIDOS.get(chave, chave)
    if chave in FICHAS:
        return FICHAS[chave]
    if chave.startswith("TRT") and chave[3:].isdigit():
        return FICHAS["TRT"]
    return None


def _vigente(inicio: Optional[date], fim: Optional[date], dia: date) -> str:
    if inicio and dia < inicio:
        return "futuro"
    if fim and dia > fim:
        return "vencido"
    return "vigente"


def _fato(f: Fato) -> dict:
    return {"texto": f.texto, "marca": f.marca}


def _sistema_bate(caminho: Caminho, sistema: str) -> bool:
    return not sistema or sistema.lower() in caminho.sistema.lower()


def consultar(tribunal: str, sistema: str = "", data: Optional[date] = None) -> dict:
    """A ficha do tribunal na data pedida. Nao calcula nada."""
    dia = data or date.today()
    ficha = ficha_de(tribunal)
    if ficha is None:
        return {
            "tribunal": tribunal, "achado": False,
            "aviso": ("A pesquisa de custas não tem ficha deste tribunal. Não "
                      "informe valor nem caminho de guia sem a página oficial."),
            "conhecidos": sorted(FICHAS),
        }
    caminhos = [c for c in ficha.caminhos if _sistema_bate(c, sistema)] or list(
        ficha.caminhos)
    avisos = [
        "Nada aqui é cálculo: o valor devido se calcula com a tabela vigente na "
        "mão (habilidade de cálculos jurídicos).",
        f"Pesquisa de {PESQUISA:%d/%m/%Y}, versão {VERSAO_DA_PESQUISA}. Antes de "
        "usar um valor, confira o ato no endereço oficial.",
    ]
    if sistema and not any(_sistema_bate(c, sistema) for c in ficha.caminhos):
        avisos.append(f"O sistema '{sistema}' não tem caminho próprio na "
                      "pesquisa; seguem os caminhos conhecidos.")

    valores, vencidos, futuros = [], [], []
    for v in ficha.valores:
        item = {"ato": v.ato, "valor": v.valor, "onde": v.onde, "marca": v.marca,
                "de": v.inicio.isoformat() if v.inicio else None,
                "ate": v.fim.isoformat() if v.fim else None}
        situacao = _vigente(v.inicio, v.fim, dia)
        {"vigente": valores, "vencido": vencidos, "futuro": futuros}[situacao].append(item)
    if vencidos:
        avisos.append(
            f"{len(vencidos)} valor(es) da pesquisa já perderam a vigência em "
            f"{dia:%d/%m/%Y} e foram retirados. Busque a tabela nova no endereço "
            "oficial; a pesquisa precisa de atualização.")
    if futuros:
        inicio = min(f["de"] for f in futuros)
        avisos.append(f"Há regime novo a partir de {date.fromisoformat(inicio):%d/%m/%Y}: "
                      "veja 'a_partir_de'.")
    if dia > PESQUISA and (dia - PESQUISA).days > 180:
        avisos.append("A pesquisa tem mais de seis meses: tabelas mudam todo ano.")

    atos = []
    for a in ficha.atos:
        atos.append({"nome": a.nome, "marca": a.marca, "endereco": a.endereco,
                     "situacao": _vigente(a.inicio, a.fim, dia),
                     "de": a.inicio.isoformat() if a.inicio else None,
                     "ate": a.fim.isoformat() if a.fim else None,
                     "observacao": a.observacao})

    if ficha.prioridade == 2:
        avisos.append("Ficha resumida: tudo veio de trechos de busca de páginas "
                      "oficiais [Não verificado].")

    return {
        "tribunal": ficha.tribunal, "nome": ficha.nome, "achado": True,
        "data_consultada": dia.isoformat(),
        "prioridade": ficha.prioridade,
        "caminhos": [{
            "sistema": c.sistema,
            "emissor": _fato(c.emissor),
            "guia_nasce_no_processo": _fato(c.nasce_no_processo),
            "sistema_confirma_o_pagamento": _fato(c.confirma_sozinho),
            "juntar_comprovante": _fato(c.juntar_comprovante),
            "vencimento": _fato(c.vencimento),
            "cuidados": [_fato(f) for f in c.cuidados],
        } for c in caminhos],
        "atos": atos,
        "valores_vigentes": valores,
        "a_partir_de": futuros,
        "gratuidade_e_isencoes": [_fato(f) for f in ficha.gratuidade],
        "pendencias_da_pesquisa": list(ficha.pendencias),
        "avisos": avisos,
    }


def custas_do_terminal(tribunal: str, sistema: str = "",
                       data: Optional[str] = None) -> int:
    dia = date.fromisoformat(data) if data else None
    r = consultar(tribunal, sistema, dia)
    print("=" * 72)
    print(f"CUSTAS E GUIAS: {r.get('nome', tribunal)}".center(72))
    print("=" * 72)
    print("Nenhum portal aberto, nenhuma guia gerada, nenhum cálculo feito.\n")
    if not r["achado"]:
        print("  " + r["aviso"])
        print("  Tribunais com ficha: " + ", ".join(r["conhecidos"]))
        return 1
    for c in r["caminhos"]:
        print(f"  {c['sistema'].upper()}")
        for rotulo, chave in (("Onde se emite", "emissor"),
                              ("Nasce no processo", "guia_nasce_no_processo"),
                              ("Sistema confirma", "sistema_confirma_o_pagamento"),
                              ("Juntar comprovante", "juntar_comprovante"),
                              ("Vencimento", "vencimento")):
            f = c[chave]
            print(f"    {rotulo}: {f['texto']} [{f['marca']}]")
        for f in c["cuidados"]:
            print(f"    Cuidado: {f['texto']} [{f['marca']}]")
        print()
    print("  ATOS")
    for a in r["atos"]:
        print(f"    [{a['situacao']}] {a['nome']} [{a['marca']}]")
        if a["endereco"]:
            print(f"      {a['endereco']}")
    if r["valores_vigentes"]:
        print(f"\n  VALORES DE TABELA EM {date.fromisoformat(r['data_consultada']):%d/%m/%Y}")
        for v in r["valores_vigentes"]:
            print(f"    {v['ato']}: {v['valor']} ({v['onde']}) [{v['marca']}]")
    if r["a_partir_de"]:
        print("\n  A PARTIR DE")
        for v in r["a_partir_de"]:
            print(f"    {v['de']}: {v['ato']}: {v['valor']} [{v['marca']}]")
    print()
    for a in r["avisos"]:
        print("  " + a)
    return 0

