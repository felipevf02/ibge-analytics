#!/usr/bin/env bash
# Executado pelo Agendador de Tarefas do Windows dentro do WSL (ver agendar-ingestao.ps1).
set -uo pipefail

cd "$(dirname "$0")/.."
mkdir -p logs

{
  echo "=== $(date -Is) inicio ==="
  make ingest-monthly
  status=$?
  echo "=== $(date -Is) fim (status $status) ==="
  exit "$status"
} >> logs/ingestao.log 2>&1
