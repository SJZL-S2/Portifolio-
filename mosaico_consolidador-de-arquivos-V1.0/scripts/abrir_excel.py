import os
import time
from typing import List, Dict, Any
from logging import Logger
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd

logger: Logger | None = None


def abrindo_excel(arquivos: List[str], num_trabalhadores: int = 4) -> Dict[str, Any]:
    """
    Função que abre unicamente os arquivos Excel,
    validando e armazenando arquivos válidos e inválidos.

    Um arquivo não depende do outro, então abre todos em paralelo.
    """

    lista_sucessos = []
    lista_falhas = []

    logger.debug("Abrindo %d arquivo(s) Excel, com %d trabalhador(es).", len(arquivos), num_trabalhadores)

    with ThreadPoolExecutor(max_workers=num_trabalhadores) as executor:
        futuros = {executor.submit(_validando_excel, arquivo): arquivo for arquivo in arquivos}

        for futuro in as_completed(futuros):
            info = futuro.result()
            if info["status"] != "OK":
                lista_falhas.append(info["falha"])
            else:
                lista_sucessos.append(info["dados"])

    if len(lista_falhas) == len(arquivos):
        logger.critical("Todos os arquivos Excel falharam.")
        return {"status": "ERRO", "arquivos_excel": [], "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos_excel": lista_sucessos,
        "lista_falhas": lista_falhas
    }


def _validando_excel(arquivo: str, max_tentativas: int = 3) -> Dict[str, Any]:
    """
    Esta função abre um arquivo Excel por vez,
    tentando duas estratégias de leitura:
    1. pd.read_excel(engine="openpyxl") → para .xlsx
    2. pd.read_excel(engine="xlrd")     → fallback para .xls
    """

    for tentativa in range(max_tentativas):
        logger.debug("Tentativa %d de %d para abrir %s.", tentativa + 1, max_tentativas, arquivo)
        try:
            # Estratégia 1 — openpyxl
            try:
                df = pd.read_excel(arquivo, engine="openpyxl")
                logger.info("O arquivo %s foi aberto com sucesso (openpyxl).", arquivo)
                logger.debug("Dimensões de %s: %d linha(s) x %d coluna(s).", arquivo, *df.shape)
                nome = os.path.basename(arquivo)
                return {"status": "OK", "dados": (nome, df)}
            except Exception as e:
                logger.warning("Falha com openpyxl em %s: %s. Tentando xlrd...", arquivo, e)

            # Estratégia 2 — xlrd
            try:
                df = pd.read_excel(arquivo, engine="xlrd")
                logger.info("O arquivo %s foi aberto com sucesso (xlrd).", arquivo)
                logger.debug("Dimensões de %s: %d linha(s) x %d coluna(s).", arquivo, *df.shape)
                nome = os.path.basename(arquivo)
                return {"status": "OK", "dados": (nome, df)}
            except Exception as e:
                logger.warning("Falha com xlrd em %s: %s", arquivo, e)
                raise e

        except FileNotFoundError as e:
            logger.error("O arquivo %s não foi encontrado.", arquivo)
            falha = {
                "arquivo": arquivo,
                "funcao": "abrir_excel",
                "tipo": "excel",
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
                    "funcao": "abrir_excel",
                    "tipo": "excel",
                    "motivo": str(e)
                }
                return {"status": "ERRO", "falha": falha}

        except Exception as e:
            logger.error("Erro ao abrir %s: %s", arquivo, e)
            falha = {
                "arquivo": arquivo,
                "funcao": "abrir_excel",
                "tipo": "excel",
                "motivo": str(e)
            }
            return {"status": "ERRO", "falha": falha}
