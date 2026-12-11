# picsou-finance — fiche projet et consignes agents

> Dernière mise à jour de la fiche : 2026-12-11

## Fiche projet

- **À quoi ça sert** : faire tourner chez soi Picsou, un tableau de bord de finances personnelles (comptes bancaires, bourse, crypto, patrimoine). Ce dépôt contient seulement l'installation (Docker) ; l'application vient du projet d'origine.
- **État au 2026-12-11** : contrôles de santé des connecteurs `*-auth` allégés (`python3 -S` + `socket` au lieu de `urllib.request`, ~126 ms au lieu de ~367 ms, soit 2,9x plus rapide) et réglages PostgreSQL ajoutés dans `docker/docker-compose.yml` pour SSD et 512 Mo (`jit=off`, `random_page_cost=1.1`, `work_mem=8MB`, `effective_cache_size=384MB`, `max_connections=30`).
- **État au 2026-12-10** : `docker/patches/Dockerfile.db` mis à jour (`postgres:16.16-alpine3.25@sha256:a0aa83bb…` + `apk upgrade --no-cache`), image `picsou-patched/db` reconstruite, épinglée dans `docker/docker-compose.yml` et conteneur `db` redémarré.
- **État au 2026-12-09 (connecteurs inutilisés mis en veille)** : `APP_NATIVE_SIDECARS=true` activé par défaut, et les 9 connecteurs `*-auth` sans compte configuré (`revolut`, `bourso`, `caisse-epargne`, `bourse-direct`, `amundi`, `corum`, `sofidy`, `amex`, `degiro`) placés sous le profil `extra-connectors` (seuls `tr-auth` et `fortuneo-auth` restent actifs par défaut).
- **État au 2026-12-09 (healthchecks espacés)** : contrôles de santé Docker espacés à `120s` (`app`, `db`, `proxy`) et `300s` (les 11 connecteurs `*-auth`), avec `start_interval: 5s`.
- **État au 2026-12-07** : Picsou 1.3.10 tourne (13 conteneurs en bonne santé, API 401 attendu, 9 comptes et 1324 transactions inchangés, base migrée en version 165). Durcissement repris du projet d'origine (droits retirés aux conteneurs, base sur un réseau privé `db-net`, 1 Go de plafond pour les connecteurs à navigateur). Image de base reconstruite avec les correctifs OpenSSL. Retour arrière : restaurer le dump de `~/picsou-backups/deploy/` du 07/12, puis `git revert` et relancer. Pas encore vérifié : une synchronisation bancaire réelle.
- **État au 2026-11-28** : Picsou 1.3.2 tourne normalement (13 conteneurs allumés, l'application répond). Le 28, après un redémarrage de la machine, l'application bouclait sur une erreur de connexion à la base : Docker avait décroché le conteneur `app` du réseau interne `default` après un échec de publication du port sur l'IP Tailscale au démarrage. Le conteneur a été recréé et tout est revenu. Depuis le 2026-12-05, le contrôle de santé des 11 connecteurs (`*-auth`) tourne toutes les 2 minutes au lieu de 30 secondes, pour réduire la charge de Docker. Si ça se reproduit : recréer le conteneur `app` avec la commande indiquée au-dessus des ports de `app` dans `docker/docker-compose.yml`.
- **Fichiers clés** :
  - `docker/docker-compose.yml` : liste des conteneurs, versions fixées et réseaux.
  - `docker/deploy.sh` : mise à jour de l'application, avec sauvegarde et essai sur une copie de la base.
  - `docker/patches/build.sh` : construit l'image de la base de données avec son correctif de sécurité.
  - `docker/.env.example` : les réglages que lit `docker/docker-compose.yml` (le vrai `docker/.env` reste privé, ne pas le lire).
  - `docker/tests/` : tests automatiques de l'installation.
  - Copies exactes du projet d'origine, à ne pas modifier ici : les fichiers listés à l'étape 1 en tête de `docker/docker-compose.yml` (une mise à jour les recopie toutes).
- **Lancer / tester** :
  - Démarrer : `docker compose -f docker/docker-compose.yml up -d`
  - Mettre à jour : suivre les étapes en tête de `docker/docker-compose.yml`.
  - Tester : `uvx --with pytest pytest -p no:cacheprovider docker/tests`
  - CI locale : `ci-local run` (sur le dernier commit ; le push est bloqué si elle échoue, voir `scripts/ci.sh`).
- **Liens** :
  - Projet d'origine : `Cloeille/picsou-finance` sur GitHub (ne jamais y pousser).
  - Branches : le travail local `main` se pousse vers la branche GitHub `deploy-stack` (`git push origin HEAD:deploy-stack`). La branche GitHub `main` a un autre historique (code de l'application).
  - Le dépôt GitHub est public : ne rien y écrire de privé.
  - Machine : m720q, accès local et par Tailscale (réseau privé).
  - Rustrak (suivi des erreurs, projet 9) : réseau dédié prévu ; bon fonctionnement avec la 1.3.2 à préciser.
  - Sauvegardes : script `~/picsou-backup.sh` chaque nuit, puis archivage sur le Pi 5 Max.
- **En attente** :
  - Vérifier la connexion et une synchronisation bancaire réelle avec la 1.3.10.

## CI locale

Les vérifications tournent sur cette machine, pas sur GitHub : `ci-local run` teste le dernier commit, et le hook `.githooks/pre-push` bloque le push si elles échouent. Elles sont dans `scripts/ci.sh` : recherche de secrets (gitleaks), tests `docker/tests` (pytest, Python 3.12, sans démarrer de conteneur) et, si `docker/patches/` a changé, construction de l'image de la base corrigée sous le nom `ci-local/picsou-db:ci`. La CI n'appelle jamais `docker compose up` ni ne touche aux conteneurs de production.

## Règle d'auto-mise-à-jour (obligatoire)

1. Tout agent lit cette fiche avant de travailler dans ce dépôt.
2. Tout agent qui modifie ce dépôt met à jour la fiche dans le même commit : la date en tête, la ligne « État au », et « En attente » si le changement les concerne. Un commit qui laisse la fiche fausse est incomplet.
3. Phrases courtes en français simple : l'utilisateur n'est pas développeur.
