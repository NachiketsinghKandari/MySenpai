#!/usr/bin/env bash
# Entry point for the deploy-api GitHub workflow.
#
# The deploy key's authorized_keys entry forces this file, so a leaked key can
# only start a deploy of origin/main, never run arbitrary commands. It lives
# outside the checkout once installed:
#
#   install -m 755 scripts/github-deploy-entry.sh ~/bin/mysenpai-deploy
#
# It reads the deploy script from git instead of the working tree, so the very
# first run can update a checkout that does not have scripts/deploy-api.sh yet.
set -euo pipefail

REPO_DIR="${MYSENPAI_REPO_DIR:-/home/nachiket/mysenpai}"
cd "$REPO_DIR"

git fetch --prune -q origin main

script="$(mktemp)"
trap 'rm -f "$script"' EXIT
git show origin/main:scripts/deploy-api.sh > "$script"
MYSENPAI_REPO_DIR="$REPO_DIR" exec bash "$script"
