#!/usr/bin/env bash
# Path: scripts/test_all.sh
# Description: Run all Simplectl tests.

set -euo pipefail

# Standard environment setup (repo root + optional venv).
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/common.sh"
simplectl::setup_environment

bash "${SCRIPT_DIR}/test_simplectl.sh"
bash "${SCRIPT_DIR}/test_simplectl_agent.sh"
bash "${SCRIPT_DIR}/test_simplectl_selenium.sh" --browser chrome
