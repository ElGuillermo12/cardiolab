#!/bin/sh
# Valida una compilació i un muntatge de producció amb fitxers inicialment privats.
set -eu
cd "$(dirname "$0")/.."
test -f frontend/dist/favicon.png

work=$(mktemp -d)
suffix=${work##*.}
image="cardiolab-test-permissions:$suffix"
api="cardiolab-test-permissions-api-$suffix"
web="cardiolab-test-permissions-web-$suffix"
cleanup() {
  result=$?
  if [ "$result" -ne 0 ]; then
    docker logs "$api" 2>/dev/null || true
    docker logs "$web" 2>/dev/null || true
  fi
  docker rm -f "$api" "$web" >/dev/null 2>&1 || true
  docker image rm "$image" >/dev/null 2>&1 || true
  rm -rf -- "$work"
}
trap cleanup EXIT

mkdir -p "$work/build" "$work/deploy/web"
cp -R backend "$work/build/backend"
cp .dockerignore "$work/build/.dockerignore"
cp -R frontend/dist/. "$work/deploy/web/"
cp frontend/nginx.conf.template "$work/deploy/default.conf.template"
# Git amb umask 077 deixa els fitxers a 600 i els directoris a 700.
chmod -R u+rwX,go-rwx "$work/build/backend" "$work/deploy"

docker build --tag "$image" --file "$work/build/backend/Dockerfile" "$work/build"
docker run -d --name "$api" --network none "$image" >/dev/null
docker exec "$api" sh -ec 'test "$(id -u)" -ne 0 && test -r /app/app/db.py && test ! -w /app/app/db.py'
for attempt in $(seq 1 30); do
  if docker exec "$api" python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=1)" 2>/dev/null; then
    break
  fi
  test "$attempt" -lt 30
  sleep 1
done

# La instal·lació nova crea un secret vàlid i conserva qualsevol configuració existent.
mkdir -p "$work/setup/scripts"
cp .env.example "$work/setup/"
cp scripts/init-env.sh "$work/setup/scripts/"
sh "$work/setup/scripts/init-env.sh"
test "$(stat -c '%a' "$work/setup/.env")" = 600
install -m 600 "$work/setup/.env" "$work/config-original"
if sh "$work/setup/scripts/init-env.sh"; then
  exit 1
fi
cmp -s "$work/config-original" "$work/setup/.env"
docker run --rm --network none --env-file "$work/setup/.env" "$image" python -c \
  'from app.garmin import encryption; assert encryption() is not None'
for invalid in '' 'invalid'; do
  docker run --rm --network none -e "GARMIN_ENCRYPTION_KEY=$invalid" "$image" python -c \
    'from app.garmin import encryption; assert encryption() is None'
done

# Mateixa reparació que al README per a recursos ja descarregats amb umask 077.
chmod -R a+rX "$work/deploy/web"
chmod a+r "$work/deploy/default.conf.template"
docker run -d --name "$web" --network none \
  -e TRUSTED_PROXY_CIDR=127.0.0.1/32 -e NGINX_ENVSUBST_FILTER=TRUSTED_PROXY_CIDR \
  -v "$work/deploy/web:/usr/share/nginx/html:ro" \
  -v "$work/deploy/default.conf.template:/etc/nginx/templates/default.conf.template:ro" \
  nginx:1.28-alpine >/dev/null
for attempt in $(seq 1 15); do
  if docker exec "$web" wget -qO- http://127.0.0.1/index.html > "$work/index.html"; then
    break
  fi
  test "$attempt" -lt 15
  sleep 1
done
cmp "$work/deploy/web/index.html" "$work/index.html"
grep -q 'rel="icon".*href="/favicon.png"' "$work/index.html"
docker exec "$web" wget -qO- http://127.0.0.1/favicon.png > "$work/favicon.png"
cmp frontend/dist/favicon.png "$work/favicon.png"
asset=$(sed -n 's/.*src="\(\/assets\/[^"]*\.js\)".*/\1/p' "$work/index.html")
test -n "$asset"
docker exec "$web" wget -qO- "http://127.0.0.1$asset" > "$work/asset.js"
cmp "$work/deploy/web$asset" "$work/asset.js"
printf '%s\n' 'Permisos verificats: API amb usuari no privilegiat i recursos servits per Nginx.'
