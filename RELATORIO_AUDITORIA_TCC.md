# Relatório de auditoria final do TCC

**Data:** 1 de dezembro de 2026 (America/Sao_Paulo).

**Autor do TCC:** Guilherme Ribeiro Almeida Lima.

**Instituição:** UFRRJ, Bacharelado em Sistemas de Informação.
**Projeto:** Sistema de Mapeamento Socioespacial para Análise de Desigualdades
Sociais em Nova Iguaçu - RJ.

## 1. Resumo executivo

**Parecer técnico: APROVADO PARA PUBLICAÇÃO DO CÓDIGO NO GITHUB**, no escopo de
protótipo acadêmico local definido pela monografia. Todos os 16 requisitos
funcionais foram exercitados com resultado aprovado. Oito requisitos não
funcionais foram aprovados nos critérios observáveis; RNF02 é PARCIAL quanto à
avaliação subjetiva de navegação intuitiva com usuários externos, estudo que a
própria monografia informa não ter realizado. Essa limitação não impede a
publicação do protótipo documentado, mas impede alegar validação de usabilidade
com seu público ou certificação de acessibilidade.

A aprovação resulta de revisão do código e da monografia, **109 testes Python
aprovados**, navegação real em Chrome nas sete larguras públicas e nas duas
administrativas, operações reais em SQLite temporário, teste de inicialização
sem banco prévio e consultas atuais de vulnerabilidades de dependências. Não
foram identificadas vulnerabilidades críticas ou altas conhecidas nos vetores
examinados. Permanecem limitações médias de sessão/login para eventual
hospedagem externa, registradas na seção 7. A publicação de fontes não equivale
à disponibilização de um servidor de produção.

Os indicadores são inteiramente sintéticos. A malha derivada do IBGE não recebeu
validação oficial independente dos limites. Nenhum resultado desta auditoria
autoriza inferências sobre desigualdades reais ou decisões de política pública.

### Materiais localizados e versão examinada

- Aplicação completa na raiz, com módulos Python, três templates, CSS/JS,
  GeoJSON, CSVs, configuração declarada e testes.
- Entrega anterior: `entrega/Sistema-de-Mapeamento-Socioespacial.zip`, 27
  arquivos. A comparação inicial confirmou igualdade dos 19 arquivos textuais
  de código/documentação/dados presentes tanto no ZIP quanto na raiz. O ZIP
  anterior omitia testes e continha banco demonstrativo; foi preservado como
  artefato anterior, sem usá-lo como referência de completude.
- Monografia: `TCC - Guilherme Lima.pdf`, 105 páginas, SHA-256
  `ec11e087f4af59307fcbeefbb92d5f37887815e73f18311d9d2b91606618a65c`.
  Requisitos nos Quadros 1 e 2, pp. 58-62; metodologia/desenvolvimento e
  limitações foram confrontados com o software. As páginas dos requisitos
  foram extraídas, renderizadas e inspecionadas visualmente.
- Documentação anterior em `docs/` foi examinada como histórico. Os resultados
  abaixo provêm das execuções desta auditoria, sem reaproveitar aprovações
  antigas. O repositório local começou sem commits ou remoto.

## 2. Matriz de rastreabilidade

APROVADO significa evidência executada no escopo descrito. PARCIAL identifica
uma dimensão não comprovada; REPROVADO e NÃO VERIFICADO não são convertidos em
aprovação por existência de código. A transcrição literal, os números de página
e a comparação detalhada estão em
[matriz da monografia](docs/matriz_requisitos_monografia.md). As funções do
frontend estão em `static/js/dashboard.js`.

| ID | Descrição | Arquivos/funções | Evidência de implementação | Teste realizado | Resultado | Observações/correções |
|---|---|---|---|---|---|---|
| RF01 | O sistema deve permitir o acesso à interface de visualização dos indicadores sociais sem necessidade de autenticação. | `app.py:criar_app/inicio/bairros/dados/indicadores`; `templates/index.html` | Rotas públicas GET independentes do blueprint administrativo | `test_app.TestAPI.test_rotas_publicas_e_aviso_de_dados_sinteticos_preservados`; `test_admin.TestAdministracao.test_rotas_publicas_mapa_filtros_comparacao_ranking_preservados`; abrir interface sem sessão no navegador | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF02 | O sistema deve disponibilizar um menu de seleção com os oito indicadores sociais, organizados nas dimensões de saúde, educação, saneamento básico e renda. | `importador.py:INDICADORES`; `app.py:indicadores`; `dashboard.js:preencherFiltros/sincronizarFiltro/alterarIndicador` | Oito metadados em quatro dimensões; seleção da dimensão oferece seus dois indicadores | API com oito metadados; navegador percorre os oito campos e confere cores/valores conforme API | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF03 | O sistema deve apresentar um mapa interativo dos bairros de Nova Iguaçu, utilizando cores para representar os valores do indicador selecionado, acompanhadas de legenda. | `dashboard.js:iniciarMapa/criarEscala/corValor/renderLegenda/aplicarEstilos`; GeoJSON | Camadas Leaflet por código e cinco intervalos iguais; caso homogêneo recebe faixa única | Navegador: 67 feições, escala e cores para oito indicadores, legenda, enquadramento, zoom, recentralização, geometria multipartes e valores homogêneos | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF04 | O sistema deve permitir a seleção de um bairro no mapa ou sua localização por meio de busca textual, apresentando os oito indicadores sociais em um painel de informações organizado por dimensão. | `dashboard.js:pesquisarBairros/normalizarNome/localizarBairro/selecionar/renderDetalhes`; `templates/index.html` | Busca por trecho sem acento/caixa; painel de oito indicadores em quatro grupos | Navegador: busca completa/parcial/sem acentos, sugestões, teclado/toque, clique no polígono, correspondência código/painel/API, bairro sem registros | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF05 | O sistema deve apresentar os bairros ordenados conforme o indicador selecionado, utilizando um gráfico de barras horizontais com visualização resumida e uma lista completa com paginação. | `dashboard.js:linhasOrdenadas/linhasRanking/renderRanking/criarGrafico/renderListaRanking` | Seis barras e lista de 12 por página; ordenação crescente/decrescente; empates | Navegador: seis barras, ordenações, posições empatadas, busca, seis páginas totalizando 67 bairros sem omissões/duplicações, seleção integrada ao mapa | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF06 | O sistema deve disponibilizar os modos Explorar, Comparar bairros e Ranking, permitindo a navegação entre eles e o compartilhamento das informações de seleção necessárias às consultas. | `dashboard.js:estado/abrirModo/alterarIndicador/selecionar/redimensionarMapa`; `templates/index.html` | Três painéis/abas compartilham indicador e seleção; mapa preserva vista ao reaparecer | Navegador: alternar modos, estado e filtros preservados, teclado nas abas, mapa redimensionado, ausência de novas consultas/recriações desnecessárias | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF07 | O sistema deve permitir a seleção de dois bairros e apresentar seus indicadores sociais de forma comparativa, possibilitando a visualização das diferenças entre os valores correspondentes às dimensões de saúde, educação, saneamento básico e renda. | `dashboard.js:preencherBairros/escolherComparacao/sincronizarComparacao/renderComparacao/formatarDiferenca` | Dois códigos distintos; oito linhas, diferenças A menos B por unidade | Navegador: escolher bairros, impedir mesmo código, trocar lados e conferir oito diferenças, ano, p.p./unidades/reais e valores ausentes | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF08 | O sistema deve apresentar a identificação do indicador selecionado, sua unidade de medida, o ano de referência e a indicação de que os valores são sintéticos. | `importador.py:INDICADORES`; `app.py:dados`; `dashboard.js:atualizarVisualizacao/renderLegenda/renderDetalhes`; `templates/index.html` | Metadados, ano da base e avisos sintéticos na interface | `test_app.TestAPI.test_api_apos_importacao_retorna_bairros_ano_e_indicadores`; navegador confere rótulo/unidade/ano em todos os modos | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF09 | O sistema deve disponibilizar autenticação para permitir o acesso exclusivo do administrador às funcionalidades de gerenciamento dos dados. | `administracao.py:proteger_administracao/login/_autenticado/logout`; `configuracao_admin.py`; `comandos.py:configurar_admin_comando` | Conta única, hash Werkzeug, sessão autenticada, bloqueio das operações administrativas | `test_admin`: login correto/incorreto, usuário incorreto, campos vazios, rotas protegidas, logout, expiração e troca do hash; `test_configuracao_admin`; formulários reais em navegador | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF10 | O sistema deve permitir ao administrador enviar arquivos CSV contendo os indicadores sociais associados aos códigos territoriais dos bairros. | `administracao.py:validar`; `templates/admin.html`; `importador.py:preparar_importacao` | Multipart CSV com limite de 2 MiB e armazenamento privado temporário | `test_admin`: upload válido, ausente/vazio/extensão incorreta, 413, arquivo fora de static; navegador envia CSV válido pelo formulário | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF11 | O sistema deve verificar a presença das dez colunas obrigatórias, a ausência de colunas adicionais e a conformidade do arquivo com o formato CSV definido. | `importador.py:COLUNAS_CSV/validar_csv` | Cabeçalho exato, UTF-8/BOM, vírgula, leitura estrita por csv e Pandas | `test_importador`: colunas ausentes/extras/repetidas, delimitador, UTF-8 inválido/BOM, campos extras/faltantes, aspas, arquivo vazio/caractere nulo | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF12 | O sistema deve verificar a correspondência entre os códigos informados e os bairros cadastrados, impedindo códigos desconhecidos, registros duplicados, bairros ausentes e divergências no ano de referência. | `importador.py:validar_bairros/validar_anos/preparar_importacao`; `database.py:codigos_cadastrados/substituir_indicadores` | Conjuntos de códigos conhecidos/recebidos, ausência/duplicação e ano único; reconferência sob bloqueio de escrita | `test_importador`: desconhecido/duplicado/ausente/ano misto/quatro dígitos/códigos com zero; `test_admin.test_confirmacao_revalida_cadastro_territorial_atual`; `test_gerador.test_cobre_todos_os_codigos_do_geojson_no_contrato` | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF13 | O sistema deve verificar o preenchimento, os tipos de dados e os limites permitidos para os indicadores, rejeitando valores incompatíveis com as regras estabelecidas. | `importador.py:validar_csv/validar_valores`; `database.py:ESQUEMA` | Obrigatoriedade, percentual 0 a 100, contagens inteiras não negativas até int64, renda não negativa/finita | `test_importador`: todos os percentuais, negativos, vazios, fracionários, não finitos, overflow e limites válidos; `test_integracao_importacao.test_renda_acima_de_int64_e_armazenada_como_real_finito` | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF14 | O sistema deve rejeitar integralmente arquivos que apresentem inconsistências, informar os erros identificados e preservar os dados anteriormente armazenados. | `administracao.py:validar/confirmar`; `importador.py:preparar_importacao/importar_csv`; `templates/admin.html` | Erros compreensíveis antes da escrita; rejeição integral e resposta 422 | `test_integracao_importacao.test_csvs_rejeitados_nao_iniciam_substituicao`; `test_admin.test_csv_invalido_exibe_erros_sem_criar_previa`; navegador CSV inválido sem alteração na base | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF15 | O sistema deve apresentar um resumo dos registros de arquivos válidos e solicitar a confirmação do administrador antes de efetivar a importação. | `administracao.py:_painel/validar/confirmar/cancelar`; `previas.py:ArmazenamentoPrevias`; `templates/admin.html` | Resumo com nome, registros, ano, indicadores e validade; confirmar/cancelar separados | `test_admin`: prévia sem escrita, cancelamento, confirmar sem prévia, bytes aprovados, aba antiga, expiração/adulteração/sessão; navegador prévia, cancelamento e confirmação | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RF16 | O sistema deve substituir integralmente a base ativa de indicadores após a confirmação da importação, preservando a base anterior caso ocorra alguma falha na operação. | `database.py:conectar/substituir_indicadores`; `importador.py:importar_csv`; `administracao.py:confirmar` | BEGIN IMMEDIATE, DELETE/INSERT na mesma transação e rollback em erro | `test_database`: substituição, falha após primeiro INSERT, constraint, base incompleta/duplicada/vazia, chaves estrangeiras; `test_admin`: confirmação atualiza API e falha faz rollback; `test_previas`: consumo concorrente | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RNF01 | A interface deve adaptar-se a diferentes tamanhos de tela, preservando as funcionalidades principais em computadores e dispositivos móveis. | `static/css/style.css`; `dashboard.js:configurarToque/redimensionarMapa`; três templates | Media queries, controles de toque, reorganização dos painéis e tabelas | Navegador em 360/390/430/768/1024/1366/1920 px, fluxos públicos; administração em celular e desktop, sem overflow. Emulação não equivale a aparelho físico | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RNF02 | A interface deve apresentar navegação intuitiva, controles identificáveis, informações legíveis e legendas compreensíveis para facilitar a consulta dos indicadores. | `templates/*.html`; `dashboard.js:pesquisarBairros/moverSugestao/abrirModo/renderLegenda`; CSS | Labels, foco visível, tablist, busca combobox, mensagens de estado, controles nomeados e alternativa textual ao canvas | Navegador e inspeção visual de legibilidade/controles/legendas; teclado. Facilidade intuitiva com usuários externos e leitores de tela exige avaliação própria e permanece fora da comprovação técnica | PARCIAL | Critérios técnicos aprovados; intuitividade com usuários externos NÃO VERIFICADA. |
| RNF03 | A associação entre os indicadores sociais e as geometrias dos bairros deve utilizar identificadores territoriais padronizados, evitando correspondências ambíguas. | `database.py:ESQUEMA/inicializar`; `importador.py:validar_bairros`; `dashboard.js:iniciar/selecionar`; GeoJSON/CSV | codigo_bairro como chave comum; chave estrangeira; junção por código e não por nome | Testes de gerador/API/validador e inspeção de 67 códigos únicos coincidentes; navegador valores do painel/API. Não constitui validação independente dos limites oficiais | APROVADO | 67 códigos coincidentes; sem validação oficial de limites. |
| RNF04 | As funcionalidades administrativas devem exigir autenticação, utilizar armazenamento seguro de senhas e impedir operações de gerenciamento por usuários não autenticados. | `administracao.py`; `configuracao_admin.py`; `previas.py` | Hash seguro, sessões, CSRF, cookies HttpOnly/SameSite/Secure em HTTPS, prévias assinadas e privadas | `test_admin` e `test_configuracao_admin`: acesso negado, hashes inválidos, CSRF, sessão expirada/revogada, cookie, cache, caminhos privados e adulteração | APROVADO | Acesso/CSRF/hash aprovados; limitações médias de logout/login na seção 7. |
| RNF05 | A atualização dos indicadores deve ocorrer de forma transacional, impedindo alterações parciais na base de dados em caso de falha. | `database.py:conectar/substituir_indicadores`; `administracao.py:confirmar/cancelar` | Transação indivisível, chaves estrangeiras e nenhuma gravação na prévia/cancelamento | `test_database`, `test_integracao_importacao`, testes administrativos de rollback/cancelamento; comparar todos os registros anteriores após erro provocado | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RNF06 | A aplicação deve permitir o carregamento e a consulta do conjunto completo de bairros cadastrados, sem bloqueios ou falhas de funcionamento durante as interações previstas. | `app.py:bairros/dados/indicadores`; `dashboard.js:iniciar/abrirModo/atualizarVisualizacao` | Dados carregados conjuntamente e reutilizados; paginação evita lista extensa simultânea | Navegador deve carregar todos os 67 bairros e completar interações sem bloqueio/erro inesperado. Requisito não fixa limite de milissegundos, carga concorrente ou disponibilidade institucional | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RNF07 | O código deve apresentar organização modular, responsabilidades identificáveis e estrutura que facilite sua compreensão, revisão, correção e manutenção. | `app.py`, `administracao.py`, `database.py`, `importador.py`, `previas.py`, `configuracao_admin.py`, `comandos.py`, `templates/`, `static/`, `tests/` | Responsabilidades identificáveis em módulos; constantes de contrato; funções de persistência/validação separadas | Revisão estática dos módulos, documentação da arquitetura e execução da suíte para confirmar importação/integração. Não há métrica quantitativa de manutenibilidade na monografia | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RNF08 | A aplicação deve utilizar formatos padronizados e documentados para entrada e representação das informações, incluindo CSV para os indicadores e GeoJSON para as geometrias. | `importador.py:COLUNAS_CSV/INDICADORES/validar_csv`; `dados/modelo_indicadores.csv`; GeoJSON; `README.md` | Contrato tabular explícito e geometria FeatureCollection Polygon/MultiPolygon | Validador, gerador e API, comparação de campos/códigos e documentação de UTF-8/vírgula/ponto/unidades; consistência do modelo CSV com contrato | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |
| RNF09 | A interface deve informar de maneira explícita que os indicadores sociais apresentados são sintéticos, evitando sua interpretação como dados estatísticos oficiais. | `templates/index.html/admin.html`; `app.py:dados`; `dashboard.js:renderDetalhes/renderComparacao/renderRanking` | Avisos visíveis de dados sintéticos/sem validade estatística e sem avaliação de melhor/pior bairro | `test_app.test_rotas_publicas_e_aviso_de_dados_sinteticos_preservados`, API sinteticos=true, inspeção do aviso em todos os modos e capturas em desktop/celular | APROVADO | Execução atual aprovada; limites das seções 6-7 aplicáveis. |

## 3. Funcionalidades efetivamente implementadas

A consulta pública funciona sem login, carrega 67 bairros por código territorial
e oferece oito indicadores em saúde, educação, saneamento e renda. Foram
verificados filtros, mapa temático, legenda/unidade/ano, busca com e sem acentos,
seleção por polígono, painel com oito valores, comparação entre bairros
distintos, diferenças por unidade, inversão dos lados, seis barras de resumo e
lista completa em páginas de 12. A navegação preserva seleção/filtros. Empates,
valores homogêneos, base vazia e um bairro sem registro foram exercitados;
ausência não é transformada em zero.

A administração utiliza conta única, hash Werkzeug, cookie assinado, CSRF e
rotas protegidas. Uploads válidos geram prévia privada com assinatura, vínculo à
sessão e validade. O CSV exige dez colunas, todos os 67 códigos exatamente uma
vez, ano único e valores dentro do contrato. Arquivos inconsistentes são
rejeitados integralmente com mensagens de erro. Validação e cancelamento
preservam a base; confirmação revalida os mesmos bytes e substitui os registros
em uma transação. Falha provocada após inserção parcial faz rollback completo.

## 4. Achados, correções e arquivos alterados

| Criticidade | Achado | Tratamento e arquivos |
|---|---|---|
| Média na reprodução da entrega | README dizia que o banco acompanhava a entrega, embora bancos locais devam ficar fora do GitHub | `README.md`: instalação inclui importação confirmada do CSV, criação do administrador e explicação da base inicialmente vazia |
| Média no ambiente de instalação | pip 26.0.1 criado pelo venv apresentava quatro IDs distintos de advisories (oito entradas com duplicatas) | Atualizado apenas o pip do ambiente isolado para 26.3; README manda atualizar pip antes da instalação; nova varredura com zero achados |
| Baixa | Exclusões cobriam somente `.venv/` e não os demais ambientes e auxiliares sqlite3 | `.gitignore`: adicionados `.venv-*/`, `venv/` e `*.sqlite3-*` |
| Baixa | Aviso público omitia Juscelino, citado nas limitações da monografia | `templates/index.html` e README: Juscelino acrescentado, preservando as ressalvas sobre Miguel Couto, Grama e Geneciano |
| Baixa, reprodutibilidade | Dependências transitivas não eram fixadas para repetir o ambiente avaliado | `requirements-verificado.txt`: 12 versões instaladas e testadas; `requirements.txt` original preservado |
| Lacuna de evidência | Sem regressões específicas de SQL/HTML no código CSV, nome HTML do upload e assinatura adulterada do cookie | `tests/test_admin.py`: três regressões significativas, todas aprovadas |
| Lacuna de evidência | Faltava harness reproduzível do fluxo administrativo real no navegador e caso público parcialmente ausente | Novo `tests/verificar_administracao.cjs`; `tests/verificar_dashboard.cjs` ampliado; repetida a regressão após a alteração do aviso |
| Documentação | Ausência de matriz final e consolidação das evidências atuais | Este relatório, `docs/matriz_requisitos_monografia.md`, `docs/auditoria_backend_atual.md`, `docs/auditoria_interface_atual.md` e `docs/evidencias_auditoria_atual/` |

Não foi necessário alterar regras de negócio, módulos Python de produção,
significado dos indicadores, CSVs ou geometrias. A revisão de SQL/XSS,
autenticação, upload e transação está detalhada na
[auditoria do backend](docs/auditoria_backend_atual.md).

## 5. Testes executados e resultados

Ambiente novo `.venv-auditoria`, Python 3.14.4/Windows, instalado a partir de
`requirements.txt`. Flask 3.1.3, Werkzeug 3.1.9, Pandas 2.3.3 e NumPy 2.3.4.
Node e Chrome real 158.0.8127.37, headless, zoom 100%, escala 1.

| Verificação | Comando ou método utilizado | Resultado atual |
|---|---|---|
| Instalação isolada | `py -m venv .venv-auditoria`; `python -m pip install -r requirements.txt`; atualização posterior do pip | Instalação e imports de Flask/Pandas/NumPy aprovados |
| Compatibilidade declarada | `.venv-auditoria/Scripts/python.exe -m pip check` | Nenhuma dependência incompatível |
| Suíte inicial | `.venv/Scripts/python.exe -m unittest discover -s tests -v` | 106 testes aprovados, 21,319 s |
| Regressões adicionais | Três novos casos de `tests/test_admin.py` no ambiente isolado | 3 aprovados |
| Suíte final completa | Descoberta `unittest discover -s tests -v`, salva por `TextTestRunner(verbosity=2)` em UTF-8 | **109 aprovados, 0 falhas, 0 erros, 0 ignorados; 18,784 s** (19,366 s com descoberta) |
| Interface/administração | `$env:AUDIT_PYTHON = Join-Path $PWD '.venv-auditoria/Scripts/python.exe'`; `node tests/verificar_administracao.cjs --publico` | Dois ciclos completos; ciclo final com saída 0 após as mudanças |
| Consulta pública | Harness invoca `node tests/verificar_dashboard.cjs <servidor-local-isolado>` | 360/390/430/768/1024/1366/1920 px: três modos, 67 bairros, oito indicadores e seis páginas aprovados |
| Administração real | Oito fluxos por formulários em 360 e 1366 px | 16 execuções de fluxo aprovadas; login, erro CSV, prévia, cancelamento, confirmação e logout |
| Erros e ausências no navegador | Interceptação CDP das respostas, base vazia, 66/67 registros, API 503, bloqueio Leaflet/Chart.js | Mensagens/alternativas adequadas; zero exceções JS inesperadas e um console.error deliberado |
| Instalação sem banco prévio | Cópia limpa sem `instance/`, CLI runner Flask: validar/importar/configurar, depois recriar app | Inicial: 67 bairros/0 indicadores; final: 67 indicadores/2026 e configuração administrativa funcional |
| Integridade territorial | Leitura nova com `json`/`csv`, conjuntos de códigos e contagens | 67 feições/códigos; 65 Polygon e 2 MultiPolygon; CSV 67 linhas/dez colunas/ano 2026; códigos coincidentes |
| Dependências Python | `uv tool run --from pip-audit pip-audit --path .venv-auditoria/Lib/site-packages --format json --output .../pip-audit.json` | Depois da atualização do pip: 13 pacotes examinados, zero vulnerabilidades conhecidas |
| Dependências JavaScript | API OSV `/v1/query`: npm leaflet 1.9.4 e chart.js 4.4.7 | Zero advisories retornados nas duas consultas |
| Cookies após logout | Dois clientes Flask, um com cópia anterior do cookie | Logout normal bloqueia navegador; cópia anterior ainda válida: limitação registrada, não ocultada |

As 16 execuções de fluxo administrativo e os cenários públicos não são contados
como testes Python adicionais. Os cenários inválidos incluem colunas
ausentes/extras/duplicadas, UTF-8 inválido, códigos repetidos/desconhecidos ou
ausentes, ano misto, negativos, percentuais fora dos limites, contagens
fracionárias/overflow, valores não finitos, acesso sem autorização, CSRF,
adulteração/expiração/concorrência de prévia e erro de gravação SQLite.

A tentativa inicial de automatizar `configurar-admin` por stdin de subprocesso
no Windows excedeu o prazo, pois a entrada de senha oculta exige o terminal;
também exigiu explicitar UTF-8 no harness. O fluxo foi então verificado com o
CLI runner oficial do Flask/Click na cópia limpa. Não foi tratado como defeito
de autenticação nem como comprovação de digitação manual em terminal físico.
As duas primeiras tentativas de pip-audit combinaram opções incompatíveis e
foram rejeitadas pelo próprio comando; o comando com `--path` acima foi o
efetivamente executado para os resultados registrados.

Evidências atuais: [unittest](docs/evidencias_auditoria_atual/backend/unittest.json),
[log](docs/evidencias_auditoria_atual/backend/unittest.txt),
[administração](docs/evidencias_auditoria_atual/administracao.json),
[consulta pública](docs/evidencias_auditoria_atual/publico/resultados.json),
[instalação limpa](docs/evidencias_auditoria_atual/instalacao_limpa.json) e
[dependências](docs/evidencias_auditoria_atual/dependencias/resumo.json).
Foram inspecionadas visualmente capturas de Explorar/Comparar mobile, Ranking
desktop e prévia administrativa mobile/desktop. As demais larguras têm
asserções de layout e capturas, sem alegação de inspeção individual de cada PNG.

A consulta de advisories é limitada ao conhecimento disponível na data da
execução. O método OSV e as correções do instalador podem ser consultados nas
fontes primárias [API OSV](https://google.github.io/osv.dev/post-v1-query/) e
[changelog do pip](https://pip.pypa.io/en/stable/news/).

## 6. Testes não executados

| Verificação | Situação e justificativa |
|---|---|
| Usuários externos e avaliação subjetiva de facilidade | NÃO VERIFICADO; sem participantes/protocolo. RNF02 é parcial nessa dimensão; a monografia também delimita essa ausência |
| Firefox/Safari, aparelhos físicos e leitores de tela | NÃO VERIFICADO; execução concentrada no Chrome com emulação de viewports/toque |
| Conformidade formal WCAG | NÃO VERIFICADO; teclado/labels/foco/alternativas textuais foram inspecionados, sem certificação |
| Digitação de senha em terminal físico | NÃO VERIFICADO nesta execução; lógica CLI testada com runner e login testado em navegador real |
| Carga concorrente e benchmark institucional | NÃO VERIFICADO; RNF06 não fixa limiar temporal nem escala de usuários; verificada interação completa com os 67 bairros |
| Hospedagem, TLS/proxy real, pentest de infraestrutura e exaustão de recursos | NÃO VERIFICADO; não foi implantado serviço web externo |
| Validação oficial cartográfica/estatística | NÃO VERIFICADO; não há medições reais nem conferência territorial independente nesta tarefa |

## 7. Riscos e limitações remanescentes

| Criticidade/contexto | Risco ou limitação | Implicação |
|---|---|---|
| Média em hospedagem externa | Logout não revoga cópia anteriormente capturada de cookie | Cópia pode continuar válida até expiração da sessão (30 min) ou troca de senha; revogação individual exige estado no servidor |
| Média em hospedagem externa | Ausência de limitação de tentativas de login na aplicação | Exige proteção de acesso administrativo na infraestrutura caso venha a ser hospedada; carga de força bruta não foi realizada |
| Baixa | `/api/saude` informa fase `estrutura inicial` | Metadado antigo, sem efeito nas operações verificadas |
| Limitação de distribuição externa | Chart.js tem versão fixa sem SRI; bibliotecas/tiles dependem de internet | Disponibilidade/cadeia de fornecimento não certificadas; degradação por bloqueio de CDN foi testada |
| Metodológica | Dados sintéticos; limites/nomes territoriais provisórios | Sem diagnóstico real; pendentes Miguel Couto/Juscelino e ressalvas históricas Grama/Geneciano |
| De escopo | Um único ano/base ativa, substituição integral, sem histórico/desfazer/offline | Comportamento documentado; cópia de segurança é responsabilidade do operador |

O SHA-256 do GeoJSON examinado é
`4bf4d5461cbfda5082973ed19aea13f4eb56b533cfbf760e4eee793b6004d758`.
Os testes de escrita do navegador e da instalação limpa usaram somente cópias
temporárias. Nenhuma senha, configuração administrativa privada ou banco local
será incluído no repositório.

## 8. Comparação com a monografia

Há correspondência funcional com RF01-RF16 e com os fluxos dos capítulos de
metodologia e desenvolvimento. O PDF atual exclui instalação/offline na p. 50 e
descreve seis barras e lista de 12 por página na p. 91. Pendências antigas sobre
PWA ou gráfico integral não foram impostas ao escopo atual nem usadas para
alterar requisitos. As 69 feições do levantamento original correspondem a 67
códigos, consolidados em 67 feições Polygon/MultiPolygon na aplicação; isso não
resolve nem oculta as limitações territoriais documentadas.

**Pendência editorial para o autor:** a p. 79 afirma repositório público e termina
com “O código-fonte pode ser acessado em:”, sem URL. Após a publicação
efetivamente verificada, inserir o endereço confirmado no documento de origem e
regenerar o PDF. O PDF foi preservado; sua redação, resultados acadêmicos e
metodologia não foram modificados silenciosamente. Essa lacuna não altera um
requisito funcional ou o comportamento do sistema.

## 9. Parecer final e revisão para publicação

Os requisitos funcionais obrigatórios foram implementados e testados; os
requisitos não funcionais têm avaliação técnica com limites explícitos, sem
pendências bloqueantes no escopo acadêmico. A suíte e os principais fluxos de
interface passaram. Não foram identificados segredos destinados à publicação
ou vulnerabilidades críticas/altas conhecidas nos vetores examinados. A
documentação de execução foi alinhada à distribuição sem banco e as limitações
continuam visíveis. Fica autorizada tecnicamente a publicação das fontes
auditadas, testes, dados sintéticos e evidências sanitizadas.

A seleção do commit é explícita: código, assets, CSVs, testes, README, dois
arquivos de dependências, este relatório, matriz/revisões atuais, capturas
selecionadas e evidências atuais. `instance/`, bancos, credenciais, `.env`,
ambientes, caches, logs privados, ZIP anterior e registros históricos de
trabalho ficam fora da publicação. Não há histórico anterior a reescrever nem
necessidade de `push --force`.

## 10. Registro da publicação

**PUBLICAÇÃO CONCLUÍDA E VERIFICADA**, após o parecer técnico e a revisão do
conteúdo do commit.

- Repositório: [Gui-r-19/tcc-mapeamento-socioespacial-nova-iguacu](https://github.com/Gui-r-19/tcc-mapeamento-socioespacial-nova-iguacu).
- Visibilidade: **público**. Branch principal: **main**.
- Commit das fontes aprovadas:
  [`898c27ef3accc58d2c5f8c71dc7e422f44bf5ffd`](https://github.com/Gui-r-19/tcc-mapeamento-socioespacial-nova-iguacu/commit/898c27ef3accc58d2c5f8c71dc7e422f44bf5ffd).
- Criação e push pelo GitHub CLI 2.106.0, obtido da distribuição oficial e
  conferido pelo SHA-256 publicado. Conta autenticada: `Gui-r-19`. Credencial
  existente usada somente em memória, sem token em arquivo do projeto ou URL
  do remoto. O nome foi consultado antes da criação. Não houve push forçado.
- Conferência anônima da API pública: repositório público, branch main e SHA
  remoto iguais ao commit local; **99 arquivos com os mesmos caminhos e blobs**
  do commit revisado; arquivos principais, testes, relatório e CSVs presentes.
- README retornado como HTML renderizado pelo GitHub, com título, instruções e
  link do relatório. Página pública também consultada sem autenticação.
- Revisão independente dos candidatos e nova revisão do índice: nenhum segredo,
  caminho pessoal, banco, ambiente ou arquivo privado na seleção. Dez padrões
  de exclusão verificados; 33 hashes de fontes/dados/dependências/monografia
  conferidos contra os bytes do índice Git. Links locais sem destino ausente;
  `git diff --cached --check` aprovado.

Este registro e [a evidência de publicação](docs/evidencias_auditoria_atual/publicacao.json)
são acrescentados em um commit documental posterior à primeira publicação.
Esse commit não altera as fontes, os dados ou os testes aprovados. A branch main
contém o commit das fontes acima e o registro documental subsequente.

A única providência editorial no PDF permanece a inserção deste endereço na
p. 79 pelo autor, conforme seção 8. Limitações de usabilidade, segurança em
hospedagem, dados e cartografia permanecem expressamente documentadas.
