# Olá, eu sou o João

Autodidata em Python e análise de dados, em Brasília. Aprendo construindo: cada projeto abaixo é um pipeline de
dados completo, da entrada ao relatório final. Estou em busca da minha primeira vaga como analista de dados júnior.

<!-- Quando tiver, descomente e ajuste:
**Contato:** [LinkedIn](https://www.linkedin.com/in/SEU-PERFIL) · seuemail@exemplo.com
-->

<!-- Quando a Release dos .exe estiver publicada, descomente:
**Download dos programas (.exe):** [Releases](https://github.com/SJZL-S2/Portifolio-/releases)
-->

## O que os projetos mostram

- **Python:** funções e dicionários, `argparse`, `logging`, tratamento de erros e paralelismo com `ThreadPoolExecutor`
- **Dados:** leitura e limpeza com pandas, a partir de CSV, Excel, JSON, PDF e SQLite
- **SQL (SQLite):** modelagem das tabelas, `JOIN`, view e consultas com agregações
- **Saídas:** planilhas Excel formatadas (openpyxl), relatórios em PDF (reportlab e matplotlib) e aviso por e-mail
- **Execução:** programa com janela para Windows (`.exe`, sem precisar instalar Python), com log ao vivo, modo
  escuro e ajuda; script `.sh` para Linux

## Projetos

### [Garimpo: extrator de tabelas de vários formatos](https://github.com/SJZL-S2/Portifolio-/tree/main/garimpo_extrator-de-tabelas_V1.0)

Lê arquivos CSV, PDF e SQLite, extrai as tabelas, faz uma limpeza básica (duplicatas, números e nulos) e entrega
**uma tabela por arquivo**, em CSV ou Excel, pronta para uma ferramenta de análise. O dado sai cru, sem colunas
calculadas.

- PDFs protegidos por senha e SQLite aberto em somente leitura
- Um arquivo com problema não derruba os outros: a falha vai para o relatório técnico
- **Stack:** Python, pandas, pdfplumber, pypdf, openpyxl

### [Mosaico: consolidador de arquivos multiformato](https://github.com/SJZL-S2/Portifolio-/tree/main/mosaico_consolidador-de-arquivos-V1.0)

Recebe arquivos CSV, Excel, JSON, PDF e SQLite, extrai o conteúdo tabular, trata os dados e consolida tudo em
**uma única planilha Excel formatada**, com uma aba por tabela. Gera um relatório técnico da execução e, se você
quiser, avisa por e-mail quando termina.

- Paralelismo em duas camadas: por tipo de arquivo e por arquivo dentro de cada tipo
- A senha do e-mail nunca vai pela linha de comando: a janela pede com o campo oculto e passa por variável de ambiente
- **Stack:** Python, pandas, openpyxl, pdfplumber, pypdf, smtplib

### [Vitrine: relatório de vendas com SQLite](https://github.com/SJZL-S2/Portifolio-/tree/main/vitrine_relatorio-de-vendas_V1.0)

Cria um banco SQLite com três tabelas relacionadas (vendas, vendedores e produtos), junta as tabelas, calcula os
insights **com SQL** (KPIs, rankings e totais por categoria e por mês) e gera um **relatório em PDF** de 3 páginas
com gráficos, que pode ser enviado por e-mail.

- Modelo estrela documentado em DER, com chaves estrangeiras conferidas pelo próprio banco
- View `vendas_completa`: o `JOIN` e o total de cada venda são montados uma vez, e todas as consultas partem dela
- **Stack:** Python, SQLite, pandas, matplotlib, reportlab

## Como os projetos são organizados

Os três seguem o mesmo padrão: pasta `ENTRADA` (quando há arquivos de entrada), uma pasta `SAIDA<data-hora>` nova a
cada execução, programa com janela para Windows (`.exe`) e script `.sh` para Linux, relatório técnico e log de cada
execução e um README com a explicação das decisões do projeto.

A janela de cada projeto (tkinter, empacotada com PyInstaller) é só uma casca em volta do pipeline: escolhe os
arquivos e as opções, roda o `main.py` num processo à parte e mostra o log ao vivo. A interface gráfica foi elaborada
com o Claude (IA).
