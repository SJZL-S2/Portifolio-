import sys
import os
import time
import shutil
import datetime
import argparse
import logging

import abrir_csv
import abrir_pdf
import abrir_sql
import extrator_pdf
import coletar_arquivos
import unir_tabelas
import limpeza
import exportar_tabelas
import salvar_resultados

from coletar_arquivos import identificando_arquivos as coletar
from unir_tabelas import unindo_tabelas
from limpeza import limpando_tabelas
from exportar_tabelas import exportando_tabelas
from relatorio_pipeline import relatorio_pipeline
from salvar_resultados import salvar_varios_resultados


def _finalizar(logger, arquivos_gerados, pasta_saida, nome_arquivo_log):
    """

    Move tudo que foi gerado pra pasta de saída e, por ÚLTIMO, o log.

    O log fica pro final de propósito: o arquivo precisa ser fechado
    antes de ser movido (no Windows um arquivo aberto não pode ser
    movido), e depois que o logging é fechado não dá mais pra registrar
    nada nele sem recriar o arquivo.

    """

    salvos = salvar_varios_resultados(arquivos_gerados, pasta_saida=pasta_saida)
    logger.info("Arquivos movidos para %s: %d", pasta_saida, len(salvos))
    logger.info("Pipeline finalizado.")

    logging.shutdown()
    try:
        os.makedirs(pasta_saida, exist_ok=True)
        shutil.move(nome_arquivo_log, os.path.join(pasta_saida, os.path.basename(nome_arquivo_log)))
        print(f"Resultados e log salvos em: {pasta_saida}")
    except Exception as e:
        print(f"Não foi possível mover o log {nome_arquivo_log} para {pasta_saida}: {e}")


def main():
    # ------------------------------------------------------- #
    #                   FLUXO PRINCIPAL
    # ------------------------------------------------------- #

    execucao_completa = False
    inicio = time.time()

    data = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    nome_arquivo_log = f"pipeline_log_{data}.txt"
    nome_arquivo_relatorio = f"relatorio_pipeline_{data}.txt"
    pasta_saida = f"SAIDA{data}"

    # ------------------------------------------------------- #
    # STEP 0: Configurando o logger — grava tudo num arquivo .txt,
    # e injeta o MESMO logger em cada módulo que precisa dele (sem
    # isso o "logger" de cada arquivo continua None e quebra na
    # primeira chamada).
    # ------------------------------------------------------- #

    logging.basicConfig(
        filename=nome_arquivo_log,
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        encoding="utf-8",
    )

    # Além do arquivo, o log também sai no console: é o que o Garimpo (a janela)
    # e o run_pipeline.sh mostram ao vivo enquanto o pipeline roda.
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logging.getLogger().addHandler(console)

    logger = logging.getLogger("pipeline")

    abrir_csv.logger = logger
    abrir_pdf.logger = logger
    abrir_sql.logger = logger
    extrator_pdf.logger = logger
    coletar_arquivos.logger = logger
    unir_tabelas.logger = logger
    limpeza.logger = logger
    exportar_tabelas.logger = logger
    salvar_resultados.logger = logger
    sys.modules["relatorio_pipeline"].logger = logger

    # ------------------------------------------------------- #
    # STEP 1: Definindo argumentos para o processamento
    # Argumentos:
    # - arquivos(s) com os dados
    # - preferência de exportação (csv ou excel)
    # - modo debug (-v), com logs mais detalhados
    # ------------------------------------------------------- #

    parser = argparse.ArgumentParser(description="Tabelas de vários formatos, limpas e prontas para análise")
    parser.add_argument("-a", nargs="+", default=None,        help="Arquivo(s) com dado(s). Obrigatório — quem decide de onde eles vêm é o Garimpo (ou o run_pipeline.sh), não o main.py.")
    parser.add_argument("-e", choices=["csv", "excel"], default="csv", help="Formato de exportação de cada tabela")
    parser.add_argument("-v", action="store_true", help="Ativa logs de debug (mais detalhado)")
    args = parser.parse_args()

    # O logging já foi configurado em INFO lá em cima (precisava existir antes de
    # ler os argumentos). Com -v sobe pra DEBUG só o logger do pipeline: subir o
    # logger raiz faria o pdfminer (usado pelo pdfplumber) despejar dezenas de
    # milhares de linhas de debug dele no log.
    if args.v:
        logger.setLevel(logging.DEBUG)

    arquivos = args.a
    if arquivos is None:
        logger.critical("Nenhum arquivo informado. Use -a arquivo1.pdf arquivo2.csv, ou abra o Garimpo.")
        print("Nenhum arquivo informado. Use -a arquivo1.pdf arquivo2.csv, ou abra o Garimpo.")
        _finalizar(logger, [], pasta_saida, nome_arquivo_log)
        sys.exit(1)

    logger.info("Pipeline iniciado com %d arquivo(s), exportação em %s.", len(arquivos), args.e)

    falhas_globais = []

    # ----------------------------------------------------------- #
    # STEP 2: Abrir os arquivos (csv, pdf, sql) e extrair as tabelas
    # de cada um. Cada tipo roda em paralelo.
    # ----------------------------------------------------------- #

    coletados = coletar(arquivos)

    if coletados["status"] == "ERRO":
        logger.critical("Nenhum arquivo pôde ser aberto. Encerrando programa...")
        relatorio_pipeline(None, None, coletados["lista_falhas"], execucao_completa, nome_arquivo=nome_arquivo_relatorio, tempo_execucao=time.time() - inicio)
        _finalizar(logger, [nome_arquivo_relatorio], pasta_saida, nome_arquivo_log)
        sys.exit(1)

    logger.info("Tabelas coletadas com sucesso: %d", len(coletados['arquivos']))
    if coletados["lista_falhas"]:
        falhas_globais.extend(coletados["lista_falhas"])
        logger.warning("Total de falhas na coleta: %d", len(coletados['lista_falhas']))

    # ------------------------------------------------------- #
    # STEP 3: Juntar as páginas da mesma tabela (PDF com a tabela
    # espalhada em várias páginas) e dar o nome final de cada tabela
    # ------------------------------------------------------- #

    unidas = unindo_tabelas(coletados["arquivos"])

    if unidas["status"] == "ERRO":
        logger.critical("Não foi possível montar nenhuma tabela. Encerrando programa...")
        relatorio_pipeline(None, None, falhas_globais + unidas["lista_falhas"], execucao_completa, nome_arquivo=nome_arquivo_relatorio, tempo_execucao=time.time() - inicio)
        _finalizar(logger, [nome_arquivo_relatorio], pasta_saida, nome_arquivo_log)
        sys.exit(1)

    logger.info("Tabelas finais: %s", list(unidas['tabelas'].keys()))
    if unidas["lista_falhas"]:
        falhas_globais.extend(unidas["lista_falhas"])

    # ------------------------------------------------------- #
    # STEP 4: Limpar cada tabela (duplicatas, números e nulos)
    # ------------------------------------------------------- #

    limpas = limpando_tabelas(unidas["tabelas"])

    if limpas["status"] == "ERRO":
        logger.critical("Nenhuma tabela foi limpa. Encerrando programa...")
        relatorio_pipeline(None, None, falhas_globais + limpas["lista_falhas"], execucao_completa, nome_arquivo=nome_arquivo_relatorio, tempo_execucao=time.time() - inicio)
        _finalizar(logger, [nome_arquivo_relatorio], pasta_saida, nome_arquivo_log)
        sys.exit(1)

    if limpas["lista_falhas"]:
        falhas_globais.extend(limpas["lista_falhas"])

    # ------------------------------------------------------- #
    # STEP 5: Exportar cada tabela no seu próprio arquivo
    # ------------------------------------------------------- #

    exportadas = exportando_tabelas(limpas["tabelas"], args.e, data)

    if exportadas["status"] == "ERRO":
        logger.critical("Nenhuma tabela foi exportada. Encerrando programa...")
        relatorio_pipeline(None, None, falhas_globais + exportadas["lista_falhas"], execucao_completa, nome_arquivo=nome_arquivo_relatorio, tempo_execucao=time.time() - inicio)
        _finalizar(logger, [nome_arquivo_relatorio], pasta_saida, nome_arquivo_log)
        sys.exit(1)

    if exportadas["lista_falhas"]:
        falhas_globais.extend(exportadas["lista_falhas"])

    # ------------------------------------------------------- #
    # STEP 6: Gera o relatório TÉCNICO do pipeline
    # ------------------------------------------------------- #

    execucao_completa = True

    print("Pipeline concluído.")

    relatorio_pipeline(
        limpas["resultados"], exportadas["arquivos"], falhas_globais, execucao_completa,
        nome_arquivo=nome_arquivo_relatorio,
        tempo_execucao=time.time() - inicio,
        )

    # ------------------------------------------------------- #
    # STEP 7: Move tudo que foi gerado pra pasta de saída
    # ------------------------------------------------------- #

    arquivos_gerados = list(exportadas["arquivos"].values()) + [nome_arquivo_relatorio]
    _finalizar(logger, arquivos_gerados, pasta_saida, nome_arquivo_log)


if __name__ == "__main__":
    main()
