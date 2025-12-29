#!/usr/bin/env bash
# Path: install.sh
# Description: Install the Simplectl agent binary, config, and systemd unit.

set -euo pipefail

CONFIG_DIR="/etc/simplectl"
CONFIG_PATH="${CONFIG_DIR}/agent.json"
STATE_DIR="/var/lib/simplectl"
BINARY_PATH="/usr/local/bin/simplectl-agent"
SERVICE_PATH="/etc/systemd/system/simplectl-agent.service"

require_root() {
  if [[ "${EUID}" -ne 0 ]]; then
    printf "%s\n" "Error: install.sh must be run as root." >&2
    exit 1
  fi
}

require_token() {
  if [[ -z "${SIMPLECTL_IDENTITY_TOKEN:-}" ]]; then
    printf "%s\n" "Usage: install.sh <enrollment-token>" >&2
    exit 1
  fi
}

detect_downloader() {
  if command -v curl >/dev/null 2>&1; then
    printf "%s\n" "curl"
    return
  fi
  if command -v wget >/dev/null 2>&1; then
    printf "%s\n" "wget"
    return
  fi
  printf "%s\n" "Error: curl or wget is required to download the agent binary." >&2
  exit 1
}

download_agent() {
  local downloader
  local url
  downloader="$(detect_downloader)"
  url="${SIMPLECTL_AGENT_DOWNLOAD_URL}"

  printf "%s\n" "Downloading Simplectl agent from ${url}..."
  if [[ "${downloader}" == "curl" ]]; then
    curl -fsSL "${url}" -o "${BINARY_PATH}"
  else
    wget -qO "${BINARY_PATH}" "${url}"
  fi
  chmod 0755 "${BINARY_PATH}"
}

write_config() {
  mkdir -p "${CONFIG_DIR}" "${STATE_DIR}"
  chmod 0755 "${CONFIG_DIR}" "${STATE_DIR}"

  printf "%s\n" "Writing agent configuration to ${CONFIG_PATH}..."
  printf "%s\n" "{" >"${CONFIG_PATH}"
  printf "%s\n" "  \"server_url\": \"${SIMPLECTL_SERVER_URL}\"," >>"${CONFIG_PATH}"
  printf "%s\n" "  \"identity_token\": \"${SIMPLECTL_IDENTITY_TOKEN}\"," >>"${CONFIG_PATH}"
  printf "%s\n" "  \"environment\": \"${SIMPLECTL_ENVIRONMENT:-production}\"," >>"${CONFIG_PATH}"
  printf "%s\n" "  \"agent_version\": \"${SIMPLECTL_AGENT_VERSION:-0.1.0}\"," >>"${CONFIG_PATH}"
  printf "%s\n" "  \"state_path\": \"${STATE_DIR}/agent_state.json\"," >>"${CONFIG_PATH}"
  printf "%s\n" "  \"log_level\": \"${SIMPLECTL_AGENT_LOG_LEVEL:-info}\"" >>"${CONFIG_PATH}"
  printf "%s\n" "}" >>"${CONFIG_PATH}"
  chmod 0600 "${CONFIG_PATH}"
}

install_systemd_unit() {
  printf "%s\n" "Installing systemd unit to ${SERVICE_PATH}..."
  cat >"${SERVICE_PATH}" <<UNIT
[Unit]
Description=Simplectl Agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=${BINARY_PATH} -config ${CONFIG_PATH}
Restart=on-failure
RestartSec=5
WorkingDirectory=/
NoNewPrivileges=true
PrivateTmp=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
RestrictSUIDSGID=true
LockPersonality=true
RestrictRealtime=true
SystemCallArchitectures=native
UMask=0077

[Install]
WantedBy=multi-user.target
UNIT

  systemctl daemon-reload
  systemctl enable --now simplectl-agent.service
}

main() {
  require_root
  SIMPLECTL_IDENTITY_TOKEN="${1:-${SIMPLECTL_IDENTITY_TOKEN:-}}"
  SIMPLECTL_SERVER_URL="${SIMPLECTL_SERVER_URL:-https://simplectl.io}"
  require_token

  SIMPLECTL_AGENT_DOWNLOAD_URL="${SIMPLECTL_AGENT_DOWNLOAD_URL:-${SIMPLECTL_SERVER_URL%/}/static/simplectl-agent}"

  download_agent
  write_config
  install_systemd_unit

  printf "%s\n" "Simplectl agent installation complete."
}

main "$@"
