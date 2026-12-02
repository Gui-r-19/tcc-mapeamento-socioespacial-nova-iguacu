# Sistema de Mapeamento Socioespacial de Nova Iguaçu – RJ

Sistema web desenvolvido como Trabalho de Conclusão de Curso em Sistemas de Informação na Universidade Federal Rural do Rio de Janeiro (UFRRJ).

A aplicação permite consultar indicadores de saúde, educação, saneamento básico e renda em 67 bairros de Nova Iguaçu, por meio de mapas interativos, comparação entre bairros e rankings. O painel administrativo permite validar e importar arquivos CSV.

Os indicadores utilizados são sintéticos, destinados à demonstração do sistema, e não representam estatísticas oficiais. A malha geográfica deriva do IBGE (Censo 2022) e não equivale necessariamente à delimitação legal municipal atual.

## Tecnologias

Python, Flask, SQLite, Pandas, NumPy, HTML, CSS, JavaScript, Leaflet e Chart.js.

## Como executar

Com o Python instalado, clone o repositório e execute os comandos abaixo no PowerShell:

```powershell
git clone https://github.com/Gui-r-19/tcc-mapeamento-socioespacial-nova-iguacu.git
cd tcc-mapeamento-socioespacial-nova-iguacu
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app importar-csv dados/indicadores_demonstrativos.csv
```

Digite `SUBSTITUIR` quando solicitado para carregar os dados de demonstração. Para configurar o acesso administrativo e iniciar o servidor:

```powershell
.\.venv\Scripts\python.exe -m flask --app app configurar-admin
.\.venv\Scripts\python.exe app.py
```

Acesse http://127.0.0.1:5000 no navegador. O painel administrativo está disponível em http://127.0.0.1:5000/admin/login, com o usuário `administrador` e a senha definida na configuração.

O banco de dados e as credenciais são criados localmente. A conexão com a internet é necessária para carregar o mapa e os gráficos.

## Autor

Guilherme Ribeiro Almeida Lima — UFRRJ, Sistemas de Informação.
