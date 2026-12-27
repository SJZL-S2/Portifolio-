import pandas as pd

from conexao_banco import conectar_banco

logger = None


def juntando_tabelas(caminho_db):
    """

    Junta as três tabelas, com a vendas como base, e devolve
    {"status", "dados", "lista_falhas"}, onde "dados" é um DataFrame
    com uma linha por venda e estas colunas:

        vendedor, produto, regiao, categoria, data, quantidade, valor_unitario

    "vendedor" e "produto" são os NOMES (que vêm das tabelas vendedores
    e produtos), não os códigos.

    """

    conexao = None
    lista_falhas = []

    try:
        conexao = conectar_banco(caminho_db)
        df = pd.read_sql_query("""
        SELECT v.nome AS vendedor,
               p.nome AS produto,
               v.regiao,
               p.categoria,
               vd.data,
               vd.quantidade,
               vd.valor_unitario

        FROM vendas vd
        INNER JOIN vendedores v ON vd.vendedor_id = v.vendedor_id
        INNER JOIN produtos p ON vd.produto_id = p.produto_id

        """, conexao)

        logger.info("Tabelas juntadas: %d linha(s) x %d coluna(s).", *df.shape)
        return {"status": "OK", "dados": df, "lista_falhas": lista_falhas}

    except Exception as e:
        logger.error("Não foi possível juntar as tabelas de %s: %s", caminho_db, e)
        lista_falhas.append({"arquivo": caminho_db, "funcao": "juntar_tabelas", "motivo": str(e)})
        return {"status": "ERRO", "dados": None, "lista_falhas": lista_falhas}

    finally:
        if conexao is not None:
            conexao.close()
