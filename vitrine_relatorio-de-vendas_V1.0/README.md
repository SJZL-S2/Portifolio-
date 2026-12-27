# Vitrine: relatório de vendas com SQLite

O **Vitrine** é um pipeline em Python que **cria um banco SQLite** com três tabelas relacionadas (vendas, vendedores e produtos),
**junta as tabelas**, **calcula os insights com SQL** e gera um **relatório em PDF**, que pode ser enviado por
e-mail. A tabela joinada também é salva em CSV.

Diferente dos projetos 1 e 2, este projeto não extrai dados de arquivos: o banco é **criado** a partir dos dados de
exemplo. O foco aqui é SQL.

No Windows ele vem como um programa com janela (`Vitrine.exe`, sem precisar instalar Python); no Linux, roda pelo
terminal.

## Sumário

1. [Como funciona](#como-funciona)
2. [Modelo de dados (DER)](#modelo-de-dados-der)
3. [Estrutura do projeto](#estrutura-do-projeto)
4. [Instalação](#instalação)
5. [Como usar](#como-usar)
6. [O que sai na pasta SAIDA](#o-que-sai-na-pasta-saida)
7. [Envio por e-mail](#envio-por-e-mail)
8. [Os insights e as consultas SQL](#os-insights-e-as-consultas-sql)
9. [Os módulos](#os-módulos)
10. [Decisões de projeto](#decisões-de-projeto)
11. [Testes](#testes)
12. [Limitações e ideias para o futuro](#limitações-e-ideias-para-o-futuro)
13. [Material de apoio](#material-de-apoio)
14. [Sobre o executável (Vitrine.exe)](#sobre-o-executável-vitrineexe)
15. [Problemas comuns](#problemas-comuns)
16. [Versões testadas](#versões-testadas)

---

## Como funciona

```
criar_banco          cria loja_<data-hora>.db com as 3 tabelas e insere os dados de exemplo
   ▼
juntar_tabelas       INNER JOIN das três tabelas (vendas é a base) → tabela joinada (CSV)
   ▼
gerar_insights       KPIs, rankings e totais por categoria e por mês, tudo com SQL
   ▼
gerar_relatorio      desenha o relatório em PDF (3 páginas) com o que o SQL calculou
   ▼
envio_email          (opcional) envia o PDF por e-mail
   ▼
relatorio_pipeline   relatório técnico da execução, em txt
   ▼
salvar_resultados    move tudo para SAIDA<data-hora>/
```

Cada etapa devolve um dicionário com `status` (`OK` ou `ERRO`), os dados e a lista de falhas. Se uma etapa essencial
falha, o pipeline gera o relatório técnico, avisa por e-mail (se estiver configurado), guarda o que já foi gerado na
pasta `SAIDA` e encerra com código `1`.

## Modelo de dados (DER)

Um vendedor faz várias vendas, e um produto aparece em várias vendas. É um modelo estrela: a tabela de fatos
(`vendas`) no meio e as dimensões (`vendedores` e `produtos`) ao redor.

```
 vendedores                    vendas                      produtos
 ------------                  ------------------          ------------
 vendedor_id (PK)  1 ----< N   id (PK)                N >---- 1  produto_id (PK)
 nome                          vendedor_id (FK)                   nome
 regiao                        produto_id  (FK)                   categoria
                               data                               preco_sugerido
                               quantidade
                               valor_unitario
```

O mesmo diagrama em Mermaid:

```mermaid
erDiagram
    VENDEDORES ||--o{ VENDAS : faz
    PRODUTOS   ||--o{ VENDAS : "aparece em"
    VENDEDORES {
        text vendedor_id PK
        text nome
        text regiao
    }
    PRODUTOS {
        text produto_id PK
        text nome
        text categoria
        real preco_sugerido
    }
    VENDAS {
        integer id PK
        text vendedor_id FK
        text produto_id FK
        text data
        integer quantidade
        real valor_unitario
    }
```

### Dicionário de dados

| Tabela | Coluna | Tipo | Significado |
|---|---|---|---|
| `vendedores` | `vendedor_id` | TEXT (PK) | código do vendedor (`V001`...) |
| | `nome` | TEXT | nome do vendedor |
| | `regiao` | TEXT | região de atuação (Norte, Sul, Sudeste, Centro-Oeste) |
| `produtos` | `produto_id` | TEXT (PK) | código do produto (`P001`...) |
| | `nome` | TEXT | nome do produto |
| | `categoria` | TEXT | Eletrônicos, Periféricos ou Acessórios |
| | `preco_sugerido` | REAL | preço de tabela, em reais |
| `vendas` | `id` | INTEGER (PK) | número da venda, gerado pelo próprio SQLite |
| | `vendedor_id` | TEXT (FK) | vendedor que fez a venda |
| | `produto_id` | TEXT (FK) | produto vendido |
| | `data` | TEXT | data da venda, no formato `AAAA-MM-DD` |
| | `quantidade` | INTEGER | unidades vendidas |
| | `valor_unitario` | REAL | preço de cada unidade nessa venda, em reais |

O faturamento de uma venda **não é uma coluna**: é `quantidade * valor_unitario`, calculado nas consultas.

As chaves estrangeiras são conferidas de verdade: o `PRAGMA foreign_keys = ON` é executado em toda conexão (o SQLite
vem com isso desligado). Uma venda de um vendedor que não existe é recusada com `FOREIGN KEY constraint failed`.

Dados de exemplo: **100 vendas** (de 2026-01-01 a 2026-03-31), **12 vendedores** e **20 produtos**.

## Estrutura do projeto

```
vitrine/
├── Vitrine.exe                 programa com janela (Windows)
├── scripts/
│   ├── main.py                 orquestra o fluxo, configura o logger e finaliza
│   ├── conexao_banco.py        abre a conexão e liga as chaves estrangeiras
│   ├── criar_banco.py          cria as tabelas e insere os dados
│   ├── dados_exemplo.py        os dados de exemplo (listas de tuplas)
│   ├── juntar_tabelas.py       o JOIN das três tabelas
│   ├── gerar_insights.py       as consultas dos insights
│   ├── gerar_relatorio.py      desenha o PDF
│   ├── envio_email.py          envia o PDF por e-mail
│   ├── relatorio_pipeline.py   relatório técnico em txt
│   ├── salvar_resultados.py    move os arquivos para a pasta de saída
│   └── conferir.py             confere se as etapas dão os resultados certos
├── SAIDA<data-hora>/           uma pasta nova por execução (criada pelo pipeline)
├── requirements.txt            dependências com versão fixa
├── run_pipeline.sh             roda tudo no Linux, pelo terminal
└── README.md
```

Não é usado ambiente virtual (venv): as dependências são instaladas direto no Python da máquina.

## Instalação

Requisitos: **Python 3.9 ou mais novo** (3.9 é o mínimo do pandas e do matplotlib fixados no `requirements.txt`;
o projeto foi testado no 3.12).

### Windows

Não precisa instalar nada: coloque o `Vitrine.exe` na pasta do projeto (ao lado de `scripts/`) e dê dois cliques. A
primeira abertura demora alguns segundos, porque o programa se descompacta antes de iniciar.

O `.exe` não tem assinatura digital, então o Windows pode mostrar o aviso do SmartScreen ("O Windows protegeu o
computador"): clique em **Mais informações** e depois em **Executar assim mesmo**.

### Linux

Rode `./run_pipeline.sh` (se precisar: `chmod +x run_pipeline.sh`). Ele instala as dependências e faz as perguntas
no terminal.

### Pelo código, em qualquer sistema

Instalando as dependências na mão (depois, rode o `scripts/main.py` como em [Pela linha de comando](#pela-linha-de-comando)):

```
python -m pip install -r requirements.txt
```

No Linux Mint e no Ubuntu recentes o pip pode recusar a instalação fora de um ambiente virtual
(erro `externally-managed-environment`). O `run_pipeline.sh` já usa `--break-system-packages` (opção do pip 23.0.1
em diante); na mão, é só acrescentar essa opção ao comando acima.

## Como usar

### Pela janela do Vitrine (Windows)

1. Abra o `Vitrine.exe`.
2. Se quiser, ligue os logs de debug e/ou o aviso por e-mail (e-mail que **recebe**, e-mail que **envia** e a senha,
   que fica oculta).
3. Clique em **Executar pipeline** e acompanhe o log. Ao terminar, os botões **Abrir relatório (PDF)** e
   **Abrir pasta de saída** levam direto ao resultado.

A janela mostra o modelo de dados (as três tabelas e as relações), tem modo escuro (botão no canto superior direito)
e uma ajuda (botão **?** ou tecla F1).

### Pelo terminal (Linux)

Rode `./run_pipeline.sh` e responda:

1. se quer ligar os logs de debug (`s`/`N`);
2. o e-mail que vai **receber** o relatório (Enter para não enviar);
3. se informou o destinatário: o e-mail que vai **enviar** e a senha (que não aparece na tela).

### Pela linha de comando

```
python scripts/main.py
python scripts/main.py -v
python scripts/main.py -email_destino chefe@exemplo.com -email_remetente eu@exemplo.com
```

| Argumento | Obrigatório | O que faz |
|---|---|---|
| `-v` | não | liga os logs de debug (mais detalhados) |
| `-email_destino` | não | e-mail que recebe o relatório |
| `-email_remetente` | não | e-mail que envia o relatório |

O e-mail só é enviado se **os dois** e-mails forem informados. A senha **nunca** vai por argumento (ficaria visível no
histórico do terminal e na lista de processos): ela vem da variável de ambiente `EMAIL_SENHA`.

Rode sempre a partir da **raiz do projeto**: o banco, o log e a pasta `SAIDA` são criados no diretório atual.
O `Vitrine.exe` e o `run_pipeline.sh` já fazem isso sozinhos.

O código de saída é `0` quando o pipeline termina (mesmo que o envio do e-mail tenha falhado) e `1` quando uma etapa
essencial falha. A janela do Vitrine e o `run_pipeline.sh` usam esse código para avisar quando o pipeline falhou.

## O que sai na pasta SAIDA

Cada execução cria uma pasta `SAIDA<ano-mês-dia_hora-minuto-segundo>/` com:

| Arquivo | O que é |
|---|---|
| `relatorio_vendas_<data-hora>.pdf` | o relatório: KPIs e insights, dois gráficos e dois rankings (3 páginas) |
| `tabela_joinada_<data-hora>.csv` | a tabela das três tabelas juntas, uma linha por venda |
| `loja_<data-hora>.db` | o banco SQLite (inclui a view `vendas_completa`) |
| `relatorio_pipeline_<data-hora>.txt` | relatório técnico: linhas por tabela, KPIs, arquivos gerados, e-mail, falhas e tempo |
| `pipeline_log_<data-hora>.txt` | log da execução (nível INFO; com `-v`, também DEBUG) |

O banco pode ser aberto em qualquer visualizador de SQLite. Mesmo quando o pipeline falha, o relatório técnico e o log
são salvos na pasta `SAIDA`.

## Envio por e-mail

- É **opcional**. Sem os dois e-mails informados, nada é enviado e o relatório técnico registra
  `E-mail: não configurado`.
- Em caso de **sucesso**, o e-mail leva só o PDF do relatório em anexo (a tabela joinada e o banco ficam na `SAIDA`).
- Em caso de **falha** de uma etapa essencial, o e-mail leva o relatório técnico e o log em anexo, como no projeto 2.
- O servidor padrão é o Gmail (`smtp.gmail.com`, porta 587); para outro provedor, troque as duas constantes no topo
  do `envio_email.py`.
- No Gmail, em geral é preciso uma **senha de app** (com a verificação em duas etapas ligada); a senha normal costuma
  ser recusada.
- Falha no envio **não derruba o pipeline**: o erro vai para o log e para o relatório técnico, e a execução termina
  normalmente.

Para definir a senha sem usar a janela nem o menu:

| Sistema | Comando |
|---|---|
| Linux | `export EMAIL_SENHA="sua-senha-de-app"` |
| Windows (cmd) | `set EMAIL_SENHA=sua-senha-de-app` |
| Windows (PowerShell) | `$env:EMAIL_SENHA="sua-senha-de-app"` |

## Os insights e as consultas SQL

Todas as consultas rodam sobre a view `vendas_completa`, que é o JOIN das três tabelas com uma coluna `total`
(`quantidade * valor_unitario`). A view é criada pelo `gerar_insights.py` e fica gravada no banco.

| Insight | Como é calculado |
|---|---|
| Faturamento total | `SUM(total)` |
| Ticket médio | `AVG(total)` (média do valor de cada linha de venda) |
| Total de vendas | `COUNT(*)` |
| Unidades vendidas | `SUM(quantidade)` |
| Top 5 produtos | `GROUP BY produto ORDER BY SUM(total) DESC LIMIT 5` |
| Top 3 vendedores | `GROUP BY vendedor ORDER BY SUM(total) DESC LIMIT 3` |
| Vendas por categoria | `GROUP BY categoria`, com `SUM(total)` |
| Vendas por mês | `strftime('%Y-%m', data)` com `GROUP BY` e `SUM(total)` |
| Produto mais vendido | o de maior **`SUM(quantidade)`** (unidades), e não o de mais linhas de venda |
| Categoria dominante | a de maior **`SUM(total)`** (faturamento) |
| Mês de pico | o mês de maior **`SUM(total)`** (faturamento) |

Com os dados de exemplo: faturamento total de R$ 449.516,31, ticket médio de R$ 4.495,16, 544 unidades vendidas,
produto mais vendido Monitor 27 pol, categoria dominante Eletrônicos e mês de pico janeiro de 2026.

## Os módulos

| Módulo | Função principal | O que faz |
|---|---|---|
| `main.py` | `main()` | orquestra o fluxo, trata os argumentos e configura o logger; `_finalizar()` move os arquivos para `SAIDA`; `_encerrar_com_erro()` encerra com relatório técnico e aviso |
| `conexao_banco.py` | `conectar_banco()` | abre a conexão e liga as chaves estrangeiras |
| `criar_banco.py` | `criando_banco()` | apaga e recria as tabelas e insere os dados de exemplo |
| `dados_exemplo.py` | (listas `VENDEDORES`, `PRODUTOS`, `VENDAS`) | os dados, em listas de tuplas |
| `juntar_tabelas.py` | `juntando_tabelas()` | `INNER JOIN` das três tabelas, devolve um DataFrame |
| `gerar_insights.py` | `gerando_insights()` | cria a view e calcula os KPIs, rankings, totais e insights |
| `gerar_relatorio.py` | `criar_relatorio()` | desenha o PDF com os gráficos e as tabelas |
| `envio_email.py` | `envio_email()` | envia o e-mail com anexos (`smtplib`) |
| `relatorio_pipeline.py` | `relatorio_pipeline()` | gera o relatório técnico em txt |
| `salvar_resultados.py` | `salvar_varios_resultados()` | move os arquivos gerados para a pasta de saída |
| `conferir.py` | `main()` | confere as etapas contra resultados conhecidos |

### Padrões usados no código

- **Retorno padronizado:** cada etapa devolve um dicionário com `status` (`OK` ou `ERRO`), os dados e a lista de
  falhas.
- **Falhas:** sempre no formato `{"arquivo", "funcao", "motivo"}`.
- **Logger injetado:** o `main.py` cria o logger e atribui a cada módulo (`modulo.logger = logger`).
- **Log em dois lugares:** o logger grava no arquivo da execução e também escreve no console; é isso que a janela
  do Vitrine e o `run_pipeline.sh` mostram ao vivo.
- **Conexão com o banco:** quem abre fecha, sempre em `try/finally`. Cada função abre a **própria** conexão.
- **Sem paralelismo:** as etapas dependem uma da outra (o JOIN precisa do banco, os insights precisam do JOIN, o PDF
  precisa dos insights) e o volume de dados é pequeno, então rodar em sequência é mais simples e igualmente rápido.
- Sem tipagem e sem bibliotecas além das do `requirements.txt` (o `sqlite3` já vem com o Python).

## Decisões de projeto

- **Janela própria em vez de menu de terminal:** quem usa o Vitrine não precisa abrir terminal nem instalar Python. A
  janela só escolhe as opções e chama o `main.py`; a lógica do pipeline continua toda em `scripts/`.
- **O relatório em PDF é o produto.** A tabela joinada fica salva na `SAIDA` (CSV) mas não vai anexada ao e-mail.
- **Criação em vez de extração:** o banco é montado a partir de listas no `dados_exemplo.py`, e não lido dos PDFs.
- **Chaves de texto (`V001`, `P013`)**, iguais às dos PDFs: por isso `TEXT PRIMARY KEY`, e não `INTEGER`.
- **View `vendas_completa`:** monta o JOIN e a coluna `total` uma vez, e todas as consultas dos insights partem dela.
- **Gráfico por mês, e não por dia:** com um dia por barra, as datas do eixo ficavam sobrepostas e ilegíveis.
- **Sem CRUD e sem abrir outro banco:** o escopo é criar, juntar, calcular e reportar.

## Testes

```
python scripts/conferir.py
```

O `conferir.py` roda as etapas (banco, JOIN, insights e PDF) e compara com os valores certos dos dados de exemplo.
Ele também roda os insights num banco com **dados alterados** (500 unidades de um produto barato e uma venda de alto
valor), onde os vencedores mudam. Isso importa porque uma consulta com a lógica errada, como ordenar pelo `COUNT(*)` em
vez de pelo `SUM(quantidade)`, pode acertar nos dados de exemplo por coincidência e errar nos outros.

Saída esperada: `24 ok, 0 com erro, 0 pendente(s)`.

## Limitações e ideias para o futuro

- **Os dados estão no código** (`dados_exemplo.py`). Para usar outros dados, é preciso trocar as listas.
- **Gmail por padrão** no envio de e-mail; o envio real depende de uma senha de app.
- **A view é gravada no banco:** a função `gerando_insights` escreve nele, então não rodaria em um banco aberto como
  somente leitura.
- **`INNER JOIN`:** uma venda sem vendedor ou produto correspondente não apareceria na tabela joinada. Com as chaves
  estrangeiras ligadas isso não acontece neste banco.
- **Ticket médio por linha de venda:** a média é calculada sobre cada linha da tabela `vendas`, e não por pedido (os
  dados não têm número de pedido).

Ideias futuras:

- Filtro por período na linha de comando (por exemplo, `-inicio` e `-fim`).
- Ler os dados dos PDFs de exemplo (com o extrator do projeto 1) em vez de usar as listas.
- Exportar também em Excel.
- Gráfico de vendas por região.


## Sobre o executável (Vitrine.exe)

- Foi gerado com **PyInstaller** (modo arquivo único, sem console) a partir do Python 3.12, com as versões do
  `requirements.txt` e **numpy 1.26.4**. Uma primeira versão de outro projeto, compilada com numpy 2.5.5, falhou no
  Windows (`DLL load failed` ao importar o numpy); com o 1.26.4 funcionou, por isso essa versão é a usada aqui.
- O `.exe` carrega uma cópia dos módulos de `scripts/`, mas **usa os arquivos da pasta `scripts/` quando ela existe**:
  ajustar um módulo não exige recompilar. A cópia embutida só entra se a pasta faltar. Biblioteca nova, essa sim,
  exigiria recompilar.
- O pipeline roda num processo à parte (o próprio `.exe` se chama de novo no modo `--pipeline`), por isso a janela não
  trava e o botão **Cancelar** funciona. Os gráficos do PDF são desenhados em segundo plano (`MPLBACKEND=Agg`), sem
  abrir janela nenhuma.
- A pasta `SAIDA...` é criada **ao lado do `.exe`**, e os scripts também são procurados ali.

## Problemas comuns

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| O Windows barra o `Vitrine.exe` ("O Windows protegeu o computador") | o programa não tem assinatura digital | **Mais informações** → **Executar assim mesmo** |
| `[ERRO]` no `conferir.py` | uma etapa não dá o resultado esperado | a mensagem mostra o que veio e o que era esperado; veja a docstring da função correspondente |
| `FOREIGN KEY constraint failed` | venda de vendedor ou produto que não existe | confira os códigos em `dados_exemplo.py` |
| `foreign key mismatch` | a `FOREIGN KEY` aponta para uma coluna que não existe | confira o nome da coluna no `REFERENCES` |
| `datatype mismatch` | código em texto numa coluna `INTEGER PRIMARY KEY` | use `TEXT PRIMARY KEY` |
| `Aviso: não foi possível enviar o e-mail` | falta a `EMAIL_SENHA`, senha recusada ou sem internet | veja o log; no Gmail, use uma senha de app |
| `O pipeline terminou com erro` | uma etapa essencial falhou | abra o relatório técnico e o log na pasta `SAIDA` mais recente |
| Erro `externally-managed-environment` | o pip recusa instalar fora de venv no Linux | use `--break-system-packages` (o `run_pipeline.sh` já faz isso) |

## Versões testadas

`requirements.txt`:

```
pandas==2.2.2
matplotlib==3.9.4
reportlab==4.4.10
```

| Pacote | Para que serve |
|---|---|
| pandas | ler o resultado das consultas SQL em DataFrames |
| matplotlib | os gráficos do relatório |
| reportlab | montar o PDF |


Testado com Python 3.12 no Linux. O envio de e-mail foi testado com um servidor SMTP simulado, e o envio real pelo
Gmail **não** foi testado. O `Vitrine.exe` foi compilado com PyInstaller (Python 3.12, pandas 2.2.2, numpy 1.26.4,
matplotlib 3.9.4, reportlab 4.4.10); a janela e o pipeline foram testados no Linux e o `.exe`, no Windows e no Wine (Windows
emulado).


### NOTAS RELEVANTES DO DESENVOLVEDOR

Diferente dos outros projetos, este exemplar é uma exposição do meu primeiro contato com SQLite,
por isso o "conferir.py" e o "dados_exemplo". 

Esse projeto foi arquitetado por mim com a ajuda da Inteligencia Artificial para:

- **Estudar, aprimorar e entender na prática como o SQLite funciona;
- **Correções de bugs, com revisão e debugados manualmente por mim**; 
- **Automatização de tarefas simples**, como implementação de loggers e processos padrões;
- **Documentação**;
- **Adições experimentais**, como build em '.exe' com interface em Tkinter e '.sh' para suporte ao Linux.