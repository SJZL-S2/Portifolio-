#!/usr/bin/env bash
# =============================================================================
# run_pipeline.sh - Vitrine, relatório de vendas com SQLite (Linux)
# =============================================================================
# Versão do Vitrine para o terminal do Linux (no Windows existe o programa
# com janela, Vitrine.exe): instala dependência, faz o menu interativo e
# chama o main.py — tudo em bash.

PROJECT_NAME="VITRINE - RELATÓRIO DE VENDAS (SQLITE)"

# Ancora tudo na pasta onde ESTE script está, não na pasta de onde foi
# chamado: sem isso, rodar de outro diretório faz o programa criar a
# pasta de saída e procurar os scripts no lugar errado.
cd "$(dirname "$(readlink -f "$0")")" || exit 1

echo "========================================"
echo " $PROJECT_NAME"
echo "========================================"
echo

echo "Instalando/Atualizando dependências..."
python3 -m pip install -r requirements.txt --quiet --disable-pip-version-check --break-system-packages
# --break-system-packages: sem venv, distros baseadas em Debian (Mint
# incluso) bloqueiam pip install por padrão (PEP 668).

if [ $? -ne 0 ]; then
    echo
    echo "ERRO: Falha ao instalar dependências."
    echo
    echo "Possíveis causas:"
    echo "  1. python3/pip3 não está instalado"
    echo "  2. Sem conexão com a internet"
    echo "  3. Leia o arquivo README.md"
    echo
    read -rp "Pressione Enter para fechar..."
    exit 1
fi

clear

echo "========================================"
echo " $PROJECT_NAME"
echo "========================================"
echo
echo "Cria um banco SQLite com vendas, vendedores e produtos,"
echo "junta as tabelas, calcula os insights com SQL e gera"
echo "o relatório em PDF (com envio por e-mail, se quiser)."
echo

# -----------------------------------------------------------------------
# PERGUNTAS — as mesmas opções que a janela do Vitrine mostra.
# -----------------------------------------------------------------------

read -rp "Ativar logs de debug (mais detalhado)? [s/N]: " DEBUG
COMANDO=(python3 scripts/main.py)
if [[ "$DEBUG" =~ ^[sS]$ ]]; then
    COMANDO+=(-v)
fi

echo
read -rp "E-mail para receber o relatório (Enter para não enviar): " EMAIL_DESTINO
if [ -n "$EMAIL_DESTINO" ]; then
    read -rp "E-mail que vai enviar o relatório: " EMAIL_REMETENTE
    if [ -n "$EMAIL_REMETENTE" ]; then
        # "-s" no read esconde o que é digitado — a senha nunca aparece
        # na tela nem vira argumento de linha de comando (o que ficaria
        # visível pra qualquer outro processo do sistema via "ps aux");
        # ela só existe na variável de ambiente deste processo, herdada
        # pelo main.py chamado logo abaixo.
        read -rsp "Senha do e-mail $EMAIL_REMETENTE (não aparece na tela): " EMAIL_SENHA
        echo
        export EMAIL_SENHA
        COMANDO+=(-email_destino "$EMAIL_DESTINO" -email_remetente "$EMAIL_REMETENTE")
    else
        echo "E-mail do remetente não informado — o relatório não será enviado por e-mail."
    fi
fi

echo
echo "Executando... Aguarde."
echo

"${COMANDO[@]}"
STATUS=$?

echo
if [ $STATUS -ne 0 ]; then
    echo "O pipeline terminou com erro."
    echo "Veja o log gerado (indicado acima) para detalhes."
else
    echo "Concluído! Verifique a pasta de saída indicada acima."
fi

echo
read -rp "Pressione Enter para fechar..."
