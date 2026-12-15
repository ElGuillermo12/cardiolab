#!/bin/sh
# Prepara la configuració d’una instal·lació nova amb un secret de Garmin privat.
set +x
set -eu
cd "$(dirname "$0")/.."
umask 077

if [ -e .env ] || [ -L .env ]; then
  printf '%s\n' 'Ja hi ha un .env. Conserva el secret de Garmin existent o recupera l’original de la còpia privada.' >&2
  exit 1
fi

db_password=$(openssl rand -hex 32)
db_root_password=$(openssl rand -hex 32)
random=$(openssl rand -base64 32)
secret=$(printf '%s' "$random" | tr '+/' '-_')
env_temp=$(mktemp .env.XXXXXXXX)
trap 'rm -f -- "$env_temp"' EXIT
{
  while IFS= read -r line; do
    case "$line" in
      DB_PASSWORD=*) printf 'DB_PASSWORD=%s\n' "$db_password" ;;
      DB_ROOT_PASSWORD=*) printf 'DB_ROOT_PASSWORD=%s\n' "$db_root_password" ;;
      *) printf '%s\n' "$line" ;;
    esac
  done < .env.example
  printf '\nGARMIN_ENCRYPTION_KEY=%s\n' "$secret"
} > "$env_temp"
# Crea .env de manera atòmica i rebutja sobreescriure'l si s'ha creat mentrestant.
ln -T "$env_temp" .env
printf '%s\n' 'Fitxer .env creat amb el secret de xifratge de Garmin.'
