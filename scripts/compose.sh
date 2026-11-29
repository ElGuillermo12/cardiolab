#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
env_name=${CARDIOLAB_ENV:-prod}
case "$env_name" in dev|prod) ;; *) echo 'CARDIOLAB_ENV ha de ser dev o prod.' >&2; exit 1;; esac
exec docker compose -f compose.yaml -f "compose.$env_name.yaml" "$@"
