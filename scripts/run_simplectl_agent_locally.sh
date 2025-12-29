#!/usr/bin/env bash
# Path: scripts/run_simplectl_agent_locally.sh
# Description: Run the Simplectl agent locally using a generated config file.
# Run the Simplectl agent with a temporary configuration for local testing.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/common.sh"

require_env() {
  local name
  name="$1"
  if [[ -z "${!name:-}" ]]; then
    printf "%s\n" "Required environment variable ${name} is not set." >&2
    exit 1
  fi
}

ensure_go() {
  if ! command -v go >/dev/null 2>&1; then
    printf "%s\n" "Error: go executable not found on PATH." >&2
    exit 1
  fi
}

write_config() {
  local config_path
  config_path="$1"
  printf "%s\n" "{" >"${config_path}"
  printf "%s\n" "  \"server_url\": \"${SIMPLECTL_SERVER_URL}\"," >>"${config_path}"
  printf "%s\n" "  \"identity_token\": \"${SIMPLECTL_IDENTITY_TOKEN}\"," >>"${config_path}"
  printf "%s\n" "  \"environment\": \"${SIMPLECTL_ENVIRONMENT:-development}\"," >>"${config_path}"
  printf "%s\n" "  \"agent_version\": \"${SIMPLECTL_AGENT_VERSION:-dev}\"," >>"${config_path}"
  printf "%s\n" "  \"state_path\": \"${SIMPLECTL_AGENT_STATE_PATH:-/tmp/simplectl-agent-state.json}\"," >>"${config_path}"
  printf "%s\n" "  \"log_level\": \"${SIMPLECTL_AGENT_LOG_LEVEL:-info}\"" >>"${config_path}"
  printf "%s\n" "}" >>"${config_path}"
}

main() {
  simplectl::setup_environment
  ensure_go
  require_env SIMPLECTL_SERVER_URL
  require_env SIMPLECTL_IDENTITY_TOKEN

  config_path="$(mktemp -t simplectl_agent_config.XXXXXX.json)"
  trap 'rm -f "${config_path}"' EXIT

  write_config "${config_path}"

  cd simplectl_agent || exit 1
  go run ./cmd/simplectl-agent -config "${config_path}"
}

main "$@"
