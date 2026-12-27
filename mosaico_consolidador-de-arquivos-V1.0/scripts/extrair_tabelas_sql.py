import os
import sqlite3
from typing import List, Dict, Any
from logging import Logger
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd

logger: Logger | None = None


def extrator_sql(arquivos: List[str], num_trabalhadores: int = 4) -> Dict[str, Any]:
    """
    Percorre cada arquivo .db (SQLite),
    extrai todas as tabelas e retorna tuplas (nome, DataFrame).

    Um arquivo não depende do outro (cada um abre sua própria conexão
    sqlite3), então extrai todos em paralelo.
    """

    lista_sucessos = []
    lista_falhas = []

    logger.debug("Extraindo tabelas de %d arquivo(s) SQL, com %d trabalhador(es).", len(arquivos), num_trabalhadores)

    with ThreadPoolExecutor(max_workers=num_trabalhadores) as executor:
        futuros = {
            executor.submit(_extrair_tabelas_banco, arquivo): arquivo
            for arquivo in arquivos
        }

        for futuro in as_completed(futuros):
            resultado = futuro.result()
            lista_sucessos.extend(resultado["tuplas"])
            lista_falhas.extend(resultado["falhas"])

    if len(lista_falhas) == len(arquivos):
        logger.critical("Todos os arquivos SQL falharam na extração.")
        return {"status": "ERRO", "arquivos_sql": [], "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos_sql": lista_sucessos,
        "lista_falhas": lista_falhas
    }


def _extrair_tabelas_banco(arquivo: str) -> Dict[str, Any]:
    """

    Extrai todas as tabelas de UM banco SQLite, devolvendo as
    próprias tuplas (nome, DataFrame) e falhas — não mexe em nenhuma
    lista compartilhada, cada arquivo abre e fecha sua própria conexão.

    """

    tuplas = []
    falhas = []

    if not os.path.exists(arquivo):
        logger.error("O arquivo %s não foi encontrado.", arquivo)
        falhas.append({
            "arquivo": arquivo,
            "funcao": "extrator_sql",
            "motivo": "Arquivo não encontrado."
        })
        return {"tuplas": tuplas, "falhas": falhas}

    conn = None
    try:
        conn = sqlite3.connect(arquivo)
        tabelas = pd.read_sql(
            "SELECT name FROM sqlite_master WHERE type='table';", conn
        )
        logger.debug("Tabelas encontradas em %s: %s", arquivo, tabelas["name"].tolist())

        for tabela in tabelas["name"].tolist():
            try:
                df = pd.read_sql(f"SELECT * FROM {tabela};", conn)
                nome = f"{os.path.basename(arquivo)}_{tabela}"
                tuplas.append((nome, df))
                logger.debug("Tabela %s de %s: %d linha(s) x %d coluna(s).", tabela, arquivo, *df.shape)
            except Exception as e:
                logger.error("Erro ao ler a tabela %s de %s: %s", tabela, arquivo, e)
                falhas.append({
                    "arquivo": arquivo,
                    "funcao": "extrator_sql",
                    "tabela": tabela,
                    "motivo": str(e)
                })

        logger.info("Extração concluída: %s", arquivo)

    except Exception as e:
        logger.error("Erro ao abrir %s: %s", arquivo, e)
        falhas.append({
            "arquivo": arquivo,
            "funcao": "extrator_sql",
            "motivo": str(e)
        })

    finally:
        if conn is not None:
            conn.close()

    return {"tuplas": tuplas, "falhas": falhas}
