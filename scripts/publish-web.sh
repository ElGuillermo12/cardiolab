#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

if [ "$#" -ne 0 ]; then
    echo 'Ús: sh scripts/publish-web.sh' >&2
    exit 1
fi

umask 022
mkdir -p .local/web/assets
exec 9>.local/publish-web.lock
flock 9
staging=$(mktemp -d "$PWD/.local/web-build.XXXXXX")
trap 'rm -rf "$staging"' EXIT
trap 'exit 1' HUP INT TERM

if command -v npm >/dev/null 2>&1; then
    npm --prefix frontend ci --prefer-offline
    npm --prefix frontend run build -- --outDir "$staging"
else
    mkdir -p .local/npm-cache
    docker run --rm --user "$(id -u):$(id -g)" -e npm_config_cache=/npm-cache \
        --mount "type=bind,source=$PWD/frontend,target=/src,readonly" \
        --mount "type=bind,source=$staging,target=/output" \
        --mount "type=bind,source=$PWD/.local/npm-cache,target=/npm-cache" \
        node:22-alpine sh -ec '
            mkdir /tmp/frontend
            cd /tmp/frontend
            tar -C /src --exclude=node_modules --exclude=dist -cf /tmp/frontend.tar .
            tar -xf /tmp/frontend.tar
            npm ci --prefer-offline
            npm run build -- --outDir /output
        '
fi

test -s "$staging/index.html"
test -d "$staging/assets"

# L’HTML es publica al final. Les pàgines obertes poden continuar usant els recursos antics.
for asset in "$staging"/assets/*; do
    mv -f "$asset" .local/web/assets/
done
mv -f "$staging/index.html" .local/web/index.html
echo 'Web publicada a .local/web.'
