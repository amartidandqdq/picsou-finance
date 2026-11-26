#!/usr/bin/env bash
# Build the patched Picsou images and print the references to pin in docker-compose.yml.
# Usage: bash docker/patches/build.sh TAG [app|db|<service>-auth ...]
# It only builds: nothing is deployed.
set -Eeuo pipefail

[[ $# -ge 1 ]] || { echo "Usage: $0 TAG [app|db|<service>-auth ...]" >&2; exit 2; }
tag=$1
shift
cd "$(dirname -- "${BASH_SOURCE[0]}")"

app_base=ghcr.io/cloeille/picsou-finance@sha256:81ee63f8c528133b5f678c55b78179f14e055b5d25b730507436654bcc8319f2
app_revision=1906d3a3acf89a3aba6359c59d05680a39e987e2

wanted=("$@")
selected() {
    local name
    (( ${#wanted[@]} == 0 )) && return 0
    for name in "${wanted[@]}"; do [[ "$name" == "$1" ]] && return 0; done
    return 1
}

report() {
    local repo=$1 id
    id=$(docker image inspect --format '{{.Id}}' "$repo:$tag")
    printf '%s@%s\n' "$repo" "$id"
}

# --pull is deliberately absent: every base is pinned by digest.
if selected app; then
    docker build --provenance=false -q -f Dockerfile.app -t "picsou-patched/app:$tag" \
        --build-arg BASE="$app_base" --build-arg UPSTREAM_REVISION="$app_revision" . >/dev/null
    report picsou-patched/app
fi
if selected db; then
    docker build --provenance=false -q -f Dockerfile.db -t "picsou-patched/db:$tag" . >/dev/null
    report picsou-patched/db
fi
while IFS=$'\t' read -r service user base packages pins; do
    [[ "$service" == \#* || -z "$service" ]] && continue
    selected "$service" || continue
    docker build --provenance=false -q -f Dockerfile.sidecar -t "picsou-patched/$service:$tag" \
        --build-arg BASE="$base" --build-arg RUN_USER="$user" \
        --build-arg SYSTEM_PACKAGES="$packages" --build-arg PYTHON_PINS="$pins" . </dev/null >/dev/null
    report "picsou-patched/$service"
done < sidecars.tsv
