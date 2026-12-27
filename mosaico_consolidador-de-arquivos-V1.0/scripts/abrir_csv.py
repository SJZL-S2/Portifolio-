import os
import time
from typing import List, Dict, Any
from logging import Logger
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd

logger: Logger | None = None


def abrindo_csv(arquivos: List[str], num_trabalhadores: int = 4) -> Dict[str, Any]:
    """

    Função que abre unicamente os arquivos CSV,
    validando e armazenando arquivos válidos e inválidos.

    Um arquivo não depende do outro, então abre todos em paralelo
    (mesma ideia do roteador entre tipos, só que aqui é entre arquivos
    do mesmo tipo).

    """

    lista_sucessos = []
    lista_falhas = []

    logger.debug("Abrindo %d arquivo(s) CSV, com %d trabalhador(es).", len(arquivos), num_trabalhadores)

    with ThreadPoolExecutor(max_workers=num_trabalhadores) as executor:
        futuros = {executor.submit(_validando_arquivos, arquivo): arquivo for arquivo in arquivos}

        for futuro in as_completed(futuros):
            info = futuro.result()
            if info["status"] != "OK":
                lista_falhas.append(info["falha"])
            else:
                lista_sucessos.append(info["dados"])

    if len(lista_falhas) == len(arquivos):
        logger.critical("Todos os arquivos CSV falharam.")
        return {"status": "ERRO", "arquivos_csv": [], "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos_csv": lista_sucessos,
        "lista_falhas": lista_falhas
        }


def _validando_arquivos(arquivo: str, max_tentativas: int = 3) -> Dict[str, Any]:

    """

    Esta função abre um arquivo por vez,
    retornando a lista dos arquivos validos e invalidos
    para a função principal

    """
    for tentativa in range(max_tentativas):

        logger.debug("Tentativa %d de %d para abrir %s.", tentativa + 1, max_tentativas, arquivo)

        try:
            df = pd.read_csv(arquivo, sep=None, engine="python", encoding="utf-8")
            logger.info("O arquivo %s foi aberto com sucesso.", arquivo)
            logger.debug("Dimensões de %s: %d linha(s) x %d coluna(s).", arquivo, *df.shape)
            nome = os.path.basename(arquivo)
            return {"status": "OK", "dados": (nome, df)}

        except FileNotFoundError as e:
            logger.error("O arquivo %s não foi encontrado.", arquivo)
            falha = {
                "arquivo": arquivo,
                "funcao": "abrir_csv",
                "tipo": "csv",
                "motivo": str(e)
                }
            return {"status": "ERRO", "falha": falha}

        except PermissionError as e:
            if tentativa < max_tentativas - 1:
                logger.warning(
                    "O arquivo %s está sendo executado em outro programa. Tentativa %d de %d.",
                    arquivo, tentativa + 1, max_tentativas,
                )
                time.sleep(5)
            else:
                logger.error("Não foi possível acessar o arquivo %s. Limite de tentativas excedido.", arquivo)
                falha = {
                    "arquivo": arquivo,
                    "funcao": "abrir_csv",
                    "tipo": "csv",
                    "motivo": str(e)
                    }
                return {"status": "ERRO", "falha": falha}

        except Exception as e:
            logger.error("Erro ao abrir o arquivo %s: %s", arquivo, e)
            falha = {
                "arquivo": arquivo,
                "funcao": "abrir_csv",
                "tipo": "csv",
                "motivo": str(e)
                }
            return {"status": "ERRO", "falha": falha}
