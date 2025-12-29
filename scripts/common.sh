#!/usr/bin/env bash
# Path: scripts/common.sh
# Description: Provide shared helper functions for Simplectl automation scripts.
# Common helper functions shared by Simplectl scripts.

set -euo pipefail

simplectl::goto_repo_root() {
  # Navigate to the root of the git repository.
  local repo_root
  if ! repo_root="$(git rev-parse --show-toplevel 2>/dev/null)"; then
    printf "%s\n" "Error: Not inside a git repository." >&2
    exit 1
  fi
  cd "${repo_root}" || exit 1
}

simplectl::activate_venv_if_available() {
  # Activate the Python virtual environment if not already active.
  local repo_venv
  repo_venv="$(pwd)/venv"
  if [[ -d "${repo_venv}" && "${VIRTUAL_ENV:-}" != "${repo_venv}" ]]; then
    export VIRTUAL_ENV="${repo_venv}"
    export PATH="${repo_venv}/bin:${PATH}"
    unset PYTHONHOME
  fi
}

simplectl::setup_environment() {
  # Perform standard script setup: ensure repo root and activate venv if present.
  simplectl::goto_repo_root
  simplectl::activate_venv_if_available
}
