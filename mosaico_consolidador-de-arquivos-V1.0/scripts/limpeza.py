from typing import List, Dict, Any, Tuple
from logging import Logger
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd

logger: Logger | None = None


def limpando_dataframes(arquivos: List[Tuple[str, pd.DataFrame]], num_trabalhadores: int = 4) -> Dict[str, Any]:
    """

    Recebe uma lista de tuplas (nome, df) e limpa cada uma em paralelo —
    um dataframe não depende do resultado do outro, igual os módulos
    de abertura fazem com os tipos de arquivo.

    """

    lista_sucessos = []
    lista_falhas = []

    logger.debug("Limpando %d dataframe(s), com %d trabalhador(es).", len(arquivos), num_trabalhadores)

    with ThreadPoolExecutor(max_workers=num_trabalhadores) as executor:
        futuros = {executor.submit(limpeza_dataframe, df): nome for nome, df in arquivos}

        for futuro in as_completed(futuros):
            nome = futuros[futuro]
            try:
                resultado = futuro.result()
            except Exception as e:
                logger.error("Falha ao limpar %s: %s", nome, e)
                lista_falhas.append({
                    "arquivo": nome,
                    "funcao": "limpeza_dataframe",
                    "motivo": str(e),
                })
                continue

            lista_sucessos.append((nome, resultado["df_limpo"]))

    if arquivos and len(lista_falhas) == len(arquivos):
        logger.critical("Todos os dataframes falharam na limpeza.")
        return {"status": "ERRO", "arquivos_limpos": [], "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos_limpos": lista_sucessos,
        "lista_falhas": lista_falhas,
    }


def limpeza_dataframe(df):
    """

    Recebe UM DataFrame direto.

    Trata duplicatas e valores nulos, nessa ordem.

    """

    logger.debug("Iniciando limpeza de um dataframe com %d linha(s) x %d coluna(s).", *df.shape)

    resultado_dup = _remocao_duplicatas(df)
    logger.info("Remoção de duplicatas completa. Duplicatas removidas: %d", resultado_dup['duplicatas_removidas'])

    resultado_nulos = _tratando_nulos(resultado_dup["df"])
    logger.info("Substituição de nulos completa. Colunas tratadas: %s", resultado_nulos['col_nulos'])

    return {
        "status": "OK",
        "df_limpo": resultado_nulos["df"],
        "info_duplicatas": resultado_dup,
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


def _tratando_nulos(df):
    """

    Identifica colunas com valor nulo e substitui por "Não Informado".

    """

    if df.isna().any().any():
        col_nulos = df.columns[df.isna().any()].tolist()
        logger.info("Valores nulos encontrados nas colunas: %s", col_nulos)
        df = df.fillna("Não Informado")
    else:
        col_nulos = []
        logger.info("Nenhum valor nulo encontrado.")

    return {
        "df": df,
        "col_nulos": col_nulos,
        "substituido": bool(col_nulos),
    }
