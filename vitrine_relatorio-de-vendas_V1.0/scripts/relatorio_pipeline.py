logger = None


def relatorio_pipeline(
        info=None, falhas=None,
        execucao_completa=False,
        nome_arquivo="relatorio_pipeline.txt",
        tempo_execucao=None,
        ):

    """

    Gera um relatório em txt, que informa:
    - Quantas linhas cada tabela do banco tem
    - A tabela joinada (linhas, colunas e o arquivo CSV)
    - Os KPIs calculados
    - O PDF do relatório e se o e-mail foi enviado
    - Quantas falhas ocorreram, onde e por quê
    - Tempo de execução

    "info" é um dicionário com o que já foi feito até o momento. Pode
    estar incompleto (quando o pipeline falha no meio), e cada item
    só aparece no relatório se existir. As chaves possíveis são:
    "banco", "tabela_joinada", "kpis", "relatorio_pdf" e "email".

    """

    info = info or {}

    with open(nome_arquivo, "a", encoding="utf-8") as a:
        a.write("=================================\n")
        a.write(" RELATÓRIO DO PIPELINE\n")
        a.write("=================================\n")
        a.write("\n")

        if execucao_completa:
            a.write("PIPELINE foi concluído com sucesso\n")
        else:
            a.write("O PIPELINE falhou\n")

        a.write("\n")

        if "banco" in info:
            a.write("Banco criado (linhas por tabela):\n")
            for tabela, linhas in info["banco"].items():
                a.write(f"  {tabela}: {linhas}\n")
            a.write("\n")

        if "tabela_joinada" in info:
            tabela = info["tabela_joinada"]
            a.write(f"Tabela joinada: {tabela['linhas']} linha(s)\n")
            a.write(f"  Colunas: {', '.join(tabela['colunas'])}\n")
            if tabela.get("arquivo"):
                a.write(f"  Arquivo gerado: {tabela['arquivo']}\n")
            a.write("\n")

        if "kpis" in info:
            a.write("KPIs:\n")
            for chave, valor in info["kpis"].items():
                a.write(f"  {chave}: {valor:.2f}\n" if isinstance(valor, float) else f"  {chave}: {valor}\n")
            a.write("\n")

        if info.get("relatorio_pdf"):
            a.write(f"Relatório em PDF: {info['relatorio_pdf']}\n")

        if "email" in info:
            a.write(f"E-mail: {info['email']}\n")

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

    if execucao_completa:
        logger.info("Relatório técnico gerado: %s", nome_arquivo)
    else:
        logger.warning("Relatório técnico gerado (execução com falha): %s", nome_arquivo)
