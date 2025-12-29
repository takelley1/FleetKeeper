#!/usr/bin/env bash
# Path: scripts/build_simplectl_agent_docker_image.sh
# Description: Build the Simplectl agent Docker image.
# Build a container image for the Simplectl agent binary.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/common.sh"
simplectl::setup_environment

ensure_docker() {
  if ! command -v docker >/dev/null 2>&1; then
    printf "%s\n" "Error: docker executable not found on PATH." >&2
    exit 1
  fi
}

main() {
  ensure_docker

  if [[ ! -f "simplectl_agent/Dockerfile" ]]; then
    printf "%s\n" "Error: simplectl_agent/Dockerfile not found." >&2
    exit 1
  fi

  docker build -t "simplectl-agent:${SIMPLECTL_AGENT_IMAGE_TAG:-1}" simplectl_agent
  docker image ls "simplectl-agent:${SIMPLECTL_AGENT_IMAGE_TAG:-1}"
}

main "$@"
