import sys
import os
import time
import shutil
import datetime
import argparse
import logging

import conexao_banco
import criar_banco
import juntar_tabelas
import gerar_insights
import gerar_relatorio
import envio_email
import relatorio_pipeline
import salvar_resultados

from criar_banco import criando_banco
from juntar_tabelas import juntando_tabelas
from gerar_insights import gerando_insights
from envio_email import envio_email as enviar_email_aviso
from relatorio_pipeline import relatorio_pipeline as gerar_relatorio_pipeline
from salvar_resultados import salvar_varios_resultados

logger = logging.getLogger("pipeline")


def _injetar_logger():
    """

    Injeta o MESMO logger em cada módulo que precisa dele (sem isso o
    "logger" de cada arquivo continua None e quebra na primeira chamada).

    """

    for modulo in (conexao_banco, criar_banco, juntar_tabelas, gerar_insights,
                   gerar_relatorio, envio_email, relatorio_pipeline,
                   salvar_resultados):
        modulo.logger = logger


def _finalizar(arquivos_gerados, pasta_saida, nome_arquivo_log):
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


def _encerrar_com_erro(mensagem, falhas, contexto):
    """

    Registra o erro, gera o relatório técnico da execução que falhou,
    avisa por e-mail (se estiver configurado, como no projeto 2),
    guarda o que já foi gerado na pasta de saída e encerra o programa
    com código 1.

    "contexto" é o dicionário com o que a função precisa saber da
    execução: info, inicio, nomes dos arquivos, pasta de saída,
    e-mails e a lista de arquivos já gerados.

    """

    logger.critical(mensagem)
    print(mensagem)

    gerar_relatorio_pipeline(
        info=contexto["info"],
        falhas=falhas,
        execucao_completa=False,
        nome_arquivo=contexto["nome_arquivo_relatorio"],
        tempo_execucao=time.perf_counter() - contexto["inicio"],
        )

    if contexto["email_remetente"] and contexto["email_destino"]:
        enviar_email_aviso(
            [contexto["nome_arquivo_relatorio"], contexto["nome_arquivo_log"]],
            contexto["email_remetente"], contexto["email_destino"],
            status_pipeline="ERRO",
            )

    arquivos = contexto["arquivos_gerados"] + [contexto["nome_arquivo_relatorio"]]
    _finalizar(arquivos, contexto["pasta_saida"], contexto["nome_arquivo_log"])
    sys.exit(1)


def main():
    # ------------------------------------------------------- #
    #                   FLUXO PRINCIPAL
    # ------------------------------------------------------- #

    inicio = time.perf_counter()

    data = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    nome_arquivo_log = f"pipeline_log_{data}.txt"
    nome_arquivo_relatorio = f"relatorio_pipeline_{data}.txt"
    nome_db = f"loja_{data}.db"
    pasta_saida = f"SAIDA{data}"

    # ------------------------------------------------------- #
    # STEP 0: Configurando o logger — grava tudo num arquivo .txt
    # e injeta o MESMO logger nos módulos.
    # ------------------------------------------------------- #

    logging.basicConfig(
        filename=nome_arquivo_log,
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        encoding="utf-8",
    )

    # Além do arquivo, o log também sai no console: é o que o Vitrine (a janela)
    # e o run_pipeline.sh mostram ao vivo enquanto o pipeline roda.
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logging.getLogger().addHandler(console)

    _injetar_logger()

    # ------------------------------------------------------- #
    # STEP 1: Definindo argumentos para o processamento
    # Argumentos:
    # - modo debug (-v), com logs mais detalhados
    # - e-mail do destinatário e do remetente (opcionais; o e-mail
    #   só é enviado se os dois forem informados). A senha vem da
    #   variável de ambiente EMAIL_SENHA, nunca por argumento.
    # ------------------------------------------------------- #

    parser = argparse.ArgumentParser(description="Relatório de vendas feito com SQLite")
    parser.add_argument("-v", action="store_true", help="Ativa logs de debug (mais detalhado)")
    parser.add_argument("-email_destino", default=None, help="E-mail que vai receber o relatório. Se não informado, não envia e-mail nenhum.")
    parser.add_argument("-email_remetente", default=None, help="E-mail que vai enviar o relatório. A senha vem da variável de ambiente EMAIL_SENHA, nunca por argumento.")
    args = parser.parse_args()

    if args.v:
        logger.setLevel(logging.DEBUG)
        logger.debug("Modo debug ativado.")

    logger.info("Pipeline iniciado.")

    falhas_globais = []
    arquivos_gerados = []
    info = {}

    contexto = {
        "info": info,
        "inicio": inicio,
        "nome_arquivo_relatorio": nome_arquivo_relatorio,
        "nome_arquivo_log": nome_arquivo_log,
        "pasta_saida": pasta_saida,
        "email_remetente": args.email_remetente,
        "email_destino": args.email_destino,
        "arquivos_gerados": arquivos_gerados,
    }

    # ------------------------------------------------------- #
    # STEP 2: Criar o banco com as três tabelas
    # ------------------------------------------------------- #

    banco = criando_banco(nome_db)

    if banco["status"] == "ERRO":
        _encerrar_com_erro("Não foi possível criar o banco. Encerrando programa...", banco["lista_falhas"], contexto)

    arquivos_gerados.append(nome_db)
    info["banco"] = banco["dados"]
    print(f"Banco criado: {banco['dados']}")

    # ------------------------------------------------------- #
    # STEP 3: Juntar as três tabelas e guardar a tabela joinada
    # ------------------------------------------------------- #

    juncao = juntando_tabelas(nome_db)

    if juncao["status"] == "ERRO":
        _encerrar_com_erro("Não foi possível juntar as tabelas. Encerrando programa...", juncao["lista_falhas"], contexto)

    tabela_joinada = juncao["dados"]
    info["tabela_joinada"] = {"linhas": len(tabela_joinada), "colunas": list(tabela_joinada.columns), "arquivo": None}

    nome_csv = f"tabela_joinada_{data}.csv"
    try:
        tabela_joinada.to_csv(nome_csv, index=False)
        arquivos_gerados.append(nome_csv)
        info["tabela_joinada"]["arquivo"] = nome_csv
        logger.info("Tabela joinada salva em %s", nome_csv)
    except Exception as e:
        logger.error("Não foi possível salvar a tabela joinada em %s: %s", nome_csv, e)
        falhas_globais.append({"arquivo": nome_csv, "funcao": "main", "motivo": str(e)})

    # ------------------------------------------------------- #
    # STEP 4: Calcular os insights com SQL
    # ------------------------------------------------------- #

    insights = gerando_insights(nome_db)

    if insights["status"] == "ERRO":
        _encerrar_com_erro("Não foi possível calcular os insights. Encerrando programa...", falhas_globais + insights["lista_falhas"], contexto)

    resumo = insights["dados"]
    info["kpis"] = resumo["kpis"]

    # ------------------------------------------------------- #
    # STEP 5: Gerar o relatório em PDF
    # ------------------------------------------------------- #

    relatorio = gerar_relatorio.criar_relatorio(resumo, data)

    if relatorio["status"] == "ERRO":
        _encerrar_com_erro("Não foi possível gerar o relatório em PDF. Encerrando programa...", falhas_globais + relatorio["lista_falhas"], contexto)

    nome_pdf = relatorio["nome_saida"]
    arquivos_gerados.append(nome_pdf)
    info["relatorio_pdf"] = nome_pdf

    # ------------------------------------------------------- #
    # STEP 6: Enviar o relatório por e-mail (opcional)
    # ------------------------------------------------------- #

    if args.email_destino and args.email_remetente:
        enviado = enviar_email_aviso(
            [nome_pdf],
            args.email_remetente, args.email_destino,
            status_pipeline="OK",
            )
        info["email"] = "enviado" if enviado else "falhou"
        if not enviado:
            print("Aviso: não foi possível enviar o e-mail. Veja o log para detalhes.")
            falhas_globais.append({"arquivo": args.email_destino, "funcao": "envio_email", "motivo": "Não foi possível enviar o e-mail (veja o log)."})
    else:
        info["email"] = "não configurado"

    # ------------------------------------------------------- #
    # STEP 7: Relatório TÉCNICO do pipeline
    # ------------------------------------------------------- #

    gerar_relatorio_pipeline(
        info=info,
        falhas=falhas_globais,
        execucao_completa=True,
        nome_arquivo=nome_arquivo_relatorio,
        tempo_execucao=time.perf_counter() - inicio,
        )
    arquivos_gerados.append(nome_arquivo_relatorio)

    # ------------------------------------------------------- #
    # STEP 8: Move tudo que foi gerado pra pasta de saída
    # ------------------------------------------------------- #

    print("Pipeline concluído.")
    _finalizar(arquivos_gerados, pasta_saida, nome_arquivo_log)


if __name__ == "__main__":
    main()
