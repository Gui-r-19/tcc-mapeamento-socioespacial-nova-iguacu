# Requisitos extraídos da monografia e rastreabilidade

Fonte primária: `TCC - Guilherme Lima.pdf`, 105 páginas, SHA-256
`ec11e087f4af59307fcbeefbb92d5f37887815e73f18311d9d2b91606618a65c`.
Conferência realizada em 01/12/2026. A paginação impressa coincide com a posição
das páginas no PDF nos trechos examinados. Os Quadros 1 e 2, páginas 58 a 62,
foram extraídos como texto e também renderizados e inspecionados visualmente.
As descrições abaixo reproduzem os requisitos dessa versão, sem substituí-los
pelas decisões históricas dos registros de desenvolvimento.

Este documento registra a origem dos requisitos, os pontos de implementação e
os testes que os exercitam. O resultado consolidado das novas execuções e o
parecer de publicação devem ser consultados em `../RELATORIO_AUDITORIA_TCC.md`.
A presença de um teste ou trecho de código nesta matriz não representa, por si
só, aprovação de sua execução.

## Requisitos funcionais: transcrição do Quadro 1

| ID | Nome | Página | Descrição na monografia |
|---|---|---:|---|
| RF01 | Acesso público | 58 | O sistema deve permitir o acesso à interface de visualização dos indicadores sociais sem necessidade de autenticação. |
| RF02 | Seleção de indicadores | 59 | O sistema deve disponibilizar um menu de seleção com os oito indicadores sociais, organizados nas dimensões de saúde, educação, saneamento básico e renda. |
| RF03 | Visualização cartográfica | 59 | O sistema deve apresentar um mapa interativo dos bairros de Nova Iguaçu, utilizando cores para representar os valores do indicador selecionado, acompanhadas de legenda. |
| RF04 | Consulta de informações por bairro | 59 | O sistema deve permitir a seleção de um bairro no mapa ou sua localização por meio de busca textual, apresentando os oito indicadores sociais em um painel de informações organizado por dimensão. |
| RF05 | Ranking dos bairros | 59 | O sistema deve apresentar os bairros ordenados conforme o indicador selecionado, utilizando um gráfico de barras horizontais com visualização resumida e uma lista completa com paginação. |
| RF06 | Navegação entre modos de consulta | 59 | O sistema deve disponibilizar os modos Explorar, Comparar bairros e Ranking, permitindo a navegação entre eles e o compartilhamento das informações de seleção necessárias às consultas. |
| RF07 | Comparação entre bairros | 59 | O sistema deve permitir a seleção de dois bairros e apresentar seus indicadores sociais de forma comparativa, possibilitando a visualização das diferenças entre os valores correspondentes às dimensões de saúde, educação, saneamento básico e renda. |
| RF08 | Identificação dos indicadores | 59 | O sistema deve apresentar a identificação do indicador selecionado, sua unidade de medida, o ano de referência e a indicação de que os valores são sintéticos. |
| RF09 | Autenticação administrativa | 60 | O sistema deve disponibilizar autenticação para permitir o acesso exclusivo do administrador às funcionalidades de gerenciamento dos dados. |
| RF10 | Importação de arquivos CSV | 60 | O sistema deve permitir ao administrador enviar arquivos CSV contendo os indicadores sociais associados aos códigos territoriais dos bairros. |
| RF11 | Validação da estrutura dos arquivos | 60 | O sistema deve verificar a presença das dez colunas obrigatórias, a ausência de colunas adicionais e a conformidade do arquivo com o formato CSV definido. |
| RF12 | Validação dos registros territoriais | 60 | O sistema deve verificar a correspondência entre os códigos informados e os bairros cadastrados, impedindo códigos desconhecidos, registros duplicados, bairros ausentes e divergências no ano de referência. |
| RF13 | Validação dos valores dos indicadores | 60 | O sistema deve verificar o preenchimento, os tipos de dados e os limites permitidos para os indicadores, rejeitando valores incompatíveis com as regras estabelecidas. |
| RF14 | Tratamento de arquivos inválidos | 60 | O sistema deve rejeitar integralmente arquivos que apresentem inconsistências, informar os erros identificados e preservar os dados anteriormente armazenados. |
| RF15 | Confirmação da importação | 60 | O sistema deve apresentar um resumo dos registros de arquivos válidos e solicitar a confirmação do administrador antes de efetivar a importação. |
| RF16 | Atualização da base de indicadores | 61 | O sistema deve substituir integralmente a base ativa de indicadores após a confirmação da importação, preservando a base anterior caso ocorra alguma falha na operação. |

## Requisitos não funcionais: transcrição do Quadro 2

| ID | Nome | Página | Descrição na monografia |
|---|---|---:|---|
| RNF01 | Responsividade | 61 | A interface deve adaptar-se a diferentes tamanhos de tela, preservando as funcionalidades principais em computadores e dispositivos móveis. |
| RNF02 | Usabilidade | 61-62 | A interface deve apresentar navegação intuitiva, controles identificáveis, informações legíveis e legendas compreensíveis para facilitar a consulta dos indicadores. |
| RNF03 | Consistência territorial | 62 | A associação entre os indicadores sociais e as geometrias dos bairros deve utilizar identificadores territoriais padronizados, evitando correspondências ambíguas. |
| RNF04 | Segurança de acesso | 62 | As funcionalidades administrativas devem exigir autenticação, utilizar armazenamento seguro de senhas e impedir operações de gerenciamento por usuários não autenticados. |
| RNF05 | Integridade dos dados | 62 | A atualização dos indicadores deve ocorrer de forma transacional, impedindo alterações parciais na base de dados em caso de falha. |
| RNF06 | Desempenho | 62 | A aplicação deve permitir o carregamento e a consulta do conjunto completo de bairros cadastrados, sem bloqueios ou falhas de funcionamento durante as interações previstas. |
| RNF07 | Manutenibilidade | 62 | O código deve apresentar organização modular, responsabilidades identificáveis e estrutura que facilite sua compreensão, revisão, correção e manutenção. |
| RNF08 | Padronização dos dados | 62 | A aplicação deve utilizar formatos padronizados e documentados para entrada e representação das informações, incluindo CSV para os indicadores e GeoJSON para as geometrias. |
| RNF09 | Identificação da natureza dos dados | 62 | A interface deve informar de maneira explícita que os indicadores sociais apresentados são sintéticos, evitando sua interpretação como dados estatísticos oficiais. |

## Pontos de implementação e verificações correspondentes

Os testes Python são identificados por módulo e método; os cenários de navegador
são implementados em `tests/verificar_dashboard.cjs`. Os resultados desta auditoria
precisam corresponder às execuções novas, não às capturas históricas em `docs/`.

| ID | Arquivos e funções responsáveis | Evidência de implementação | Testes e critérios de aceite |
|---|---|---|---|
| RF01 | `app.py:criar_app/inicio/bairros/dados/indicadores`; `templates/index.html` | Rotas públicas GET independentes do blueprint administrativo | `test_app.TestAPI.test_rotas_publicas_e_aviso_de_dados_sinteticos_preservados`; `test_admin.TestAdministracao.test_rotas_publicas_mapa_filtros_comparacao_ranking_preservados`; abrir interface sem sessão no navegador |
| RF02 | `importador.py:INDICADORES`; `app.py:indicadores`; `dashboard.js:preencherFiltros/sincronizarFiltro/alterarIndicador` | Oito metadados em quatro dimensões; seleção da dimensão oferece seus dois indicadores | API com oito metadados; navegador percorre os oito campos e confere cores/valores conforme API |
| RF03 | `dashboard.js:iniciarMapa/criarEscala/corValor/renderLegenda/aplicarEstilos`; GeoJSON | Camadas Leaflet por código e cinco intervalos iguais; caso homogêneo recebe faixa única | Navegador: 67 feições, escala e cores para oito indicadores, legenda, enquadramento, zoom, recentralização, geometria multipartes e valores homogêneos |
| RF04 | `dashboard.js:pesquisarBairros/normalizarNome/localizarBairro/selecionar/renderDetalhes`; `templates/index.html` | Busca por trecho sem acento/caixa; painel de oito indicadores em quatro grupos | Navegador: busca completa/parcial/sem acentos, sugestões, teclado/toque, clique no polígono, correspondência código/painel/API, bairro sem registros |
| RF05 | `dashboard.js:linhasOrdenadas/linhasRanking/renderRanking/criarGrafico/renderListaRanking` | Seis barras e lista de 12 por página; ordenação crescente/decrescente; empates | Navegador: seis barras, ordenações, posições empatadas, busca, seis páginas totalizando 67 bairros sem omissões/duplicações, seleção integrada ao mapa |
| RF06 | `dashboard.js:estado/abrirModo/alterarIndicador/selecionar/redimensionarMapa`; `templates/index.html` | Três painéis/abas compartilham indicador e seleção; mapa preserva vista ao reaparecer | Navegador: alternar modos, estado e filtros preservados, teclado nas abas, mapa redimensionado, ausência de novas consultas/recriações desnecessárias |
| RF07 | `dashboard.js:preencherBairros/escolherComparacao/sincronizarComparacao/renderComparacao/formatarDiferenca` | Dois códigos distintos; oito linhas, diferenças A menos B por unidade | Navegador: escolher bairros, impedir mesmo código, trocar lados e conferir oito diferenças, ano, p.p./unidades/reais e valores ausentes |
| RF08 | `importador.py:INDICADORES`; `app.py:dados`; `dashboard.js:atualizarVisualizacao/renderLegenda/renderDetalhes`; `templates/index.html` | Metadados, ano da base e avisos sintéticos na interface | `test_app.TestAPI.test_api_apos_importacao_retorna_bairros_ano_e_indicadores`; navegador confere rótulo/unidade/ano em todos os modos |
| RF09 | `administracao.py:proteger_administracao/login/_autenticado/logout`; `configuracao_admin.py`; `comandos.py:configurar_admin_comando` | Conta única, hash Werkzeug, sessão autenticada, bloqueio das operações administrativas | `test_admin`: login correto/incorreto, usuário incorreto, campos vazios, rotas protegidas, logout, expiração e troca do hash; `test_configuracao_admin`; formulários reais em navegador |
| RF10 | `administracao.py:validar`; `templates/admin.html`; `importador.py:preparar_importacao` | Multipart CSV com limite de 2 MiB e armazenamento privado temporário | `test_admin`: upload válido, ausente/vazio/extensão incorreta, 413, arquivo fora de static; navegador envia CSV válido pelo formulário |
| RF11 | `importador.py:COLUNAS_CSV/validar_csv` | Cabeçalho exato, UTF-8/BOM, vírgula, leitura estrita por csv e Pandas | `test_importador`: colunas ausentes/extras/repetidas, delimitador, UTF-8 inválido/BOM, campos extras/faltantes, aspas, arquivo vazio/caractere nulo |
| RF12 | `importador.py:validar_bairros/validar_anos/preparar_importacao`; `database.py:codigos_cadastrados/substituir_indicadores` | Conjuntos de códigos conhecidos/recebidos, ausência/duplicação e ano único; reconferência sob bloqueio de escrita | `test_importador`: desconhecido/duplicado/ausente/ano misto/quatro dígitos/códigos com zero; `test_admin.test_confirmacao_revalida_cadastro_territorial_atual`; `test_gerador.test_cobre_todos_os_codigos_do_geojson_no_contrato` |
| RF13 | `importador.py:validar_csv/validar_valores`; `database.py:ESQUEMA` | Obrigatoriedade, percentual 0 a 100, contagens inteiras não negativas até int64, renda não negativa/finita | `test_importador`: todos os percentuais, negativos, vazios, fracionários, não finitos, overflow e limites válidos; `test_integracao_importacao.test_renda_acima_de_int64_e_armazenada_como_real_finito` |
| RF14 | `administracao.py:validar/confirmar`; `importador.py:preparar_importacao/importar_csv`; `templates/admin.html` | Erros compreensíveis antes da escrita; rejeição integral e resposta 422 | `test_integracao_importacao.test_csvs_rejeitados_nao_iniciam_substituicao`; `test_admin.test_csv_invalido_exibe_erros_sem_criar_previa`; navegador CSV inválido sem alteração na base |
| RF15 | `administracao.py:_painel/validar/confirmar/cancelar`; `previas.py:ArmazenamentoPrevias`; `templates/admin.html` | Resumo com nome, registros, ano, indicadores e validade; confirmar/cancelar separados | `test_admin`: prévia sem escrita, cancelamento, confirmar sem prévia, bytes aprovados, aba antiga, expiração/adulteração/sessão; navegador prévia, cancelamento e confirmação |
| RF16 | `database.py:conectar/substituir_indicadores`; `importador.py:importar_csv`; `administracao.py:confirmar` | BEGIN IMMEDIATE, DELETE/INSERT na mesma transação e rollback em erro | `test_database`: substituição, falha após primeiro INSERT, constraint, base incompleta/duplicada/vazia, chaves estrangeiras; `test_admin`: confirmação atualiza API e falha faz rollback; `test_previas`: consumo concorrente |
| RNF01 | `static/css/style.css`; `dashboard.js:configurarToque/redimensionarMapa`; três templates | Media queries, controles de toque, reorganização dos painéis e tabelas | Navegador em 360/390/430/768/1024/1366/1920 px, fluxos públicos; administração em celular e desktop, sem overflow. Emulação não equivale a aparelho físico |
| RNF02 | `templates/*.html`; `dashboard.js:pesquisarBairros/moverSugestao/abrirModo/renderLegenda`; CSS | Labels, foco visível, tablist, busca combobox, mensagens de estado, controles nomeados e alternativa textual ao canvas | Navegador e inspeção visual de legibilidade/controles/legendas; teclado. Facilidade intuitiva com usuários externos e leitores de tela exige avaliação própria e permanece fora da comprovação técnica |
| RNF03 | `database.py:ESQUEMA/inicializar`; `importador.py:validar_bairros`; `dashboard.js:iniciar/selecionar`; GeoJSON/CSV | codigo_bairro como chave comum; chave estrangeira; junção por código e não por nome | Testes de gerador/API/validador e inspeção de 67 códigos únicos coincidentes; navegador valores do painel/API. Não constitui validação independente dos limites oficiais |
| RNF04 | `administracao.py`; `configuracao_admin.py`; `previas.py` | Hash seguro, sessões, CSRF, cookies HttpOnly/SameSite/Secure em HTTPS, prévias assinadas e privadas | `test_admin` e `test_configuracao_admin`: acesso negado, hashes inválidos, CSRF, sessão expirada/revogada, cookie, cache, caminhos privados e adulteração |
| RNF05 | `database.py:conectar/substituir_indicadores`; `administracao.py:confirmar/cancelar` | Transação indivisível, chaves estrangeiras e nenhuma gravação na prévia/cancelamento | `test_database`, `test_integracao_importacao`, testes administrativos de rollback/cancelamento; comparar todos os registros anteriores após erro provocado |
| RNF06 | `app.py:bairros/dados/indicadores`; `dashboard.js:iniciar/abrirModo/atualizarVisualizacao` | Dados carregados conjuntamente e reutilizados; paginação evita lista extensa simultânea | Navegador deve carregar todos os 67 bairros e completar interações sem bloqueio/erro inesperado. Requisito não fixa limite de milissegundos, carga concorrente ou disponibilidade institucional |
| RNF07 | `app.py`, `administracao.py`, `database.py`, `importador.py`, `previas.py`, `configuracao_admin.py`, `comandos.py`, `templates/`, `static/`, `tests/` | Responsabilidades identificáveis em módulos; constantes de contrato; funções de persistência/validação separadas | Revisão estática dos módulos, documentação da arquitetura e execução da suíte para confirmar importação/integração. Não há métrica quantitativa de manutenibilidade na monografia |
| RNF08 | `importador.py:COLUNAS_CSV/INDICADORES/validar_csv`; `dados/modelo_indicadores.csv`; GeoJSON; `README.md` | Contrato tabular explícito e geometria FeatureCollection Polygon/MultiPolygon | Validador, gerador e API, comparação de campos/códigos e documentação de UTF-8/vírgula/ponto/unidades; consistência do modelo CSV com contrato |
| RNF09 | `templates/index.html/admin.html`; `app.py:dados`; `dashboard.js:renderDetalhes/renderComparacao/renderRanking` | Avisos visíveis de dados sintéticos/sem validade estatística e sem avaliação de melhor/pior bairro | `test_app.test_rotas_publicas_e_aviso_de_dados_sinteticos_preservados`, API sinteticos=true, inspeção do aviso em todos os modos e capturas em desktop/celular |

## Correspondência com metodologia e desenvolvimento

Na inspeção independente dos arquivos de dados em 01/12/2026, a leitura com
`json` e `csv.DictReader` confirmou 67 feições GeoJSON, 67 códigos únicos,
65 geometrias Polygon e duas MultiPolygon. O CSV demonstrativo possui 67
registros, dez colunas, 67 códigos únicos coincidentes com o GeoJSON e apenas o
ano 2026. O SHA-256 do GeoJSON é
`4bf4d5461cbfda5082973ed19aea13f4eb56b533cfbf760e4eee793b6004d758`.
Essa verificação de formato e chaves foi executada nesta auditoria; não é
reaproveitamento de um resultado histórico nem validação oficial dos limites.

- Páginas 40-46 e 52: indicadores sintéticos exclusivamente demonstrativos;
  dez colunas CSV; um registro por código e um único ano; um conjunto ativo;
  nenhuma inferência sobre desigualdades reais. A implementação mantém essa
  delimitação. Não há obrigação de histórico, séries temporais ou diagnóstico.
- Páginas 44, 47, 52, 85 e 101: malha derivada do IBGE, provisória e sem validação
  administrativa independente. As 69 feições citadas no levantamento original
  correspondem a 67 códigos; o arquivo usado pela aplicação consolida 67
  feições/códigos e admite MultiPolygon. Consistência da chave não comprova
  exatidão territorial, sobretudo nos casos de Miguel Couto e Juscelino citados
  na monografia. Os registros históricos também mencionam Grama e Geneciano.
- Página 50: a monografia delimita expressamente uma aplicação responsiva,
  sem exigir instalação ou funcionamento offline. A pendência antiga sobre PWA
  em `docs/controle_mestre_atualizado.md` não pertence ao escopo do PDF atual.
- Páginas 47, 59 e 90-91: gráfico resumido de seis bairros e lista completa com
  até doze registros por página. A proposta antiga de um gráfico com todos os
  bairros e rolagem vertical foi substituída no texto acadêmico atual.
- Páginas 47-48, 85 e 89: ausência de dado deve ser explícita, com cor distinta,
  traço ou mensagem apropriada; não pode virar zero. O frontend usa
  `Number.isFinite`, formatação com traço e mensagens para bairros/base vazios.
- Páginas 88-91: comparação entre bairros distintos, oito indicadores, diferença
  A menos B em p.p./unidades/reais, inversão dos lados, ranking crescente ou
  decrescente e empates com ordem alfabética. As funções correspondentes estão
  identificadas acima e precisam ser exercitadas no navegador.
- Páginas 93-96: envio, validação, prévia, confirmação/cancelamento e atualização
  transacional. Após importar, a consulta pública precisa ser recarregada.
- Páginas 51, 97, 99 e 102: as verificações descritas no manuscrito são práticas,
  sem estudo com usuários externos e sem certificação formal de qualidade,
  desempenho ou segurança institucional. A auditoria de 01/12/2026 adiciona
  evidências técnicas; não altera retroativamente os métodos descritos no PDF.

## Pendência editorial da monografia

A página 79 afirma disponibilização em repositório público e termina o parágrafo
com "O código-fonte pode ser acessado em:", mas não apresenta endereço. A página
foi renderizada e inspecionada; não contém hiperlink. Após uma publicação
efetivamente aprovada e verificada, o autor deve inserir o endereço confirmado
na versão acadêmica de origem e regenerar o PDF. Se a publicação ficar impedida,
a afirmação precisa ser revista para refletir essa situação. O PDF não foi
modificado nesta auditoria.

Essa lacuna editorial não foi convertida em um requisito funcional adicional.
Também não autoriza publicar antes de satisfeitos os critérios técnicos da
tarefa. O parecer final e eventuais impedimentos estão no relatório principal.
