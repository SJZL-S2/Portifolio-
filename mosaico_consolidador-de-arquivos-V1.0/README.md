# Mosaico: consolidador de arquivos multiformato

O **Mosaico** é um pipeline em Python que recebe arquivos CSV, Excel, JSON, PDF e SQL
(SQLite), abre e valida cada um, extrai o conteúdo tabular, trata os
dados, consolida tudo numa única planilha Excel formatada, gera um
relatório técnico da execução e, opcionalmente, avisa por e-mail.

No Windows ele vem como um programa com janela (`Mosaico.exe`, sem precisar
instalar Python); no Linux, roda pelo terminal.

Projeto de portfólio, construído do zero, com foco em ser funcional e
demonstrar raciocínio de pipeline de dados de ponta a ponta — não em
arquitetura complexa. Segue direto de um projeto anterior (só PDF);
aqui o mesmo raciocínio foi estendido pra vários formatos de entrada.

---

## Como rodar

**Windows**: dê dois cliques em `Mosaico.exe`. Ele precisa ficar na pasta do
projeto, ao lado de `ENTRADA/` e `scripts/`. A primeira abertura demora alguns
segundos, porque o programa se descompacta antes de iniciar. Como o `.exe` não
tem assinatura digital, o Windows pode mostrar o aviso do SmartScreen: clique em
**Mais informações** e depois em **Executar assim mesmo**.

**Linux**: `bash run_pipeline.sh` — instala as dependências, confere `ENTRADA/`,
faz as perguntas no terminal e chama o `main.py`.

A janela do Mosaico detecta os arquivos de `ENTRADA/` sozinha (e aceita
arquivos de outras pastas pelo botão **Adicionar…**), deixa marcar quais
processar, pergunta o nome da planilha final, se quer logs de debug e o
e-mail de aviso, e monta o comando certo pra chamar o `main.py`. O log da
execução aparece ao vivo na própria janela. Tem modo escuro (botão no canto
superior direito) e uma ajuda (botão **?** ou tecla F1).

**Passo a passo:**

1. Coloque os arquivos (`.csv`, `.xlsx`, `.json`, `.pdf`, `.db`) dentro
   da pasta `ENTRADA/`
2. Abra o `Mosaico.exe` (Windows) ou rode `run_pipeline.sh` (Linux)
3. Marque os arquivos, ajuste as opções (ou deixe o padrão e não envie
   e-mail) e clique em **Executar pipeline**
4. Os resultados aparecem numa pasta nova `SAIDA<data_hora>/`, criada
   a cada execução: a planilha final, o relatório técnico e o log. Ao
   terminar, os botões **Abrir planilha** e **Abrir pasta de saída** levam
   direto ao resultado.

Também dá pra pular o menu e rodar direto pela linha de comando:

```
python scripts/main.py -a caminho/arquivo1.csv caminho/arquivo2.pdf -o nome_da_planilha
```

Argumentos aceitos:

| Argumento            | Obrigatório | Descrição                                                         |
| -------------------- | :----------: | ------------------------------------------------------------------- |
| `-a`               |     sim     | Arquivo(s) de entrada, um ou mais                                   |
| `-o`               |     não     | Nome base da planilha final (padrão:`planilha_final`)            |
| `-v`               |     não     | Ativa logs de debug (mais detalhados)                               |
| `-email_destino`   |     não     | E-mail que recebe o aviso de conclusão                             |
| `-email_remetente` |     não     | E-mail que envia o aviso (senha vem de`EMAIL_SENHA`, veja abaixo) |

⚠️ Rode esse comando sempre a partir da **raiz do projeto** (a pasta
onde estão `ENTRADA/` e `scripts/`), não de dentro de `scripts/` —
os caminhos são relativos à pasta de onde o comando é chamado.

`-a` é sempre obrigatório: quem monta a lista de arquivos (a partir de
`ENTRADA/` e das marcações) é a janela ou o `run_pipeline.sh`, não o `main.py`.

Se quiser mandar o e-mail de aviso rodando o `main.py` direto (sem a
janela), a senha do remetente precisa estar na variável de ambiente
antes de rodar:

```
export EMAIL_SENHA="sua-senha-ou-senha-de-app"
python scripts/main.py -a ... -email_destino x@x.com -email_remetente y@y.com
```

---

## Estrutura do pipeline

```
Mosaico.exe (Windows) / run_pipeline.sh (Linux)
      │  (janela ou menu: escolhe os arquivos, o nome de saída, debug
      │   e e-mail; monta o comando e chama o main.py)
      ▼
ENTRADA/*.csv .xlsx .json .pdf .db
      │
      ▼
abrindo_arquivos.py   → agrupa por tipo e abre cada grupo em paralelo
      │
      ├──► abrir_csv.py / abrir_excel.py / abrir_json.py / abrir_sql.py
      └──► abrir_pdf.py    (valida e desbloqueia PDFs com senha)
      │
      ▼
extraindo_tabelas.py (pdf) / extrair_tabelas_sql.py (sql)
      │  (tabelas → DataFrame, cada arquivo em paralelo)
      ▼
limpeza.py             → remove duplicata, trata valor nulo (em paralelo)
      │
      ▼
formatacao.py          → escreve tudo numa única planilha Excel formatada
      │
      ▼
relatorio_pipeline.py  → gera o relatório técnico (.txt)
      │
      ▼
salvar_resultados.py   → move tudo pra SAIDA<data_hora>/
      │
      ▼
envio_email.py         → avisa por e-mail, se configurado
```

Cada seta representa uma etapa sequencial do pipeline como um todo, mas
dentro de várias dessas etapas os itens (arquivos, tabelas, dataframes)
são processados em paralelo entre si — um arquivo não espera o outro
terminar. A única exceção de propósito é a escrita da planilha final:
todas as abas vão pro mesmo objeto Excel, e escrever nele em paralelo
arriscaria corromper o arquivo.

---

## Decisões de projeto (e o porquê)

**Paralelismo em duas camadas.** Primeiro por tipo de arquivo (csv,
excel, json, pdf, sql rodam ao mesmo tempo), depois por arquivo dentro
de cada tipo (3 csv também rodam entre si ao mesmo tempo). As duas
camadas usam o mesmo limite de "trabalhadores" — pra um projeto desse
porte não pesa, mas o total de threads simultâneas pode multiplicar
nos dois níveis.

**Saída sempre é uma única planilha, sem escolha de formato.**
Diferente do projeto anterior (que deixava escolher entre csv e excel
na saída), aqui o objetivo é sempre consolidar tudo numa aba por
tabela dentro de um único Excel — o objetivo do pipeline é que o produto final 
seja junção de vários formatos de entrada.

**Janela própria em vez de menu de terminal.** Quem usa o Mosaico não
precisa abrir terminal nem instalar Python. A janela só escolhe arquivos e
opções e chama o `main.py`; a lógica do pipeline continua toda em `scripts/`.

**Log fechado antes de mover pra `SAIDA` (só no Windows).** No Windows não
dá pra mover um arquivo que ainda está aberto (`WinError 32`), então o
`main.py` fecha o arquivo de log antes de movê-lo. As poucas linhas depois
desse ponto aparecem só no console/janela. No Linux o mover funciona com o
arquivo aberto, e nada muda.

**Pasta de saída com data no nome (`SAIDA<data_hora>`).**
Cada execução gera sua própria pasta, sem sobrescrever nem
misturar com a execução anterior.

**Senha de e-mail nunca por argumento de linha de comando.** Argumento
de CLI fica visível no histórico do terminal e pra qualquer processo
do sistema (`ps aux`, por exemplo). A senha vem da variável de ambiente
`EMAIL_SENHA` — a janela do Mosaico (campo com a senha oculta) e o
`run_pipeline.sh` pedem ela e injetam só pro processo do pipeline, nunca
gravam em disco.

---

## Padrão de código usado em todos os módulos

- Logger injetado de fora (`logger: Logger | None = None` no topo de
  cada arquivo, preenchido pelo `main.py` antes de qualquer chamada)
- Toda função de processamento devolve
  `{"status": "OK"|"PARCIAL"|"ERRO", "arquivos_<tipo>": [...], "lista_falhas": [...]}`
- Falha sempre registrada como `{"arquivo": ..., "funcao": ..., "motivo": ...}`
- Um arquivo com erro nunca derruba o processamento dos outros (try/except
  por item, dentro do loop)
- Itens independentes entre si (arquivos do mesmo tipo, dataframes,
  tabelas) rodam em paralelo via `ThreadPoolExecutor`, sempre juntando
  o resultado de volta na thread principal — nenhuma thread mexe
  direto numa lista compartilhada
- Funções auxiliares "privadas" começam com `_`

---

## Sobre o executável (Mosaico.exe)

- Foi gerado com **PyInstaller** (modo arquivo único, sem console) a partir do
  Python 3.12, com as versões do `requirements.txt` e **numpy 1.26.4**. Uma
  primeira versão compilada com numpy 2.5.5 falhou no Windows (`DLL load
  failed` ao importar o numpy); com o 1.26.4 funcionou.
- O `.exe` carrega uma cópia dos módulos de `scripts/`, mas **usa os arquivos
  da pasta `scripts/` quando ela existe**: ajustar um módulo não exige
  recompilar. A cópia embutida só entra se a pasta faltar. Biblioteca nova,
  essa sim, exigiria recompilar.
- O pipeline roda num processo à parte (o próprio `.exe` se chama de novo no
  modo `--pipeline`), por isso a janela não trava e o botão **Cancelar**
  funciona.
- Pastas e arquivos (`ENTRADA/`, `scripts/`, `senhas.txt`, `SAIDA...`) são
  sempre procurados **ao lado do `.exe`**.
- A janela e o pipeline foram testados no Linux e o `.exe`, no Windows e no Wine (Windows
  emulado).

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| O Windows barra o `Mosaico.exe` ("O Windows protegeu o computador") | o programa não tem assinatura digital | **Mais informações** → **Executar assim mesmo** |
| A janela diz que a pasta ENTRADA não foi encontrada | o `.exe` está fora da pasta do projeto | mova o `.exe` para a pasta que tem `ENTRADA/` e `scripts/`, ou use o botão **Criar pasta** |
| O e-mail de aviso não é enviado | o envio é por Gmail; com verificação em duas etapas é preciso senha de app | gere uma senha de app e use no lugar da senha normal |

---

## Dependências

```
pip install -r requirements.txt
```

(o `run_pipeline.sh` já faz isso sozinho, e o `Mosaico.exe` já leva tudo
dentro — só precisa rodar manualmente se for usar `python scripts/main.py`
direto)

Sem dependência de sistema operacional além do Python — diferente do
projeto anterior, esse aqui não usa OCR, então não precisa de nada
como o Tesseract instalado.

---

## Próximos passos possíveis (não implementados de propósito)

- Relatório de negócio em PDF por aba (KPIs, gráficos, tabelas).
- Suporte a mais formatos de entrada (ex: `.txt`, `.xml`).
- Servidor SMTP configurável (hoje fixo em Gmail, `smtp.gmail.com:587`,
  nas constantes do `envio_email.py`),
- Assim como no GARIMPO, um identificador e juntor de tabelas contínuas de PDFs.



### NOTAS RELEVANTES DO DESENVOLVEDOR

Esse projeto foi arquitetado por mim, embora tenha utilizado Inteligencia Artificial para:
- **Complementos de ideias e aplicação de boas práticas**, como o sistema de email;
- **Correções de bugs, com revisão e validação manual por mim**; 
- **Automatização de tarefas simples**, como implementação de loggers, tipagem e processos padrões;
- **Documentação**;
- **Adições experimentais**, como build em '.exe' com interface em Tkinter e '.sh' para suporte ao Linux.
