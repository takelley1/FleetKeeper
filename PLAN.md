# Plan: Simplectl Server Management Refactor

## Goals
- Replace the SSH automation domain with a simple server management plane.
- Keep Django + SQLite for the server and a Go daemon for the agent.
- Preserve the current UI design language, layout, and table styling.
- Use a user-level enrollment token with automatic host registration.
- Maintain 100% test coverage and follow TDD for new logic.

## Constraints and Decisions
- Keep the Django stack; do not change core framework choices.
- Do not commit migration files; generate and run them locally when needed.
- Agent auth uses a single enrollment token per user (no per-host tokens).
- Host primary key is the hostname; hosts are never created manually in the UI.
- Remove desired state, rollouts, and scheduler features entirely.
- Job specs are signed by the server using the token hash; the agent derives the same secret.
- The Go agent is installable via a curlable install script and systemd unit.
- No custom CSS beyond current Tailwind usage and existing styles.
- Use `.scratchpad.txt` for temporary tracking during execution.

## Naming and Renames (Required)
- Replace all "fleet" references with "hosts" in views, templates, URLs, and docs.
- Rename models and services:
  - `AgentToken` -> `EnrollmentToken`
  - `services/agent_tokens.py` -> `services/enrollment_tokens.py`
- Rename views and routes:
  - `views/fleet.py` -> `views/hosts.py`
  - URL paths from `/fleet` to `/hosts`
  - Use `hostname` in URLs and forms instead of numeric IDs.
- Update template routing to use `item.pk` when primary keys are non-integer.
- Keep top-of-file path comments accurate after any rename.

## Phase 0: Recon and Pattern Mapping
- Inventory CRUD patterns in:
  - `simplectl/simplectl_server/views/object_crud.py`
  - `simplectl/simplectl_server/utils.py` (MODEL_FORM_CONFIG, OBJECT_TABLE_CONFIG)
  - `simplectl/simplectl_server/templates/objects/*`
- Identify reusable UI elements (tables, partials, status badges).
- Catalog current API endpoints used by the agent.
- Create a rename checklist and update all legacy references.

## Phase 1: Data Model Refactor (Server)
- Replace SSH models with server management models:
  - Host (hostname, tags, environment, last_seen, status, latest metrics fields).
  - HostGroup (name, description, hosts).
  - EnrollmentToken (user, token_hash, token_prefix, last_used_at).
  - Job + JobExecution (run command, update packages, restart service, reboot).
  - Metric (time-series snapshot for CPU, memory, disk, load, packages).
  - AuditLogEntry (actor, action, target, metadata).
- Update `admin.py` registrations and related forms.
- Update `MODEL_FORM_CONFIG` and `OBJECT_TABLE_CONFIG`.
- Centralize helpers in `simplectl/simplectl_server/utils.py`.

## Phase 2: Server API and Auth
- Agent API endpoints:
  - `POST /api/agents/register` (token + hostname + metadata; auto-create host).
  - `POST /api/agents/heartbeat` (token + hostname).
  - `POST /api/agents/metrics` (token + hostname + metrics payload).
  - `GET /api/agents/jobs/poll` (token + hostname -> next job).
  - `POST /api/agents/jobs/{id}/ack`
  - `POST /api/agents/jobs/{id}/logs`
  - `POST /api/agents/jobs/{id}/complete`
- Token auth:
  - Token is stored hashed; plaintext only shown once in the UI.
  - Agents send token via `Authorization: Bearer` or payload.
- Add audit logging for enrollment, job dispatch, and completion.

## Phase 3: UI Refactor (Preserve Design Language)
- Navigation: Hosts, Host Groups, Account.
- Host list table includes CPU, memory, disk, and update counts.
- Host detail view includes:
  - System snapshot (OS version, cores, RAM, disk IO, usage).
  - Package versions.
  - Recent metrics and recent actions.
  - Quick actions: run command, update packages, security updates only.
- Account page surfaces the enrollment token and the install command.
- Remove desired state, rollout, and scheduler UI entirely.

## Phase 4: Go Agent
- Go module under `simplectl_agent`:
  - `cmd/simplectl-agent/main.go`
  - `internal/config`, `internal/api`, `internal/metrics`,
    `internal/jobs`, `internal/state`, `internal/logging`
- Agent behavior:
  - Metrics loop: CPU, memory, disk, load, process health, service status, package versions.
  - Control loop: poll server, execute jobs, stream logs, report status.
  - Idempotent jobs: run command, update packages, restart service, reboot.
  - Local state store: file-backed JSON for last job IDs and backoff.
- Verify job signatures using the token-derived secret.

## Phase 5: Install Script + systemd
- `install.sh`:
  - Accepts a single enrollment token argument.
  - Uses `SIMPLECTL_SERVER_URL` and `SIMPLECTL_AGENT_DOWNLOAD_URL` when provided.
  - Writes `/etc/simplectl/agent.json`.
  - Installs and starts `simplectl-agent.service`.
- Ensure script follows shellcheck rules and repo conventions.

## Phase 6: Tests and Tooling
- Server tests:
  - Update tests under `simplectl/tests/` for new models and endpoints.
  - Maintain 100% coverage; follow TDD.
- Agent tests:
  - Run `go test -cover` via `scripts/test_simplectl_agent.sh`.
- Linting:
  - Run `bash ./scripts/lint.sh` and fix all findings.
- Migration handling:
  - Generate and run migrations locally, but do not commit them.

## Phase 7: Docs, Changelog, and Completion
- Update `README.md` for enrollment, install script, and UI changes.
- Update `CHANGELOG.md` after each component using `date`.
- Do not touch `USER_GUIDE.md` or `DEPLOYMENT_GUIDE.md`.
- Run:
  - `bash ./scripts/test_simplectl.sh`
  - `bash ./scripts/test_simplectl_agent.sh`
  - `bash ./scripts/lint.sh`
- Run `scripts/notify.sh` before final handoff.
