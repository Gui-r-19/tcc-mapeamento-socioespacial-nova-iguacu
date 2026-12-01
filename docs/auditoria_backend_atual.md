# Auditoria atual do backend e da segurança

Execução em 1 de dezembro de 2026. Este documento registra a inspeção e os
testes desta sessão; os relatórios de auditorias anteriores não foram usados
como prova de execução atual. O parecer completo depende também da matriz
acadêmica, da interface e da revisão do conteúdo para publicação.

## Escopo e ambiente

Foram lidos integralmente `app.py`, `administracao.py`, `database.py`,
`importador.py`, `previas.py`, `configuracao_admin.py`, `comandos.py`, as
templates administrativas e os testes Python. Foram examinados os fluxos de
autenticação, sessão, CSRF, upload, prévia, cancelamento, confirmação,
consultas públicas, banco e configuração privada.

A suíte foi repetida em `.venv-auditoria`, preparado a partir das dependências
declaradas, com Python 3.14.4, Flask 3.1.3, Werkzeug 3.1.9, Pandas 2.3.3 e
NumPy 2.3.4. Os testes usam bancos SQLite e credenciais de teste temporários.
Nenhum valor de senha, chave, hash administrativo real ou cookie foi incluído
nos logs deste relatório.

## Evidências por área

| Área | Implementação examinada | Evidência executada | Resultado |
|---|---|---|---|
| Rotas públicas | `app.criar_app`: `/`, `/api/saude`, `/api/indicadores`, `/api/bairros`, `/api/dados` | `TestAPI` verifica 67 códigos territoriais, oito indicadores, ano, flag `sinteticos`, base vazia e respostas após importação | APROVADO no contrato HTTP |
| Login e autorização | `administracao.configurado`, `login`, `_autenticado`, `proteger_administracao` | Login correto/incorreto, usuário incorreto, campos vazios, falta de credenciais, hash inválido, rotas privadas sem autenticação | APROVADO |
| Senhas e configuração | `configuracao_admin` e `comandos.configurar_admin_comando` | Hash Werkzeug verificável; entrada oculta; precedência das variáveis; substituição confirmada; preservação do arquivo em falhas; configuração fora de `static` | APROVADO |
| Proteção de formulários | `csrf_token`, `proteger_administracao`, rotação após login/upload | POST sem token ou com token inválido rejeitado; aba com prévia antiga não confirma arquivo posterior | APROVADO |
| Sessão | `SessaoSegura`, configuração Flask e vínculo com `_credencial_atual` | HttpOnly, SameSite=Lax, Secure em HTTPS, expiração, alteração de hash, cookie adulterado | APROVADO nos cenários testados; ressalva de logout abaixo |
| Upload e contrato CSV | `validar`, `importador.validar_csv`, `validar_bairros`, `validar_anos`, `validar_valores` | Limite de upload, extensão, UTF-8/BOM, dez colunas, códigos ausentes/desconhecidos/duplicados, formato numérico, limites, NaN/infinito, ano único, contagens inteiras | APROVADO |
| Prévia | `ArmazenamentoPrevias` | Conteúdo e hash adulterados, outra sessão, expiração, consumo único, confirmação concorrente, limite de arquivo e caminho privado | APROVADO |
| Cancelamento e confirmação | `cancelar`, `confirmar`, `importador.importar_csv` | Prévia não modifica base; cancelamento e logout removem prévia; confirmação revalida e publica valores pela API | APROVADO |
| Transações e integridade | `database.conectar`, `substituir_indicadores` | Chaves estrangeiras ligadas, conjunto territorial conferido sob `BEGIN IMMEDIATE`, falha após primeiro INSERT e falha de constraint preservam a base anterior | APROVADO |
| SQL Injection | Placeholders em consultas/inserções; códigos validados antes da escrita | Código CSV com `DROP TABLE` rejeitado com HTTP 422; tabela e valores anteriores preservados | APROVADO no vetor testado |
| XSS administrativo | Autoescape Jinja em nome do upload e erros de validação | Nome de arquivo e código com elemento HTML/evento aparecem escapados, sem tag ativa | APROVADO nos vetores testados |
| Respostas e arquivos privados | `proteger_resposta`, tratamento de exceções e verificações de diretório | `no-store`, configuração não servida por `static`, erro de gravação sem detalhe interno, CSV fora de cookie | APROVADO nos cenários testados |

Os nomes e funções acima indicam a responsabilidade pelo comportamento, e os
testes exercitam estado e efeito real. A presença isolada da função não foi
considerada prova de funcionamento.

## Alterações desta etapa

Não foi necessária alteração no código de produção do backend para os
cenários funcionais executados. `tests/test_admin.py` recebeu três regressões:

1. `test_nome_html_do_upload_e_escapado_na_previa`: um upload válido com nome
   contendo HTML não gera elemento ativo na prévia e mantém a base anterior.
2. `test_payloads_sql_e_html_no_codigo_sao_rejeitados_sem_alterar_base`: códigos
   com payloads SQL e HTML são rejeitados com HTTP 422, sem criar prévia ou
   modificar a tabela; a mensagem HTML é escapada.
3. `test_cookie_com_assinatura_adulterada_nao_autoriza_painel_ou_escrita`: um
   cookie com assinatura modificada não abre o painel nem confirma importação
   e não consome a prévia do navegador autenticado.

Esses testes cobrem fronteiras de segurança observáveis; não repetem apenas a
estrutura interna das funções.

## Comandos e resultados

Execução inicial no ambiente já existente:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Resultado observado: **106 testes, 0 falhas, 0 erros, 0 ignorados; 21,319 s**.

Execução dos três testes complementares no ambiente isolado: **3 testes,
0 falhas/erros; 1,334 s**. Depois foi executada toda a suíte desse ambiente:

```powershell
.\.venv-auditoria\Scripts\python.exe -m unittest discover -s tests -v
```

A execução final usou o mesmo `unittest.defaultTestLoader.discover('tests')`
e `unittest.TextTestRunner(verbosity=2)` por um script via entrada padrão, para
salvar o log em UTF-8 e o resumo JSON. Resultado: **109 testes, 0 falhas,
0 erros, 0 ignorados; 18,784 s de testes (19,366 s incluindo a descoberta)**. Evidências atuais:
[log completo](evidencias_auditoria_atual/backend/unittest.txt) e
[resumo com versões](evidencias_auditoria_atual/backend/unittest.json).

## Riscos e limitações encontrados

| Criticidade | Achado | Evidência e consequência | Tratamento |
|---|---|---|---|
| Média em hospedagem externa | Logout não revoga no servidor uma cópia anterior do cookie autenticado | Experimento com `test_client`, credenciais temporárias e um cookie copiado antes do logout: o navegador que saiu recebeu HTTP 303 em `/admin`; outro cliente com a cópia anterior recebeu HTTP 200. A assinatura protege adulteração, mas o modelo de sessão Flask não registra revogação individual no servidor | Limitação documentada. Expiração de 30 minutos e troca do hash da senha invalidam acesso; revogação imediata de cópias exige estado de sessão no servidor, fora da arquitetura atual do protótipo |
| Média em hospedagem externa | Não há limitação de tentativas de login na aplicação | Inspeção de `login`/`proteger_administracao`: cada POST com CSRF correto verifica a senha. Não foi executada carga de força bruta | Usar acesso administrativo restrito e proteção do servidor se o protótipo vier a ser hospedado; a publicação do código no GitHub não equivale à hospedagem |
| Baixa | `/api/saude` ainda informa `fase: estrutura inicial` | Inspeção da resposta de saúde; mensagem não condiz com uma versão final | Ajuste editorial opcional; não muda disponibilidade nem integridade |

Não foram identificadas vulnerabilidades críticas ou altas reproduzidas nos
vetores examinados do código de produção. Essa afirmação é limitada ao escopo
descrito; não substitui uma avaliação de segurança de uma infraestrutura
hospedada. A avaliação de vulnerabilidades das versões de dependências é
registrada separadamente pela auditoria principal.

Não foram executados testes de carga, exaustão de disco, pentest de
infraestrutura, TLS/proxy real ou análise formal de todos os vetores XSS/SQL.
A configuração deve usar chave aleatória e senha próprias; o servidor de
desenvolvimento Flask permanece com `debug=False` e não é solução de hospedagem
de produção. As limitações cartográficas e a natureza sintética dos dados não
foram modificadas.
