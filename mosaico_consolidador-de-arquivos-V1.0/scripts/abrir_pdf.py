from typing import List, Dict, Any
from logging import Logger
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pypdf import PdfReader

logger: Logger | None = None


def abrindo_pdf(arquivos_pdf: List[str], num_trabalhadores: int = 4) -> Dict[str, Any]:

    """

    Aqui é a função mãe que recebe e distribui os arquivos
    para receberem o devido tratamento.

    Ela trabalha com duas funções:
    - _validador_arquivos
    - _destrancar_arquivo -> _destrancando_individualmente

    Um arquivo não depende do outro em nenhuma das duas fases, então
    ambas rodam em paralelo — mas cada arquivo só devolve o próprio
    resultado (não mexe direto nas listas compartilhadas de dentro da
    thread), que são só juntadas aqui na thread principal.

    """

    lista_sucesso = []
    lista_protegidos = []
    lista_falhas = []

    logger.debug("Validando %d arquivo(s) PDF, com %d trabalhador(es).", len(arquivos_pdf), num_trabalhadores)

    with ThreadPoolExecutor(max_workers=num_trabalhadores) as executor:
        futuros = {executor.submit(_validador_arquivos, arquivo): arquivo for arquivo in arquivos_pdf}

        for futuro in as_completed(futuros):
            resultado = futuro.result()
            if resultado["status"] == "OK":
                lista_sucesso.append(resultado["arquivo"])
            elif resultado["status"] == "PROTEGIDO":
                lista_protegidos.append(resultado["arquivo"])
            else:
                lista_falhas.append(resultado["falha"])

    if lista_protegidos:
        logger.info("Arquivos protegidos encontrados: %d. Processo de desbloqueio iniciado...", len(lista_protegidos))
        senhas = carregar_senhas()
        _destrancar_arquivo(senhas, lista_sucesso, lista_protegidos, lista_falhas, num_trabalhadores)

    if len(lista_sucesso) == 0:
        logger.critical("Nenhum arquivo válido encontrado. Processo finalizado.")
        return {"status": "ERRO", "arquivos_pdf": [], "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos_pdf": lista_sucesso,
        "lista_falhas": lista_falhas,
        }


def _validador_arquivos(arquivo: str, max_tentativas: int = 3) -> Dict[str, Any]:
    """

    Os arquivos recebidos são analisados e classificados em três
    categorias: válido (status OK), protegido com senha (status
    PROTEGIDO) ou inválido (status ERRO, com a falha anexada).

    """

    for tentativas in range(max_tentativas):
        logger.debug("Tentativa %d de %d para validar %s.", tentativas + 1, max_tentativas, arquivo)
        try:
            reader = PdfReader(arquivo)

            if reader.is_encrypted:
                logger.debug("%s está protegido por senha.", arquivo)
                return {"status": "PROTEGIDO", "arquivo": arquivo}

            logger.debug("%s validado com sucesso, %d página(s).", arquivo, len(reader.pages))
            return {"status": "OK", "arquivo": arquivo}

        except PermissionError:
            if tentativas < max_tentativas - 1:
                logger.warning(
                    "O arquivo %s está em uso em outro programa. Tentativa %d de %d.",
                    arquivo, tentativas + 1, max_tentativas,
                )
                time.sleep(5)
            else:
                falha = {
                    "arquivo": arquivo,
                    "funcao": "_validador_arquivos",
                    "motivo": "Permissão de acesso negada.",
                }
                logger.error("Permissão negada. Máximo de tentativas excedido para o arquivo %s.", arquivo)
                return {"status": "ERRO", "falha": falha}

        except FileNotFoundError:
            falha = {
                "arquivo": arquivo,
                "funcao": "_validador_arquivos",
                "motivo": "Arquivo não encontrado.",
            }
            logger.error("Arquivo não encontrado: %s", arquivo)
            return {"status": "ERRO", "falha": falha}

        except Exception as e:
            falha = {
                "arquivo": arquivo,
                "funcao": "_validador_arquivos",
                "motivo": str(e),
            }
            logger.error("Erro inesperado ao abrir o arquivo %s. Erro: %s", arquivo, e)
            return {"status": "ERRO", "falha": falha}


def carregar_senhas() -> List[str]:
    """

    Essa função carrega senhas de um arquivo externo "senhas.txt"
    e retorna uma lista para a função destrancar_arquivo.

    """

    try:
        with open("senhas.txt", "r", encoding="utf-8") as a:
            senhas = [linha.strip() for linha in a if linha.strip()]
            logger.debug("%d senha(s) carregada(s) de senhas.txt.", len(senhas))
            return senhas
    except FileNotFoundError:
        logger.warning("Arquivo 'senhas.txt' não encontrado. Nenhuma senha será testada.")
        return []


def _destrancar_arquivo(senhas: List[str], lista_sucesso: List[str], lista_protegidos: List[str], lista_falhas: List[Dict[str, Any]], num_trabalhadores: int = 4, max_tentativas: int = 3) -> None:
    """

    Essa função recebe as senhas e as listas, e testa cada arquivo
    protegido em paralelo (um arquivo não depende da tentativa de
    desbloqueio do outro).

    """

    if not senhas:
        logger.warning("Nenhuma senha encontrada no arquivo 'senhas.txt'. Não é possível destrancar os arquivos protegidos.")
        for arquivo in lista_protegidos:
            falha = {
                "arquivo": arquivo,
                "funcao": "_destrancar_arquivo",
                "motivo": "Impossível destrancar os arquivos sem senha.",
            }
            lista_falhas.append(falha)
        return

    with ThreadPoolExecutor(max_workers=num_trabalhadores) as executor:
        futuros = {
            executor.submit(_destrancando_individualmente, senhas, arquivo, max_tentativas): arquivo
            for arquivo in lista_protegidos
        }

        for futuro in as_completed(futuros):
            resultado = futuro.result()
            if resultado["status"] == "OK":
                lista_sucesso.append(resultado["arquivo"])
            else:
                lista_falhas.append(resultado["falha"])


def _destrancando_individualmente(senhas: List[str], arquivo: str, max_tentativas: int = 3) -> Dict[str, Any]:
    """

    Essa função recebe as senhas e tenta operar num arquivo por vez,
    devolvendo o resultado (não muta lista nenhuma direto — quem
    chama essa função de dentro de uma thread é quem junta o
    resultado depois, na thread principal).

    """

    for tentativa in range(max_tentativas):
        logger.debug("Tentativa %d de %d para destrancar %s.", tentativa + 1, max_tentativas, arquivo)
        try:
            for senha in senhas:
                reader = PdfReader(arquivo)
                if reader.decrypt(senha) > 0:
                    logger.info(
                        "Arquivo %s foi destrancado com sucesso, com a senha %s%s",
                        arquivo, senha[:1], "*" * (len(senha) - 1),
                    )
                    return {"status": "OK", "arquivo": arquivo}
            break

        except PermissionError:
            if tentativa < max_tentativas - 1:
                logger.warning(
                    "O arquivo %s está em uso em outro programa. Tentativa %d de %d.",
                    arquivo, tentativa + 1, max_tentativas,
                )
                time.sleep(5)
                continue
            else:
                falha = {
                    "arquivo": arquivo,
                    "funcao": "_destrancando_individualmente",
                    "motivo": "Permissão de acesso negada.",
                }
                logger.error("Permissão negada. Máximo de tentativas excedido para o arquivo %s.", arquivo)
                return {"status": "ERRO", "falha": falha}

        except Exception as e:
            falha = {
                "arquivo": arquivo,
                "funcao": "_destrancando_individualmente",
                "motivo": str(e),
            }
            logger.error("Erro inesperado ao abrir o arquivo %s. Erro: %s", arquivo, e)
            return {"status": "ERRO", "falha": falha}

    logger.warning("Não foi possível destrancar o arquivo %s com as senhas fornecidas.", arquivo)
    falha = {
        "arquivo": arquivo,
        "funcao": "_destrancando_individualmente",
        "motivo": "Não foi possível destrancar o arquivo com as senhas fornecidas.",
    }
    return {"status": "ERRO", "falha": falha}
