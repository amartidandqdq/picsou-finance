#!/usr/bin/env bash
# Vérifications de la CI locale (pas de GitHub Actions).
# Lancé par `ci-local` (hook pre-push) sur une copie propre du commit ; à la main : `ci-local run`.
# Ce dépôt est l'installation Docker (docker/) ; l'application vient du projet d'origine. Jamais de
# `docker compose up` ici : les conteneurs de production ne sont pas touchés.
set -euo pipefail

# Secrets : les commits poussés. Base connue : CI_BASE..CI_REV. Base inconnue (nouvelle branche) :
# tous les commits de CI_REV qui ne sont encore sur aucune branche distante, pas seulement le dernier.
echo "::: gitleaks"
if [ -n "${CI_BASE:-}" ]; then
  plage="$CI_BASE..$CI_REV"
else
  plage="$CI_REV --not --remotes"
fi
gitleaks git --no-banner --redact --log-opts "$plage" "$CI_REPO"

# Tests de docker/tests (pytest) : Python 3.12 dans CI_ENV, refait à neuf quand la version change.
# Dans le bac à sable (CI_SANDBOXED=1, pas de réseau), uv n'utilise que son cache (--offline).
PY=3.12
venv=$CI_ENV/py$PY
preparer_venv() {
  local empreinte hors_ligne=()
  empreinte=$(echo "python $PY pytest" | sha256sum | cut -d' ' -f1)
  if [ -x "$venv/bin/python" ] && [ "$(cat "$venv/.ci-empreinte" 2>/dev/null)" = "$empreinte" ]; then
    return 0
  fi
  [ "${CI_SANDBOXED:-0}" = 1 ] && hors_ligne=(--offline)
  rm -rf "$venv.ancien"
  [ -d "$venv" ] && mv "$venv" "$venv.ancien"
  if uv venv -q "${hors_ligne[@]}" --python "$PY" "$venv" &&
     uv pip install -q "${hors_ligne[@]}" --python "$venv/bin/python" pytest; then
    echo "$empreinte" > "$venv/.ci-empreinte"
    rm -rf "$venv.ancien"
    return 0
  fi
  rm -rf "$venv"
  [ -d "$venv.ancien" ] && mv "$venv.ancien" "$venv"
  return 1
}
echo "::: environnement Python $PY (pytest)"
preparer_venv
# test_compose_local lit docker/docker-compose.yml avec la CLI docker (sans démarrer rien) ;
# test_deploy exécute docker/deploy.sh contre de faux outils (aucun conteneur réel).
echo "::: pytest docker/tests"
"$venv/bin/python" -m pytest -q -p no:cacheprovider docker/tests

# Image de la base corrigée : seulement si docker/patches/ a changé (ou --full, ou base inconnue).
# Nom de CI séparé : jamais picsou-patched/db (la production).
construire=0
if [ "${CI_FULL:-0}" = 1 ] || [ -z "${CI_BASE:-}" ]; then
  construire=1
else
  fichiers=$(git -C "$CI_REPO" diff --name-only "$CI_BASE" "$CI_REV")
  if grep -q '^docker/patches/' <<<"$fichiers"; then construire=1; fi
fi
if [ "$construire" = 0 ]; then
  echo "::: docker/patches/ inchangé, image non construite"
elif [ "${CI_SANDBOXED:-0}" = 1 ]; then
  echo "::: image : bac à sable (pas de docker), construction NON vérifiée ; lancer « ci-local run » hors bac à sable"
else
  echo "::: image de la base corrigée (construction seule)"
  (cd docker/patches && docker build --provenance=false -q -f Dockerfile.db -t ci-local/picsou-db:ci . >/dev/null)
fi
