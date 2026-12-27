import os
import smtplib
from email.message import EmailMessage

logger = None

SMTP_SERVIDOR = "smtp.gmail.com"
SMTP_PORTA = 587
# Assumindo Gmail por padrão. Pra outro provedor, troque essas duas
# constantes (ex: Outlook é smtp.office365.com, porta 587 também).


def envio_email(
        arquivos_saida,
        email_remetente,
        email_destino,
        status_pipeline="OK",
        ):
    """

    Envia um e-mail avisando que o relatório de vendas foi gerado,
    anexando os arquivos que forem passados (o PDF do relatório).

    Só tenta enviar se os dois e-mails (remetente e destino) forem
    informados — sem isso, a função só avisa no log e não faz nada,
    sem quebrar o resto do pipeline.

    ⚠️ A senha do remetente NÃO vem por argumento de linha de comando
    de propósito — argumentos de CLI ficam visíveis no histórico do
    terminal e na lista de processos do sistema (`ps aux`, por
    exemplo). Ela vem da variável de ambiente EMAIL_SENHA. A janela do
    Vitrine (campo com a senha oculta) e o run_pipeline.sh pedem a senha e
    injetam só pro processo do pipeline; rodando o main.py direto, defina a
    variável no terminal antes (ex: export EMAIL_SENHA=...).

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


def _assunto_por_status(status_pipeline):
    """

    Monta um assunto genérico de acordo com o resultado do pipeline.

    """
    if status_pipeline == "ERRO":
        return "[Relatório de Vendas] Execução falhou"
    return "[Relatório de Vendas] Relatório gerado com sucesso"


def _corpo_por_status(status_pipeline, arquivos_saida):
    """

    Monta uma mensagem genérica de acordo com o resultado do pipeline,
    listando os arquivos anexados.

    """
    nomes = [os.path.basename(a) for a in arquivos_saida if a and os.path.isfile(a)]
    lista_nomes = ", ".join(nomes) if nomes else "nenhum"

    if status_pipeline == "ERRO":
        return (
            "O pipeline foi executado, mas não foi possível gerar o "
            "relatório de vendas.\n\n"
            f"Arquivos anexados: {lista_nomes}\n\n"
            "Verifique o log em anexo para mais detalhes."
        )

    return (
        "O relatório de vendas foi gerado a partir do banco SQLite.\n\n"
        f"Arquivos anexados: {lista_nomes}\n"
    )
