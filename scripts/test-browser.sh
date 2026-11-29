#!/bin/sh
# Executar només contra una base de dades de prova amb el compte «prova».
set -eu
cd "$(dirname "$0")/.."
if [ "${ALLOW_SYNTHETIC_TESTS:-}" != 'yes' ]; then
  echo 'Cal ALLOW_SYNTHETIC_TESTS=yes i un servei local amb dades fictícies.' >&2
  exit 1
fi
export CARDIOLAB_REPO="$PWD"
npm --prefix frontend run test:e2e
