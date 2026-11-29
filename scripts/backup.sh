#!/bin/sh
# Atura les escriptures per obtenir una parella coherent BD + fitxers.
set -eu
umask 077
cd "$(dirname "$0")/.."
keep_stopped=false
if [ "${1:-}" = "--keep-stopped" ]; then
    keep_stopped=true
    shift
fi
if [ "$#" -gt 1 ]; then
    echo 'Ús: sh scripts/backup.sh [--keep-stopped] [DIRECTORI]' >&2
    exit 1
fi
backup_dir=${1:-"backups/$(date +%Y%m%d-%H%M%S)"}
mkdir -p -- "$backup_dir"
backup_dir=$(realpath "$backup_dir")
if [ -e "$backup_dir/manifest.txt" ]; then echo 'El directori ja conté una còpia.' >&2; exit 1; fi
sh scripts/compose.sh stop web backend
trap 'sh scripts/compose.sh up -d backend web' EXIT
sh scripts/compose.sh exec -T db sh -c 'export MYSQL_PWD="$MARIADB_ROOT_PASSWORD"; exec mariadb-dump -uroot --single-transaction --routines --triggers --events --add-drop-database --databases cardiolab' > "$backup_dir/database.sql"
sh scripts/compose.sh run --rm --no-deps -T --entrypoint tar backend -C /data/attachments -czf - . > "$backup_dir/attachments.tar.gz"
git rev-parse HEAD > "$backup_dir/commit.txt"
(cd "$backup_dir" && sha256sum database.sql attachments.tar.gz commit.txt > manifest.txt)
if [ "$keep_stopped" = true ]; then
    trap - EXIT
    printf '%s\n' 'El web i el backend queden aturats per continuar l’actualització.'
fi
printf 'Còpia creada: %s\n' "$backup_dir"
