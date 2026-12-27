import os
import time
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
import pdfplumber

logger = None


def extrator_pdf(arquivos, max_operacoes=4, max_tentativas=3, senhas=None):
    """

    Extrai tabelas de PDFs e retorna tuplas (nome, DataFrame).

    Um arquivo não depende do outro, então cada um é extraído em
    paralelo — cada thread devolve só as próprias tuplas, e a junção
    final acontece aqui, na thread principal.

    "senhas" é um dicionário {arquivo: senha} com as senhas dos PDFs
    que foram destrancados antes (ver abrir_pdf). Sem a senha o
    pdfplumber não consegue abrir o arquivo, mesmo ele já tendo sido
    destrancado pelo pypdf — são leitores independentes.

    """

    tuplas_final = []
    lista_falhas = []
    senhas = senhas or {}

    logger.debug("Extraindo tabelas de %d arquivo(s) PDF, com %d trabalhador(es).", len(arquivos), max_operacoes)

    with ThreadPoolExecutor(max_workers=max_operacoes) as executor:
        futuros = {
            executor.submit(_extrair_tabelas_arquivo, arquivo, max_tentativas, senhas.get(arquivo)): arquivo
            for arquivo in arquivos
        }

        for futuro in as_completed(futuros):
            resultado = futuro.result()
            tuplas_final.extend(resultado["tuplas"])
            if resultado["falha"]:
                lista_falhas.append(resultado["falha"])

    logger.info("Extração de PDF concluída: %d tabela(s) extraída(s) e %d falha(s).", len(tuplas_final), len(lista_falhas))

    if len(lista_falhas) == len(arquivos):
        logger.critical("Todos os arquivos falharam na extração.")
        return {"status": "ERRO", "arquivos_pdf": [], "lista_falhas": lista_falhas}

    return {
        "status": "OK" if not lista_falhas else "PARCIAL",
        "arquivos_pdf": tuplas_final,
        "lista_falhas": lista_falhas
    }


def _extrair_tabelas_arquivo(arquivo, max_tentativas=3, senha=None):
    """

    Extrai a tabela de cada página de UM pdf, devolvendo as próprias
    tuplas (nome, DataFrame) e a falha (se tiver). Não mexe em nenhuma
    estrutura compartilhada com os outros arquivos — cada um cuida
    só das próprias tabelas, o que permite rodar vários arquivos ao
    mesmo tempo sem risco de misturar dado entre threads.

    Premissa: UMA tabela por página, e cada página vira um DataFrame
    (nome: arquivo_pPAGINA). Tabela que continua em outra página NÃO é
    juntada — ver "Limitações e ideias" no README.

    """

    if senha:
        logger.debug("%s foi destrancado antes, abrindo com a senha.", arquivo)

    for tentativa in range(max_tentativas):
        logger.debug("Tentativa %d de %d para extrair tabelas de %s.", tentativa + 1, max_tentativas, arquivo)

        tuplas = []

        try:
            with pdfplumber.open(arquivo, password=senha) as a:
                for n_pagina, pagina in enumerate(a.pages, start=1):
                    tabelas = pagina.extract_tables()

                    if not tabelas:
                        logger.debug("Página %d de %s: nenhuma tabela.", n_pagina, arquivo)
                        continue

                    # Como a premissa é uma tabela por página, só a primeira é
                    # usada; o aviso evita perder uma segunda tabela em silêncio.
                    if len(tabelas) > 1:
                        logger.warning(
                            "Página %d de %s tem %d tabelas, mas o pipeline espera uma por página. Só a primeira será usada.",
                            n_pagina, arquivo, len(tabelas),
                        )

                    tabela = tabelas[0]
                    if len(tabela) < 2:
                        logger.debug("Página %d de %s: tabela vazia ou só com cabeçalho.", n_pagina, arquivo)
                        continue

                    cabecalho = [
                        str(col).strip() if col else f"col_{i}"
                        for i, col in enumerate(tabela[0])
                    ]

                    registros = []
                    for linha in tabela[1:]:
                        if len(linha) != len(cabecalho):
                            continue
                        registros.append({
                            cabecalho[i]: (cell.strip() if cell else None)
                            for i, cell in enumerate(linha)
                        })

                    if not registros:
                        logger.debug("Página %d de %s: nenhuma linha com o mesmo tamanho do cabeçalho.", n_pagina, arquivo)
                        continue

                    nome = f"{os.path.basename(arquivo)}_p{n_pagina}"
                    tuplas.append((nome, pd.DataFrame(registros)))

            logger.info("Extração concluída: %s", arquivo)

            if not tuplas:
                logger.warning("Nenhuma tabela encontrada em %s.", arquivo)
            logger.debug("%d tabela(s) extraída(s) de %s.", len(tuplas), arquivo)
            return {"tuplas": tuplas, "falha": None}

        except PermissionError as e:
            if tentativa < max_tentativas - 1:
                logger.warning(
                    "O arquivo %s está em uso em outro programa. Tentativa %d de %d.",
                    arquivo, tentativa + 1, max_tentativas,
                )
                time.sleep(5)
            else:
                logger.error("Não foi possível acessar o arquivo %s. Limite de tentativas excedido.", arquivo)
                falha = {"arquivo": arquivo, "funcao": "extrator_pdf", "motivo": str(e)}
                return {"tuplas": [], "falha": falha}

        except Exception as e:
            logger.error("Erro na extração de %s: %s", arquivo, e)
            falha = {"arquivo": arquivo, "funcao": "extrator_pdf", "motivo": str(e)}
            return {"tuplas": [], "falha": falha}

    return {"tuplas": [], "falha": None}
