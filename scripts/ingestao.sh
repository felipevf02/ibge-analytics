#!/usr/bin/env bash
# Executado pelo Agendador de Tarefas do Windows dentro do WSL (ver agendar-ingestao.ps1).
# Uso: ingestao.sh ingest-monthly | ingest-weekly   (log em logs/<alvo>.log)
set -uo pipefail

alvo="${1:-}"
case "$alvo" in
  ingest-monthly | ingest-weekly) ;;
  *)
    echo "uso: $0 ingest-monthly|ingest-weekly" >&2
    exit 2
    ;;
esac

cd "$(dirname "$0")/.."
mkdir -p logs

{
  echo "=== $(date -Is) inicio ($alvo) ==="
  make "$alvo"
  status=$?
  echo "=== $(date -Is) fim (status $status) ==="
  exit "$status"
} >> "logs/$alvo.log" 2>&1
