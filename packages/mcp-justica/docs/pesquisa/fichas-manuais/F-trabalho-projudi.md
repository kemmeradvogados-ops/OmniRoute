# Grupo F: Justiça do Trabalho e Projudi

## Síntese do grupo

Segundo fator no Processo Judicial Eletrônico trabalhista: desde 22/4/2025 o login é só pela Plataforma Digital do Poder Judiciário (PDPJ-Br). O código de 6 dígitos, antes enviado por e-mail, passou em 03/11/2025 a vir de aplicativo autenticador (Google Authenticator, FreeOTP). Ele é configurado no primeiro login, lendo um QR code, e é pedido a cada acesso. Pelo gov.br, o código sai do próprio aplicativo gov.br. Nenhum manual trata da perda do aparelho nem de dispositivo confiável sob o aplicativo (só a fase do e-mail falava em "mesmo dispositivo e navegador"). Nenhum manual é do Tribunal Regional do Trabalho da 1ª Região: o tutorial 052 só adapta material dele.

No Projudi, a mesa separa "Aguardando Ciência" de "Aguardando Cumprimento". Isso permite listar sem abrir, mas no Paraná visualizar a citação ou intimação pendente abre o prazo, e a busca por número leva direto a essa tela. Para protocolo: "Concluir Movimento", com número de protocolo na tela. Botões irreversíveis: "Renunciar Prazo", "Solicitar Destaque" e substabelecimento "SEM RESERVA".

## Quadro do segundo fator na Justiça do Trabalho (049, 052, 053, 054)

- Como se configura: no primeiro login (certificado ou CPF e senha) após 03/11/2025, a tela da PDPJ mostra um QR code. O usuário lê o código com o botão "+" e a opção "Fazer a leitura de um QR code" do aplicativo e digita o código temporário de 6 dígitos (053 p. 5 a 7; 054). Nos acessos seguintes, depois da senha ou do PIN do certificado, o sistema sempre pede o código do aplicativo (053 p. 7; 054: repetir "apenas os passos 1 e 4").
- Antes de 03/11/2025 o código ia para o e-mail cadastrado no PJe. Na época, o 049 dizia que o código "não será solicitado a cada novo acesso" e que, "dentro do mesmo dispositivo e navegador, é esperado que não seja exigido repetidamente". O 052 (p. 2) diz que as três formas de acesso exigem segundo fator: e-mail para certificado e para CPF e senha, aplicativo gov.br para a conta Ouro.
- gov.br: exige conta nível Ouro e o aplicativo gov.br configurado. O código sai de "Gerar código de acesso" e vale por tempo limitado, com temporizador (053 p. 8 e 9). Nesse caminho a PDPJ não pede de novo o seu segundo fator (052 p. 4). O 052 marca esse caminho como "(temporariamente suspenso)" (p. 2 e 4).
- Perda do aparelho: nenhum dos documentos trata do assunto, nem de recadastrar a chave, códigos de recuperação ou desativação. Só indicam suporte por telefone (053 p. 10; 054).
- Dispositivo confiável: não consta para o aplicativo autenticador.
- [Inferência] O QR code é uma semente TOTP padrão, compatível com Google Authenticator e FreeOTP. O cofre da extensão poderia gerar o código se recebesse essa semente na configuração inicial. Como os manuais não dizem como refazer a configuração, perder a semente pode exigir atendimento humano.
- Instabilidade: as falhas do MFA em 3 e 4/11/2025 levaram à prorrogação dos prazos no TRT da 3ª Região (Portaria GP nº. 348/2025) (049).

---

### [048] Tutorial de acesso à plataforma emergencial de videoconferência (Cisco Webex), versão usuário externo
- TRT da 3ª Região (Minas Gerais). Plataforma Webex do CNJ, instituída pela Portaria CNJ nº. 61, de 31/03/2020. Versão do manual: não consta. 25 páginas.
- Público: advogados e partes, para audiências virtuais da época da pandemia.
- Fatos úteis:
  - O convite chega por e-mail, que o advogado deve informar à unidade "nos próprios autos do PJE", ou o link vem no próprio despacho (p. 4 a 6). Pode haver registro prévio pelo botão "REGISTRAR-ME AGORA" (p. 5).
  - Pelo navegador, só Chrome ou Firefox, opção "Entre do seu navegador" (p. 7). Também há aplicativo e celular (p. 10 a 22).
  - Pode ser preciso aguardar admissão na sala (p. 10, 15).
- Riscos para a extensão: nenhum. Não trata de sistema processual.

### [049] TRT da 3ª Região: página "Acesso ao Sistema PJe"
- Página da web. Data lida: aviso de prorrogação de prazos de novembro de 2025. Sem número de páginas.
- Público: usuários externos, inclusive advogados.
- Fatos úteis (página web):
  - A Portaria CNJ nº. 140/2024 tornou o MFA obrigatório. O acesso ao PJe passou a ser exclusivamente pelo login único (SSO) da PDPJ-Br.
  - Login com certificado digital (exige PJeOffice Pro instalado) ou com CPF ou CNPJ e senha, as mesmas credenciais do PJe. Neste último caso, com código enviado ao e-mail cadastrado no PJe.
  - Segundo o texto, o código seria pedido uma vez e não seria exigido de novo "dentro do mesmo dispositivo e navegador".
  - As falhas do MFA levaram à prorrogação dos prazos vencidos em 3 e 4/11/2025 para 5/11/2025 (Portaria GP nº. 348/2025).
  - Depois do login, "todas as funcionalidades do PJe permanecem as mesmas".
- Índice: links para PJe 1º e 2º grau, consulta de autenticidade, consulta pública unificada, FAQ, manuais, "Indisponibilidade do Sistema", Certidão Eletrônica de Ações Trabalhistas (CEAT), Certidão Negativa de Débitos Trabalhistas (CNDT), "Guias de Pagamento", Plantão Judiciário.
- PDFs relevantes:
  - https://portal.trt3.jus.br/internet/conheca-o-trt/comunicacao/noticias-institucionais/downloads/portaria-gp-n-348-2025.pdf
  - https://portal.trt3.jus.br/internet/servicos/calculos-judiciais/downloads/2016/manual-de-calculo-2016-1.pdf
  - https://portal.trt3.jus.br/internet/conheca-o-trt/comunicacao/noticias-institucionais/downloads/cartilha-forum-digital-23072025.pdf
- Riscos para a extensão: [Inferência] uma instabilidade do MFA pode gerar falhas de login. Elas não devem ser repetidas às cegas, porque a credencial é uma só.

### [050] Avisos do PJe de 2º grau, TRT da 3ª Região
- Folheto de avisos. Cita o Manual do Advogado versão 1.4.8.2.4. Data: não consta (antigo). 4 páginas.
- Público: em grande parte servidores. Alguns avisos interessam a advogados.
- Fatos úteis:
  - Advogados da reclamada podem se habilitar no processo "a QUALQUER TEMPO". Os da parte autora, só no ato da distribuição (p. 2).
  - A emissão da Certidão de Distribuição de Ações Trabalhistas (CDAT) foi retirada do PJe da 3ª Região (p. 3).
  - Procurador de município é cadastrado como "ADVOGADO" em "+ Procurador/Terceiro Vinculado" (p. 4).
  - Expedientes com "Tipo do Prazo" "sem prazo" têm o prazo encerrado automaticamente pelo sistema em cinco dias (p. 4).
  - O texto registrado no campo "VOTOS" fica visível às partes depois da assinatura do acórdão (p. 2).
- Riscos para a extensão: [Inferência] um expediente "sem prazo" também se encerra sozinho. O painel deve mostrá-lo como prazo real.

### [051] TRT da 18ª Região (Goiás): página "Tutoriais e Recursos Disponíveis"
- Página da web atualizada em 22/06/2026, conforme o próprio texto.
- Público: advogados e cidadãos.
- Fatos úteis (página web):
  - Juntada no PJe Mídias: login no PJe com certificado digital via PDPJ. Caminho: "Meu Painel", depois "Acervo Geral", depois "Peticionar" (ícone de lápis à direita da coluna "Data de autuação").
  - É preciso elaborar a petição e clicar em "Salvar". Só então aparece a aba "Anexos", que aceita PDF ou MP3/MP4 (200Mb). Escolhe-se o "Tipo de documento", depois "Salvar" e "Assinar documentos e juntar ao processo".
  - Conferência: cadeado fechado indica juntada correta. Cadeado aberto indica erro e exige nova assinatura.
  - O PJe Mídias exige cadastro no Escritório Digital do CNJ.
  - Lista os manuais do CSJT: Manual do Advogado, Manual do Push, Nova Sessão de Julgamento.
- PDFs relevantes:
  - https://www.trt18.jus.br/portal/arquivos/2012/11/TABELA_CUSTAS_E_EMOLUMENTOS_INTERNET.pdf
  - https://www.trt18.jus.br/portal/arquivos/2012/09/advocacia-voluntaria-informacoes.pdf
- Riscos para a extensão: "Assinar documentos e juntar ao processo" protocola. A extensão deve conferir o cadeado depois.

### [052] Orientações sobre a mudança no login e no software de assinatura do PJe
- Tribunal: não consta no título. Diz ser adaptado de material dos TRTs da 15ª, 1ª e 7ª Regiões, com suporte do TRT da 12ª Região. Data: não consta. Menciona o marco de 22/4/2025. 5 páginas.
- Público: usuários externos.
- Fatos úteis:
  - Desde 22/4/2025 há só a opção "Entrar com PDPJ" (p. 1 e 2).
  - Três formas de login: certificado digital (exige PJeOffice PRO), conta Ouro do gov.br "(temporariamente suspenso)" e CPF e senha cadastrados no PJe. Todas exigem segundo fator: e-mail nas formas 1 e 3, aplicativo gov.br na forma 2 (p. 2).
  - Pelo gov.br, a PDPJ não pede de novo o segundo fator (p. 4).
  - A senha é a definida no próprio PJe, "e não a senha do usuário do Corporativo do CNJ" (p. 4).
  - Sem PJeOffice PRO a assinatura de documentos não funciona. O Shodô será descontinuado (p. 5).
- Riscos para a extensão: [Inferência] o texto descreve a fase do código por e-mail, superada em 03/11/2025 (ver 053 e 054).

### [053] Manual de configuração de MFA via aparelho celular para acesso ao PJe
- TRT da 12ª Região, identificado na p. 4. SETIC, outubro de 2025. 10 páginas.
- Público: usuários externos (desde 03/11/2025) e internos (desde 18/5/2026).
- Fatos úteis:
  - O aplicativo autenticador substitui o código por e-mail. Exemplos: Google Authenticator e FreeOTP (p. 2, 4). Base: Portaria CNJ nº. 140/2024 (p. 4).
  - No primeiro login com certificado ou CPF e senha, aparece um QR code. No aplicativo: botão "+" e "Fazer a leitura de um QR code". Depois, informar o código de 6 dígitos (p. 5 a 7).
  - Nos acessos seguintes, depois da senha ou do PIN, o sistema "solicitará um código de 6 dígitos" (p. 7).
  - gov.br: conta Ouro e aplicativo. Opção "Entrar com gov.br" em "Outras opções de acesso". O código sai de "Gerar código de acesso" e expira com um temporizador, e não se deve digitar código "já defasado" (p. 8 e 9).
  - Suporte: só telefone (p. 10).
- Riscos para a extensão:
  - [Inferência] Um código vencido conta como tentativa falha. É preciso gerar o código perto do envio.
  - Sem procedimento para perda do aparelho.

### [054] TRT da 12ª Região: notícia "Confira o que mudou na autenticação em dois fatores para acesso ao PJe"
- Página da web de 28/10/2025, atualizada em 04/11/2025.
- Público: usuários externos.
- Fatos úteis (página web):
  - Desde 3/11 o código não vai mais por e-mail e vem de aplicativo autenticador, "podendo ser, inclusive, o GOV.BR". Motivo: códigos iam para e-mails antigos esquecidos.
  - Fluxo com certificado ou com usuário e senha: autenticar, ler o QR Code no primeiro acesso e informar os 6 dígitos. Nos acessos seguintes, só os passos 1 e 4 (login e código).
  - gov.br: escolher "Entrar com GOV.BR", com conta Ouro, e informar o código do aplicativo.
  - Suporte: (48) 3216.4099, das 12h às 18h.
- Riscos para a extensão: nada sobre perda do aparelho nem sobre dispositivo confiável.

### [091] Manual do Advogado e Defensor Público para uso do PROJUDI (Vara de Execuções Penais do Rio de Janeiro)
- TJRJ, Projudi da Vara de Execuções Penais. Elaborado pela PUC-Rio e marcado "RESTRITO" (p. 1). Versão e data: não constam. 14 páginas.
- Público: advogados e defensores.
- Fatos úteis:
  - Login: "Inserir login e senha e clicar em 'Entrar'". Não menciona certificado nem segundo fator (p. 2).
  - A "Mesa" lista intimações e citações classificadas como "Aguardando Ciência" ou "Aguardando Cumprimento". Mostra também processos, audiências e "Últimas Movimentações" (p. 2).
  - Para cumprir uma intimação, clica-se em "Ver". A tela de dados da intimação oferece "Cumprir Prazo", "Renunciar Prazo", "Imprimir" e "Voltar" (p. 2 e 3).
  - O manual não diz se "Ver" dá ciência. [Inferência] No Projudi do Paraná (123, p. 4) visualizar a pendente abre o prazo. Trate "Ver" como ato de ciência.
  - Aba "Processos": ativos, suspensos e arquivados. É possível peticionar em vários processos de uma vez com o botão "Peticionar" (p. 3 e 4).
  - Petição: "Tipo de Movimento" e "Adicionar" (p. 5). Três formas: "Digitar texto" ("Digitar Texto", "Continuar", "Alterar", "Assinar"), "Selecionar e assinar" ("Adicionar...", "Assinar") e "Enviar assinado" ("Choose Files", "Enviar Assinado") (p. 6 a 11). Depois, "Confirmar Inclusão" (p. 12) e "Concluir Movimento" (p. 13).
  - Ao final aparece uma mensagem de sucesso (p. 14). Não fala em recibo.
  - Não traz limites de arquivo.
- Riscos para a extensão:
  - "Ver" (possível ciência).
  - "Renunciar Prazo" (irreversível).
  - "Concluir Movimento" (protocola).
  - A petição em lote atinge vários processos de uma vez.

### [123] Projudi, perfil do Representante Legal (Paraná)
- TJPR. Versão e data: não constam. 23 páginas.
- Público: representante de pessoa jurídica, não advogado. Útil pela lógica de ciência.
- Fatos úteis:
  - Login com senha ou certificado (p. 3).
  - A "Mesa" tem as abas "Citações", "Intimações", "Audiências" e "Sessões de Julgamento", com as colunas "Aguardando Ciência" e "Aguardando Cumprimento" (p. 3 a 5).
  - É possível habilitar ou substabelecer advogado sem abrir os autos nem a citação: "NÃO É OBRIGADO A INICIAR O PRAZO" (p. 4).
  - Os autos só ficam visíveis depois que o prazo é aberto. O prazo abre ao visualizar a citação pendente, numa tela de confirmação (p. 4, figura 6).
  - A busca por número redireciona para a tela da citação ou intimação pendente, se houver (p. 10 e 11).
  - Leitura automática depois de 10 dias corridos, quando o prazo começa (p. 21).
  - Cumprimento: "Concluir Movimento". O editor ou PDF exige certificado (p. 23).
  - Substabelecimento "COM RESERVA" ou "SEM RESERVA". O segundo dá baixa no advogado de origem (p. 18). O status fica "Aguardando Confirmação" até salvar (p. 20 e 21).
  - "Meus Dados" permite alterar a senha (p. 11).
- Riscos para a extensão:
  - A confirmação de leitura (figura 6).
  - "Busca por Número do Processo" com pendência aberta.
  - "Substabelecer" "SEM RESERVA".
  - "Remover".

### [124] Manual aos advogados: Sessões virtuais Projudi (Paraná)
- TJPR. Data: não consta. Cita a Emenda Regimental nº. 37/2025, em vigor desde 1/8/2025. 27 páginas.
- Público: advogados.
- Fatos úteis:
  - Menu "Sessões 2º Grau" > "Sessões Virtuais" > "Destaque para Sessão Presencial", com o link "Solicitar Destaque" e uma confirmação. O processo sai "imediatamente" da pauta virtual. Prazo: até 48 horas antes da sessão (p. 3, 7 e 8).
  - "Juntada de Arquivo de Sustentação Oral" > "Juntar Arquivo de Áudio/Vídeo": dois arquivos obrigatórios (a mídia e o termo de responsabilidade), até 48 horas antes. Gera protocolo (p. 10 a 14).
  - Esclarecimento de fato: petição comum, tipo "Matéria de Fato" (p. 14).
  - Sessão presencial: "Cadastro Interesse" e "Cadastro Sustentação Oral", com botão "Cadastrar". Prazos: até o início da sessão, ou até 24 horas antes se for por videoconferência (p. 15 a 22).
  - Só se aceita um cadastro de sustentação por parte (p. 23).
  - "Indicar Outro Advogado Sustentação Oral", "Cancelar outro advogado Sustentação Oral" e "Cancelar Sustentação Oral" (p. 24 e 25).
- Riscos para a extensão: "Solicitar Destaque" (retira o processo da pauta) e os cancelamentos.

### [125] Projudi: Manual do Gerente de Procuradoria (Paraná)
- TJPR. Data: não consta. 16 páginas.
- Público: procuradorias.
- Fatos úteis:
  - Menu "Cadastrar" > "Procurador", "Novo", "Salvar", aba "Habilitações" (p. 1 a 5).
  - "Substabelecimento de Procurador": "Substabelecer Selecionado (s)" ou "Substabelecer Todos", com ou sem reserva, e "Concluir" (p. 9 a 14).
  - Termo de adesão: a senha é "de uso pessoal, intransferível e confidencial" (p. 16).
- Riscos para a extensão: "Substabelecer Todos".

### [126] Manual Fórum de Conciliação Virtual (Projudi, Paraná)
- TJPR. Data: não consta. 10 páginas.
- Público: advogados.
- Fatos úteis:
  - A "Mesa do Advogado" mostra a contagem de fóruns abertos. A lista tem data de início, previsão de encerramento, status e número de mensagens. O botão é "Acessar" (p. 3 e 4).
  - No primeiro acesso de cada processo é preciso aceitar os termos de uso (p. 4).
  - "Nova Mensagem": "Salvar e Publicar" ou "Salvar" (rascunho). Não é possível publicar enquanto houver rascunho. Os PDFs anexados não vão aos autos (p. 7).
  - "Visualizar Proposta": aceitar ou recusar. Com o aceite de todos, o fórum se encerra e o status passa a "Aguardando Assinatura do Conciliador" (p. 8 a 10).
- Riscos para a extensão: o aceite dos termos, "Salvar e Publicar" e aceitar a proposta, que encerra o fórum.

### [127] Manual Projudi: Perfil Promotor, Juizados Especiais (Paraná)
- TJPR. Data: não consta. 30 páginas.
- Público: Ministério Público, não advogado.
- Fatos úteis:
  - A área do promotor separa "Aguardando Parecer" e "Aguardando Ciência" (p. 3).
  - O botão "NAVEGAR" mostra os autos completos (p. 5).
  - Assinatura com certificado A1 (p. 18).
  - "A senha do certificado não é passível de inicialização" (p. 29).
- Riscos para a extensão: nenhum específico para advogado.

### [129] Manual do Projudi: Manifestação em Processo (Roraima, com telas do Paraná)
- Projudi. Data: não consta (antigo). 10 páginas.
- Público: advogados.
- Fatos úteis:
  - Login com usuário e senha (p. 1).
  - "Buscas" > "Busca Processual Simples", sem digitar pontos (p. 3 e 4). Depois, "Peticionar" (p. 5) e "Adicionar" (p. 6).
  - Opções de juntada: "Digitar texto", "Selecionar arquivo e assinar" (recomendada, com PDF) e "Enviar arquivo assinado". Se o tipo não se encaixa, usar "outros" (p. 7).
  - Assinador em applet Java, com id.p12 ou cartão (p. 8 e 9).
  - "Concluir" gera número de protocolo e a movimentação "Petição Enviada". A tela pode ser impressa (p. 9 e 10).
- Riscos para a extensão: "Concluir" protocola.

### [130] Manual do Projudi: Cadastro de Nova Ação (Roraima, com telas do Paraná)
- Projudi. Data: não consta (antigo). 30 páginas.
- Público: advogados.
- Fatos úteis:
  - "Ações 1º Grau" > "Cadastrar Nova Ação", em 7 passos: informações iniciais (dependência, comarca, vara), classe e assunto, partes (lupa, "criar novo", "salvar"), advogados, valor da causa, juntada e características especiais (p. 3 a 29).
  - Ao salvar, o sistema gera o número dos autos, aponta prevenções e marca data e hora da audiência (p. 29).
- Riscos para a extensão: o último "salvar" distribui a ação.

### [138] TJGO: FAQ sobre serviços judiciários (Projudi/PJD)
- TJGO, Ouvidoria. Data: não consta. Cita fatos de 2025. 26 páginas.
- Público: geral, com itens para advogados.
- Fatos úteis:
  - Para ver arquivados, é preciso remover o filtro "status do processo" (p. 4).
  - O DJEN é o meio oficial desde 16/05/2025 e suas publicações têm "valor legal de intimação" (p. 6 e 7). Também é consultado pelo Comunica PJe, sem login (p. 6).
  - Pessoa jurídica: cadastro no Domicílio Judicial Eletrônico (p. 13).
  - Guias pelo ícone "$" do Projudi: "Guia Inicial - 1º ou 2º Grau", "Guia Recurso Inominado", "guia de certidão". Primeiro "Prévia", depois a emissão (p. 12, 19 e 20). A compensação leva de 15 minutos a 72 horas (p. 14 e 15).
  - Certidão de interrupção: https://projudi.tjgo.jus.br/RelatorioInterrupcoes, publicada no dia seguinte (p. 17).
  - Cadastro de advogado: "Cadastro com Certificado Digital", com token A3 (p. 23).
  - Recesso de 20/12 a 6/1, com prazos suspensos (p. 25).
- Riscos para a extensão: emitir guia final (gera cobrança).
