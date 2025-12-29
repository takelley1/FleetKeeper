#!/usr/bin/env bash
# Path: scripts/start_simplectl.sh
# Description: Launch the Simplectl Django server using local development settings.
# Start the Simplectl server in a development configuration.

set -euo pipefail

# Standard environment setup (repo root + optional venv).
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/common.sh"
simplectl::setup_environment

export SIMPLECTL_DEBUG=true
export SIMPLECTL_ALLOWED_HOSTS="127.0.0.1,localhost"
export SIMPLECTL_CSRF_TRUSTED_ORIGINS="http://localhost:8000,http://127.0.0.1:8000"
export SIMPLECTL_SECRET_KEY="test-test-test-test-test"
export SIMPLECTL_DISABLE_MIGRATIONS="1"

cd simplectl
python manage.py migrate --run-syncdb
python manage.py runserver
