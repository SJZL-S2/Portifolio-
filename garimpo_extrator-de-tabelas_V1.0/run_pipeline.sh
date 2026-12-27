#!/usr/bin/env bash
# =============================================================================
# run_pipeline.sh - Garimpo, extrator de tabelas (Linux)
# =============================================================================
# Versão do Garimpo para o terminal do Linux (no Windows existe o programa
# com janela, Garimpo.exe): instala dependência, confere ENTRADA/, faz o
# menu interativo e chama o main.py — tudo em bash.

PROJECT_NAME="GARIMPO - EXTRATOR DE TABELAS"
EXTENSOES_SUPORTADAS=("*.csv" "*.pdf" "*.db" "*.sqlite" "*.sqlite3")

# Ancora tudo na pasta onde ESTE script está, não na pasta de onde foi
# chamado: sem isso, rodar de outro diretório faz o programa procurar
# ENTRADA/pasta de saída no lugar errado.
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
echo "Abre CSV, PDF e SQL, extrai as tabelas, limpa os dados"
echo "e entrega uma tabela por arquivo, pronta para análise."
echo

if [ ! -d "ENTRADA" ]; then
    echo "ERRO: Pasta ENTRADA não encontrada."
    echo
    echo "Crie a pasta ENTRADA e coloque seus arquivos lá."
    echo
    read -rp "Pressione Enter para fechar..."
    exit 1
fi

# Monta os parâmetros -iname pro find a partir da lista de extensões
# suportadas, e junta tudo num array bash.
FIND_ARGS=()
for ext in "${EXTENSOES_SUPORTADAS[@]}"; do
    [ ${#FIND_ARGS[@]} -gt 0 ] && FIND_ARGS+=(-o)
    FIND_ARGS+=(-iname "$ext")
done
mapfile -t ARQUIVOS < <(find ENTRADA -maxdepth 1 -type f \( "${FIND_ARGS[@]}" \) | sort)

if [ ${#ARQUIVOS[@]} -eq 0 ]; then
    echo "Nenhum arquivo suportado encontrado em ENTRADA."
    echo "Extensões aceitas: ${EXTENSOES_SUPORTADAS[*]//\*/}"
    echo
    read -rp "Pressione Enter para fechar..."
    exit 1
fi

echo "${#ARQUIVOS[@]} arquivo(s) encontrado(s) em ENTRADA:"
for arquivo in "${ARQUIVOS[@]}"; do
    echo "  - $(basename "$arquivo")"
done
echo

# -----------------------------------------------------------------------
# PERGUNTAS — as mesmas opções que a janela do Garimpo mostra.
# -----------------------------------------------------------------------

read -rp "Formato de exportação das tabelas (csv/excel) [csv]: " FORMATO
FORMATO="${FORMATO:-csv}"
FORMATO="${FORMATO,,}"
if [ "$FORMATO" != "csv" ] && [ "$FORMATO" != "excel" ]; then
    echo "Formato '$FORMATO' inválido, usando csv."
    FORMATO="csv"
fi

read -rp "Ativar logs de debug (mais detalhado)? [s/N]: " DEBUG
COMANDO=(python3 scripts/main.py -a "${ARQUIVOS[@]}" -e "$FORMATO")
if [[ "$DEBUG" =~ ^[sS]$ ]]; then
    COMANDO+=(-v)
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
