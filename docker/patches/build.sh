#!/usr/bin/env bash
# Build the patched Picsou database image and print the reference to pin in docker-compose.yml.
# Usage: bash docker/patches/build.sh TAG
# It only builds: nothing is deployed. The app and the connectors use the upstream images:
# since 1.3.x (Rust backend) they carried no fixable critical or high finding (2026-11-27).
set -Eeuo pipefail

[[ $# -eq 1 ]] || { echo "Usage: $0 TAG" >&2; exit 2; }
cd "$(dirname -- "${BASH_SOURCE[0]}")"

# --pull is deliberately absent: the base is pinned by digest.
docker build --provenance=false -q -f Dockerfile.db -t "picsou-patched/db:$1" . >/dev/null
printf 'picsou-patched/db@%s\n' "$(docker image inspect --format '{{.Id}}' "picsou-patched/db:$1")"
