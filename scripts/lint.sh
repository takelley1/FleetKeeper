#!/usr/bin/env bash
# Path: scripts/lint.sh
# Description: Execute the full Simplectl linting suite using shared helpers.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/common.sh"
simplectl::setup_environment

PYTHON_BIN="$(command -v python || true)"
if [[ -z "${PYTHON_BIN}" ]]; then
  printf "%s\n" "Error: python executable not found on PATH." >&2
  exit 1
fi

LINT_FAILURE=0

run_codespell() {
  printf "%s\n" "CODESPELL #######################################################################"
  if ! ${PYTHON_BIN} -m codespell_lib \
    --skip "./venv/*,*ansible*.j2,./node_modules,./simplectl_agent/coverage.out,./.gocache/*,./.gomodcache/*,./TODO.md" \
    --ignore-words-list "assertIn,ure"; then
    LINT_FAILURE=1
  fi
}

run_yamllint() {
  printf "%s\n" "YAMLLINT #########################################################################"
  local yaml_files
  yaml_files="$(git ls-files '*.yml')"
  if [[ -z "${yaml_files}" ]]; then
    printf "%s\n" "No YAML files found for yamllint."
    return
  fi
  if ! ${PYTHON_BIN} -m yamllint --config-file ./conf/.yamllint ${yaml_files}; then
    LINT_FAILURE=1
  fi
}

run_ruff_format() {
  printf "%s\n" "RUFF FORMAT ######################################################################"
  if ! ${PYTHON_BIN} -m ruff --config ./conf/ruff.toml format .; then
    LINT_FAILURE=1
  fi
}

run_ruff_lint() {
  printf "%s\n" "RUFF LINT ########################################################################"
  local extra_args=()
  if [[ "${CI:-}" != "true" ]]; then
    extra_args+=(--fix)
  fi
  if ! ${PYTHON_BIN} -m ruff --config ./conf/ruff.toml check "${extra_args[@]}" .; then
    LINT_FAILURE=1
  fi
}

run_ruff_format
run_codespell
run_yamllint
run_ruff_lint

if [[ "${LINT_FAILURE}" -ne 0 ]]; then
  exit "${LINT_FAILURE}"
fi
