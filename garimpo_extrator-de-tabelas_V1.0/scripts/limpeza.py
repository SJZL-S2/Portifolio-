import pandas as pd
from concurrent.futures import ThreadPoolExecutor

logger = None


def limpando_tabelas(tabelas, max_operacoes=4):
    """

    Recebe o dicionário {nome_da_tabela: DataFrame} e limpa as
    tabelas em paralelo, porque uma não depende da outra. O try/except
    fica dentro de cada tarefa: uma tabela com problema não derruba as
    outras.

    """

    tabelas_limpas = {}
    resultados = {}
    lista_falhas = []

    with ThreadPoolExecutor(max_workers=max_operacoes) as executor:
        retornos = list(executor.map(_limpando_tabela, list(tabelas.items())))

    for retorno in retornos:
        if retorno["falha"]:
            lista_falhas.append(retorno["falha"])
        else:
            tabelas_limpas[retorno["nome"]] = retorno["resultado"]["df_limpo"]
            resultados[retorno["nome"]] = retorno["resultado"]

    if len(tabelas_limpas) == 0:
        logger.critical("Nenhuma tabela foi limpa com sucesso.")
        return {"status": "ERRO", "tabelas": {}, "resultados": {}, "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "tabelas": tabelas_limpas,
        "resultados": resultados,
        "lista_falhas": lista_falhas,
        }


def _limpando_tabela(item):
    """

    Limpa UMA tabela e devolve o próprio resultado, sem mexer em nada
    compartilhado com as outras threads: quem junta os resultados é a
    thread principal.

    """

    nome, df = item

    try:
        resultado = limpeza_dataframe(df)
        logger.info("Tabela '%s' limpa: %d linha(s) x %d coluna(s).", nome, *resultado["df_limpo"].shape)
        return {"nome": nome, "resultado": resultado, "falha": None}
    except Exception as e:
        logger.error("Não foi possível limpar a tabela '%s': %s", nome, e)
        falha = {"arquivo": nome, "funcao": "limpeza", "motivo": str(e)}
        return {"nome": nome, "resultado": None, "falha": falha}


def limpeza_dataframe(df):
    """

    Recebe UM DataFrame direto.

    Trata duplicatas, colunas numéricas e valores nulos, nessa ordem.
    
    """

    resultado_dup = _remocao_duplicatas(df)
    logger.info("Remoção de duplicatas completa. Duplicatas removidas: %d", resultado_dup['duplicatas_removidas'])

    resultado_num = _convertendo_numericas(resultado_dup["df"])
    logger.info("Conversão numérica completa. Colunas convertidas: %s", resultado_num['col_convertidas'])

    resultado_nulos = _tratando_nulos(resultado_num["df"])
    logger.info("Substituição de nulos completa. Colunas tratadas: %s", resultado_nulos['col_nulos'])

    return {
        "status": "OK",
        "df_limpo": resultado_nulos["df"],
        "info_duplicatas": resultado_dup,
        "info_numericas": resultado_num,
        "info_nulos": resultado_nulos,
    }


def _remocao_duplicatas(df):
    """

    Detecta linhas duplicadas, informa quantas encontrou
    e devolve o DataFrame já sem elas.

    """

    mascara_duplicadas = df.duplicated(keep="first")

    contagem = int(mascara_duplicadas.sum())

    if contagem > 0:
        logger.info("%d linha(s) duplicada(s) encontrada(s) e removida(s).", contagem)
    else:
        logger.info("Nenhuma linha duplicada encontrada.")

    df_limpo = df.drop_duplicates(keep="first")

    return {
        "df": df_limpo,
        "registros": int(len(df_limpo)),
        "duplicatas_removidas": contagem,
    }


def _convertendo_numericas(df):
    """

    Converte pra número as colunas em que TODO valor preenchido é um
    número. O dado extraído de PDF chega todo como texto, e sem essa
    conversão o Excel guardaria os números como texto e a ferramenta
    de análise não conseguiria somar.

    Duas proteções:
    - Coluna com zero à esquerda ("007") fica como texto: virar 7
      estragaria um código ou ID.
    - Inteiro com valor vazio vira decimal no pandas (3 -> 3.0), e
      "3.0" não bate com "3" na relação entre as tabelas. Por isso
      esses casos viram Int64, que aceita vazio e continua inteiro.

    """

    df = df.copy()
    col_convertidas = []

    for coluna in df.columns:
        serie = df[coluna]
        validos = serie.dropna()

        if validos.empty:
            continue

        if pd.api.types.is_numeric_dtype(serie):
            numerica = serie
        else:
            if validos.astype(str).str.match(r"^0\d").any():
                logger.debug("Coluna '%s' tem zero à esquerda, continua como texto.", coluna)
                continue

            numerica = pd.to_numeric(serie, errors="coerce")
            if numerica.notna().sum() != len(validos):
                continue

        if pd.api.types.is_float_dtype(numerica) and (numerica.dropna() % 1 == 0).all():
            numerica = numerica.astype("Int64")

        if numerica.dtype != serie.dtype:
            df[coluna] = numerica
            col_convertidas.append(coluna)

    return {
        "df": df,
        "col_convertidas": col_convertidas,
    }


def _tratando_nulos(df):
    """

    Identifica colunas de TEXTO com valor nulo e substitui por
    "Não Informado". Coluna numérica com nulo fica como está (vazia):
    escrever texto numa coluna de números faria a ferramenta de
    análise ler a coluna inteira como texto.

    """

    df = df.copy()
    colunas_com_nulo = df.columns[df.isna().any()].tolist()
    col_nulos = [c for c in colunas_com_nulo if not pd.api.types.is_numeric_dtype(df[c])]
    col_numericas_mantidas = [c for c in colunas_com_nulo if c not in col_nulos]

    if col_nulos:
        logger.info("Valores nulos encontrados nas colunas de texto: %s", col_nulos)
        for coluna in col_nulos:
            df[coluna] = df[coluna].fillna("Não Informado")
    else:
        logger.info("Nenhum valor nulo encontrado em colunas de texto.")

    if col_numericas_mantidas:
        logger.info("Colunas numéricas com nulo mantidas vazias: %s", col_numericas_mantidas)

    return {
        "df": df,
        "col_nulos": col_nulos,
        "col_numericas_mantidas": col_numericas_mantidas,
        "substituido": bool(col_nulos),
    }
