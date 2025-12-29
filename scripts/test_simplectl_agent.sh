#!/usr/bin/env bash
# Path: scripts/test_simplectl_agent.sh
# Description: Run the Simplectl agent Go test suite with coverage.
# Run tests for all of the Simplectl agent code.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/common.sh"

ensure_go() {
  if ! command -v go >/dev/null 2>&1; then
    printf "%s\n" "Error: go executable not found on PATH." >&2
    exit 1
  fi
}

run_tests() {
  local repo_root
  local agent_dir
  local coverage_file
  repo_root="$(pwd)"
  agent_dir="${repo_root}/simplectl_agent"
  coverage_file="${agent_dir}/coverage.out"

  if [[ ! -d "${agent_dir}" ]]; then
    printf "%s\n" "Error: simplectl_agent directory not found in repo root." >&2
    exit 1
  fi

  mkdir -p "${repo_root}/.gocache" "${repo_root}/.gomodcache"
  export GOCACHE="${repo_root}/.gocache"
  export GOMODCACHE="${repo_root}/.gomodcache"

  printf "%s\n" "############################################"
  printf "%s\n" "####       RUNNING AGENT TESTS         ####"
  printf "%s\n" "############################################"

  cd "${agent_dir}" || exit 1
  go test -covermode=atomic -coverprofile="${coverage_file}" ./...
  go tool cover -func="${coverage_file}"
}

main() {
  simplectl::setup_environment
  ensure_go
  run_tests
}

main "$@"
