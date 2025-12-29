#!/usr/bin/env bash
# Path: scripts/deploy_simplectl.sh
# Description: Build, package, transfer, and deploy the Simplectl server Docker image.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/common.sh"
simplectl::setup_environment

LOCAL_ARCHIVE="${SIMPLECTL_LOCAL_IMAGE_TAR:?SIMPLECTL_LOCAL_IMAGE_TAR must point to a built server image tar.}"
REMOTE_ARCHIVE_PATH="${REMOTE_ARCHIVE_PATH:-/tmp/simplectl-server-image.tar}"
DEPLOY_REMOTE_USER="${DEPLOY_REMOTE_USER:-${DEPLOY_USER}}"

require_env() {
  local name
  name="$1"
  if [[ -z "${!name:-}" ]]; then
    printf "%s\n" "Required environment variable ${name} is not set." >&2
    exit 1
  fi
}

prepare_ssh_key() {
  SSH_KEY_FILE="$(mktemp)"
  printf "%s" "${DEPLOY_SSH_KEY}" > "${SSH_KEY_FILE}"
  chmod 0600 "${SSH_KEY_FILE}"
}

run_ansible() {
  printf "%s\n" "Running Ansible deployment..."
  cd ansible || exit 1
  ANSIBLE_HOST_KEY_CHECKING=false ANSIBLE_PRIVATE_KEY_FILE="${SSH_KEY_FILE}" ansible-playbook pb-deploy-app.yml \
    -i hosts.yml \
    -e "user=${DEPLOY_REMOTE_USER}" \
    -e "simplectl_docker_image_name=${SIMPLECTL_DOCKER_IMAGE_NAME}" \
    -e "simplectl_docker_image_tag=${SIMPLECTL_DOCKER_IMAGE_TAG}" \
    -e "simplectl_docker_archive_path=${REMOTE_ARCHIVE_PATH}" \
    -e "simplectl_docker_archive_local_path=${LOCAL_ARCHIVE}" \
    -e "simplectl_secret_key=${SIMPLECTL_SECRET_KEY}" \
    -e "simplectl_nginx_server_name=${SIMPLECTL_NGINX_SERVER_NAME}"
}

cleanup() {
  if [[ -n "${SSH_KEY_FILE:-}" && -f "${SSH_KEY_FILE}" ]]; then
    rm -f "${SSH_KEY_FILE}"
  fi
}

main() {
  trap cleanup EXIT
  require_env DEPLOY_HOST
  require_env DEPLOY_USER
  require_env DEPLOY_SSH_KEY
  require_env SIMPLECTL_SECRET_KEY
  require_env SIMPLECTL_NGINX_SERVER_NAME

  prepare_ssh_key
  run_ansible
}

main "$@"
