import abrir_csv
import abrir_pdf
import abrir_sql

import os
from concurrent.futures import ThreadPoolExecutor, as_completed

logger = None


def identificando_arquivos(arquivos, max_operacoes=4):
    """

    Recebe uma lista de arquivos do main
    para identificar a ext e distribuir cada grupo
    para os abridores, que devolvem tuplas: "(nome, df)"

    """

    logger.info("Identificando %d arquivo(s)...", len(arquivos))

    agrupados = _agrupando_arquivos(arquivos)
    lista_falhas = agrupados["lista_falhas"]

    lista_sucessos, falhas_abertura = _enviando_para_abridores(agrupados["grupos"], max_operacoes)
    lista_falhas.extend(falhas_abertura)

    logger.info("Coleta concluída: %d tabela(s) aberta(s) e %d falha(s).", len(lista_sucessos), len(lista_falhas))

    if len(lista_sucessos) == 0:
        logger.critical("Nenhum arquivo foi aberto com sucesso.")
        return {"status": "ERRO", "arquivos": [], "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos": lista_sucessos,
        "lista_falhas": lista_falhas
        }


def _agrupando_arquivos(arquivos):
    """

    Agrupa os arquivos por extensão,
    retornando um dicionário com listas de cada grupo
    e a lista de arquivos de extensão não compatível

    """
    logger.info("Iniciando agrupamento de arquivos...")

    grup_ext = {
        "csv": [],
        "pdf": [],
        "sql": [],
    }
    lista_falhas = []

    for arquivo in arquivos:
        ext = os.path.splitext(arquivo)[1].lower().strip(".")

        if ext == "csv":
            grup_ext["csv"].append(arquivo)
        elif ext == "pdf":
            grup_ext["pdf"].append(arquivo)
        elif ext in ("db", "sqlite", "sqlite3"):
            grup_ext["sql"].append(arquivo)
        else:
            logger.warning("%s Não compatível com o sistema do pipeline.", arquivo)
            falha = {
                "arquivo": arquivo,
                "funcao": "coletar_arquivos",
                "motivo": "Extensão não compatível com o pipeline",
            }
            lista_falhas.append(falha)

    logger.debug(
        "%d arquivo(s) CSV, %d arquivo(s) PDF, %d arquivo(s) SQL e %d não identificado(s)",
        len(grup_ext["csv"]), len(grup_ext["pdf"]), len(grup_ext["sql"]), len(lista_falhas)
        )

    return {"grupos": grup_ext, "lista_falhas": lista_falhas}


def _enviando_para_abridores(grupos, max_operacoes):
    """

    Envia cada grupo para o seu abridor. Os grupos são independentes
    entre si, então cada tipo roda em uma thread. Recebe de volta as
    tuplas de (nome_tabela, dataframe) e as falhas de todos eles.

    """

    logger.info("Enviando os grupos para seus abridores...")

    abridores = {
        "csv": abrir_csv.abrindo_csv,
        "pdf": abrir_pdf.abrindo_pdf,
        "sql": abrir_sql.abrindo_sql,
    }

    lista_sucessos = []
    lista_falhas = []
    tipos_ativos = []

    for tipo, arquivos in grupos.items():
        if not arquivos:
            continue
        if tipo not in abridores:
            logger.warning("Ainda não existe abridor para o tipo '%s'. %d arquivo(s) ignorado(s).", tipo, len(arquivos))
            for arquivo in arquivos:
                lista_falhas.append({
                    "arquivo": arquivo,
                    "funcao": "coletar_arquivos",
                    "motivo": f"Abridor do tipo '{tipo}' ainda não implementado.",
                })
            continue
        tipos_ativos.append(tipo)

    if not tipos_ativos:
        return lista_sucessos, lista_falhas

    with ThreadPoolExecutor(max_workers=len(tipos_ativos)) as executor:
        futuros = {
            executor.submit(abridores[tipo], grupos[tipo], max_operacoes): tipo
            for tipo in tipos_ativos
        }

        for futuro in as_completed(futuros):
            tipo = futuros[futuro]
            try:
                info = futuro.result()
            except Exception as e:
                logger.error("O abridor '%s' quebrou: %s", tipo, e)
                for arquivo in grupos[tipo]:
                    lista_falhas.append({
                        "arquivo": arquivo,
                        "funcao": "coletar_arquivos",
                        "motivo": str(e),
                    })
                continue

            logger.info("Abridor '%s' finalizado com status %s.", tipo, info["status"])
            lista_sucessos.extend(info["arquivos"])
            lista_falhas.extend(info["lista_falhas"])

    return lista_sucessos, lista_falhas
