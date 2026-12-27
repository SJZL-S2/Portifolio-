import os
import shutil

logger = None


def salvar_resultados(caminho_origem, pasta_saida="SAIDA"):
    """

    Move um arquivo já gerado (banco, CSV, PDF, relatório...) pra dentro
    da pasta de saída do projeto, criando a pasta se ela não existir.

    Devolve o novo caminho do arquivo (dentro de SAIDA/), ou None se
    algo der errado — nunca derruba o pipeline por causa disso, já que
    o dado em si já foi gerado com sucesso antes de chegar aqui.

    """

    try:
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


def salvar_varios_resultados(caminhos, pasta_saida="SAIDA"):
    """

    Mesma coisa que salvar_resultados(), só que pra uma LISTA de
    arquivos de uma vez — útil quando o pipeline gera vários arquivos
    no mesmo processamento (ex: banco + CSV + PDF + relatório).

    Ignora automaticamente qualquer item None (arquivo que não chegou
    a ser gerado por algum motivo) — evita quebrar o loop por causa de
    uma etapa que já falhou antes.

    """

    salvos = []
    for caminho in caminhos:
        if caminho is None:
            continue
        resultado = salvar_resultados(caminho, pasta_saida)
        if resultado:
            salvos.append(resultado)

    return salvos
