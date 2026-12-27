# Garimpo: extrator de tabelas de vários formatos

O **Garimpo** é um pipeline em Python que lê arquivos **CSV, PDF e SQLite**, extrai as tabelas, faz uma limpeza
básica e entrega **uma tabela por arquivo**, em CSV ou Excel, pronta para uma ferramenta de análise (Power BI,
Excel ou pandas, por exemplo) montar as relações e os relatórios.

No Windows ele vem como um programa com janela (`Garimpo.exe`, sem precisar instalar Python); no Linux, roda pelo
terminal.

O pipeline entrega o dado **cru**: não cria coluna calculada (média, total...) e não formata nada.
Quem transforma dado em decisão visual é a ferramenta de análise (veja os exemplos em [Usando o resultado](#usando-o-resultado)).

## Sumário

- [Garimpo: extrator de tabelas de vários formatos](#garimpo-extrator-de-tabelas-de-vários-formatos)
  - [Sumário](#sumário)
  - [Como funciona](#como-funciona)
  - [Estrutura do projeto](#estrutura-do-projeto)
  - [Instalação](#instalação)
    - [Windows](#windows)
    - [Linux](#linux)
    - [Pelo código, em qualquer sistema](#pelo-código-em-qualquer-sistema)
  - [Como usar](#como-usar)
    - [Pela janela do Garimpo (Windows)](#pela-janela-do-garimpo-windows)
    - [Pelo terminal (Linux)](#pelo-terminal-linux)
    - [Pela linha de comando](#pela-linha-de-comando)
    - [Dados de exemplo](#dados-de-exemplo)
  - [Formatos de entrada](#formatos-de-entrada)
    - [CSV](#csv)
    - [PDF](#pdf)
    - [SQLite (`.db`, `.sqlite`, `.sqlite3`)](#sqlite-db-sqlite-sqlite3)
  - [Como as tabelas são nomeadas](#como-as-tabelas-são-nomeadas)
  - [O que a limpeza faz](#o-que-a-limpeza-faz)
  - [O que sai na pasta SAIDA](#o-que-sai-na-pasta-saida)
  - [Os módulos](#os-módulos)
    - [Padrões usados no código](#padrões-usados-no-código)
  - [Decisões de projeto](#decisões-de-projeto)
  - [Limitações conhecidas e ideias para o futuro](#limitações-conhecidas-e-ideias-para-o-futuro)
    - [Tabela que continua em outra página](#tabela-que-continua-em-outra-página)
    - [Ideia guardada: juntar a tabela que continua, mesmo sem cabeçalho repetido](#ideia-guardada-juntar-a-tabela-que-continua-mesmo-sem-cabeçalho-repetido)
    - [Outras limitações](#outras-limitações)
    - [Ideias para o futuro](#ideias-para-o-futuro)
  - [Sobre o executável (Garimpo.exe)](#sobre-o-executável-garimpoexe)
  - [Problemas comuns](#problemas-comuns)
  - [Versões testadas](#versões-testadas)

---

## Como funciona

```
ENTRADA/                       arquivos .csv, .pdf, .db/.sqlite/.sqlite3
   │
   ▼
coletar_arquivos               agrupa por extensão e manda cada grupo para o seu abridor,
   │                           em paralelo (uma thread por tipo)
   ├── abrir_csv  ─────────┐
   ├── abrir_pdf ──► extrator_pdf ──┤    cada abridor devolve tuplas (nome, DataFrame)
   └── abrir_sql  ─────────┘
   ▼
unir_tabelas                   junta as páginas da mesma tabela e dá o nome final de cada tabela
   ▼
limpeza                        duplicatas, colunas numéricas e nulos, tabela por tabela
   ▼
exportar_tabelas               um arquivo (csv ou excel) por tabela
   ▼
relatorio_pipeline             relatório técnico em txt
   ▼
salvar_resultados              move tudo para SAIDA<data-hora>/
```

Em cada etapa, um arquivo ou tabela com problema **não derruba os outros**: ele vira uma falha registrada
no relatório, e o pipeline segue com o resto.

## Estrutura do projeto

```
garimpo/
├── Garimpo.exe              programa com janela (Windows)
├── ENTRADA/                 coloque aqui os arquivos de entrada
├── SAIDA<data-hora>/        uma pasta nova por execução (criada pelo pipeline)
├── scripts/                 main.py e os demais módulos
├── senhas.txt               (opcional) senhas de PDFs protegidos, uma por linha
├── requirements.txt         dependências com versão fixa
├── run_pipeline.sh          roda tudo no Linux, pelo terminal
└── README.md
```

O `Garimpo.exe` é só uma janela em volta do `main.py`: escolhe os arquivos e as opções, roda o pipeline e mostra o
log ao vivo. Todo o trabalho está em `scripts/`.

Não é usado ambiente virtual (venv): as dependências são instaladas direto no Python da máquina.

## Instalação

### Windows

Não precisa instalar nada: coloque o `Garimpo.exe` na pasta do projeto (ao lado de `ENTRADA/` e `scripts/`) e dê
dois cliques. A primeira abertura demora alguns segundos, porque o programa se descompacta antes de iniciar.

O `.exe` não tem assinatura digital, então o Windows pode mostrar o aviso do SmartScreen ("O Windows protegeu o
computador"): clique em **Mais informações** e depois em **Executar assim mesmo**.

### Linux

Requisitos: **Python 3.9 ou mais novo** (3.9 é o mínimo do pandas fixado no `requirements.txt`; o projeto foi
testado no 3.12).

Rode `./run_pipeline.sh` (se precisar: `chmod +x run_pipeline.sh`). Ele instala as dependências, confere a pasta
`ENTRADA`, mostra os arquivos encontrados e faz as perguntas (formato de exportação e modo debug).

### Pelo código, em qualquer sistema

Instalando as dependências na mão (depois, rode o `scripts/main.py` como em [Pela linha de comando](#pela-linha-de-comando)):

```
python -m pip install -r requirements.txt
```

No Linux Mint e no Ubuntu recentes o pip pode recusar a instalação fora de um ambiente virtual
(erro `externally-managed-environment`). O `run_pipeline.sh` já usa
`--break-system-packages` (opção do pip 23.0.1 em diante); na mão, é só acrescentar essa opção ao comando acima.

## Como usar

### Pela janela do Garimpo (Windows)

1. Coloque os arquivos na pasta `ENTRADA/` (ou use o botão **Adicionar…** para escolher arquivos de outras pastas).
2. Abra o `Garimpo.exe` e marque na lista os arquivos que quer processar.
3. Escolha o formato das tabelas de saída (`CSV` ou `Excel`) e, se quiser, ligue os logs de debug.
4. Clique em **Executar pipeline** e acompanhe o log. Ao terminar, os botões **Abrir relatório** e
   **Abrir pasta de saída** levam direto ao resultado.

A janela tem modo escuro (botão no canto superior direito) e uma ajuda (botão **?** ou tecla F1). O botão
**senhas.txt** abre o arquivo de senhas dos PDFs protegidos.

### Pelo terminal (Linux)

Rode `./run_pipeline.sh`, responda às perguntas (formato de exportação, `csv` ou `excel`, Enter = `csv`; e se
quer ligar os logs de debug, `s`/`N`) e acompanhe o log.

### Pela linha de comando

```
python scripts/main.py -a ENTRADA/vendas.pdf ENTRADA/vendedores.pdf ENTRADA/produtos.pdf -e csv
```

| Argumento | Obrigatório | O que faz |
|---|---|---|
| `-a` | sim | arquivos de entrada (quem decide de onde eles vêm é o Garimpo ou o `run_pipeline.sh`; o `main.py` só recebe a lista) |
| `-e` | não | formato de saída de cada tabela: `csv` (padrão) ou `excel` |
| `-v` | não | liga os logs de debug (mais detalhados) no log da execução |

Rode sempre a partir da **raiz do projeto**: o log, o relatório e a pasta `SAIDA` são criados no diretório
atual, e o `senhas.txt` também é procurado ali. O `Garimpo.exe` e o `run_pipeline.sh` já fazem isso sozinhos.

O código de saída é `0` quando o pipeline termina e `1` quando falha por completo (por exemplo, nenhum
arquivo pôde ser aberto). A janela do Garimpo e o `run_pipeline.sh` usam esse código para avisar quando o
pipeline falhou.

### Dados de exemplo

A pasta `ENTRADA/` já vem com três PDFs fictícios que formam um esquema estrela:

| Arquivo | Tipo | Colunas | Linhas |
|---|---|---|---|
| `vendas.pdf` | fato | vendedor_id, produto_id, data, quantidade, valor_unitario | 100 (em 3 páginas) |
| `vendedores.pdf` | dimensão | vendedor_id, nome, regiao | 12 |
| `produtos.pdf` | dimensão | produto_id, nome, categoria, preco_sugerido | 20 |

Uma execução já feita com esses arquivos está em `SAIDA<data-hora>/`, para você ver o resultado.

## Formatos de entrada

### CSV
- O separador é detectado sozinho (vírgula, ponto e vírgula, tab...). Codificação esperada: UTF-8.
- Tudo é lido como **texto** na entrada. A limpeza converte para número só o que for seguro
  (veja [O que a limpeza faz](#o-que-a-limpeza-faz)), e assim um código como `007` não vira `7`.

### PDF
- A premissa é **uma tabela por página**. Cada página com tabela vira um DataFrame.
- Páginas sem tabela (uma capa, por exemplo) são puladas. Se uma página tiver mais de uma tabela, só a
  primeira é usada, e o log avisa.
- Quando uma tabela ocupa várias páginas **com o mesmo cabeçalho**, as páginas são juntadas numa tabela só.
  Para isso, o PDF precisa repetir o cabeçalho em toda página (veja [Limitações](#limitações-conhecidas-e-ideias-para-o-futuro)).
- PDFs com senha: coloque as senhas possíveis em `senhas.txt` na raiz do projeto, uma por linha.
  O pipeline testa cada uma. A senha que funcionou é usada para ler o PDF.
- PDFs escaneados (imagem) não são lidos: não há OCR neste projeto.

### SQLite (`.db`, `.sqlite`, `.sqlite3`)
- O banco é aberto em **somente leitura**: o pipeline nunca altera o original.
- Cada tabela do banco vira uma tabela do pipeline. Tabelas internas do SQLite (`sqlite_...`) são ignoradas.

## Como as tabelas são nomeadas

O nome de cada tabela final vem do arquivo de origem e vira o nome do arquivo de saída:

| Origem | Nome da tabela |
|---|---|
| `vendas.csv` | `vendas` |
| `vendas.pdf` (1 ou várias páginas com o mesmo cabeçalho) | `vendas` |
| tabela `vendas` dentro de `loja.db` | `vendas` |

Se o mesmo nome aparecer com **colunas diferentes**, o pipeline não junta nem sobrescreve: as estruturas
ficam separadas, com o número da página no nome (`relatorio_p1`, `relatorio_p2`) ou numeradas (`vendas_1`,
`vendas_2`), e o log avisa. Se o mesmo nome aparecer com as **mesmas colunas** em arquivos diferentes
(por exemplo, `vendas.csv` e `vendas.pdf`), as linhas são empilhadas numa tabela só.

## O que a limpeza faz

Aplicada em cada tabela, nesta ordem:

1. **Duplicatas:** linhas totalmente iguais são removidas (fica a primeira).
2. **Colunas numéricas:** a coluna em que todo valor preenchido é número vira número (inteiro ou decimal).
   Isso importa porque o dado de PDF chega todo como texto, e sem a conversão o Excel guardaria os números
   como texto e a ferramenta de análise não conseguiria somar. Duas proteções:
   - coluna com **zero à esquerda** (`007`) continua como texto, para não estragar códigos e IDs;
   - inteiro com valor vazio continua inteiro (`3`, não `3.0`), para a chave bater com a da outra tabela.
3. **Nulos:** em colunas de **texto**, o valor vazio vira `Não Informado`. Em colunas **numéricas**, o vazio
   continua vazio (escrever texto numa coluna de números faria a ferramenta de análise ler a coluna inteira como texto).

Não há colunas novas, cálculos nem formatação. Datas continuam como texto (`2026-01-15`); as ferramentas de análise costumam reconhecer
o formato.

Atenção: se a sua tabela de fatos **não tem um identificador único por linha** (como um número de pedido),
duas vendas idênticas e legítimas parecem duplicatas e uma delas é removida. O relatório técnico informa
quantas duplicatas foram removidas em cada tabela.

## O que sai na pasta SAIDA

Cada execução cria uma pasta `SAIDA<ano-mês-dia_hora-minuto-segundo>/` com:

| Arquivo | O que é |
|---|---|
| `<tabela>_<data-hora>.csv` ou `.xlsx` | uma tabela, uma por arquivo |
| `relatorio_pipeline_<data-hora>.txt` | relatório técnico: tabelas, linhas, duplicatas, colunas convertidas, nulos, falhas e tempo de execução |
| `pipeline_log_<data-hora>.txt` | log da execução (nível INFO; com `-v`, também DEBUG) |

O relatório técnico lista as falhas no formato `Arquivo | falhou em | motivo`. Mesmo quando o pipeline falha por
completo, o relatório e o log são salvos na pasta `SAIDA`.


## Os módulos

| Módulo | Função principal | O que faz |
|---|---|---|
| `main.py` | `main()` | orquestra o fluxo, configura o logger e injeta nos módulos, trata os argumentos; `_finalizar()` move os arquivos para `SAIDA` |
| `coletar_arquivos.py` | `identificando_arquivos()` | identifica os arquivos por extensão e distribui para os abridores, um por tipo, em paralelo |
| `abrir_csv.py` | `abrindo_csv()` | abre CSVs (em paralelo), com nova tentativa se o arquivo estiver em uso |
| `abrir_pdf.py` | `abrindo_pdf()` | valida PDFs, destranca os protegidos com `senhas.txt` e chama o extrator |
| `extrator_pdf.py` | `extrator_pdf()` | extrai a tabela de cada página (em paralelo por arquivo) |
| `abrir_sql.py` | `abrindo_sql()` | abre bancos SQLite em somente leitura e lê as tabelas |
| `unir_tabelas.py` | `unindo_tabelas()` | junta as páginas da mesma tabela e define o nome final (uma tabela por thread) |
| `limpeza.py` | `limpando_tabelas()` | duplicatas, números e nulos (uma tabela por thread) |
| `exportar_tabelas.py` | `exportando_tabelas()` | grava um arquivo por tabela (uma tabela por thread) |
| `relatorio_pipeline.py` | `relatorio_pipeline()` | gera o relatório técnico em txt |
| `salvar_resultados.py` | `salvar_varios_resultados()` | move os arquivos gerados para a pasta de saída |

### Padrões usados no código

- **Retorno padronizado:** cada etapa devolve um dicionário com `status` (`OK`, `PARCIAL` ou `ERRO`), os dados e
  a lista de falhas.
- **Falhas:** sempre no formato `{"arquivo", "funcao", "motivo"}`.
- **Logger injetado:** o `main.py` cria o logger e atribui a cada módulo (`modulo.logger = logger`).
- **Log em dois lugares:** o logger grava no arquivo da execução e também escreve no console; é isso que a janela
  do Garimpo e o `run_pipeline.sh` mostram ao vivo.
- **try/except dentro do loop**, item por item, para um item ruim não parar os outros.
- **Paralelismo:** `ThreadPoolExecutor` para abrir os arquivos (tipos diferentes e arquivos do mesmo tipo ao
  mesmo tempo) e também para unir, limpar e exportar as tabelas, uma tabela por tarefa. Cada thread devolve só o
  próprio resultado e a junção é feita na thread principal; a conexão de cada banco SQLite é aberta dentro da
  própria thread. Onde a ordem importa (unir, limpar e exportar) usa-se `executor.map`, que devolve na ordem em que
  as tarefas foram enviadas; os nomes dos arquivos de saída são definidos antes, na thread principal, para dois
  arquivos nunca ficarem com o mesmo nome. O ganho de velocidade vem principalmente da abertura dos arquivos
  (leitura de disco); nas outras etapas, com tabelas pequenas, ele é pequeno ou nenhum.
- **Nova tentativa** em caso de `PermissionError` (arquivo aberto em outro programa): até 3 tentativas, com
  espera de 5 segundos.
- Sem tipagem e sem bibliotecas além das do `requirements.txt` (o `sqlite3` já vem com o Python).

## Decisões de projeto

- **Uma tabela por arquivo de saída**, e não uma tabela única com tudo junto: ferramentas como o Power BI criam as relações
  entre as tabelas, o que mantém o modelo em estrela e evita repetir o texto de vendedores e produtos em cada
  linha de venda.
- **Dado cru:** sem coluna calculada e sem formatação, porque o relatório visual fica a cargo da ferramenta de análise.
- **Exportação em CSV ou Excel**, sem SQL: as ferramentas de análise leem esses formatos direto.
- **Data e hora no nome de cada arquivo de saída**, e uma pasta `SAIDA` nova por execução, para nunca
  sobrescrever um resultado anterior.
- **Janela própria em vez de menu de terminal:** quem usa o Garimpo não precisa abrir terminal nem instalar Python. A
  janela só escolhe arquivos e opções e chama o `main.py`; a lógica do pipeline continua toda em `scripts/`.
- **Uma tabela por página no PDF:** é a premissa que mantém o extrator simples (veja as limitações abaixo).

## Limitações conhecidas e ideias para o futuro

### Tabela que continua em outra página

**Plano básico (o que o código faz hoje):** o `extrator_pdf` presume **uma tabela por página**.
Cada página com tabela vira um DataFrame, nomeado `arquivo_pN` (ex.: `vendas.pdf_p1`), e o `unir_tabelas` junta
as páginas que têm as mesmas colunas.
Página sem tabela (uma capa, por exemplo) é pulada. Se uma página tiver mais de uma tabela,
só a primeira é usada e o log avisa.

**O que acontece se uma tabela se espalhar por várias páginas sem repetir o cabeçalho:** só a primeira página
tem cabeçalho, então a primeira linha de dado das páginas seguintes vira o nome das colunas e
essa linha some do resultado. Testado: tabela de 100 linhas em 3 páginas → 3 DataFrames,
e as páginas 2 e 3 saem com o cabeçalho errado.

**Contorno, sem mexer no código:** gerar os PDFs com o cabeçalho repetido em toda
página (`repeatRows=1` na `Table` do reportlab). Cada página sai com o cabeçalho certo e o `unir_tabelas` junta
as páginas. É assim que o `vendas.pdf` de exemplo foi gerado. Testado: o resultado final ficou idêntico
ao original.

### Ideia guardada: juntar a tabela que continua, mesmo sem cabeçalho repetido

Foi implementada e testada, mas descartada por ora para manter o projeto simples.
Uma tabela é **continuação** da anterior quando as 5 condições valem juntas:

1. é a primeira tabela da página;
2. já existe um cabeçalho guardado;
3. a tabela anterior chegou perto do **fim da página** dela (`fundo / altura >= LIMITE_FIM_DA_PAGINA`,
   com `LIMITE_FIM_DA_PAGINA = 0.80`): uma tabela só "vaza" para a página seguinte porque o espaço acabou;
4. a tabela anterior estava na página imediatamente anterior;
5. tem o mesmo número de colunas.

Sendo continuação: reaproveita o cabeçalho da primeira página, junta as linhas no mesmo
DataFrame, descarta a primeira linha se ela for igual ao cabeçalho (PDF com cabeçalho repetido) e
**não** exige 2 linhas no mínimo (a última página pode ter só 1 linha de dado).

Detalhes para quem for reimplementar:

- A posição da tabela vem de `pagina.find_tables()` (`.bbox[3]` é o fundo, `.extract()` devolve as linhas);
  o `extract_tables()` não informa posição.
- Medido em PDF do reportlab: continuação de verdade ≈ 0,91 da altura; tabela curta que acaba no meio
  da página ≈ 0,33. Funcionou com margem inferior de 2,5 a 5 cm; com 6 cm a tabela quebrava em pedaços
  (nesse caso é o `LIMITE_FIM_DA_PAGINA` que precisa baixar).
- Comparar a largura da tabela não ajuda: todas saíram com a mesma largura.
- Limitação que sobra: se a tabela A terminar exatamente no fim da página e uma tabela B diferente, com o
  mesmo número de colunas, começar na página seguinte, elas seriam juntadas por engano.

### Outras limitações

- **Valores em formato brasileiro** (`1.234,50`, `R$ 12,90`) não são reconhecidos como número e continuam como
  texto; é preciso converter na ferramenta de análise.
- **Datas** continuam como texto.
- **Sem OCR:** PDF escaneado (imagem) não é lido.
- **CSV** só é lido em UTF-8.
- **Cada tabela no PDF precisa ter bordas** que o pdfplumber reconheça; tabelas sem linhas podem não ser detectadas.

### Ideias para o futuro

- Reconhecer números e datas no formato brasileiro.
- Envio do resultado por e-mail.
- Integrar a leitura de OCRs(PDFs escaneados).

## Sobre o executável (Garimpo.exe)

- Foi gerado com **PyInstaller** (modo arquivo único, sem console) a partir do Python 3.12, com pandas 2.2.2 e
  **numpy 1.26.4**. Uma primeira versão compilada com numpy 2.5.5 falhou no Windows (`DLL load failed` ao importar
  o numpy); com o 1.26.4 funcionou.
- O `.exe` carrega uma cópia dos módulos de `scripts/`, mas **usa os arquivos da pasta `scripts/` quando ela existe**:
  ajustar um módulo não exige recompilar. A cópia embutida só entra se a pasta faltar. Biblioteca nova, essa sim,
  exigiria recompilar.
- O pipeline roda num processo à parte (o próprio `.exe` se chama de novo no modo `--pipeline`), por isso a janela
  não trava e o botão **Cancelar** funciona.
- Pastas e arquivos (`ENTRADA/`, `scripts/`, `senhas.txt`, `SAIDA...`) são sempre procurados **ao lado do `.exe`**.

## Problemas comuns

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `Arquivo não encontrado` no relatório | caminho errado ou arquivo movido | confira o nome e a pasta `ENTRADA` |
| `Permissão de acesso negada` | arquivo aberto em outro programa (Excel, leitor de PDF) | feche o arquivo; o pipeline já tenta 3 vezes antes de desistir |
| PDF protegido aparece como falha | `senhas.txt` ausente ou sem a senha certa | crie `senhas.txt` na raiz com uma senha por linha |
| `Nenhuma tabela encontrada` no log | o PDF não tem tabela com bordas, ou é escaneado | confira o PDF; para escaneado seria preciso OCR |
| `Página N tem X tabelas` no log | a página tem mais de uma tabela | só a primeira é usada; separe as tabelas em páginas diferentes |
| Colunas do PDF com nomes estranhos na página 2 em diante | tabela espalhada em páginas sem cabeçalho repetido | gere o PDF com o cabeçalho repetido em toda página |
| Número saiu como texto na ferramenta de análise | valor em formato brasileiro, ou a coluna tem algum texto no meio | veja a coluna no relatório técnico (colunas convertidas) |
| O Windows barra o `Garimpo.exe` ("O Windows protegeu o computador") | o programa não tem assinatura digital | **Mais informações** → **Executar assim mesmo** |
| A janela diz que a pasta ENTRADA não foi encontrada | o `.exe` está fora da pasta do projeto | mova o `.exe` para a pasta que tem `ENTRADA/` e `scripts/`, ou use o botão **Criar pasta** |
| Erro `externally-managed-environment` | pip recusa instalar fora de venv no Linux | use `--break-system-packages` (o `run_pipeline.sh` já faz isso) |

## Versões testadas

`requirements.txt`:

```
pandas==2.2.2
openpyxl==3.1.5
pypdf==6.17.0
pdfplumber==0.11.10
```


| Pacote | Para que serve |
|---|---|
| pandas | DataFrames, limpeza, leitura de CSV e SQL, exportação |
| pdfplumber | extrair as tabelas dos PDFs |
| pypdf | verificar e destrancar PDFs protegidos |
| openpyxl | gravar a exportação em Excel |

Testado com Python 3.12 no Linux, com as versões do `requirements.txt` e também com pandas 2.3.3 e 3.0.2;
o resultado foi idêntico. O `Garimpo.exe` foi compilado com PyInstaller (Python 3.12, pandas 2.2.2, numpy 1.26.4);
a janela e o pipeline foram testados no Linux e o `.exe`, no Windows e no Wine (Windows emulado).



### NOTAS RELEVANTES DO DESENVOLVEDOR
Esse projeto foi arquitetado por mim, embora tenha utilizado Inteligencia Artificial para:
- **Complementos de ideias e aplicação de boas práticas**, como a forma de extrair e unir as tabelas tabelas em PDF;
- **Correções de bugs, com revisão e validação manual por mim**; 
- **Automatização de tarefas simples**, como implementação de loggers e processos padrões;
- **Documentação**;
- **Adições experimentais**, como build em '.exe' com interface em Tkinter e '.sh' para suporte ao Linux.