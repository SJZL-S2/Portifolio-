import os
import sys
import tempfile
import logging
import sqlite3

# Roda de qualquer pasta: o conferir.py acha os outros arquivos pela própria localização
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import conexao_banco
import criar_banco
import juntar_tabelas
import gerar_insights
import gerar_relatorio

logger = logging.getLogger("conferir")
for modulo in (conexao_banco, criar_banco, juntar_tabelas, gerar_insights, gerar_relatorio):
    modulo.logger = logger

# Valores de referência, calculados nos dados de exemplo (100 vendas, 12 vendedores, 20 produtos)
ESPERADO = {
    "kpis": {"faturamento_total": 449516.31, "ticket_medio": 4495.16, "total_pedidos": 100, "qtd_produtos_vendidos": 544},
    "top_5_produtos": [
        ("Notebook 14 pol", 144351.45), ("Notebook 15 pol", 89579.23), ("Monitor 27 pol", 78787.76),
        ("Impressora Laser", 40719.81), ("Tablet 10 pol", 27312.72),
    ],
    "vendas_por_categoria": {"Eletrônicos": 403974.09, "Periféricos": 32983.95, "Acessórios": 12558.27},
    "top_3_vendedores": [("Elaine Costa", 80172.03), ("Ana Souza", 68171.47), ("Isabela Rocha", 66595.05)],
    "vendas_por_mes": [("2026-01", 184160.84), ("2026-02", 143103.95), ("2026-03", 122251.52)],
    "insights": {"produto_mais_vendido_qtd": "Monitor 27 pol", "categoria_dominante": "Eletrônicos", "mes_pico": "2026-01"},
}

COLUNAS_JOIN = ["vendedor", "regiao", "produto", "categoria", "data", "quantidade", "valor_unitario"]

resultados = {"OK": 0, "ERRO": 0, "PENDENTE": 0}


def _mostrar(status, nome, detalhe=""):
    resultados[status] += 1
    texto = f"[{status:8s}] {nome}"
    if detalhe:
        texto += f"\n             {detalhe}"
    print(texto)


def _checar(nome, condicao, detalhe_se_errado=""):
    _mostrar("OK" if condicao else "ERRO", nome, "" if condicao else detalhe_se_errado)


def _pares(df):
    """Transforma um DataFrame [nome, total] numa lista de (nome, total arredondado)."""
    return [(linha.iloc[0], round(float(linha["total"]), 2)) for _, linha in df.iterrows()]


def _iguais(obtido, esperado):
    return abs(float(obtido) - float(esperado)) < 0.01


def conferir_criacao(caminho_db):
    print("\n--- PASSO 1: criar o banco ---")
    banco = criar_banco.criando_banco(caminho_db)
    _checar("banco criado com 12 vendedores, 20 produtos e 100 vendas",
            banco["status"] == "OK" and banco["dados"] == {"vendedores": 12, "produtos": 20, "vendas": 100},
            f"resultado: {banco}")

    conexao = conexao_banco.conectar_banco(caminho_db)
    try:
        try:
            conexao.execute("INSERT INTO vendas (vendedor_id, produto_id, data, quantidade, valor_unitario) VALUES ('V999', 'P001', '2026-01-01', 1, 1.0)")
            _mostrar("ERRO", "chave estrangeira ligada", "uma venda de um vendedor que não existe entrou no banco")
        except sqlite3.IntegrityError:
            _mostrar("OK", "chave estrangeira ligada (venda de vendedor inexistente foi recusada)")
        conexao.rollback()
    finally:
        conexao.close()
    return banco["status"] == "OK"


def conferir_join(caminho_db):
    print("\n--- PASSO 2: juntar as tabelas ---")
    resultado = juntar_tabelas.juntando_tabelas(caminho_db)

    _checar("juntando_tabelas terminou com status OK", resultado["status"] == "OK", f"resultado: {resultado}")
    if resultado["status"] != "OK":
        return
    df = resultado["dados"]

    _checar("tem 100 linhas (nenhuma venda perdida no JOIN)", len(df) == 100, f"tem {len(df)} linha(s)")
    faltando = [c for c in COLUNAS_JOIN if c not in df.columns]
    _checar(f"tem as colunas {COLUNAS_JOIN}", not faltando, f"faltam as colunas: {faltando}; colunas atuais: {list(df.columns)}")
    if faltando:
        return
    _checar("não tem valores vazios", int(df[COLUNAS_JOIN].isna().sum().sum()) == 0, "tem valores vazios (algum JOIN deixou linha sem par)")
    faturamento = float((df["quantidade"] * df["valor_unitario"]).sum())
    _checar("quantidade x valor_unitario soma 449516.31", _iguais(faturamento, 449516.31), f"soma {faturamento:.2f}")
    _checar("vendedor e produto vieram como nomes (e não como códigos)",
            "Ana Souza" in set(df["vendedor"]) and "Notebook 14 pol" in set(df["produto"]),
            f"exemplo de vendedor: {df['vendedor'].iloc[0]!r}, de produto: {df['produto'].iloc[0]!r}")


def conferir_insights(caminho_db):
    print("\n--- PASSO 3: gerar os insights ---")
    retorno = gerar_insights.gerando_insights(caminho_db)

    _checar("gerando_insights terminou com status OK", retorno["status"] == "OK", f"resultado: {retorno}")
    if retorno["status"] != "OK":
        return None
    resumo = retorno["dados"]

    for chave in ("kpis", "top_5_produtos", "vendas_por_categoria", "top_3_vendedores", "vendas_por_mes", "insights"):
        if chave not in resumo:
            _mostrar("ERRO", f"'{chave}'", "essa chave não está no dicionário devolvido")

    if "kpis" in resumo:
        for nome, valor in ESPERADO["kpis"].items():
            obtido = resumo["kpis"].get(nome)
            _checar(f"kpis['{nome}'] = {valor}", obtido is not None and _iguais(obtido, valor), f"obtido: {obtido}")

    for chave in ("top_5_produtos", "top_3_vendedores", "vendas_por_mes"):
        if chave not in resumo:
            continue
        try:
            obtido = _pares(resumo[chave])
        except Exception as e:
            _mostrar("ERRO", f"{chave} (DataFrame com uma coluna de nome e a coluna 'total')", f"{type(e).__name__}: {e}")
            continue
        esperado = ESPERADO[chave]
        certo = len(obtido) == len(esperado) and all(a[0] == b[0] and _iguais(a[1], b[1]) for a, b in zip(obtido, esperado))
        _checar(f"{chave} (valores e ordem)", certo, f"esperado: {esperado}\n             obtido:   {obtido}")

    if "vendas_por_categoria" in resumo:
        try:
            obtido = dict(_pares(resumo["vendas_por_categoria"]))
            certo = set(obtido) == set(ESPERADO["vendas_por_categoria"]) and all(_iguais(obtido[k], v) for k, v in ESPERADO["vendas_por_categoria"].items())
            _checar("vendas_por_categoria (valores)", certo, f"esperado: {ESPERADO['vendas_por_categoria']}\n             obtido:   {obtido}")
        except Exception as e:
            _mostrar("ERRO", "vendas_por_categoria (DataFrame com 'categoria' e 'total')", f"{type(e).__name__}: {e}")

    if "insights" in resumo:
        for nome, valor in ESPERADO["insights"].items():
            obtido = resumo["insights"].get(nome)
            _checar(f"insights['{nome}'] = {valor}", obtido == valor, f"obtido: {obtido!r}")

    return resumo


def conferir_insights_com_outros_dados(pasta):
    """
    Roda o gerando_insights num banco com dados ALTERADOS. Nos dados de exemplo, algumas
    consultas com lógica errada dão a resposta certa por coincidência; aqui os vencedores mudam.
    """
    print("\n--- PASSO 3b: gerar os insights com outros dados ---")
    caminho_db = os.path.join(pasta, "outros_dados.db")
    criar_banco.criando_banco(caminho_db)
    conexao = conexao_banco.conectar_banco(caminho_db)
    try:
        conexao.executemany(
            "INSERT INTO vendas (vendedor_id, produto_id, data, quantidade, valor_unitario) VALUES (?, ?, ?, ?, ?)",
            [("V002", "P009", "2026-04-11", 500, 5.0),        # 500 unidades de um mouse barato
             ("V001", "P019", "2026-02-10", 1, 2000000.0)],   # uma venda de alto valor em Acessórios
        )
        conexao.commit()
    finally:
        conexao.close()

    retorno = gerar_insights.gerando_insights(caminho_db)
    if retorno["status"] != "OK":
        _mostrar("ERRO", "gerando_insights quebrou com outros dados", f"resultado: {retorno}")
        return

    esperado = {
        "produto_mais_vendido_qtd": ("Mouse Óptico", "o produto com mais UNIDADES vendidas (SUM(quantidade)), e não com mais linhas de venda"),
        "categoria_dominante": ("Acessórios", "a categoria com maior FATURAMENTO, e não com mais linhas de venda"),
        "mes_pico": ("2026-02", "o mês com maior FATURAMENTO, e não o mês da venda com mais unidades"),
    }
    for nome, (valor, dica) in esperado.items():
        obtido = retorno["dados"].get("insights", {}).get(nome)
        _checar(f"[outros dados] insights['{nome}'] = {valor}", obtido == valor, f"obtido: {obtido!r}. Lembre: {dica}.")


def conferir_relatorio(resumo):
    print("\n--- PASSO 4: relatório em PDF ---")
    if resumo is None:
        _mostrar("PENDENTE", "o relatório depende dos insights")
        return
    pasta_atual = os.getcwd()
    pasta_temporaria = tempfile.mkdtemp()
    os.chdir(pasta_temporaria)
    try:
        retorno = gerar_relatorio.criar_relatorio(resumo, "conferencia")
        saida = retorno["nome_saida"]
        _checar("PDF gerado", retorno["status"] == "OK" and os.path.exists(saida) and os.path.getsize(saida) > 1000, f"resultado: {retorno}")
    finally:
        os.chdir(pasta_atual)


def main():
    pasta = tempfile.mkdtemp()
    caminho_db = os.path.join(pasta, "conferencia.db")

    if not conferir_criacao(caminho_db):
        return
    conferir_join(caminho_db)
    resumo = conferir_insights(caminho_db)
    conferir_insights_com_outros_dados(pasta)
    conferir_relatorio(resumo)

    print(f"\nResumo: {resultados['OK']} ok, {resultados['ERRO']} com erro, {resultados['PENDENTE']} pendente(s).")
    if resultados["ERRO"] == 0 and resultados["PENDENTE"] == 0:
        print("Tudo certo!")


if __name__ == "__main__":
    main()
