import pandas as pd

from conexao_banco import conectar_banco

logger = None


def gerando_insights(caminho_db):
    """

    Calcula os insights do relatório COM SQL e devolve
    {"status", "dados", "lista_falhas"}, onde "dados" é o dicionário
    "resumo" que o gerar_relatorio.py espera:

        resumo = {
            "kpis": {
                "faturamento_total": ...,      # soma de quantidade * valor_unitario
                "ticket_medio": ...,           # média de quantidade * valor_unitario
                "total_pedidos": ...,          # quantidade de linhas de venda
                "qtd_produtos_vendidos": ...,  # soma de quantidade
            },
            "top_5_produtos":       DataFrame [produto, total]   (5 linhas, do maior pro menor)
            "vendas_por_categoria": DataFrame [categoria, total]
            "top_3_vendedores":     DataFrame [vendedor, total]  (3 linhas, do maior pro menor)
            "vendas_por_mes":       DataFrame [mes, total]       (mes no formato AAAA-MM, em ordem)
            "insights": {
                "produto_mais_vendido_qtd": ...,  # nome do produto com mais UNIDADES vendidas
                "categoria_dominante": ...,       # categoria com maior faturamento
                "mes_pico": ...,                  # mês com maior faturamento (AAAA-MM)
            },
        }

    "total" nas tabelas é sempre o faturamento: SUM(quantidade * valor_unitario).

    """

    resumo = {}
    kpis = {}
    insights = {}

    conexao = None
    lista_falhas = []

    try:
        conexao = conectar_banco(caminho_db)

        #. A view fica gravada no banco (esta função escreve nele); o DROP IF EXISTS deixa rodar de novo sem erro
        conexao.execute("DROP VIEW IF EXISTS vendas_completa")
        conexao.execute("""
            CREATE VIEW vendas_completa AS
            SELECT 
                v.nome AS vendedor,
                p.nome AS produto,
                v.regiao,
                p.categoria,
                vd.data,
                vd.quantidade,
                vd.valor_unitario,
                (vd.quantidade * vd.valor_unitario) AS total
            FROM vendas vd
            INNER JOIN vendedores v ON vd.vendedor_id = v.vendedor_id
            INNER JOIN produtos p ON vd.produto_id = p.produto_id
        """)
        conexao.commit()
        
        faturamento_total = conexao.execute("SELECT SUM(total) FROM vendas_completa").fetchone()[0]
        kpis["faturamento_total"] = faturamento_total

        ticket_medio = conexao.execute("SELECT AVG(total) FROM vendas_completa").fetchone()[0]
        kpis["ticket_medio"] = ticket_medio

        total_pedidos = conexao.execute("SELECT COUNT(*) FROM vendas_completa").fetchone()[0]
        kpis["total_pedidos"] = total_pedidos

        qtd_produtos_vendidos = conexao.execute("SELECT SUM(quantidade) FROM vendas_completa").fetchone()[0]
        kpis["qtd_produtos_vendidos"] = qtd_produtos_vendidos

        resumo["kpis"] = kpis
        logger.debug("KPIs calculados: %s", kpis)

        top_5_produtos = pd.read_sql_query("""
            SELECT produto, SUM(total) as total 
            FROM vendas_completa 
            GROUP BY produto 
            ORDER BY total DESC LIMIT 5
        """, conexao)
        resumo["top_5_produtos"] = top_5_produtos

        vendas_por_categoria = pd.read_sql_query("""
            SELECT categoria, SUM(total) as total 
            FROM vendas_completa 
            GROUP BY categoria
        """, conexao)
        resumo["vendas_por_categoria"] = vendas_por_categoria

        top_3_vendedores = pd.read_sql_query("""
            SELECT vendedor, SUM(total) as total 
            FROM vendas_completa 
            GROUP BY vendedor 
            ORDER BY total DESC LIMIT 3
        """, conexao)
        resumo["top_3_vendedores"] = top_3_vendedores

        vendas_por_mes = pd.read_sql_query("""
            SELECT strftime('%Y-%m', data) AS mes, SUM(total) as total
            FROM vendas_completa 
            GROUP BY mes ORDER BY mes
        """, conexao)
        resumo["vendas_por_mes"] = vendas_por_mes
        logger.debug("Rankings e vendas por categoria e por mês calculados.")


        #. Mais vendido = mais UNIDADES (SUM(quantidade)); COUNT(*) conta quantas linhas de venda o produto tem
        produto_mais_vendido_qtd = conexao.execute("""
            SELECT produto
            FROM vendas_completa
            GROUP BY produto 
            ORDER BY SUM(quantidade) DESC LIMIT 1
        """).fetchone()[0]

        #. Dominante = maior FATURAMENTO (SUM(total)), como diz a docstring, e não a categoria com mais linhas de venda
        categoria_dominante = conexao.execute("""
            SELECT categoria
            FROM vendas_completa
            GROUP BY categoria
            ORDER BY SUM(total) DESC LIMIT 1
        """).fetchone()[0]

        #. Pico = o MÊS que mais faturou: agrupa por mês e soma o total. O ORDER BY quantidade antigo pegava
        #. o mês de uma venda isolada (e, com empate de quantidade, um mês qualquer entre as empatadas)
        mes_pico = conexao.execute("""
            SELECT strftime('%Y-%m', data) AS mes_pico
            FROM vendas_completa
            GROUP BY mes_pico
            ORDER BY SUM(total) DESC LIMIT 1
        """).fetchone()[0]

        insights["produto_mais_vendido_qtd"] = produto_mais_vendido_qtd
        insights["categoria_dominante"] = categoria_dominante
        insights["mes_pico"] = mes_pico
        resumo["insights"] = insights

        logger.info("Insights calculados: %s", insights)
        return {"status": "OK", "dados": resumo, "lista_falhas": lista_falhas}

    except Exception as e:
        logger.error("Não foi possível calcular os insights de %s: %s", caminho_db, e)
        lista_falhas.append({"arquivo": caminho_db, "funcao": "gerar_insights", "motivo": str(e)})
        return {"status": "ERRO", "dados": {}, "lista_falhas": lista_falhas}

    finally:
        if conexao is not None:
            conexao.close()
