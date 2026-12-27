import sqlite3

logger = None


def conectar_banco(caminho_db):
    """

    Abre a conexão com o banco e liga a conferência das chaves
    estrangeiras. O SQLite NÃO confere chave estrangeira por padrão:
    o PRAGMA precisa ser executado em TODA conexão nova, e logo depois
    do connect (dentro de uma transação ele não faz efeito).

    Quem abre a conexão é quem fecha: use sempre dentro de um
    try/finally com conexao.close() no finally.

    """

    conexao = sqlite3.connect(caminho_db)
    conexao.execute("PRAGMA foreign_keys = ON")
    logger.debug("Conexão aberta com %s (chaves estrangeiras ligadas).", caminho_db)
    return conexao
