import os
import smtplib
from email.message import EmailMessage
from typing import List, Optional
from logging import Logger

logger: Logger | None = None

SMTP_SERVIDOR = "smtp.gmail.com"
SMTP_PORTA = 587
# Assumindo Gmail por padrão. Pra outro provedor, troque essas duas
# constantes (ex: Outlook é smtp.office365.com, porta 587 também).


def envio_email(
        arquivos_saida: List[str],
        email_remetente: Optional[str],
        email_destino: Optional[str],
        status_pipeline: str = "OK",
        ) -> bool:
    """

    Envia um e-mail avisando que o pipeline terminou, anexando os
    arquivos gerados na pasta de saída (planilha, relatório, log).

    Só tenta enviar se os dois e-mails (remetente e destino) forem
    informados — sem isso, a função só avisa no log e não faz nada,
    sem quebrar o resto do pipeline.

    ⚠️ A senha do remetente NÃO vem por argumento de linha de comando
    de propósito — argumentos de CLI ficam visíveis no histórico do
    terminal e na lista de processos do sistema (`ps aux`, por
    exemplo). Ela vem da variável de ambiente EMAIL_SENHA, que o
    a janela do Mosaico (ou o run_pipeline.sh) pede com campo escondido e injeta só pro
    processo do pipeline, sem nunca gravar em disco ou aparecer na tela.

    """

    if not email_remetente or not email_destino:
        logger.info("E-mail não configurado (remetente ou destinatário ausente) — envio pulado.")
        return False

    senha = os.environ.get("EMAIL_SENHA")
    if not senha:
        logger.error("EMAIL_SENHA não encontrada nas variáveis de ambiente. Envio de e-mail cancelado.")
        return False

    logger.debug("Preparando e-mail de %s para %s (status: %s).", email_remetente, email_destino, status_pipeline)

    mensagem = EmailMessage()
    mensagem["Subject"] = _assunto_por_status(status_pipeline)
    mensagem["From"] = email_remetente
    mensagem["To"] = email_destino
    mensagem.set_content(_corpo_por_status(status_pipeline, arquivos_saida))

    for caminho in arquivos_saida:
        if not caminho or not os.path.isfile(caminho):
            continue
        with open(caminho, "rb") as f:
            dados_arquivo = f.read()
        mensagem.add_attachment(
            dados_arquivo,
            maintype="application",
            subtype="octet-stream",
            filename=os.path.basename(caminho),
        )
        logger.debug("Anexado ao e-mail: %s", caminho)

    try:
        with smtplib.SMTP(SMTP_SERVIDOR, SMTP_PORTA) as servidor:
            servidor.starttls()
            servidor.login(email_remetente, senha)
            servidor.send_message(mensagem)

        logger.info("E-mail de aviso enviado para %s.", email_destino)
        return True

    except Exception as e:
        logger.error("Não foi possível enviar o e-mail: %s", e)
        return False


def _assunto_por_status(status_pipeline: str) -> str:
    """

    Monta um assunto genérico de acordo com o resultado do pipeline.

    """
    if status_pipeline == "ERRO":
        return "[Pipeline de Arquivos] Execução falhou"
    if status_pipeline == "PARCIAL":
        return "[Pipeline de Arquivos] Execução concluída com falhas parciais"
    return "[Pipeline de Arquivos] Execução concluída com sucesso"


def _corpo_por_status(status_pipeline: str, arquivos_saida: List[str]) -> str:
    """

    Monta uma mensagem genérica de acordo com o resultado do pipeline,
    listando os arquivos anexados.

    """
    nomes = [os.path.basename(a) for a in arquivos_saida if a and os.path.isfile(a)]
    lista_nomes = ", ".join(nomes) if nomes else "nenhum"

    if status_pipeline == "ERRO":
        return (
            "O pipeline de extração de arquivos foi executado, mas não foi "
            "possível concluir o processamento.\n\n"
            f"Arquivos anexados: {lista_nomes}\n\n"
            "Verifique o log e o relatório em anexo para mais detalhes."
        )

    corpo = (
        "O pipeline de extração de arquivos foi executado.\n\n"
        f"Arquivos anexados: {lista_nomes}\n"
    )

    if status_pipeline == "PARCIAL":
        corpo += "\nAlguns itens falharam durante o processo — veja o relatório em anexo para detalhes."

    return corpo
