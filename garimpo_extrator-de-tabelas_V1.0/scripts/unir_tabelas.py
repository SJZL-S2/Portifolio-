import os
import pandas as pd
from concurrent.futures import ThreadPoolExecutor

logger = None


def unindo_tabelas(tuplas, max_operacoes=4):
    """

    Recebe a lista de tuplas (nome, DataFrame) do coletar_arquivos e
    devolve um dicionário {nome_da_tabela: DataFrame}, uma entrada por
    tabela de verdade.

    Um PDF com a tabela espalhada em várias páginas chega aqui em
    vários DataFrames (vendas.pdf_p1, vendas.pdf_p2...). Se eles têm
    as MESMAS colunas, viram uma tabela só (vendas). Se as colunas
    são diferentes, são tabelas diferentes e continuam separadas.

    Montar a lista de trabalhos (ordenar, agrupar e nomear) acontece
    aqui na thread principal. Só a união de cada tabela roda em
    paralelo, porque uma tabela não depende da outra.

    """

    logger.info("Unindo %d tabela(s) coletada(s)...", len(tuplas))

    # As threads do coletar_arquivos terminam em ordem imprevisível,
    # então ordena aqui: sem isso as páginas poderiam ser coladas fora
    # de ordem, e o resultado mudaria de uma execução pra outra.
    separadas = []
    for nome, df in tuplas:
        tabela, pagina = _separando_nome(nome)
        separadas.append((tabela, pagina, nome, df))
    separadas.sort(key=lambda item: (item[0], item[1], item[2]))

    # Chave do grupo: nome da tabela + colunas. Mesmo nome com colunas
    # diferentes não pode ser colado numa tabela só.
    grupos = {}
    lista_falhas = []
    for tabela, pagina, nome, df in separadas:
        try:
            chave = (tabela, tuple(df.columns))
            grupos.setdefault(chave, []).append((pagina, df))
        except Exception as e:
            logger.error("Não foi possível agrupar %s: %s", nome, e)
            lista_falhas.append({"arquivo": nome, "funcao": "unir_tabelas", "motivo": str(e)})

    estruturas_por_tabela = {}
    for tabela, colunas in grupos:
        estruturas_por_tabela[tabela] = estruturas_por_tabela.get(tabela, 0) + 1

    trabalhos = []
    contador = {}
    for (tabela, colunas), paginas in grupos.items():
        nome_final = tabela
        if estruturas_por_tabela[tabela] > 1:
            # Mesmo nome com estruturas diferentes: não pode sobrescrever.
            # Em PDF usa a página onde a estrutura começa; nos outros formatos, numera.
            primeira_pagina = paginas[0][0]
            if primeira_pagina > 0:
                nome_final = f"{tabela}_p{primeira_pagina}"
            else:
                contador[tabela] = contador.get(tabela, 0) + 1
                nome_final = f"{tabela}_{contador[tabela]}"
            logger.warning("A tabela '%s' aparece com estruturas diferentes. Esta ficou como '%s'.", tabela, nome_final)

        trabalhos.append((nome_final, paginas))

    with ThreadPoolExecutor(max_workers=max_operacoes) as executor:
        resultados = list(executor.map(_unindo_grupo, trabalhos))

    tabelas = {}
    for resultado in resultados:
        if resultado["falha"]:
            lista_falhas.append(resultado["falha"])
        else:
            tabelas[resultado["nome"]] = resultado["df"]

    logger.info("União concluída: %d tabela(s) final(is).", len(tabelas))

    if len(tabelas) == 0:
        logger.critical("Nenhuma tabela restou depois da união.")
        return {"status": "ERRO", "tabelas": {}, "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "tabelas": tabelas,
        "lista_falhas": lista_falhas,
        }


def _unindo_grupo(trabalho):
    """

    Une UMA tabela (as páginas já vêm em ordem). Devolve o próprio
    resultado e não mexe em nada compartilhado com as outras threads:
    quem junta os resultados é a thread principal.

    """

    nome_final, paginas = trabalho

    try:
        dfs = [df for pagina, df in paginas]
        df_unido = pd.concat(dfs, ignore_index=True)
        logger.debug("Tabela '%s': %d parte(s) unida(s), %d linha(s).", nome_final, len(dfs), len(df_unido))
        return {"nome": nome_final, "df": df_unido, "falha": None}
    except Exception as e:
        logger.error("Não foi possível unir a tabela '%s': %s", nome_final, e)
        falha = {"arquivo": nome_final, "funcao": "unir_tabelas", "motivo": str(e)}
        return {"nome": nome_final, "df": None, "falha": falha}


def _separando_nome(nome):
    """

    Descobre, a partir do nome da tupla, qual é a tabela e qual é a
    página dela. Os nomes vêm dos abridores:
    - PDF: "vendas.pdf_p2"   -> ("vendas", 2)
    - SQL: "loja.db_vendas"  -> ("vendas", 0)
    - CSV: "vendas.csv"      -> ("vendas", 0)

    """

    if ".pdf_p" in nome:
        base, pagina = nome.rsplit(".pdf_p", 1)
        if pagina.isdigit():
            return base, int(pagina)

    for marcador in (".db_", ".sqlite_", ".sqlite3_"):
        if marcador in nome:
            return nome.split(marcador, 1)[1], 0

    return os.path.splitext(nome)[0], 0
