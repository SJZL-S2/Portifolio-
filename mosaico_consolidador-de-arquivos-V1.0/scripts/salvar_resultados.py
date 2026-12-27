import os
import shutil
from typing import List, Optional
from logging import Logger
from concurrent.futures import ThreadPoolExecutor, as_completed

logger: Logger | None = None


def salvar_resultados(caminho_origem: str, pasta_saida: str = "SAIDA") -> Optional[str]:
    """

    Move um arquivo já gerado (Excel, log, relatório...) pra dentro da
    pasta de saída do projeto, criando a pasta se ela não existir.

    Devolve o novo caminho do arquivo (dentro de SAIDA/), ou None se
    algo der errado — nunca derruba o pipeline por causa disso, já que
    o dado em si já foi gerado com sucesso antes de chegar aqui.

    """

    try:
        logger.debug("Movendo %s para %s.", caminho_origem, pasta_saida)
        os.makedirs(pasta_saida, exist_ok=True)

        nome_arquivo = os.path.basename(caminho_origem)

        destino = os.path.join(pasta_saida, nome_arquivo)

        if os.path.abspath(caminho_origem) == os.path.abspath(destino):

            logger.info("%s já está em %s, nada a mover.", nome_arquivo, pasta_saida)
            return destino

        shutil.move(caminho_origem, destino)

        logger.info("Arquivo movido para: %s", destino)
        return destino

    except Exception as e:
        logger.error("Não foi possível mover %s para %s: %s", caminho_origem, pasta_saida, e)
        return None


def salvar_varios_resultados(caminhos: List[Optional[str]], pasta_saida: str = "SAIDA", num_trabalhadores: int = 4) -> List[str]:
    """

    Mesma coisa que salvar_resultados(), só que pra uma LISTA de
    arquivos de uma vez — útil quando o pipeline gera vários arquivos
    no mesmo processamento (ex: planilha final + relatório + log).
    Move todos em paralelo, já que são arquivos independentes.

    Ignora automaticamente qualquer item None (arquivo que não chegou
    a ser gerado por algum motivo) — evita quebrar o loop por causa de
    uma etapa que já falhou antes.

    """

    caminhos_validos = [c for c in caminhos if c is not None]
    logger.debug("Movendo %d arquivo(s) pra %s, com %d trabalhador(es).", len(caminhos_validos), pasta_saida, num_trabalhadores)

    salvos = []
    with ThreadPoolExecutor(max_workers=num_trabalhadores) as executor:
        futuros = {
            executor.submit(salvar_resultados, caminho, pasta_saida): caminho
            for caminho in caminhos_validos
        }

        for futuro in as_completed(futuros):
            resultado = futuro.result()
            if resultado:
                salvos.append(resultado)

    return salvos
