import os
import time
import json
from typing import List, Dict, Any
from logging import Logger
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd

logger: Logger | None = None


def abrindo_json(arquivos: List[str], num_trabalhadores: int = 4) -> Dict[str, Any]:
    """
    Função que abre unicamente os arquivos JSON,
    validando e armazenando arquivos válidos e inválidos.

    Um arquivo não depende do outro, então abre todos em paralelo.
    """

    lista_sucessos = []
    lista_falhas = []

    logger.debug("Abrindo %d arquivo(s) JSON, com %d trabalhador(es).", len(arquivos), num_trabalhadores)

    with ThreadPoolExecutor(max_workers=num_trabalhadores) as executor:
        futuros = {executor.submit(_validando_json, arquivo): arquivo for arquivo in arquivos}

        for futuro in as_completed(futuros):
            info = futuro.result()
            if info["status"] != "OK":
                lista_falhas.append(info["falha"])
            else:
                lista_sucessos.append(info["dados"])

    if len(lista_falhas) == len(arquivos):
        logger.critical("Todos os arquivos JSON falharam.")
        return {"status": "ERRO", "arquivos_json": [], "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos_json": lista_sucessos,
        "lista_falhas": lista_falhas
    }


def _validando_json(arquivo: str, max_tentativas: int = 3) -> Dict[str, Any]:
    """
    Esta função abre um arquivo JSON por vez,
    tentando três estratégias de leitura:
    1. pd.read_json() padrão
    2. pd.read_json(lines=True) para JSONL
    3. json.load() + DataFrame como fallback
    """

    for tentativa in range(max_tentativas):
        logger.debug("Tentativa %d de %d para abrir %s.", tentativa + 1, max_tentativas, arquivo)
        try:
            # Estratégia 1 — JSON padrão
            try:
                df = pd.read_json(arquivo, encoding="utf-8")
                logger.info("O arquivo %s foi aberto como JSON padrão.", arquivo)
                logger.debug("Dimensões de %s: %d linha(s) x %d coluna(s).", arquivo, *df.shape)
                nome = os.path.basename(arquivo)
                return {"status": "OK", "dados": (nome, df)}
            except ValueError:
                logger.warning("Falha na leitura padrão de %s, tentando JSONL...", arquivo)

            # Estratégia 2 — JSONL
            try:
                df = pd.read_json(arquivo, encoding="utf-8", lines=True)
                logger.info("O arquivo %s foi aberto como JSONL.", arquivo)
                logger.debug("Dimensões de %s: %d linha(s) x %d coluna(s).", arquivo, *df.shape)
                nome = os.path.basename(arquivo)
                return {"status": "OK", "dados": (nome, df)}
            except ValueError:
                logger.warning("Falha na leitura JSONL de %s, tentando fallback...", arquivo)

            # Estratégia 3 — Fallback com json.load()
            try:
                with open(arquivo, "r", encoding="utf-8") as f:
                    data = json.load(f)

                if isinstance(data, dict):
                    df = pd.DataFrame([data])
                else:
                    df = pd.DataFrame(data)

                logger.info("O arquivo %s foi aberto via json.load().", arquivo)
                logger.debug("Dimensões de %s: %d linha(s) x %d coluna(s).", arquivo, *df.shape)
                nome = os.path.basename(arquivo)
                return {"status": "OK", "dados": (nome, df)}
            except Exception as e:
                logger.warning("Falha no fallback de %s: %s", arquivo, e)
                raise e

        except FileNotFoundError as e:
            logger.error("O arquivo %s não foi encontrado.", arquivo)
            falha = {
                "arquivo": arquivo,
                "funcao": "abrir_json",
                "tipo": "json",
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
                    "funcao": "abrir_json",
                    "tipo": "json",
                    "motivo": str(e)
                }
                return {"status": "ERRO", "falha": falha}

        except Exception as e:
            logger.error("Erro ao abrir %s: %s", arquivo, e)
            falha = {
                "arquivo": arquivo,
                "funcao": "abrir_json",
                "tipo": "json",
                "motivo": str(e)
            }
            return {"status": "ERRO", "falha": falha}
