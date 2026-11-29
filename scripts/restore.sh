#!/bin/sh
# Restauració deliberada; cal passar el marcador explícit.
set -eu
cd "$(dirname "$0")/.."
if [ "$#" -ne 2 ] || [ "$2" != '--confirm-replace' ]; then
    echo 'Ús: sh scripts/restore.sh DIRECTORI --confirm-replace' >&2; exit 1
fi
backup_dir=$(realpath "$1")
(cd "$backup_dir" && sha256sum -c manifest.txt)
# No s’admeten camins absoluts o escapades en la còpia de fitxers.
if tar -tzf "$backup_dir/attachments.tar.gz" | grep -E '(^/|(^|/)\.\.(/|$))'; then echo 'La còpia conté camins no vàlids.' >&2; exit 1; fi
sh scripts/compose.sh stop web backend
trap 'sh scripts/compose.sh stop web backend' EXIT
sh scripts/compose.sh up -d --wait db
sh scripts/compose.sh exec -T db sh -c 'export MYSQL_PWD="$MARIADB_ROOT_PASSWORD"; exec mariadb -uroot' < "$backup_dir/database.sql"
# La BD restaurada és l’autoritat. Els blobs orfes antics es netegen amb gc-files.
sh scripts/compose.sh run --rm --no-deps -T --entrypoint tar backend -C /data/attachments -xzf - < "$backup_dir/attachments.tar.gz"
sh scripts/compose.sh run --rm --no-deps -T backend python -m app.admin gc-files
sh scripts/compose.sh up -d --wait backend
sh scripts/compose.sh up -d --no-deps --force-recreate --wait web
trap - EXIT
printf 'Restauració completada des de %s\n' "$backup_dir"
