import os
import time
import pandas as pd
from typing import List, Dict, Any
from logging import Logger
from concurrent.futures import ThreadPoolExecutor, as_completed
import pdfplumber

logger: Logger | None = None


def extrator_pdf(arquivos: List[str], num_trabalhadores: int = 4, max_tentativas: int = 3) -> Dict[str, Any]:
    """
    Extrai tabelas de PDFs e retorna tuplas (nome, DataFrame).

    Um arquivo não depende do outro, então cada um é extraído em
    paralelo — cada thread devolve só as próprias tuplas, e a junção
    final acontece aqui, na thread principal.
    """

    tuplas_final = []
    lista_falhas = []

    logger.debug("Extraindo tabelas de %d arquivo(s) PDF, com %d trabalhador(es).", len(arquivos), num_trabalhadores)

    with ThreadPoolExecutor(max_workers=num_trabalhadores) as executor:
        futuros = {
            executor.submit(_extrair_tabelas_arquivo, arquivo, max_tentativas): arquivo
            for arquivo in arquivos
        }

        for futuro in as_completed(futuros):
            resultado = futuro.result()
            tuplas_final.extend(resultado["tuplas"])
            if resultado["falha"]:
                lista_falhas.append(resultado["falha"])

    if len(lista_falhas) == len(arquivos):
        logger.critical("Todos os arquivos falharam na extração.")
        return {"status": "ERRO", "arquivos_pdf": [], "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos_pdf": tuplas_final,
        "lista_falhas": lista_falhas
    }


def _extrair_tabelas_arquivo(arquivo: str, max_tentativas: int = 3) -> Dict[str, Any]:
    """

    Extrai as tabelas de UM pdf, devolvendo as próprias tuplas
    (nome, DataFrame) e a falha (se tiver). Não mexe em nenhuma
    estrutura compartilhada com os outros arquivos — cada um cuida
    só do próprio dicionário de tabelas, o que permite rodar vários
    arquivos ao mesmo tempo sem risco de misturar dado entre threads.

    """
    dados_por_tabela = {}  # chave: (pagina, tabela), valor: lista de linhas

    for tentativa in range(max_tentativas):
        logger.debug("Tentativa %d de %d para extrair tabelas de %s.", tentativa + 1, max_tentativas, arquivo)
        try:
            with pdfplumber.open(arquivo) as a:
                for n_pagina, pagina in enumerate(a.pages, start=1):
                    tabelas = pagina.extract_tables()

                    for n_tabela, tabela in enumerate(tabelas):
                        if not tabela or len(tabela) < 2:
                            logger.debug("Página %d, tabela %d de %s: vazia ou inválida.", n_pagina, n_tabela, arquivo)
                            continue

                        cabecalho = [
                            str(col).strip() if col else f"col_{i}"
                            for i, col in enumerate(tabela[0])
                        ]
                        linhas = tabela[1:]

                        for linha in linhas:
                            if len(linha) != len(cabecalho):
                                continue
                            registro = {
                                cabecalho[i]: (cell.strip() if cell else None)
                                for i, cell in enumerate(linha)
                            }
                            dados_por_tabela.setdefault((n_pagina, n_tabela), []).append(registro)

            logger.info("Extração concluída: %s", arquivo)

            tuplas = []
            for (pagina, tabela), registros in dados_por_tabela.items():
                df = pd.DataFrame(registros)
                nome = f"{os.path.basename(arquivo)}_p{pagina}_t{tabela}"
                tuplas.append((nome, df))

            logger.debug("%d tabela(s) extraída(s) de %s.", len(tuplas), arquivo)
            return {"tuplas": tuplas, "falha": None}

        except PermissionError as e:
            if tentativa < max_tentativas - 1:
                logger.warning(
                    "O arquivo %s está em uso em outro programa. Tentativa %d de %d.",
                    arquivo, tentativa + 1, max_tentativas,
                )
                time.sleep(5)
            else:
                logger.error("Não foi possível acessar o arquivo %s. Limite de tentativas excedido.", arquivo)
                falha = {"arquivo": arquivo, "funcao": "extrator_tabelas", "motivo": str(e)}
                return {"tuplas": [], "falha": falha}

        except Exception as e:
            logger.error("Erro na extração de %s: %s", arquivo, e)
            falha = {"arquivo": arquivo, "funcao": "extrator_tabelas", "motivo": str(e)}
            return {"tuplas": [], "falha": falha}

    return {"tuplas": [], "falha": None}
