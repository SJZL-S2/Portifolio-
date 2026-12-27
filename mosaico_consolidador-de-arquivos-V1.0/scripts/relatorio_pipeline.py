from typing import List, Dict, Any, Optional, Tuple
from logging import Logger
import pandas as pd

logger: Logger | None = None


def relatorio_pipeline(
        arquivos_limpos: Optional[List[Tuple[str, pd.DataFrame]]] = None,
        nome_saida: Optional[str] = None,
        falhas: Optional[List[Dict[str, Any]]] = None,
        execucao_completa: bool = False,
        tempo_execucao: Optional[float] = None,
        nome_arquivo: str = "relatorio_pipeline.txt",
        ) -> None:

    """

    Gera um relatório em txt, que informa:
    - Quantas abas/planilhas foram processadas, e quantas linhas cada uma tem,
    - Nome do arquivo final gerado,
    - Quantos arquivos falharam,
    - Lista os arquivos que falharam dizendo onde e o porquê

    ⚠️ nome_arquivo tem que bater com o nome que quem chama essa função
    depois vai tentar mover pra SAIDA/ — antes o nome aqui era sempre
    fixo ("relatorio_pipeline.txt"), mas o main.py já tentava mover um
    nome com data no meio, e a movimentação nunca encontrava o arquivo.

    """

    logger.debug("Gerando relatório técnico em %s.", nome_arquivo)

    with open(nome_arquivo, "a", encoding="utf-8") as a:
        a.write("=================================\n")
        a.write(" RELATÓRIO DO PIPELINE\n")
        a.write("=================================\n")
        a.write("\n")

        if execucao_completa:
            a.write("PIPELINE foi concluído com sucesso\n")

            if arquivos_limpos:
                a.write(f"Número de aba(s) processada(s): {len(arquivos_limpos)}\n")
                for nome, df in arquivos_limpos:
                    a.write(f"  - {nome}: {len(df)} linha(s)\n")

            if nome_saida:
                a.write(f"Planilha final gerada em: {nome_saida}\n")

            if tempo_execucao is not None:
                a.write(f"Tempo de execução: {tempo_execucao:.2f} segundos\n")

            a.write("\n________________________________________________________________________________________________________\n")

            if falhas:
                a.write("Falhas detectadas\n")
                a.write(f"Número de falhas registradas: {len(falhas)}\n")

                for falha in falhas:
                    nome = falha.get('arquivo', 'desconhecido')
                    funcao = falha.get('funcao', 'desconhecido')
                    motivo = falha.get('motivo', 'desconhecido')
                    a.write(f"Arquivo: {nome} | falhou em: {funcao} | motivo: {motivo}\n")

            logger.info("Relatório técnico gerado: %s", nome_arquivo)
            return

        if not execucao_completa:
            a.write("O PIPELINE falhou\n")
            a.write("________________________________________________________________________________________________________\n")

            if falhas:
                a.write("Falhas detectadas\n")
                a.write(f"Número de falhas registradas: {len(falhas)}\n")

                for falha in falhas:
                    nome = falha.get('arquivo', 'desconhecido')
                    funcao = falha.get('funcao', 'desconhecido')
                    motivo = falha.get('motivo', 'desconhecido')
                    a.write(f"Arquivo: {nome} | falhou em: {funcao} | motivo: {motivo}\n")

            if tempo_execucao is not None:
                a.write(f"Tempo de execução: {tempo_execucao:.2f} segundos\n")

            logger.warning("Relatório técnico gerado (execução com falha): %s", nome_arquivo)
            return
