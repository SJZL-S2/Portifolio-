import os
from typing import List, Dict, Any, Tuple
from logging import Logger
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

logger: Logger | None = None

CARACTERES_INVALIDOS_ABA = ':\\/?*[]'

EXTENSOES_CONHECIDAS = (".csv", ".xlsx", ".json", ".pdf", ".db", ".sqlite", ".sqlite3")


def escrevendo_excel(arquivos: List[Tuple[str, pd.DataFrame]], nome_saida: str) -> Dict[str, Any]:
    """

    Recebe a lista de tuplas (nome, df) já limpas e escreve cada uma
    em uma aba de um único arquivo Excel, com formatação padrão de
    cabeçalho, linhas zebradas e largura de coluna automática.

    """

    estilos_cabecalho = _estilo_formatacao_cabecalho()
    lista_falhas = []

    planilha = openpyxl.Workbook()

    for nome, dados in arquivos:
        logger.debug("Formatando aba de %s (%d linha(s) x %d coluna(s)).", nome, *dados.shape)
        try:
            nome_aba = _nome_aba_valido(nome)
            aba = planilha.create_sheet(nome_aba)

            linha = Side(style="thin", color="000000")
            borda_completa = Border(left=linha, right=linha, top=linha, bottom=linha)

            for n_coluna, coluna in enumerate(dados.columns, start=1):
                cell = aba.cell(row=1, column=n_coluna, value=coluna)
                cell.font = estilos_cabecalho["fonte"]
                cell.fill = estilos_cabecalho["fundo"]
                cell.alignment = estilos_cabecalho["posicao"]
                cell.border = borda_completa


            for n_linha, linha in enumerate(dados.itertuples(index=False), start=2):
                for n_coluna, valor in enumerate(linha, start=1):
                    celula = aba.cell(row=n_linha, column=n_coluna, value=valor)
                    celula.alignment = Alignment(horizontal="center", vertical="center")
                    celula.border = borda_completa

                if n_linha % 2 == 0:
                    for n_coluna in range(1, len(dados.columns) + 1):
                        aba.cell(row=n_linha, column=n_coluna).fill = PatternFill("solid", fgColor="d3d3d3")

            for n_coluna, coluna in enumerate(dados.columns, start=1):
                maior_valor = max([len(str(coluna))] + [len(str(v)) for v in dados[coluna]])
                aba.column_dimensions[get_column_letter(n_coluna)].width = maior_valor + 2

            logger.debug("Largura de coluna ajustada pra %d coluna(s) na aba '%s'.", len(dados.columns), nome_aba)
            logger.info("Aba '%s' formatada com sucesso (%d linha(s)).", nome_aba, len(dados))

        except Exception as e:
            logger.error("Não foi possível formatar a aba de %s: %s", nome, e)
            falha = {"arquivo": nome, "funcao": "escrevendo_excel", "motivo": str(e)}
            lista_falhas.append(falha)


    if "Sheet" in planilha.sheetnames and len(planilha.sheetnames) > 1:
        del planilha["Sheet"]

    if len(lista_falhas) == len(arquivos):
        logger.critical("Nenhuma aba pôde ser formatada.")
        return {"status": "ERRO", "nome_saida": None, "lista_falhas": lista_falhas}

    planilha.save(nome_saida)
    logger.info("Planilha final salva em: %s", nome_saida)

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "nome_saida": nome_saida,
        "lista_falhas": lista_falhas,
    }


def _nome_aba_valido(nome: str) -> str:
    """

    Limpa o nome recebido pra virar um nome de aba válido no Excel:
    tira o caminho de pasta (se tiver), a extensão, os caracteres
    proibidos, e corta em 31 caracteres (limite do Excel).

    """
    nome_aba = os.path.basename(nome)

    for ext in EXTENSOES_CONHECIDAS:
        if ext in nome_aba:
            nome_aba = nome_aba.replace(ext, "")
            break

    for caractere in CARACTERES_INVALIDOS_ABA:
        nome_aba = nome_aba.replace(caractere, "_")
    return nome_aba[:31]


def _estilo_formatacao_cabecalho() -> Dict[str, Any]:
    """

    Define os estilos padrão para os cabeçalhos das abas.

    """
    fonte_cabecalho = Font(
        bold=True,
        color="000000",
        size=12,
    )
    fundo_cabecalho = PatternFill(
        "solid",
        fgColor="383838",
    )
    posicao_cabecalho = Alignment(
        horizontal="center",
        vertical="center",
    )

    return {
        "fonte": fonte_cabecalho,
        "fundo": fundo_cabecalho,
        "posicao": posicao_cabecalho,
    }
