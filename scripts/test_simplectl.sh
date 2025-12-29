#!/usr/bin/env bash
# Path: scripts/test_simplectl.sh
# Description: Execute the Django test suite with coverage for Simplectl server.
# Run tests for all of the Simplectl server code.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/common.sh"

simplectl::setup_environment

if [[ -z "${SIMPLECTL_SECRET_KEY:-}" ]]; then
  # Ensure Django tests run with a valid secret key.
  export SIMPLECTL_SECRET_KEY="test-secret-key"
fi

# Default to a quiet log level for tests unless explicitly overridden.
if [[ -z "${SIMPLECTL_LOG_LEVEL:-}" ]]; then
  export SIMPLECTL_LOG_LEVEL="CRITICAL"
fi

PYTHON_BIN="$(command -v python || true)"
if [[ -z "${PYTHON_BIN}" ]]; then
  PYTHON_BIN="$(command -v python3 || true)"
fi
if [[ -z "${PYTHON_BIN}" ]]; then
  printf "%s\n" "Error: python executable not found on PATH." >&2
  exit 1
fi

REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
TEST_DB_PATH="${REPO_ROOT}/simplectl/test_db.sqlite3"
TEST_COMMAND_OVERRIDE="${SIMPLECTL_TEST_COMMAND_OVERRIDE:-}"

if [[ -f "${TEST_DB_PATH}" && -z "${TEST_COMMAND_OVERRIDE}" ]]; then
  printf "%s\n" "Removing existing test database at ${TEST_DB_PATH}"
  rm -f "${TEST_DB_PATH}"
fi

printf "%s\n" "############################################"
printf "%s\n" "####    RUNNING TESTS FOR DJANGO APP    ####"
printf "%s\n" "############################################"
cd simplectl/tests || exit 1
if [[ -n "${TEST_COMMAND_OVERRIDE}" ]]; then
  bash -c "${TEST_COMMAND_OVERRIDE}"
else
  export SIMPLECTL_DISABLE_MIGRATIONS="1"
  "${PYTHON_BIN}" -m coverage erase
  "${PYTHON_BIN}" -m coverage run --branch --source=../simplectl_server \
    --omit=../simplectl_server/migrations/* \
    ../manage.py test --force-color "$@"
  "${PYTHON_BIN}" -m coverage report --skip-covered --show-missing
fi
