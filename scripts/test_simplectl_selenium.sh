#!/usr/bin/env bash
# Path: scripts/test_simplectl_selenium.sh
# Description: Execute Selenium smoke tests against the Simplectl Django application.
# Run Selenium end-to-end tests for the Simplectl Django app.

# Usage:
#   scripts/test_simplectl_selenium.sh [--browser chrome|firefox] [--headed] [--] [extra manage.py test args...]
#
# Examples:
#   scripts/test_simplectl_selenium.sh
#   scripts/test_simplectl_selenium.sh --browser firefox --headed -k AuthenticationTests
#
# Environment variables:
#   SELENIUM_BROWSER  - chrome (default) or firefox
#   SELENIUM_HEADLESS - 1 (default) for headless, 0 for headed

set -euo pipefail

# Initialize optional extra args array to avoid unbound var with set -u
declare -a EXTRA_ARGS=()

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/common.sh"

usage() {
  printf "%s\n" "Run Selenium end-to-end tests."
  printf "%s\n" "Options:"
  printf "  %-24s %s\n" "--browser chrome|firefox" "Choose browser (default: chrome)"
  printf "  %-24s %s\n" "--headed" "Run with browser UI (disables headless)"
  printf "  %-24s %s\n" "--headless" "Force headless mode"
  printf "  %-24s %s\n" "--help" "Show this help"
  printf "%s\n" "All remaining args are passed to 'manage.py test'."
}

parse_args() {
  BROWSER="${SELENIUM_BROWSER:-chrome}"
  HEADLESS="${SELENIUM_HEADLESS:-1}"
  EXTRA_ARGS=()

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --browser)
        if [[ $# -lt 2 ]]; then
          printf "%s\n" "Error: --browser requires an argument." >&2
          exit 1
        fi
        BROWSER="$2"
        shift 2
        ;;
      --browser=*)
        BROWSER="${1#*=}"
        shift 1
        ;;
      --chrome)
        BROWSER="chrome"
        shift 1
        ;;
      --firefox)
        BROWSER="firefox"
        shift 1
        ;;
      --headed)
        HEADLESS="0"
        shift 1
        ;;
      --headless)
        HEADLESS="1"
        shift 1
        ;;
      --help|-h)
        usage
        exit 0
        ;;
      --)
        shift
        while [[ $# -gt 0 ]]; do
          EXTRA_ARGS+=("$1")
          shift
        done
        ;;
      *)
        EXTRA_ARGS+=("$1")
        shift 1
        ;;
    esac
  done

  # Normalize values
  case "${BROWSER}" in
    chrome|firefox) ;;
    *)
      printf "%s\n" "Error: Unsupported browser '${BROWSER}'. Use 'chrome' or 'firefox'." >&2
      exit 1
      ;;
  esac
  case "${HEADLESS}" in
    0|1) ;;
    *)
      printf "%s\n" "Error: SELENIUM_HEADLESS must be 0 or 1." >&2
      exit 1
      ;;
  esac
}

main() {
  simplectl::setup_environment

  if [[ ! -f "simplectl/manage.py" ]]; then
    printf "%s\n" "Error: simplectl/manage.py not found in repo root." >&2
    exit 1
  fi

  parse_args "$@"

  export SELENIUM_BROWSER="${BROWSER}"
  export SELENIUM_HEADLESS="${HEADLESS}"

  printf "%s\n" "==============================================="
  printf "%s\n" " Running Selenium tests"
  printf "%s\n" " Browser:  ${SELENIUM_BROWSER}"
  printf "%s\n" " Headless: ${SELENIUM_HEADLESS}"
  printf "%s\n" "==============================================="

  # Run only the selenium tests package to avoid running entire suite unless requested.
  # If EXTRA_ARGS are provided, assume they are test labels and pass them directly.
  if [[ ${#EXTRA_ARGS[@]} -gt 0 ]]; then
    python "simplectl/manage.py" test "${EXTRA_ARGS[@]}" -v 2
    return
  fi

  if [[ ! -d "simplectl/tests/selenium_tests" ]]; then
    printf "%s\n" "No selenium tests found under simplectl/tests/selenium_tests; skipping."
    return
  fi

  python "simplectl/manage.py" test simplectl/tests/selenium_tests --pattern="selenium_*.py" -v 2
}

main "$@"
