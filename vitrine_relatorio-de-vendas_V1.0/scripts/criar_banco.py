from conexao_banco import conectar_banco
from dados_exemplo import VENDEDORES, PRODUTOS, VENDAS

logger = None


def criando_banco(caminho_db):
    """

    Cria o banco do zero (apaga as tabelas se já existirem) e insere
    os dados que estão no dados_exemplo.py.

    A ordem importa por causa das chaves estrangeiras: as tabelas
    "mães" (vendedores e produtos) são criadas e preenchidas ANTES da
    "filha" (vendas), e na hora de apagar é o contrário.

    Devolve {"status", "dados", "lista_falhas"}, onde "dados" é a
    quantidade de linhas de cada tabela criada.

    """

    conexao = None
    lista_falhas = []

    try:
        conexao = conectar_banco(caminho_db)

        conexao.executescript("""
        DROP TABLE IF EXISTS vendas;
        DROP TABLE IF EXISTS vendedores;
        DROP TABLE IF EXISTS produtos;

        CREATE TABLE vendedores (
            vendedor_id     TEXT PRIMARY KEY,
            nome            TEXT NOT NULL,
            regiao          TEXT NOT NULL
        );

        CREATE TABLE produtos (
            produto_id      TEXT PRIMARY KEY,
            nome            TEXT NOT NULL,
            categoria       TEXT NOT NULL,
            preco_sugerido  REAL NOT NULL
        );

        CREATE TABLE vendas (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            vendedor_id     TEXT    NOT NULL,
            produto_id      TEXT    NOT NULL,
            data            TEXT    NOT NULL,
            quantidade      INTEGER NOT NULL,
            valor_unitario  REAL    NOT NULL,
            FOREIGN KEY (vendedor_id) REFERENCES vendedores(vendedor_id),
            FOREIGN KEY (produto_id)  REFERENCES produtos(produto_id)
        );
        """)

        conexao.executemany("INSERT INTO vendedores VALUES (?, ?, ?)", VENDEDORES)
        logger.debug("Vendedores inseridos: %d", len(VENDEDORES))
        conexao.executemany("INSERT INTO produtos VALUES (?, ?, ?, ?)", PRODUTOS)
        logger.debug("Produtos inseridos: %d", len(PRODUTOS))
        conexao.executemany(
            "INSERT INTO vendas (vendedor_id, produto_id, data, quantidade, valor_unitario) VALUES (?, ?, ?, ?, ?)",
            VENDAS,
        )
        logger.debug("Vendas inseridas: %d", len(VENDAS))
        conexao.commit()

        contagens = {}
        for tabela in ("vendedores", "produtos", "vendas"):
            contagens[tabela] = conexao.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]

        logger.info("Banco criado em %s: %s", caminho_db, contagens)
        return {"status": "OK", "dados": contagens, "lista_falhas": lista_falhas}

    except Exception as e:
        logger.error("Não foi possível criar o banco %s: %s", caminho_db, e)
        lista_falhas.append({"arquivo": caminho_db, "funcao": "criar_banco", "motivo": str(e)})
        return {"status": "ERRO", "dados": {}, "lista_falhas": lista_falhas}

    finally:
        if conexao is not None:
            conexao.close()
