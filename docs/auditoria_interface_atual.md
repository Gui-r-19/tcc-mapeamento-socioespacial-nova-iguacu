# Auditoria da interface e navegador — 1º de dezembro de 2026

## Parecer do escopo examinado

Os fluxos públicos e administrativos executados foram aprovados em Chrome real
headless, versão `158.0.8127.37`, com zoom de 100% e escala de dispositivo 1.
A execução final terminou com código 0. Não houve erros JavaScript inesperados
nem transbordamento horizontal nas larguras avaliadas. Isso não equivale a uma
certificação formal de acessibilidade nem à validação cartográfica ou estatística.

Foram feitos dois ciclos completos. O segundo inclui o aviso cartográfico com
Juscelino e a nova regressão de um bairro sem registro social. Somente as
evidências do ciclo final permanecem nos caminhos abaixo.

## Comando reproduzível

Na raiz do projeto, com Node 22+ e Chrome ou Edge instalados, após instalar
`requirements.txt` no ambiente Python isolado:

```powershell
$env:AUDIT_PYTHON = Join-Path (Get-Location) '.venv-auditoria\Scripts\python.exe'
node tests/verificar_administracao.cjs --publico
```

O executável Python pode ser o de outro ambiente isolado que tenha as
dependências do projeto instaladas. `CHROME_EXECUTABLE` permite escolher um
navegador diferente dos caminhos reconhecidos pelo teste. Não há dependências
Node adicionais. O comando cria um servidor Flask local em porta livre e invoca
também `tests/verificar_dashboard.cjs` contra esse servidor.

## Isolamento e integridade

O novo harness copia os fontes Python, `templates/`, `static/` e `dados/` para
um diretório temporário antes de importar `app.py`. Isso isola inclusive a
inicialização global da aplicação: o banco, as prévias e a configuração privada
do projeto original não participam do teste.

O servidor escuta somente em `127.0.0.1`. As credenciais são geradas
aleatoriamente, mantidas em memória e não aparecem nos artefatos. O perfil de
navegador é temporário. Servidor, navegador e diretório temporário foram
encerrados/removidos pelo harness. As capturas de login são realizadas antes do
preenchimento da senha; as demais não mostram cookies, tokens ou credenciais.

O teste inicia uma base de 67 registros/2025 usando uma cópia em memória do CSV
demonstrativo de 2026, sem alterar o arquivo original. Compara o JSON integral da
API antes e depois de validação, erro e cancelamento. A confirmação real no
navegador publica 67 registros/2026 apenas no banco descartável.

## Resultados públicos

| Cenário | Evidência e verificação | Resultado |
|---|---|---|
| Consulta sem autenticação | Página pública e APIs carregadas sem sessão administrativa | APROVADO |
| Mapa e associação territorial | 67 feições, códigos territoriais e registros; seleção por clique real e busca | APROVADO |
| Filtros e painel | Oito indicadores/quatro dimensões; valores e unidades comparados com a API; seleção preservada | APROVADO |
| Busca nominal | Nome completo/parcial, sem acento, caixa diferente, inexistente, teclado, mouse e toque emulado | APROVADO |
| Geometrias | Polygon, MultiPolygon, enquadramento completo, limite de zoom e seleção visível | APROVADO |
| Comparação | Dois bairros distintos, oito valores e diferenças A − B, troca de lados e rejeição do mesmo bairro | APROVADO |
| Ranking | Seis barras, oito indicadores, ordens crescente/decrescente, empates, busca e 67 bairros em seis páginas | APROVADO |
| Navegação e teclado | Abas, Home/End/setas, restauração de filtros, gráfico/mapa e seleção | APROVADO |
| Legenda | Intervalos iguais, cores coerentes com os valores e cenário homogêneo | APROVADO |
| Registro ausente | API simulada com 66/67 registros: mapa cinza para o ausente, painel informativo e exclusão no ranking | APROVADO |
| Base vazia e falhas externas | Busca territorial sem indicadores, API 503, Leaflet bloqueado e Chart.js bloqueado; mensagens e alternativas verificadas | APROVADO |
| Responsividade e rolagem | 360, 390, 430, 768, 1024, 1366 e 1920 px; rolagem natural, gesto e ativação explícita do mapa | APROVADO |

A falha HTTP 503 foi simulada apenas no navegador por interceptação CDP.
O único `console.error` foi o esperado nesse cenário deliberado. O servidor e os
arquivos de dados não receberam essas respostas artificiais.

## Resultados administrativos

Os oito fluxos abaixo foram repetidos em **360 e 1366 px**, por formulários HTML
reais: acesso sem sessão bloqueado; login incorreto; login correto; CSV inválido
rejeitado; prévia sem escrita; cancelamento com preservação da base; confirmação
com 67 registros/2026; logout seguido de novo bloqueio do painel. Todos foram
aprovados. Essas execuções são cenários de navegador e não aumentam a contagem
da suíte Python `unittest`.

## Revisão de frontend e alterações

A interface utiliza `createElement`, `textContent` e nós DOM no tooltip do
Leaflet para exibir nomes/valores, sem `innerHTML`, `eval` ou montagem de HTML
com valores de dados. Labels, estados ARIA, foco visível, atalhos e alternativa
textual ao gráfico estão implementados. A inspeção estática complementa os
testes de teclado e não substitui uma avaliação formal de acessibilidade.

| Arquivo | Alteração e motivo |
|---|---|
| `templates/index.html` | Inclusão de Juscelino no aviso de limitações da cartografia, conforme ressalva da monografia; preservados Miguel Couto, Grama e Geneciano |
| `tests/verificar_administracao.cjs` | Novo harness reproduzível de servidor/banco/configuração isolados e formulários reais; pode executar também a regressão pública |
| `tests/verificar_dashboard.cjs` | Regressão de registro parcialmente ausente, incluindo mapa, painel e ranking |

Não foram alterados indicadores, geometrias, regras de comparação, filtros ou
layout. Não foi encontrado defeito funcional de frontend nos cenários executados.

## Evidências e inspeção visual

- [Resultado administrativo](evidencias_auditoria_atual/administracao.json): duas larguras, fluxos e versão do navegador.
- [Resultado público](evidencias_auditoria_atual/publico/resultados.json): sete larguras, zero exceções JavaScript e um erro de console deliberado.
- `evidencias_auditoria_atual/`: seis PNGs administrativos (login, painel e prévia em 360/1366 px).
- `evidencias_auditoria_atual/publico/`: 35 PNGs públicos (cinco cenas em sete larguras).

Foram inspecionadas visualmente as capturas finais de Explorar e Comparar em
360 px, Ranking em 1366 px e prévia administrativa em 360/1366 px, sem cortes,
sobreposição ou transbordamento. As demais dimensões possuem asserções de layout
no navegador e capturas preservadas, sem alegação de inspeção visual individual.

## Limitações e não verificados

Firefox, Safari, aparelhos físicos, leitores de tela e conformidade WCAG formal
permanecem **NÃO VERIFICADOS**. A emulação de toque não substitui um aparelho
físico. A validação dos limites oficiais dos bairros não integra o teste de
interface, e as ressalvas metodológicas continuam visíveis.

Leaflet, Chart.js e tiles dependem de serviços externos. Leaflet CSS/JS possuem
SRI; Chart.js utiliza uma versão fixa por CDN, sem SRI. A degradação quando essas
bibliotecas são bloqueadas foi aprovada. Disponibilidade contínua dos serviços
externos e auditoria de sua cadeia de fornecimento não foram comprovadas.

Este parecer cobre a interface executada e não autoriza, isoladamente, a
publicação: a decisão final depende da matriz da monografia, dos testes de
backend, da revisão de segredos e dos demais critérios da tarefa.
