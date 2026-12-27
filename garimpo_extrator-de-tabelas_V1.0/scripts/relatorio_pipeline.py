logger = None


def relatorio_pipeline(
        resultados=None, arquivos_saida=None, falhas=None,
        execucao_completa=False,
        nome_arquivo="relatorio_pipeline.txt",
        tempo_execucao=None,
        ):

    """

    Gera um relatório em txt, que informa:
    - Quantas tabelas foram processadas e, de cada uma, as linhas finais,
      duplicatas removidas, colunas convertidas pra número e colunas
      de texto com nulo tratado
    - Nome dos arquivos finais gerados (um por tabela)
    - Quantas falhas ocorreram
    - Lista as falhas dizendo onde e o porquê
    - Tempo de execução

    "resultados" é o dicionário {nome_da_tabela: resultado da limpeza}
    e "arquivos_saida" é o dicionário {nome_da_tabela: caminho_do_arquivo}.

    """

    with open(nome_arquivo, "a", encoding="utf-8") as a:
        a.write("=================================\n")
        a.write(" RELATÓRIO DO PIPELINE\n")
        a.write("=================================\n")
        a.write("\n")

        if execucao_completa:
            a.write("PIPELINE foi concluído com sucesso\n")

            if resultados:
                a.write(f"Número de tabelas processadas: {len(resultados)}\n")
                a.write("\n")

                for nome, resultado in resultados.items():
                    a.write(f"Tabela: {nome}\n")
                    a.write(f"  Linhas finais: {len(resultado['df_limpo'])}\n")
                    a.write(f"  Colunas: {', '.join(str(c) for c in resultado['df_limpo'].columns)}\n")
                    a.write(f"  Duplicatas removidas: {resultado['info_duplicatas']['duplicatas_removidas']}\n")
                    a.write(f"  Colunas convertidas pra número: {resultado['info_numericas']['col_convertidas']}\n")
                    a.write(f"  Colunas de texto com nulo tratado: {resultado['info_nulos']['col_nulos']}\n")
                    a.write(f"  Colunas numéricas com nulo mantido vazio: {resultado['info_nulos']['col_numericas_mantidas']}\n")
                    if arquivos_saida and nome in arquivos_saida:
                        a.write(f"  Arquivo gerado: {arquivos_saida[nome]}\n")
                    a.write("\n")

            if tempo_execucao is not None:
                a.write(f"Tempo de execução: {tempo_execucao:.2f} segundo(s)\n")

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

            if tempo_execucao is not None:
                a.write(f"Tempo de execução: {tempo_execucao:.2f} segundo(s)\n")

            a.write("________________________________________________________________________________________________________\n")

            if falhas:
                a.write("Falhas detectadas\n")
                a.write(f"Número de falhas registradas: {len(falhas)}\n")

                for falha in falhas:
                    nome = falha.get('arquivo', 'desconhecido')
                    funcao = falha.get('funcao', 'desconhecido')
                    motivo = falha.get('motivo', 'desconhecido')
                    a.write(f"Arquivo: {nome} | falhou em: {funcao} | motivo: {motivo}\n")
            logger.warning("Relatório técnico gerado (execução com falha): %s", nome_arquivo)
            return
