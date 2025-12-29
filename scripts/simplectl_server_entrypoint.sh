#!/usr/bin/env bash
# Path: scripts/simplectl_server_entrypoint.sh
# Description: Container entrypoint for the Simplectl Django server.
set -euo pipefail

run_migrations() {
  if [[ "${SIMPLECTL_SKIP_MIGRATIONS:-false}" == "true" ]]; then
    return
  fi
  python manage.py migrate --noinput
}

collect_static_assets() {
  if [[ "${SIMPLECTL_SKIP_COLLECTSTATIC:-false}" == "true" ]]; then
    return
  fi
  python manage.py collectstatic --noinput
}

launch_server() {
  if [[ "${SIMPLECTL_START_GUNICORN:-true}" != "true" ]]; then
    tail -f /dev/null
    return
  fi

  local bind
  local workers
  local extra_args=()
  bind="${SIMPLECTL_GUNICORN_BIND:-0.0.0.0:${SIMPLECTL_SERVER_PORT:-8000}}"
  workers="${SIMPLECTL_GUNICORN_WORKERS:-3}"
  if [[ "${bind}" == unix:* ]]; then
    local bind_dir
    bind_dir="$(dirname "${bind#unix:}")"
    mkdir -p "${bind_dir}"
  fi

  if [[ -n "${SIMPLECTL_GUNICORN_EXTRA_ARGS:-}" ]]; then
    # shellcheck disable=SC2206
    extra_args=(${SIMPLECTL_GUNICORN_EXTRA_ARGS})
  fi

  exec gunicorn "simplectl.wsgi:application" --bind "${bind}" --workers "${workers}" "${extra_args[@]}"
}

main() {
  run_migrations
  collect_static_assets
  launch_server
}

main "$@"
