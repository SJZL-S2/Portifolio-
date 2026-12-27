import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pypdf import PdfReader

from extrator_pdf import extrator_pdf

logger = None


def abrindo_pdf(arquivos_pdf, max_operacoes=4):

    """

    Aqui é a função mãe que recebe e distribui os arquivos
    para receberem o devido tratamento.

    Ela trabalha com três etapas:
    - _validador_arquivos
    - _destrancar_arquivo -> _destrancando_individualmente
    - extrator_pdf (já roda em paralelo por dentro, então é chamado uma vez só)

    """

    lista_sucesso = []
    lista_protegidos = []
    lista_falhas = []
    senhas_usadas = {} 

    logger.debug("Validando %d arquivo(s) PDF, com %d trabalhador(es).", len(arquivos_pdf), max_operacoes)

    with ThreadPoolExecutor(max_workers=max_operacoes) as executor:
        futuros = {executor.submit(_validador_arquivos, arquivo): arquivo for arquivo in arquivos_pdf}

        for futuro in as_completed(futuros):
            resultado = futuro.result()
            if resultado["status"] == "OK":
                lista_sucesso.append(resultado["arquivo"])
            elif resultado["status"] == "PROTEGIDO":
                lista_protegidos.append(resultado["arquivo"])
            else:
                lista_falhas.append(resultado["falha"])

    logger.info(
        "Validação de PDF concluída: %d válido(s), %d protegido(s) e %d falha(s).",
        len(lista_sucesso), len(lista_protegidos), len(lista_falhas),
    )

    if lista_protegidos:
        logger.info("Arquivos protegidos encontrados: %d. Processo de desbloqueio iniciado...", len(lista_protegidos))
        senhas = carregar_senhas()
        _destrancar_arquivo(senhas, lista_sucesso, lista_protegidos, lista_falhas, senhas_usadas, max_operacoes)
        logger.info("Desbloqueio concluído: %d arquivo(s) destrancado(s).", len(senhas_usadas))

    if len(lista_sucesso) == 0:
        logger.critical("Nenhum arquivo válido encontrado. Processo finalizado.")
        return {"status": "ERRO", "arquivos": [], "lista_falhas": lista_falhas}

    logger.info("Iniciando a extração de tabelas de %d arquivo(s) PDF.", len(lista_sucesso))
    extraidos = extrator_pdf(lista_sucesso, max_operacoes=max_operacoes, max_tentativas=3, senhas=senhas_usadas)
    lista_falhas.extend(extraidos["lista_falhas"])

    if len(extraidos["arquivos_pdf"]) == 0:
        logger.critical("Nenhuma tabela foi extraída dos PDFs. Processo finalizado.")
        return {"status": "ERRO", "arquivos": [], "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos": extraidos["arquivos_pdf"],
        "lista_falhas": lista_falhas,
        }


def _validador_arquivos(arquivo, max_tentativas=3):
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


def carregar_senhas():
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


def _destrancar_arquivo(senhas, lista_sucesso, lista_protegidos, lista_falhas, senhas_usadas, max_operacoes=4, max_tentativas=3):
    """

    Essa função recebe as senhas e as listas, e testa cada arquivo
    protegido em paralelo (um arquivo não depende da tentativa de
    desbloqueio do outro). Guarda em "senhas_usadas" qual senha
    funcionou pra cada arquivo.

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

    with ThreadPoolExecutor(max_workers=max_operacoes) as executor:
        futuros = {
            executor.submit(_destrancando_individualmente, senhas, arquivo, max_tentativas): arquivo
            for arquivo in lista_protegidos
        }

        for futuro in as_completed(futuros):
            resultado = futuro.result()
            if resultado["status"] == "OK":
                lista_sucesso.append(resultado["arquivo"])
                senhas_usadas[resultado["arquivo"]] = resultado["senha"]
            else:
                lista_falhas.append(resultado["falha"])


def _destrancando_individualmente(senhas, arquivo, max_tentativas=3):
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
                    return {"status": "OK", "arquivo": arquivo, "senha": senha}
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
