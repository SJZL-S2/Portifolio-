import sys
import time
import datetime
import logging
import argparse

import abrindo_arquivos
import abrir_csv
import abrir_excel
import abrir_json
import abrir_pdf
import abrir_sql
import extraindo_tabelas
import extrair_tabelas_sql
import limpeza
import formatacao
import relatorio_pipeline
import salvar_resultados
import envio_email

from abrindo_arquivos import validando_arquivos
from extraindo_tabelas import extrator_pdf
from extrair_tabelas_sql import extrator_sql
from limpeza import limpando_dataframes
from formatacao import escrevendo_excel
from relatorio_pipeline import relatorio_pipeline as gerar_relatorio_pipeline
from salvar_resultados import salvar_varios_resultados
from envio_email import envio_email as enviar_email_aviso

NUM_TRABALHADORES = 4
data = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def _configurar_logger() -> logging.Logger:
    logger = logging.getLogger("pipeline")
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        formato = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

        console = logging.StreamHandler()
        console.setFormatter(formato)
        logger.addHandler(console)

        nome_arquivo_log = f"pipeline_log_{data}.txt"
        arquivo_log = logging.FileHandler(nome_arquivo_log, encoding="utf-8")
        arquivo_log.setFormatter(formato)
        logger.addHandler(arquivo_log)

    return logger


def _injetar_logger(logger: logging.Logger) -> None:
    for modulo in (abrindo_arquivos, abrir_csv, abrir_excel, abrir_json,
                   abrir_pdf, abrir_sql, extraindo_tabelas, extrair_tabelas_sql,
                   limpeza, formatacao, relatorio_pipeline, salvar_resultados,
                   envio_email):
        modulo.logger = logger


def main():
    # -------------------- #
    # Fluxo principal
    # -------------------- #

    logger = _configurar_logger()
    _injetar_logger(logger)

    falhas_globais = []
    execucao_completa = False
    nome_arquivo_relatorio = f"relatorio_pipeline_{data}.txt"
    nome_arquivo_log = f"pipeline_log_{data}.txt"

    # -------------------- #
    # Argparses
    # -------------------- #
    parser = argparse.ArgumentParser(description="Base de Arquivos")
    parser.add_argument("-a", nargs="+", default=None, help="Arquivo(s) com dado(s).")
    parser.add_argument("-o", default="planilha_final", help="Nome base da planilha final (a data é adicionada automaticamente)")
    parser.add_argument("-v", action="store_true", help="Ativa logs de debug (mais detalhados que o normal).")
    parser.add_argument("-email_destino", default=None, help="E-mail que vai receber o aviso de conclusão. Se não informado, não envia e-mail nenhum.")
    parser.add_argument("-email_remetente", default=None, help="E-mail que vai enviar o aviso. A senha vem da variável de ambiente EMAIL_SENHA, nunca por argumento.")
    args = parser.parse_args()

    if args.v:
        logger.setLevel(logging.DEBUG)
        logger.debug("Modo debug ativado.")

    arquivos = args.a
    if arquivos is None:
        logger.critical("Nenhum arquivo informado. Use -a arquivo1 arquivo2 ..., ou abra o Mosaico.")
        print("Nenhum arquivo informado. Use -a arquivo1 arquivo2 ..., ou abra o Mosaico.")
        sys.exit(1)

    inicio = time.perf_counter()

    #--------------------------------------#
    # Abrindo arquivos
    #--------------------------------------#
    arquivos_abertos = validando_arquivos(arquivos, NUM_TRABALHADORES)
    if arquivos_abertos["status"] == "ERRO":
        logger.critical("Nenhum arquivo pôde ser aberto. Encerrando.")
        fim = time.perf_counter()
        gerar_relatorio_pipeline(
            falhas=arquivos_abertos["lista_falhas"],
            execucao_completa=execucao_completa,
            tempo_execucao=fim - inicio,
            nome_arquivo=nome_arquivo_relatorio,
            )
        enviar_email_aviso(
            [nome_arquivo_relatorio, nome_arquivo_log],
            args.email_remetente, args.email_destino,
            status_pipeline="ERRO",
            )
        sys.exit(1)

    if arquivos_abertos["lista_falhas"]:
        falhas_globais.extend(arquivos_abertos["lista_falhas"])

    #--------------------------------------#
    # Extraindo tabelas de pdf e sql
    #--------------------------------------#

    # PDF
    if arquivos_abertos["lista_sucessos"]["pdf"]:
        pdfs = extrator_pdf(arquivos_abertos["lista_sucessos"]["pdf"], NUM_TRABALHADORES)

        if pdfs["lista_falhas"]:
            falhas_globais.extend(pdfs["lista_falhas"])

        arquivos_abertos["lista_sucessos"]["pdf"] = pdfs["arquivos_pdf"]

    # SQL
    if arquivos_abertos["lista_sucessos"]["sql"]:
        sql = extrator_sql(arquivos_abertos["lista_sucessos"]["sql"], NUM_TRABALHADORES)

        if sql["lista_falhas"]:
            falhas_globais.extend(sql["lista_falhas"])

        arquivos_abertos["lista_sucessos"]["sql"] = sql["arquivos_sql"]

    #--------------------------------------#
    # Limpando cada dataframe:
    # - tratando de nulos,
    # - removendo duplicatas
    #--------------------------------------#

    todas_tuplas = []
    for lista in arquivos_abertos["lista_sucessos"].values():
        todas_tuplas.extend(lista)

    resultado_limpeza = limpando_dataframes(todas_tuplas, NUM_TRABALHADORES)
    if resultado_limpeza["lista_falhas"]:
        falhas_globais.extend(resultado_limpeza["lista_falhas"])

    arquivos_limpos = resultado_limpeza["arquivos_limpos"]

    if not arquivos_limpos:
        logger.critical("Nenhum dataframe disponível pra gerar a planilha. Encerrando.")
        fim = time.perf_counter()
        gerar_relatorio_pipeline(
            falhas=falhas_globais,
            execucao_completa=execucao_completa,
            tempo_execucao=fim - inicio,
            nome_arquivo=nome_arquivo_relatorio,
            )
        enviar_email_aviso(
            [nome_arquivo_relatorio, nome_arquivo_log],
            args.email_remetente, args.email_destino,
            status_pipeline="ERRO",
            )
        sys.exit(1)

    #--------------------------------------#
    # Area de Formatação
    #--------------------------------------#
    nome_saida = f"{args.o}_{data}.xlsx"

    resultado_formatacao = escrevendo_excel(arquivos_limpos, nome_saida)
    if resultado_formatacao["lista_falhas"]:
        falhas_globais.extend(resultado_formatacao["lista_falhas"])

    if resultado_formatacao["status"] == "ERRO":
        logger.critical("Não foi possível gerar a planilha final.")
        nome_saida = None
    else:
        nome_saida = resultado_formatacao["nome_saida"]

    #--------------------------------------#
    # Relatório técnico do pipeline
    #--------------------------------------#

    execucao_completa = True
    fim = time.perf_counter()

    gerar_relatorio_pipeline(
        arquivos_limpos=arquivos_limpos,
        nome_saida=nome_saida,
        falhas=falhas_globais,
        execucao_completa=execucao_completa,
        tempo_execucao=fim - inicio,
        nome_arquivo=nome_arquivo_relatorio,
        )

    #--------------------------------------#
    # Movendo tudo pra SAIDA
    #--------------------------------------#

    # No Windows não dá pra mover um arquivo que ainda está aberto (WinError 32),
    # então o log é fechado antes. As linhas depois daqui saem só no console.
    # No Linux o mover funciona com o arquivo aberto, por isso lá nada muda.
    if sys.platform == "win32":
        for handler in list(logger.handlers):
            if isinstance(handler, logging.FileHandler):
                handler.close()
                logger.removeHandler(handler)

    pasta_saida = f"SAIDA{data}"
    arquivos_gerados = [nome_saida, nome_arquivo_relatorio, nome_arquivo_log]
    salvos = salvar_varios_resultados(arquivos_gerados, pasta_saida=pasta_saida, num_trabalhadores=NUM_TRABALHADORES)
    logger.info("Arquivos movidos para %s: %d", pasta_saida, len(salvos))

    #--------------------------------------#
    # Aviso por e-mail (se configurado)
    #--------------------------------------#

    if nome_saida is None:
        status_pipeline = "ERRO"
    elif falhas_globais:
        status_pipeline = "PARCIAL"
    else:
        status_pipeline = "OK"

    enviar_email_aviso(salvos, args.email_remetente, args.email_destino, status_pipeline=status_pipeline)

    logger.info("Pipeline finalizado.")


if __name__ == "__main__":
    main()
