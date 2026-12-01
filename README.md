# Sistema de Mapeamento Socioespacial de Nova Iguaçu – RJ

Projeto acadêmico de Sistemas de Informação da UFRRJ para consultar indicadores
sociais associados aos bairros de Nova Iguaçu. A interface pública oferece os
modos **Explorar**, **Comparar bairros** e **Ranking**. A administração permite
validar um CSV, conferir sua prévia e confirmar ou cancelar a importação.

**Autor:** Guilherme Ribeiro Almeida Lima. **Instituição:** Universidade Federal
Rural do Rio de Janeiro (UFRRJ), Bacharelado em Sistemas de Informação.

A auditoria, a matriz de RF01–RF16/RNF01–RNF09 e os resultados desta versão
estão em [RELATORIO_AUDITORIA_TCC.md](RELATORIO_AUDITORIA_TCC.md).

A demonstração contém **67 bairros e oito indicadores inteiramente sintéticos,
sem validade estatística**. Os valores não representam estatísticas oficiais dos
bairros e não devem orientar decisões reais de política pública.

## Tecnologias e dependências

- Python e Flask: aplicação web, rotas públicas e administração.
- SQLite, incluído no Python: armazenamento dos bairros e indicadores.
- Pandas e NumPy: leitura e tratamento dos dados CSV.
- HTML, CSS e JavaScript: interface pública e administrativa.
- Leaflet e GeoJSON: mapa temático e associação territorial.
- Chart.js: gráficos dos indicadores.

As dependências Python estão em `requirements.txt`: `Flask>=3.0,<4`,
`pandas>=2.0,<3` e `numpy==2.3.4`. O NumPy permanece fixado para manter a
compatibilidade com o ambiente Windows utilizado no desenvolvimento. O arquivo
`requirements-verificado.txt` fixa também as dependências transitivas do ambiente
avaliado em 01/12/2026. Leaflet,
Chart.js e os tiles do OpenStreetMap são carregados pela internet.

## Estrutura da distribuição

```text
Sistema de mapeamento socioespacial/
├── app.py                         # Configuração Flask e rotas públicas
├── administracao.py               # Login, sessão, CSRF e importação web
├── comandos.py                    # Comandos locais de administração
├── configuracao_admin.py          # Configuração administrativa privada
├── database.py                    # Esquema, consultas e transações SQLite
├── gerar_dados_demonstrativos.py   # Geração reproduzível do CSV sintético
├── importador.py                  # Contrato e validação dos indicadores CSV
├── previas.py                     # Armazenamento temporário das prévias
├── requirements.txt
├── requirements-verificado.txt     # Versões do ambiente auditado
├── README.md
├── RELATORIO_AUDITORIA_TCC.md
├── dados/
│   ├── indicadores_demonstrativos.csv
│   └── modelo_indicadores.csv
├── instance/
│   └── tcc.sqlite                 # Criado localmente; não versionado
├── static/
│   ├── css/
│   ├── geojson/bairros_ibge2022.geojson
│   └── js/dashboard.js
├── templates/
│   ├── index.html
│   ├── login.html
│   └── admin.html
├── tests/                         # Testes Python e navegador
└── docs/                          # Matriz, relatórios e evidências
```

A configuração administrativa e as prévias são criadas localmente em
`instance/`. A distribuição não acompanha senha, hash administrativo ou chave
de sessão.

## Instalação e inicialização no Windows

Clone ou extraia o projeto para uma pasta local. Use Python 3.11 ou posterior
(ambiente auditado: Python 3.14.4 no Windows) e o inicializador `py`.
Abra o PowerShell na raiz do projeto e execute:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-verificado.txt
.\.venv\Scripts\python.exe -m flask --app app importar-csv dados\indicadores_demonstrativos.csv
# Confira o resumo e digite SUBSTITUIR para carregar a demonstração.
.\.venv\Scripts\python.exe -m flask --app app configurar-admin
.\.venv\Scripts\python.exe app.py
```

Crie `.venv` somente se esse ambiente ainda não existir. Os comandos usam o
executável do ambiente virtual, sem exigir sua ativação nem alteração da
política de execução do PowerShell. Se `python` abrir a Microsoft Store,
continue usando `.\.venv\Scripts\python.exe`.

Abra **http://127.0.0.1:5000** para a consulta pública e
**http://127.0.0.1:5000/admin/login** para a administração. O servidor inicia com
debug desativado. Para encerrá-lo, pressione **Ctrl+C** no terminal.

O repositório não inclui banco SQLite nem configuração administrativa privada.
O aplicativo cria o esquema e cadastra os bairros; a importação acima preenche
os 67 registros sintéticos para a primeira consulta. Se ela for cancelada, o
mapa continua disponível e os indicadores são apresentados como ausentes.
`requirements.txt` preserva as faixas declaradas pelo projeto; instale a partir
dele se desejar resolver outras versões compatíveis, que exigirão nova avaliação.

## Configuração administrativa

Existe uma única conta, com nome **administrador**, sem cadastro público de
usuários. O comando `configurar-admin` solicita a senha e sua confirmação com
entrada oculta. Escolha uma senha própria.

O comando grava o hash seguro do Werkzeug e a chave de sessão em
`instance/admin_config.json`, fora de `static`. Uma configuração existente exige
confirmação antes da substituição da senha; a resposta padrão é **Não**, e a
chave existente é preservada. Um arquivo local danificado não é sobrescrito
automaticamente.

Para trocar a senha, encerre o servidor, execute novamente o comando abaixo,
confirme a substituição e inicie o servidor:

```powershell
.\.venv\Scripts\python.exe -m flask --app app configurar-admin
.\.venv\Scripts\python.exe app.py
```

As sessões autenticadas com o hash anterior deixam de autorizar o acesso. Não
inclua `instance/admin_config.json`, arquivos `.env`, senhas ou chaves em uma
cópia distribuída do projeto.

### Variáveis de ambiente

`TCC_ADMIN_PASSWORD_HASH` e `TCC_SECRET_KEY` têm prioridade sobre os respectivos
valores do arquivo local. Como alternativa à configuração em arquivo:

```powershell
.\.venv\Scripts\python.exe -m flask --app app gerar-senha-admin
$env:TCC_ADMIN_PASSWORD_HASH = Read-Host 'Cole somente o hash gerado'
$env:TCC_SECRET_KEY = (.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))")
.\.venv\Scripts\python.exe app.py
```

Essas variáveis valem para o terminal atual e seus processos filhos. Preserve
uma chave já existente. Se `TCC_ADMIN_PASSWORD_HASH` estiver ativa,
`configurar-admin` recusa a gravação local; para trocar a senha, gere outro hash,
atualize a variável e reinicie o servidor. Sem hash e chave válidos, o acesso
administrativo fica indisponível e a consulta pública continua funcionando.

### Sessões e prévias de importação

Os formulários administrativos exigem proteção CSRF. As operações de importação
exigem autenticação. A sessão dura até 30 minutos, com cookies HttpOnly e
SameSite=Lax. Secure é aplicado em HTTPS direto. Se o HTTPS terminar em um
proxy, use `$env:TCC_COOKIE_SECURE = '1'` no ambiente do servidor, somente com
acesso por HTTPS.

O logout encerra a sessão do navegador. Como a sessão Flask é assinada e não
possui cadastro de revogação no servidor, uma cópia previamente obtida do cookie
pode continuar válida até o limite da sessão ou a troca da senha. A demonstração
local não oferece revogação global de sessões nem limitação de tentativas de login.

O upload tem limite de **2 MiB por requisição**, incluindo o formulário. As
prévias ficam em `instance/admin_importacoes/`, com assinatura, vínculo com a
sessão e validade de 15 minutos. Confirmação, cancelamento e logout descartam a
prévia; uma reserva exclusiva impede a confirmação simultânea do mesmo arquivo.

Prévias expiradas são removidas na inicialização ou no próximo acesso
administrativo. Sem novas requisições, a remoção física pode ser adiada, mas sua
confirmação já fica bloqueada. Para fazer a limpeza manual:

```powershell
.\.venv\Scripts\python.exe -m flask --app app limpar-previas-admin
```

## Utilização da interface pública

| Modo | Utilização |
|---|---|
| Explorar | Escolha a dimensão e o indicador. Busque um bairro pelo nome completo ou parcial, com ou sem acentos, ou selecione seu polígono no mapa. O bairro é destacado e seu painel apresenta os oito indicadores. |
| Comparar bairros | Escolha dois bairros distintos para consultar os valores e a diferença A − B no mesmo ano, em pontos percentuais, unidades ou reais. |
| Ranking | Escolha maiores ou menores valores, consulte o gráfico de seis bairros e navegue pela lista em páginas de 12 bairros. A busca ajuda a localizar um bairro. |

Os modos compartilham o indicador, a seleção e os filtros. Na busca, use setas,
Enter e Escape; nas abas, setas, Home e End. Os polígonos aceitam Enter/Espaço.
No celular, **Ativar toque no mapa** habilita gestos. As ações **Recentralizar**,
**Ver no mapa** e **Ver indicadores** auxiliam a navegação.

A legenda usa cinco intervalos iguais ou uma faixa para valores homogêneos. As
cores indicam magnitude, sem classificar os bairros por qualidade. As rotas
públicas são `/`, `/api/bairros`, `/api/dados`, `/api/indicadores` e `/api/saude`.

## Importação de indicadores CSV

No painel administrativo, selecione o arquivo e clique em **Validar arquivo**.
Confira nome, ano, quantidade de registros e indicadores na prévia. A validação
não modifica a base. Use **Cancelar importação** ou **Confirmar substituição**.

A confirmação confere os mesmos bytes do arquivo, revalida os códigos
territoriais e substitui todos os indicadores em uma transação SQLite. Falhas
fazem rollback, preservando a base anterior. Após a importação, recarregue a
consulta pública para visualizar os dados atualizados.

### Formato e validação

Use o [modelo CSV](dados/modelo_indicadores.csv), que contém as dez colunas
obrigatórias:

```text
codigo_bairro,ano_referencia,cobertura_aps,quantidade_ubs,taxa_alfabetizacao,quantidade_escolas,cobertura_esgoto,acesso_agua_tratada,renda_per_capita,populacao_baixa_renda
```

O arquivo deve usar UTF-8, com BOM opcional, vírgula como separador e ponto
decimal. Todos os campos precisam estar preenchidos e o ano deve ser único,
válido e ter quatro dígitos. Cada código territorial cadastrado deve aparecer
exatamente uma vez.

São rejeitados bairros ausentes, desconhecidos ou duplicados, colunas extras ou
duplicadas, valores negativos, percentuais fora de 0–100, contagens fracionárias
e números não finitos. As contagens precisam caber no inteiro SQLite de 64 bits
com sinal. A conferência dos códigos associa os indicadores aos bairros da
malha, sem comprovar a exatidão cartográfica ou a origem estatística dos valores.

O [CSV demonstrativo](dados/indicadores_demonstrativos.csv) contém 67 registros
do ano 2026, inteiramente artificiais. Para reproduzi-lo sem alterar o banco:

```powershell
.\.venv\Scripts\python.exe gerar_dados_demonstrativos.py --ano 2026 --semente 42
```

### Operação pelo terminal

Para somente validar o arquivo e apresentar o resumo:

```powershell
.\.venv\Scripts\python.exe -m flask --app app importar-csv dados\indicadores_demonstrativos.csv --validar
```

Para importar, com confirmação explícita:

```powershell
.\.venv\Scripts\python.exe -m flask --app app importar-csv dados\indicadores_demonstrativos.csv
```

O comando exige a resposta exata **SUBSTITUIR**. Qualquer outra resposta cancela
a operação. Para usar outro banco, defina antes dos comandos Flask e também no
terminal que iniciará o servidor:

```powershell
$env:TCC_DATABASE = Join-Path $PWD 'instance\demonstracao.sqlite'
```

Sem essa variável, o sistema usa `instance/tcc.sqlite`. Faça uma cópia de
segurança do banco antes de substituir uma base que queira conservar.

## Capturas selecionadas

As imagens em `docs/capturas/` ilustram as funcionalidades do aplicativo para a
monografia:

- [Mapa temático](docs/capturas/01-mapa-tematico.png).
- [Busca e seleção de bairro](docs/capturas/02-busca-selecao.png).
- [Comparação de bairros](docs/capturas/03-comparacao.png).
- [Ranking](docs/capturas/04-ranking.png).
- [Painel administrativo](docs/capturas/05-painel-administrativo.png).
- [Validação de CSV](docs/capturas/06-validacao-csv.png).

## Limitações conhecidas

- Os indicadores são sintéticos e servem à demonstração das funcionalidades;
  não sustentam diagnósticos sociais ou recomendações de políticas públicas.
- A malha de bairros deriva do IBGE/Censo 2022 e não equivale necessariamente à
  delimitação legal municipal atual. A conferência cartográfica das
  localizações/denominações de Miguel Couto, Juscelino, Grama e Geneciano
  permanece pendente, conforme a monografia e os registros do projeto.
- O sistema mantém uma única base e um único ano ativos. A importação substitui
  todos os indicadores; não há histórico, desfazer ou séries temporais.
- Não há atualização em tempo real. É necessário recarregar a consulta pública
  após uma importação.
- O carregamento completo do mapa e dos gráficos depende da internet. Não há
  modo offline ou instalação como PWA.
- O servidor iniciado por `app.py` destina-se à execução local. Uma publicação
  na internet exige infraestrutura adequada de hospedagem e HTTPS.

## Testes

Na raiz do projeto, com as dependências instaladas:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
```

Os casos de banco/importação usam bases temporárias. Para evitar também que a
inicialização global do Flask abra o banco principal durante a descoberta, é
possível apontar `TCC_DATABASE` para um arquivo temporário antes da execução:

```powershell
$env:TCC_DATABASE = Join-Path $env:TEMP ('tcc-testes-' + [guid]::NewGuid().ToString('N') + '.sqlite')
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
Remove-Item Env:TCC_DATABASE
```

Para verificar a administração em navegador real, instale Node 22 ou posterior
e Chrome ou Edge. O teste abaixo cria uma cópia temporária do código e um banco
isolado, gera credenciais somente para o teste e executa os formulários reais.
Não exige instalar pacotes npm. Consulte o cabeçalho do script para as opções:

```powershell
node tests/verificar_administracao.cjs
```

Para testar a consulta pública contra um servidor com o CSV demonstrativo
carregado, inicie a aplicação e, em outro terminal, execute:

```powershell
$env:DASHBOARD_ARTIFACTS = Join-Path $env:TEMP ('tcc-dashboard-' + [guid]::NewGuid().ToString('N'))
node tests/verificar_dashboard.cjs http://127.0.0.1:5000
```

Esse teste cobre os três modos, os filtros, a busca, a seleção cartográfica,
a comparação, a ordenação/paginação, falhas de carregamento e sete larguras de
tela. Capturas anteriores em `docs/` têm caráter histórico; os resultados da
auditoria desta versão ficam em `docs/evidencias_auditoria_atual/`.
