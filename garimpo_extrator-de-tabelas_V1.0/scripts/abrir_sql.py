import os
import time
import sqlite3
import pandas as pd
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

logger = None


def abrindo_sql(arquivos, max_operacoes=4):
    """

    Função que abre os bancos SQLite e já extrai as tabelas deles,
    devolvendo tuplas (nome, DataFrame) — mesma lógica do abrir_pdf,
    que abre e extrai no mesmo lugar. Por isso não existe um
    extrator_sql separado: ler uma tabela já é uma chamada só.

    """

    tuplas_final = []
    lista_falhas = []

    logger.debug("Abrindo %d banco(s) SQL, com %d trabalhador(es).", len(arquivos), max_operacoes)

    with ThreadPoolExecutor(max_workers=max_operacoes) as executor:
        futuros = {executor.submit(_extrair_tabelas_banco, arquivo): arquivo for arquivo in arquivos}

        for futuro in as_completed(futuros):
            resultado = futuro.result()
            tuplas_final.extend(resultado["tuplas"])
            lista_falhas.extend(resultado["falhas"])

    logger.info("Abertura de SQL concluída: %d tabela(s) lida(s) e %d falha(s).", len(tuplas_final), len(lista_falhas))

    if len(tuplas_final) == 0:
        logger.critical("Nenhuma tabela foi lida dos bancos SQL.")
        return {"status": "ERRO", "arquivos": [], "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos": tuplas_final,
        "lista_falhas": lista_falhas
        }


def _extrair_tabelas_banco(arquivo, max_tentativas=3):
    """

    Abre UM banco e devolve as próprias tuplas (nome, DataFrame) e as
    falhas (uma por tabela que não pôde ser lida, ou uma só se o banco
    inteiro não abriu). Não mexe em nenhuma estrutura compartilhada
    com os outros arquivos.

    """

    for tentativa in range(max_tentativas):
        logger.debug("Tentativa %d de %d para abrir %s.", tentativa + 1, max_tentativas, arquivo)

        try:
            if not os.path.exists(arquivo):
                raise FileNotFoundError("Arquivo não encontrado.")

            conexao = sqlite3.connect(Path(arquivo).resolve().as_uri() + "?mode=ro", uri=True)
            try:
                return _ler_tabelas(conexao, arquivo)
            finally:
                conexao.close()

        except FileNotFoundError as e:
            logger.error("O arquivo %s não foi encontrado.", arquivo)
            falha = {"arquivo": arquivo, "funcao": "abrir_sql", "motivo": str(e)}
            return {"tuplas": [], "falhas": [falha]}

        except PermissionError as e:
            if tentativa < max_tentativas - 1:
                logger.warning(
                    "O arquivo %s está em uso em outro programa. Tentativa %d de %d.",
                    arquivo, tentativa + 1, max_tentativas,
                )
                time.sleep(5)
            else:
                logger.error("Não foi possível acessar o arquivo %s. Limite de tentativas excedido.", arquivo)
                falha = {"arquivo": arquivo, "funcao": "abrir_sql", "motivo": str(e)}
                return {"tuplas": [], "falhas": [falha]}

        except Exception as e:
            logger.error("Erro ao abrir o banco %s: %s", arquivo, e)
            falha = {"arquivo": arquivo, "funcao": "abrir_sql", "motivo": str(e)}
            return {"tuplas": [], "falhas": [falha]}

    return {"tuplas": [], "falhas": []}


def _ler_tabelas(conexao, arquivo):
    """

    Lista as tabelas do banco e lê cada uma num DataFrame.
    Se uma tabela falhar, ela vira uma falha e as outras continuam.

    """

    tuplas = []
    falhas = []

    cursor = conexao.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    nomes_tabelas = [linha[0] for linha in cursor.fetchall() if not linha[0].startswith("sqlite_")]

    logger.debug("%d tabela(s) encontrada(s) em %s.", len(nomes_tabelas), arquivo)
    if not nomes_tabelas:
        logger.warning("Nenhuma tabela encontrada em %s.", arquivo)

    for nome_tabela in nomes_tabelas:
        try:
            nome_seguro = nome_tabela.replace('"', '""')
            df = pd.read_sql_query(f'SELECT * FROM "{nome_seguro}"', conexao)

            if df.empty:
                logger.warning("A tabela '%s' de %s está vazia.", nome_tabela, arquivo)
            logger.debug("Tabela '%s' de %s: %d linha(s) x %d coluna(s).", nome_tabela, arquivo, *df.shape)

            nome = f"{os.path.basename(arquivo)}_{nome_tabela}"
            tuplas.append((nome, df))

        except Exception as e:
            logger.error("Não foi possível ler a tabela '%s' de %s: %s", nome_tabela, arquivo, e)
            falhas.append({
                "arquivo": arquivo,
                "funcao": "abrir_sql",
                "motivo": f"Tabela '{nome_tabela}': {e}",
            })

    return {"tuplas": tuplas, "falhas": falhas}
