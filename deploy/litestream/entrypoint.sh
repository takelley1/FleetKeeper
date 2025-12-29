#!/usr/bin/env bash
# Path: deploy/litestream/entrypoint.sh
# Description: Restore SQLite from Litestream replica and start replication to GCS.

set -euo pipefail

configure_environment() {
  : "${SQLITE_DB_PATH:=/data/db.sqlite3}"

  if [[ -n "${LITESTREAM_GCS_ACCESS_KEY_ID:-}" ]]; then
    export AWS_ACCESS_KEY_ID="${LITESTREAM_GCS_ACCESS_KEY_ID}"
  fi

  if [[ -n "${LITESTREAM_GCS_SECRET_ACCESS_KEY:-}" ]]; then
    export AWS_SECRET_ACCESS_KEY="${LITESTREAM_GCS_SECRET_ACCESS_KEY}"
  fi

  if [[ -n "${LITESTREAM_GCS_SESSION_TOKEN:-}" ]]; then
    export AWS_SESSION_TOKEN="${LITESTREAM_GCS_SESSION_TOKEN}"
  fi

  if [[ -n "${LITESTREAM_GCS_REGION:-}" ]]; then
    export AWS_REGION="${LITESTREAM_GCS_REGION}"
  fi
}

restore_database() {
  mkdir -p "$(dirname "${SQLITE_DB_PATH}")"
  if [[ -f "${SQLITE_DB_PATH}" ]]; then
    printf "%s\n" \
      "Litestream: existing database detected at ${SQLITE_DB_PATH}, skipping restore."
    return
  fi

  printf "%s\n" \
    "Litestream: no local database found, attempting restore from configured replica."
  if litestream restore "${SQLITE_DB_PATH}"; then
    printf "%s\n" "Litestream: database restored from remote replica."
    return
  fi

  printf "%s\n" \
    "Litestream: no replica available; continuing with a fresh database."
}

start_replication() {
  printf "%s\n" "Litestream: starting replication service."
  exec litestream replicate
}

main() {
  configure_environment
  restore_database
  start_replication
}

main "$@"
