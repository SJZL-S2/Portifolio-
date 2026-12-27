import os
import time
import sqlite3
from typing import List, Dict, Any
from logging import Logger
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd

logger: Logger | None = None


def abrindo_sql(arquivos: List[str], num_trabalhadores: int = 4) -> Dict[str, Any]:
    """
    Função que abre unicamente os arquivos SQL (SQLite),
    validando e armazenando arquivos válidos e inválidos.

    Um arquivo não depende do outro, então abre todos em paralelo.
    """

    lista_sucessos = []
    lista_falhas = []

    logger.debug("Abrindo %d arquivo(s) SQL, com %d trabalhador(es).", len(arquivos), num_trabalhadores)

    with ThreadPoolExecutor(max_workers=num_trabalhadores) as executor:
        futuros = {executor.submit(_validando_sql, arquivo): arquivo for arquivo in arquivos}

        for futuro in as_completed(futuros):
            info = futuro.result()
            if info["status"] != "OK":
                lista_falhas.append(info["falha"])
            else:
                lista_sucessos.append(info["dados"])

    if len(lista_falhas) == len(arquivos):
        logger.critical("Todos os arquivos SQL falharam.")
        return {"status": "ERRO", "arquivos_sql": [], "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos_sql": lista_sucessos,
        "lista_falhas": lista_falhas
    }


def _validando_sql(arquivo: str, max_tentativas: int = 3) -> Dict[str, Any]:
    """
    Esta função abre um arquivo SQL (SQLite) por vez,
    retornando a lista dos arquivos válidos e inválidos
    para a função principal.
    Aqui só valida a conexão, sem extrair tabelas.
    """

    if not os.path.exists(arquivo):
        logger.error("O arquivo %s não foi encontrado.", arquivo)
        falha = {
            "arquivo": arquivo,
            "funcao": "_validando_sql",
            "tipo": "sql",
            "motivo": "Arquivo não encontrado."
        }
        return {"status": "ERRO", "falha": falha}

    for tentativa in range(max_tentativas):
        conn = None
        logger.debug("Tentativa %d de %d para abrir %s.", tentativa + 1, max_tentativas, arquivo)
        try:
            # abre conexão com o arquivo .db
            conn = sqlite3.connect(arquivo)

            try:
                tabelas = pd.read_sql(
                    "SELECT name FROM sqlite_master WHERE type='table';", conn
                )
                logger.info("O arquivo %s foi aberto com sucesso.", arquivo)
                logger.debug("Tabelas encontradas em %s: %s", arquivo, tabelas["name"].tolist())
                return {"status": "OK", "dados": arquivo}

            except pd.io.sql.DatabaseError as e:
                logger.error("Erro ao ler dados do banco %s: %s", arquivo, e)
                falha = {
                    "arquivo": arquivo,
                    "funcao": "_validando_sql",
                    "tipo": "sql",
                    "motivo": str(e)
                }
                return {"status": "ERRO", "falha": falha}

        except PermissionError as e:
            if tentativa < max_tentativas - 1:
                logger.warning("O arquivo %s está em uso. Tentativa %d/%d.", arquivo, tentativa + 1, max_tentativas)
                time.sleep(5)
            else:
                logger.error("Não foi possível acessar o arquivo %s.", arquivo)
                falha = {
                    "arquivo": arquivo,
                    "funcao": "_validando_sql",
                    "tipo": "sql",
                    "motivo": str(e)
                }
                return {"status": "ERRO", "falha": falha}

        except Exception as e:
            logger.error("Erro inesperado ao abrir %s: %s", arquivo, e)
            falha = {
                "arquivo": arquivo,
                "funcao": "_validando_sql",
                "tipo": "sql",
                "motivo": str(e)
            }
            return {"status": "ERRO", "falha": falha}

        finally:
            if conn is not None:
                conn.close()
