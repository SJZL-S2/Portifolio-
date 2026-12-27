from concurrent.futures import ThreadPoolExecutor

logger = None


def exportando_tabelas(tabelas, extensao, data, max_operacoes=4):
    """

    Exporta cada tabela para o seu PRÓPRIO arquivo (csv ou excel),
    porque a ferramenta de análise recebe uma tabela por arquivo e cria
    as relações entre elas. Devolve {nome_da_tabela: caminho_do_arquivo}.

    Os nomes dos arquivos são definidos aqui, na thread principal,
    antes de qualquer gravação: o conjunto de nomes já usados é
    compartilhado entre as tabelas, e mexer nele de várias threads ao
    mesmo tempo poderia dar o mesmo nome a dois arquivos. A gravação em
    si roda em paralelo, uma tabela por tarefa.

    O try/except fica dentro de cada tarefa: uma tabela que não puder
    ser gravada não derruba as outras.

    """

    arquivos = {}
    lista_falhas = []
    nomes_usados = set()
    trabalhos = []

    for nome_tabela, df in tabelas.items():
        nome_base = _nome_de_arquivo(nome_tabela)

        #. Dois nomes de tabela diferentes podem virar o mesmo nome de
        #. arquivo depois da limpeza dos caracteres. Sem isso o segundo
        #. arquivo sobrescreveria o primeiro sem avisar.
        nome_unico = nome_base
        contador = 1
        while nome_unico in nomes_usados:
            contador += 1
            nome_unico = f"{nome_base}_{contador}"
        nomes_usados.add(nome_unico)

        trabalhos.append((nome_tabela, df, nome_unico))

    with ThreadPoolExecutor(max_workers=max_operacoes) as executor:
        retornos = list(executor.map(lambda trabalho: _exportando_tabela(trabalho, extensao, data), trabalhos))

    for retorno in retornos:
        if retorno["falha"]:
            lista_falhas.append(retorno["falha"])
        else:
            arquivos[retorno["nome"]] = retorno["caminho"]

    if len(arquivos) == 0:
        logger.critical("Nenhuma tabela foi exportada.")
        return {"status": "ERRO", "arquivos": {}, "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos": arquivos,
        "lista_falhas": lista_falhas,
        }


def _exportando_tabela(trabalho, extensao, data):
    """

    Grava UMA tabela e devolve o próprio resultado, sem mexer em nada
    compartilhado com as outras threads.

    """

    nome_tabela, df, nome_unico = trabalho

    try:
        if extensao == "excel":
            caminho = f"{nome_unico}_{data}.xlsx"
            df.to_excel(caminho, index=False)
        else:
            caminho = f"{nome_unico}_{data}.csv"
            df.to_csv(caminho, index=False)

        logger.info("Tabela '%s' exportada em: %s", nome_tabela, caminho)
        return {"nome": nome_tabela, "caminho": caminho, "falha": None}

    except Exception as e:
        logger.error("Não foi possível exportar a tabela '%s': %s", nome_tabela, e)
        falha = {"arquivo": nome_tabela, "funcao": "exportar_tabelas", "motivo": str(e)}
        return {"nome": nome_tabela, "caminho": None, "falha": falha}


def _nome_de_arquivo(nome_tabela):
    """

    Troca por "_" os caracteres que não podem aparecer no nome de um
    arquivo (barra, dois pontos, aspas...). Letras com acento, números,
    espaço, "-" e "_" ficam como estão.

    """

    limpo = "".join(c if (c.isalnum() or c in " -_") else "_" for c in nome_tabela).strip()
    return limpo or "tabela"
