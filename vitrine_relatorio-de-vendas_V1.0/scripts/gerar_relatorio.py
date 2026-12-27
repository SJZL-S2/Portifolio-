import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, PageBreak,
    Table, TableStyle, Image,
)
import matplotlib.pyplot as plt


logger = None

# Nome legível de cada item do relatório (a chave do dicionário vira o texto
# que aparece no PDF). Chave que não estiver aqui aparece com o nome da própria chave.
ROTULOS = {
    "faturamento_total": "Faturamento total",
    "ticket_medio": "Ticket médio",
    "total_pedidos": "Total de vendas",
    "qtd_produtos_vendidos": "Unidades vendidas",
    "produto_mais_vendido_qtd": "Produto mais vendido (unidades)",
    "categoria_dominante": "Categoria dominante (faturamento)",
    "mes_pico": "Mês de pico (faturamento)",
}

CHAVES_MONETARIAS = {"faturamento_total", "ticket_medio"}


def _formatar_moeda(valor):
    """

    Formata um número no padrão monetário brasileiro (ponto pra
    milhar, vírgula pra decimal) — o f-string ":,.2f" do Python só
    formata no padrão americano (vírgula pra milhar, ponto pra
    decimal), então faz a troca na mão depois. Evita usar o módulo
    "locale" porque ele depende do sistema ter o pt_BR instalado, o
    que varia de máquina pra máquina (principalmente no Windows).

    """
    return f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def criar_relatorio(resumo, data):
    """

    Função mãe: recebe o "resumo" JÁ CALCULADO (pelas consultas SQL do
    gerar_insights.py) e só desenha o PDF. Este módulo não calcula
    nada: quem calcula é o SQL.

    "data" é o timestamp da execução, pra não sobrescrever o relatório
    de uma execução anterior.

    O "resumo" é um dicionário com estas chaves:
    - "kpis": dicionário com faturamento_total, ticket_medio,
      total_pedidos e qtd_produtos_vendidos
    - "top_5_produtos": DataFrame com as colunas produto, total
    - "vendas_por_categoria": DataFrame com as colunas categoria, total
    - "top_3_vendedores": DataFrame com as colunas vendedor, total
    - "vendas_por_mes": DataFrame com as colunas mes, total (mes = AAAA-MM)
    - "insights": dicionário com produto_mais_vendido_qtd,
      categoria_dominante e mes_pico

    Devolve {"status", "nome_saida", "lista_falhas"}.

    """

    saida = f"relatorio_vendas_{data}.pdf"

    try:
        _validar_resumo(resumo)
        _criar_relatorio_pdf(resumo, saida, data)
    except Exception as e:
        logger.error("Não foi possível gerar o relatório %s: %s", saida, e)
        falha = {"arquivo": saida, "funcao": "gerar_relatorio", "motivo": str(e)}
        return {"status": "ERRO", "nome_saida": None, "lista_falhas": [falha]}

    logger.info("Relatório gerado: %s", saida)
    return {"status": "OK", "nome_saida": saida, "lista_falhas": []}


def _validar_resumo(resumo):
    """

    Confere se o resumo tem tudo o que o relatório precisa, e avisa
    o que está faltando em vez de deixar o erro aparecer no meio do
    desenho do PDF.

    """

    esperado = {
        "top_5_produtos": ["produto", "total"],
        "vendas_por_categoria": ["categoria", "total"],
        "top_3_vendedores": ["vendedor", "total"],
        "vendas_por_mes": ["mes", "total"],
    }
    problemas = []

    for chave in ("kpis", "insights"):
        if chave not in resumo:
            problemas.append(f"falta a chave '{chave}'")

    for chave, colunas in esperado.items():
        if chave not in resumo:
            problemas.append(f"falta a chave '{chave}'")
            continue
        faltando = [c for c in colunas if c not in resumo[chave].columns]
        if faltando:
            problemas.append(f"'{chave}' precisa das colunas {colunas}, mas faltam {faltando}")

    if problemas:
        raise ValueError("Resumo incompleto: " + "; ".join(problemas))


def _criar_relatorio_pdf(resumo, saida, data):
    doc = SimpleDocTemplate(
        saida,
        pagesize=A4,
        topMargin=2.5 * cm,
        bottomMargin=2.5 * cm,
    )

    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("Relatório de Vendas", styles["Title"]))
    story.append(Spacer(1, 12))

    story.append(Paragraph(
        "Este relatório resume as vendas registradas no banco de dados SQLite. "
        "Todos os números foram calculados com consultas SQL sobre as tabelas de "
        "vendas, vendedores e produtos, e estão organizados por produto, "
        "categoria, vendedor e mês.",
        styles["Normal"],
    ))
    story.append(Spacer(1, 20))

    # ------------------------------ #
    # DEF: INFORMAÇÕES GERAIS + INSIGHTS / PAG 1
    # ------------------------------ #

    story.append(Paragraph("<b>Informações gerais (KPIs)</b>", styles["Heading2"]))
    story.append(Spacer(1, 15))

    for chave, valor in resumo["kpis"].items():
        nome_legivel = ROTULOS.get(chave, chave)
        if chave in CHAVES_MONETARIAS:
            texto = f"{nome_legivel}: R$ {_formatar_moeda(valor)}"
        else:
            texto = f"{nome_legivel}: {int(valor)}"
        story.append(Paragraph(texto, styles["Normal"]))

    story.append(Spacer(1, 16))

    story.append(Paragraph("<b>Insights</b>", styles["Heading2"]))
    story.append(Spacer(1, 10))
    for chave, valor in resumo["insights"].items():
        nome_legivel = ROTULOS.get(chave, chave)
        story.append(Paragraph(f"{nome_legivel}: {valor}", styles["Normal"]))

    story.append(PageBreak())

    # ------------------------------ #
    # DEF: GRÁFICOS / PAG 2
    # ------------------------------ #

    story.append(Paragraph("Relatório de Vendas", styles["Title"]))
    story.append(Spacer(1, 15))

    story.append(Paragraph("Gráficos", styles["Heading2"]))
    story.append(Spacer(1, 10))

    graficos = _gerador_grafico(resumo, data)

    # O espaço entre os gráficos só entra ENTRE eles. Um Spacer depois do último
    # estourava a página (os dois gráficos já ocupam quase tudo), e o PageBreak
    # logo em seguida deixava uma página em branco no meio do PDF.
    for i, caminho_grafico in enumerate(graficos.values()):
        if i > 0:
            story.append(Spacer(1, 20))
        story.append(Image(caminho_grafico, width=15 * cm, height=10 * cm))

    story.append(PageBreak())

    # ------------------------------ #
    # DEF: TABELAS / PAG 3
    # ------------------------------ #

    story.append(Paragraph("Relatório de Vendas", styles["Title"]))
    story.append(Spacer(1, 15))

    story.append(Paragraph("Tabelas", styles["Heading2"]))
    story.append(Spacer(1, 10))

    tabelas = _gerador_tabela(resumo)
    for titulo, tabela in tabelas:
        story.append(Paragraph(titulo, styles["Normal"]))
        story.append(tabela)
        story.append(Spacer(1, 20))

    try:
        doc.build(story)
    finally:
        # Os gráficos são só arquivos temporários pra montar o PDF
        for caminho_grafico in graficos.values():
            try:
                os.remove(caminho_grafico)
            except OSError as e:
                logger.warning("Não foi possível remover o gráfico temporário %s: %s", caminho_grafico, e)


def _gerador_grafico(resumo, data):
    graficos = {}

    plt.figure()
    resumo["vendas_por_categoria"].plot(x="categoria", y="total", kind="bar", legend=False)
    plt.title("Vendas por Categoria")
    plt.xlabel("")
    plt.ylabel("Faturamento (R$)")
    plt.xticks(rotation=0)
    plt.tight_layout()
    nome_grafico_categoria = f"grafico_vendas_categoria_{data}.png"
    plt.savefig(nome_grafico_categoria)
    plt.close()
    graficos["categoria"] = nome_grafico_categoria

    # Por mês e não por dia: com um dia por barra, as datas do eixo ficavam
    # umas em cima das outras e ninguém conseguia ler.
    plt.figure()
    resumo["vendas_por_mes"].plot(x="mes", y="total", kind="bar", legend=False)
    plt.title("Vendas por Mês")
    plt.xlabel("")
    plt.ylabel("Faturamento (R$)")
    plt.xticks(rotation=0)
    plt.tight_layout()
    nome_grafico_mes = f"grafico_vendas_por_mes_{data}.png"
    plt.savefig(nome_grafico_mes)
    plt.close()
    graficos["mes"] = nome_grafico_mes

    return graficos


def _gerador_tabela(resumo):
    """

    Monta uma Table do reportlab pra cada ranking do resumo
    (top_5_produtos, top_3_vendedores). Cada ranking é um DataFrame
    de duas colunas: o nome (produto, vendedor...) e o total.

    """
    tabelas = []

    nomes_tabelas = {
        "top_5_produtos": "Top 5 Produtos",
        "top_3_vendedores": "Top 3 Vendedores",
    }

    for chave, titulo in nomes_tabelas.items():
        ranking = resumo[chave]
        nome_coluna = ranking.columns[0].title()

        dados_formatados = [[nome_coluna, "Total"]]
        for _, linha in ranking.iterrows():
            dados_formatados.append([linha.iloc[0], f"R$ {_formatar_moeda(linha['total'])}"])

        n_colunas = len(dados_formatados[0])
        larguras = [15 * cm / n_colunas] * n_colunas
        tabela = Table(dados_formatados, colWidths=larguras)

        estilos = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#353636")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.HexColor("#DDDDDD")]),

        ]

        for l, linha in enumerate(dados_formatados[1:], start=1):
            for v, valor in enumerate(linha):
                if isinstance(valor, str) and valor.startswith("R$"):
                    estilos.append(("ALIGN", (v, l), (v, l), "RIGHT"))
                else:
                    estilos.append(("ALIGN", (v, l), (v, l), "CENTER"))

        tabela.setStyle(TableStyle(estilos))
        tabelas.append((titulo, tabela))

    return tabelas
