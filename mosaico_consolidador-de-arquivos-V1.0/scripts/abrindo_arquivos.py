import os
from typing import List, Dict, Any
from logging import Logger
from concurrent.futures import ThreadPoolExecutor, as_completed

from abrir_csv import abrindo_csv
from abrir_json import abrindo_json
from abrir_excel import abrindo_excel
from abrir_pdf import abrindo_pdf
from abrir_sql import abrindo_sql

logger: Logger | None = None


def validando_arquivos(arquivos: List[str], num_trabalhadores: int = 4) -> Dict[str, Any]:

    arquivos_agrupados = _agrupando_tipos(arquivos)
    if arquivos_agrupados["status"] == "ERRO":
        return {
            "status": "ERRO",
            "arquivos_abertos": [],
            "lista_falhas": _falhas_nao_identificados(arquivos_agrupados["n_i"]),
            }

    recomendacoes = _abridor_recomendado()

    arquivos_abertos = _abrindo_arquivos(recomendacoes, arquivos_agrupados["t"], num_trabalhadores)

    lista_falhas = list(arquivos_abertos["lista_falhas"]) + _falhas_nao_identificados(arquivos_agrupados["n_i"])

    if arquivos_abertos["status"] == "ERRO":
        return {
            "status": "ERRO",
            "arquivos_abertos": [],
            "lista_falhas": lista_falhas
            }

    status_final = arquivos_abertos["status"]
    if arquivos_agrupados["n_i"] and status_final == "OK":
        status_final = "PARCIAL"

    return {
        "status": status_final,
        "lista_sucessos": arquivos_abertos["arquivos_abertos"],
        "lista_falhas": lista_falhas
        }


def _falhas_nao_identificados(nao_identificados: List[str]) -> List[Dict[str, Any]]:
    """

    Converte a lista de arquivos com extensão não reconhecida pro
    mesmo formato de falha usado em todo o resto do pipeline.

    """
    return [
        {"arquivo": arquivo, "funcao": "_agrupando_tipos", "motivo": "Extensão não suportada."}
        for arquivo in nao_identificados
    ]


def _agrupando_tipos(arquivos: List[str]) -> Dict[str, Any]:
    """

    Agrupa todos os arquivos por tipos,
    repassando as informações para
    determinar como abrir cada grupo

    """

    tipos = {
        "csv": [],
        "excel": [],
        "json": [],
        "pdf": [],
        "sql": [],
        }

    nao_identificado = []

    for arquivo in arquivos:
        ext = os.path.splitext(arquivo)[1].lower().strip(".")

        if ext == "csv":
            tipos["csv"].append(arquivo)
        elif ext == "xlsx":
            tipos["excel"].append(arquivo)
        elif ext == "json":
            tipos["json"].append(arquivo)
        elif ext == "pdf":
            tipos["pdf"].append(arquivo)
        elif ext in ("db", "sqlite", "sqlite3"):
            tipos["sql"].append(arquivo)
        else:
            nao_identificado.append(arquivo)

    if len(nao_identificado) == len(arquivos):
        logger.critical("Nenhuma extensão compatível foi identificada.")
        return {"status": "ERRO", "n_i": nao_identificado}

    return {
        "status": "OK" if not nao_identificado else "PARCIAL",
        "t": tipos,
        "n_i": nao_identificado,
        }


def _abridor_recomendado() -> Dict[str, Any]:

    modulos_abertura = {
        "csv": abrindo_csv,
        "excel": abrindo_excel,
        "json": abrindo_json,
        "pdf": abrindo_pdf,
        "sql": abrindo_sql,
        }

    return modulos_abertura


def _abrindo_arquivos(recomendacoes: Dict[str, Any], arquivos: Dict[str, List[str]], num_trabalhadores: int = 4) -> Dict[str, Any]:
    """

    Roda cada módulo de abertura (csv, excel, json, pdf, sql) em paralelo,
    já que um tipo não depende do resultado do outro. Cada módulo, por sua
    vez, também abre os arquivos DAQUELE tipo em paralelo entre si (ex: 3
    csv ao mesmo tempo) — os dois níveis usam o mesmo num_trabalhadores,
    então o total de threads simultâneas pode chegar a
    num_trabalhadores × num_trabalhadores no pior caso (vários tipos,
    cada um com vários arquivos). Pra um projeto desse porte não é
    pesado, mas é bom ter em mente se num_trabalhadores crescer muito.

    """

    abertos = {
        "csv": [],
        "excel": [],
        "json": [],
        "pdf": [],
        "sql": [],
    }

    lista_falhas = []
    status_por_tipo = []

    tipos_com_arquivo = {tipo: lista for tipo, lista in arquivos.items() if lista}
    logger.debug("Tipos com arquivo pra abrir: %s", list(tipos_com_arquivo.keys()))

    with ThreadPoolExecutor(max_workers=num_trabalhadores) as executor:
        futuros = {
            executor.submit(recomendacoes[tipo], lista, num_trabalhadores): tipo
            for tipo, lista in tipos_com_arquivo.items()
            if tipo in recomendacoes
        }

        for futuro in as_completed(futuros):
            tipo = futuros[futuro]
            try:
                resultado = futuro.result()
            except Exception as e:
                logger.error("Módulo de %s falhou inesperadamente: %s", tipo, e)
                lista_falhas.append({
                    "arquivo": None,
                    "funcao": tipo,
                    "tipo": tipo,
                    "motivo": f"módulo falhou inesperadamente: {e}",
                })
                status_por_tipo.append("ERRO")
                continue

            logger.debug("Módulo de %s concluído com status %s.", tipo, resultado["status"])
            abertos[tipo].extend(resultado[f"arquivos_{tipo}"])
            lista_falhas.extend(resultado["lista_falhas"])
            status_por_tipo.append(resultado["status"])

    if not status_por_tipo:
        status_geral = "OK"
    elif all(s == "ERRO" for s in status_por_tipo):
        status_geral = "ERRO"
    elif any(s != "OK" for s in status_por_tipo):
        status_geral = "PARCIAL"
    else:
        status_geral = "OK"

    return {
        "status": status_geral,
        "arquivos_abertos": abertos,
        "lista_falhas": lista_falhas
    }
