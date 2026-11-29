#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

if [ "$(git branch --show-current)" != main ] || [ -n "$(git status --porcelain)" ]; then
    echo 'Cal tenir la branca main activa i el directori de treball net.' >&2
    exit 1
fi

git fetch origin main
target=$(git rev-parse FETCH_HEAD)
if ! git merge-base --is-ancestor HEAD "$target"; then
    echo 'La branca local no es pot avançar directament fins a origin/main.' >&2
    exit 1
fi

if ! git diff --quiet HEAD "$target" -- backend/ compose.yaml compose.dev.yaml compose.prod.yaml \
    frontend/nginx.conf.template scripts/compose.sh; then
    echo 'L’actualització inclou canvis de servidor. Segueix els passos del README per conservar la BD i els adjunts.' >&2
    exit 1
fi

git merge --ff-only "$target"
exec sh scripts/publish-web.sh
