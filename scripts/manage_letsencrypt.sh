#!/usr/bin/env bash
# Path: scripts/manage_letsencrypt.sh
# Description: Request or renew Let's Encrypt certificates using the Compose certbot service.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/common.sh"
simplectl::setup_environment

require_env() {
  local name
  if [[ -z "${!name:-}" ]]; then
    printf "%s\n" "Environment variable ${name} must be set." >&2
    exit 1
  fi
}

docker_compose() {
  docker compose "$@"
}

reload_nginx_if_running() {
  if [[ -n "$(docker_compose ps -q simplectl-nginx 2>/dev/null)" ]]; then
    docker_compose exec simplectl-nginx nginx -s reload
  fi
}

issue_certificate() {
  local args=(
    certonly
    --webroot
    -w
    /var/www/certbot
    -d
    "${SIMPLECTL_NGINX_SERVER_NAME}"
    --email
    "${CERTBOT_EMAIL}"
    --agree-tos
    --no-eff-email
  )

  if [[ "${CERTBOT_INCLUDE_WWW:-true}" == "true" ]]; then
    args+=(-d "www.${SIMPLECTL_NGINX_SERVER_NAME}")
  fi
  if [[ "${CERTBOT_STAGING:-false}" == "true" ]]; then
    args+=(--staging)
  fi

  docker_compose run --rm certbot "${args[@]}"
  reload_nginx_if_running
}

renew_certificates() {
  local args=(
    renew
    --webroot
    -w
    /var/www/certbot
  )
  if [[ "${CERTBOT_STAGING:-false}" == "true" ]]; then
    args+=(--staging)
  fi

  docker_compose run --rm certbot "${args[@]}"
  reload_nginx_if_running
}

command="${1:-issue}"
SIMPLECTL_NGINX_SERVER_NAME="${SIMPLECTL_NGINX_SERVER_NAME:-}"
CERTBOT_EMAIL="${CERTBOT_EMAIL:-}"

require_env SIMPLECTL_NGINX_SERVER_NAME
require_env CERTBOT_EMAIL

case "${command}" in
  issue)
    issue_certificate
    ;;
  renew)
    renew_certificates
    ;;
  *)
    printf "%s\n" "Unknown command: ${command}. Use 'issue' or 'renew'." >&2
    exit 1
    ;;
esac
