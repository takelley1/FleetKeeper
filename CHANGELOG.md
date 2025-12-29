# Changelog

## 2025-12-28
- Restored the account access layout, terminal base styles, and host list install/status UI after
  the revert, keeping the form buttons aligned and the status dots/toggle intact; ran
  `bash ./scripts/lint.sh`, `bash ./scripts/test_simplectl.sh`, and
  `bash ./scripts/test_simplectl_agent.sh`.
- Fixed account access form field widths to span the full card and avoid awkward spacing; ran
  `bash ./scripts/lint.sh`, `bash ./scripts/test_simplectl.sh`, and
  `bash ./scripts/test_simplectl_agent.sh`.
- Removed the Oxide token-based palette and restored the hacker terminal styling across the base
  layout, nav, forms, landing, and alerts; ran `bash ./scripts/lint.sh`,
  `bash ./scripts/test_simplectl.sh`, and `bash ./scripts/test_simplectl_agent.sh`.
- Canceled the Oxide-inspired redesign and restored the terminal palette; ran
  `bash ./scripts/lint.sh`, `bash ./scripts/test_simplectl.sh`, and
  `bash ./scripts/test_simplectl_agent.sh`.
- Hardened the agent systemd unit with additional isolation directives and added install
  script coverage; ran `bash ./scripts/lint.sh`, `bash ./scripts/test_simplectl.sh`, and
  `bash ./scripts/test_simplectl_agent.sh`.
- Added a subtle scanline overlay for a more hacker-like terminal feel; ran
  `bash ./scripts/lint.sh`, `bash ./scripts/test_simplectl.sh`, and
  `bash ./scripts/test_simplectl_agent.sh`.
- Hid the hosts list install command behind a toggle button with coverage updates; ran
  `bash ./scripts/lint.sh`, `bash ./scripts/test_simplectl.sh`, and
  `bash ./scripts/test_simplectl_agent.sh`.
- Restored account settings to update email/password and delete accounts with success popups and
  expanded branch coverage for the new flows; ran `bash ./scripts/lint.sh`,
  `bash ./scripts/test_simplectl.sh`, and `bash ./scripts/test_simplectl_agent.sh`.
- Softened the terminal theme with a lower-contrast gray palette and emerald accents across
  navigation, forms, tables, and CTAs; ran `bash ./scripts/lint.sh`,
  `bash ./scripts/test_simplectl.sh`, and `bash ./scripts/test_simplectl_agent.sh`.
- Reworked the UI into a monochrome terminal palette, surfaced per-user install commands on the
  Hosts list, persisted enrollment tokens for reuse/rotation, and updated the dev start script to
  use syncdb migrations; ran `bash ./scripts/lint.sh`, `bash ./scripts/test_simplectl.sh`, and
  `bash ./scripts/test_simplectl_agent.sh`.
- Rendered host status as colored dots in the hosts table with a view regression test; ran
  `bash ./scripts/lint.sh`, `bash ./scripts/test_simplectl.sh`, and
  `bash ./scripts/test_simplectl_agent.sh`.
- Simplified enrollment to a per-user token, removed rollout/desired state flows, refreshed host
  views/actions and helper scripts, and expanded test coverage for new branches; ran
  `bash ./scripts/lint.sh`, `bash ./scripts/test_simplectl.sh`, and
  `bash ./scripts/test_simplectl_agent.sh`.
- Refactored Simplectl into a server management control plane with host inventory, tokens, desired
  state, rollouts, jobs, metrics ingest, and audit logging, alongside updated views/templates that
  keep the existing UI language and layouts; added the curlable `install.sh` for systemd-backed
  agent installs and aligned scripts/Ansible wiring to the new architecture.
- Delivered the Go-based `simplectl-agent` with token registration, metrics/control loops, signed
  job verification, local state persistence, and job execution coverage; ran
  `bash ./scripts/test_simplectl_agent.sh`.
- Expanded Django test coverage for the new CRUD, API, and rollout flows while keeping 100% branch
  coverage and updated linting to skip empty YAML checks; ran `bash ./scripts/lint.sh` and
  `bash ./scripts/test_simplectl.sh`.
- Added host CPU/memory/update summaries on fleet tables, captured pending package updates in agent
  metrics payloads, and stored the latest values on hosts for display; ran
  `bash ./scripts/lint.sh`, `bash ./scripts/test_simplectl.sh`, and
  `bash ./scripts/test_simplectl_agent.sh`.
- Expanded host metrics to include OS version, package versions, CPU cores, total RAM, disk IO, and
  filesystem usage with updated agent collection, ingest storage, and UI snapshots; ran
  `bash ./scripts/lint.sh`, `bash ./scripts/test_simplectl.sh`, and
  `bash ./scripts/test_simplectl_agent.sh`.

## 2025-12-24
- Switched active log streaming to chunked reads with a readline fallback and stat polling, adding
  coverage for empty lines, missing stats, mid-stream compressed fallback, idle-file growth polling,
  pause toggling after claims, and credit ledger double-charge/NotSupportedError handling to keep
  branch coverage at 100%; ran `bash ./scripts/lint.sh` and
  `SSHERLOCK_SECRET_KEY=dummy bash ./scripts/test_ssherlock.sh`.
- Refactored runner job claiming to use clearer helpers and intent-revealing names while preserving
  optimistic retries; refactored log streaming helpers to split parsing, error handling, and event
  formatting, and broke form validation into smaller methods; ran `bash ./scripts/lint.sh` and
  `bash ./scripts/test_ssherlock.sh`.
- Reduced large service/view functions by extracting helpers: social provider settings specs are
  centralized, job schedule edit/history share rendering helpers, job template launches and MFA
  flows now lean on focused helpers, and job creation/log compression code is decomposed for
  readability; ran `bash ./scripts/lint.sh` and `bash ./scripts/test_ssherlock.sh`.

## 2025-12-17
- Defaulted `scripts/test_ssherlock.sh` to `SSHERLOCK_LOG_LEVEL=CRITICAL` (unless overridden) so
  expected warning/error logs and tracebacks do not spam test output; added coverage for the script
  behavior and ran `bash ./scripts/lint.sh` plus `bash ./scripts/test_ssherlock.sh`.
- Rejected whitespace-only runner command charges to prevent bogus debits and ensure the ledger is
  never invoked for empty commands; added a regression test and ran `bash ./scripts/lint.sh` and
  `bash ./scripts/test_ssherlock.sh`.
- Refactored `log_job_data` into smaller helpers enforcing payload parsing, job retrieval, and log
  size caps to keep the runner API view maintainable; ran `bash ./scripts/lint.sh` and
  `bash ./scripts/test_ssherlock.sh`.

## 2025-12-14
- Added focused regression tests to close remaining coverage gaps across adapters, encryption helpers,
  LLM/job forms, models, job schedule services/streams, billing, and signals while keeping QR/code
  utilities and template filters resilient; ran `bash ./scripts/lint.sh` and `bash ./scripts/test_ssherlock.sh`.
- Exercised branch-only paths for resend-verification redirects and runner status updates to hit full
  branch coverage on the server suite; ran `bash ./scripts/lint.sh` and `bash ./scripts/test_ssherlock.sh`.

## 2025-12-07
- Reworked landing page CTA flow for indie sysadmins with concrete SSH automation examples and dual
  primary/secondary CTAs; ran `export SSHERLOCK_SECRET_KEY=testsecret && source ./venv/bin/activate &&
  python ssherlock/manage.py test --noinput
  tests.test_ssherlock_server_views_dashboard_and_runner.TestLandingView.test_landing_surfaces_indie_admin_cta_and_examples`
  and `bash ./scripts/lint.sh`.
- Fixed canceled jobs showing repeating "Job finished" logs by emitting status-aware terminal log
  messages and stopping canceled log streams; ran `export SSHERLOCK_SECRET_KEY=testsecret && source ./venv/bin/activate &&
  python ssherlock/manage.py test --noinput tests.test_ssherlock_server_views_jobs_status.TestUpdateJobStatus.test_canceled_job_log_stream_surfaces_canceled_once
  tests.test_ssherlock_server_views_jobs_status.TestStreamJobLog.test_stream_job_log_canceled_job_surfaces_canceled_once
  tests.test_ssherlock_server_utils_core.JobLogUtilityTests.test_stream_job_log_generator_yields_htmx_events
  tests.test_ssherlock_server_utils_core.JobLogUtilityTests.test_stream_job_log_generator_skips_blank_lines`
  and `bash ./scripts/lint.sh`.
- Restored Job Template list Run buttons by stopping row click propagation and added a Django view
  regression test covering the behavior; ran `export SSHERLOCK_SECRET_KEY=testsecret && source ./venv/bin/activate &&
  python ssherlock/manage.py test --noinput
  tests.test_ssherlock_server_views_job_templates.JobTemplateViewTests.test_job_template_run_button_stops_row_navigation`
  and `bash ./scripts/lint.sh`.
- Ensure the Django test script backs up and restores `ssherlock_runner_job_logs` when present to
  avoid clobbering local logs; ran `export SSHERLOCK_SECRET_KEY=testsecret && source ./venv/bin/activate &&
  python ssherlock/manage.py test --noinput
  tests.test_test_ssherlock_script_backup.TestServerTestScriptBackup.test_script_restores_runner_logs_after_clobber`
  and `bash ./scripts/lint.sh`.

## 2025-12-06
- Show job details pages the triggering job template with a linked reference and a Django view
  regression test; ran `export SSHERLOCK_SECRET_KEY=testsecret && source ./venv/bin/activate &&
  python ssherlock/manage.py test --noinput
  tests.test_ssherlock_server_views_jobs_status.TestViewJob.test_view_job_surfaces_template_when_present`
  and `bash ./scripts/lint.sh`.
- Anchored runner log paths to `BASE_DIR` for mounts and aligned HTMX status stream assertions
  with outerHTML swaps; ran `export SSHERLOCK_SECRET_KEY=testsecret && source ./venv/bin/activate && python ssherlock/manage.py test tests.test_ssherlock_server_utils_core.JobLogUtilityTests.test_get_job_log_path_stays_under_base_dir tests.test_ssherlock_server_views_jobs_status.TestViewJob.test_view_job_uses_htmx_status_stream`
  and `source ./venv/bin/activate && bash ./scripts/lint.sh`.
- Simplified job status badges to a single ring, aligned help/docs/examples, and switched the status
  SSE swap to outerHTML with regression tests to prevent nested badge rendering; ran
  `source ./venv/bin/activate && bash ./scripts/lint.sh` and
  `export SSHERLOCK_SECRET_KEY=testsecret && source ./venv/bin/activate && python ssherlock/manage.py test tests.test_ssherlock_server_views_jobs_status.TestViewJob.test_view_job_status_badge_swaps_outer_html`.
- Added user columns to admin list views for user-owned objects with a regression test covering the
  requirement; ran `bash ./scripts/test_ssherlock.sh` and `bash ./scripts/lint.sh`.
- Matched Job Schedule list/create styling to Job Templates (CTA casing, empty-state, warning placement, field help copy), aligned error alerts with shared padding/spacing, and added template-existence warnings and navbar/help/account cleanups; ran `bash ./scripts/lint.sh` and `export SSHERLOCK_SECRET_KEY=test-key && bash ./scripts/test_ssherlock.sh`.
- Routed Job Schedule creation through the shared add-object template, added a Target Host Group prerequisite warning when no Target Hosts exist, and covered both behaviors with view tests; ran `bash ./scripts/lint.sh` and `export SSHERLOCK_SECRET_KEY=test-key && bash ./scripts/test_ssherlock.sh`.

## 2025-12-05
- Added job template scheduling with cron/systemd expressions, schedule/run logs, hourly throttling,
  a template detail page showing upcoming triggers and history, and a navbar-linked Job Schedules
  page with a creation form; ran `export SSHERLOCK_SECRET_KEY=test-key && bash ./scripts/test_ssherlock.sh`
  and `bash ./scripts/lint.sh`.

## 2025-12-04
- Capped runner log payloads at 32KB, blocked log writes for missing/terminal jobs, added a per-job
  log file size limit with coverage to prevent disk abuse, and ran
  `export SSHERLOCK_SECRET_KEY=test-secret; bash ./scripts/test_ssherlock.sh` and
  `bash ./scripts/lint.sh`.
- Render MFA setup QR codes server-side (data URI PNG) without CDN dependencies, expose them on the
  setup view with new tests, and ran `export SSHERLOCK_SECRET_KEY=test-secret; bash
  ./scripts/test_ssherlock.sh` and `bash ./scripts/lint.sh`.

## 2025-12-03
- Pass the configured bastion port to runner gateway connections and cover it with a unit test; ran
  `bash ./scripts/lint.sh` and `bash ./scripts/test_ssherlock_runner.sh`.
- Reject default runner tokens in the control plane, update fixtures to use a secure token, and add coverage to block leaking job payloads when auth is misconfigured.
- Enforce single-target job serialization, stop job-status SSE generators once a terminal state is reached, and align utils tests with the finite stream behavior.
- Add retry/backoff to runner API POST helpers, adjust expectations for JSON payloads, and harden request_job serialization to fail fast when jobs are malformed.
- Refactored the runner into a config object and interaction controller to reduce the God-object surface while keeping existing behaviors and tests green.
- Ran `bash ./scripts/lint.sh`, `bash ./scripts/test_ssherlock.sh`, and `bash ./scripts/test_ssherlock_runner.sh`.

## 2025-12-02
- Refactored billing checkout into helper functions so success alerts render only once and command
  capacities stay readable, adding Django view coverage; ran `bash ./scripts/lint.sh` and
  `PATH=./venv/bin:$PATH bash ./scripts/test_ssherlock.sh`.
- Simplified the duration formatting filter with shared parsing/pluralization helpers to remove
  trailing whitespace and keep output consistent, updating template filter tests.
- Trimmed social-login env parsing to drop whitespace-only credentials and normalized runner/bastion
  ports to parsed integers via new initialization helpers, covering the changes with unit tests;
  ran `PATH=./venv/bin:$PATH bash ./scripts/test_ssherlock_runner.sh`.
- Ensured the help page shows the full authenticated navbar for signed-in users by sharing the nav
  component and covering the flow with a Django view test; ran `bash ./scripts/lint.sh` and
  `bash ./scripts/test_ssherlock.sh tests.test_ssherlock_server_views_help`.
- Added a regression test confirming the home dashboard renders the authenticated navbar for logged
  in users; ran `bash ./scripts/lint.sh` and
  `bash ./scripts/test_ssherlock.sh tests.test_ssherlock_server_views_dashboard_and_runner`.
- Switched the root landing page to render the authenticated navbar for signed-in visitors and
  covered it with a Django view test; ran `bash ./scripts/lint.sh` and
  `bash ./scripts/test_ssherlock.sh tests.test_ssherlock_server_views_dashboard_and_runner`.
- Sized all single-line form inputs to half the container across forms and auth templates, adding
  tests for widget classes and rendered pages; ran `bash ./scripts/lint.sh` and
  `SSHERLOCK_SECRET_KEY=test bash ./scripts/test_ssherlock.sh`.
- Surfaced prerequisite warnings on job template creation (mirroring job creation) with Django view
  tests; ran `bash ./scripts/lint.sh` and `bash ./scripts/test_ssherlock.sh`.
- Added descriptive help text for credential, bastion host, target host, target host group, and
  security profile fields, ensuring add-object forms surface guidance for each field; ran
  `bash ./scripts/lint.sh` and `bash ./scripts/test_ssherlock.sh`.
- Added bastion host hostname help text clarifying it should be the FQDN/IP Simplectl uses to reach
  target hosts, verified with a Django view test; ran `bash ./scripts/lint.sh` and
  `bash ./scripts/test_ssherlock.sh`.
- Removed the non-functional "New entry" label from add-object headers and covered the absence with
  a Django view test; ran `bash ./scripts/lint.sh` and `bash ./scripts/test_ssherlock.sh`.
- Allowed object list description cells to span the full table width without truncation across
  object listings, covered by a Django view rendering test; ran `bash ./scripts/lint.sh` and
  `bash ./scripts/test_ssherlock.sh`.
- Encrypted credential and LLM secret fields with a SECRET_KEY-derived Fernet-backed text field,
  decrypting values for runner payloads while keeping database values opaque; added Django tests
  enforcing at-rest encryption, generated migrations, and ran `bash ./scripts/lint.sh` plus
  `bash ./scripts/test_ssherlock.sh`.
- Enforced Django secret key validation to reject missing or placeholder values in the settings env
  helper so the server fails fast, covered by Django tests; ran `bash ./scripts/lint.sh` and
  `bash ./scripts/test_ssherlock.sh`.

## 2025-12-01
- Widened the job and job template instructions textarea to span the full form width, covering the
  styling with form widget tests; ran `bash ./scripts/lint.sh` and
  `bash ./scripts/test_ssherlock.sh`.
- Updated job and job template instructions help text to explain that Simplectl sends the content to
  an LLM and executes against the selected target hosts, with regression tests verifying the copy.
- Clarified Target Host Group help text so users know group selection auto-selects member Target
  Hosts and can be adjusted; added form test coverage for the copy.
- Refactored signup flow into smaller helpers to simplify control flow while preserving onboarding,
  verification gating, and redirect behavior.
- Added `SSHERLOCK_REQUIRE_EMAIL_VERIFICATION` env flag to bypass signup verification, mark
  onboarding profiles verified, short-circuit resend flows, and covered the paths with Django
  settings/env tests; reran `scripts/lint.sh` and `scripts/test_ssherlock.sh`.
- Added `SSHERLOCK_REQUIRE_EMAIL_VERIFICATION` to `docker-compose.yml` for local deployments.
- Ensure runner SSH commands and fact gatherers export non-interactive environment variables so remote processes inherit safety flags.
- Guard run_job handler initialization failures so metrics and status updates still record when runner tokens are misconfigured.
- Expand runner test coverage for environment propagation and handler initialization errors.

## 2025-11-30
- Reworked exception handling and logging across server and runner modules to satisfy TRY linting,
  adding purpose-built exception classes and switching to `logging.exception` where appropriate.
- Updated Selenium helpers, runner/job loop utilities, and related tests to use clearer retry flows
  and avoid inline exception messages flagged by lint.
- Delete stale Django test database files before server test runs to prevent prompts from blocking
  automated test execution.
- Patched job log streaming and full-log reads to use Path.open plus Path-based test mocks, fixing
  the job status/log streaming Django test hangs without tripping Ruff PTH rules.
- Swapped os.path and file primitives for pathlib Path usage across job log services, streaming
  helpers, utilities, runner key handling, and related tests to clear Ruff PTH lint findings.
- Scoped Selenium fallback type ignores to assignment-specific codes to clear PGH003 lint warnings.

## 2025-11-29
- Added package initializers for deployment configs, middleware, scripts, and runner tests to
  satisfy Ruff INP001 namespace checks.
- Resolved Ruff unused-argument and unnecessary-return warnings across database hooks, signals,
  CRUD views, and middleware-related tests to keep linting clean.

## 2025-11-27
- Consolidated nested context managers in job log, utils, and runner tests plus key cleanup helpers
  to satisfy Ruff SIM117/SIM105 without changing behaviours.
- Normalised docstrings and strings for lint compliance (imperative first lines, ASCII apostrophes)
  across tests and runner modules.
- Aligned runner CI build/release flow with git tags, added runner image smoke tests and artifact
  upload, and documented pushing the runner image to GCP Cloud Run.

## 2025-11-26
- Added an upgrade-safe job drain flow: configurable dispatch pause sentinel, runner API maintenance
  responses that block new assignments while preserving heartbeats/metrics, a drain/resume management
  command that waits for running jobs to finish, and service/tests covering the helpers.
- Wired Ansible deployments to pause runner dispatch before container restarts (using the drain
  command), resume after upgrades, and ship the pause-file env configuration in the docker env
  defaults. Post-load cleanup now deletes the transferred image archive and prunes older images,
  keeping the latest three Simplectl images on target hosts.
- Added CI server image coverage: build the server Docker image on pushes, run a containerized
  `manage.py check --deploy` smoke test with sqlite defaults, then publish the image tar (tagged
  with the git tag when present) as an artifact for deploy.
- Deployment workflow now downloads the prebuilt image artifact by git tag and reuses it (no
  rebuild), passing it to the deploy script for SCP + remote load.
- Replaced Black + Pylint + Pydocstyle with Ruff formatter/linter across scripts and CI; lint jobs
  now run via a single lint workflow invoking `scripts/lint.sh`.
- Extended settings env helpers to expose the dispatch pause file location with Django tests for the
  default and override paths, plus new service-level coverage for draining behavior.
- Fixed a Help page typo and reran `bash ./scripts/lint.sh` and `bash ./scripts/test_ssherlock.sh`.

## 2025-11-25
- Centralized runner control-plane calls by moving job-status polling and command charging into the
  shared API client, refactoring Runner to delegate to those helpers, updating unit tests, and
  rerunning `scripts/test_ssherlock_runner.sh`.
- Added regression coverage for the help page object reference details and refreshed the template to
  restore the quick start flow, runner startup guidance, and object reference copy without LLM
  jargon or duplicated sections.
- Corrected help page wording around bastions, credentials, and job templates while tightening the
  quick start steps for bastion-aware credentials and runner activation.
- Fixed canceling running jobs so the cancel view stamps `stopped_at` and `duration`, reuses the
  shared status update helpers, and compresses job logs; added a regression test for the timestamp
  handling.
- Refactored job creation to reuse helpers for payload extraction and prerequisite messaging, and
  factored runner construction into a helper to shrink the runner job loop without changing behavior.
- Ran `bash ./scripts/lint.sh` and `bash ./scripts/test_ssherlock.sh`.

## 2025-11-24
- Handle SQLite backends by falling back to non-locking wallet reads when row locks are unsupported
  so `/request_job` returns an empty queue instead of 500s, and add coverage for the dual
  NotSupportedError path.
- Close bastion gateway connections after job loops finish and extend runner bastion tests to assert
  gateway cleanup.
- Clean temporary SSH key files even when initialization fails so unreachable hosts do not leak
  key material on disk; cover the regression in runner tests.
- Prevent the optimistic job-claim path from exhausting its retry budget on sequences of unfunded
  jobs by continuing to evaluate subsequent pending jobs; add a regression test for the scenario.
- Rebuilt the help page into a structured user manual with a quick start, object reference, and
  top-to-bottom job flow guidance, and updated tests to assert the new layout.
- Align Selenium auth/account flows with the email verification UX, add helpers that mark test users
  verified before UI logins, tighten assertions around the verification page, and attempted
  `scripts/test_ssherlock_selenium.sh` (sandboxed browser binding timed out).
- Enabled Google social login end-to-end by adding a custom allauth adapter plus signal hooks that
  link logins to existing accounts, ensure onboarding profiles exist, and mark provider-verified
  emails, added Django tests for the login start/callback/linking flows, documented the env vars and
  redirect URIs, surfaced Google OAuth env placeholders in docker-compose, and reran
  `scripts/lint.sh` plus `scripts/test_ssherlock.sh`.
- Mock the runner API logger in the job status persistence failure test to keep test output clean
  while still asserting that the error path is logged; reran `scripts/lint.sh` and
  `scripts/test_ssherlock.sh`.
- Silence other intentional error-path logs in runner API and job log service tests by mocking the
  relevant loggers while continuing to assert logging behavior, then reran
  `scripts/lint.sh` and `scripts/test_ssherlock.sh`.
- Lower `django.request` logging to `ERROR` in the test package init so warning-only responses do
  not clutter test runs, keeping actionable errors visible.

## 2025-11-23
- Rename the Netdata container to `ssherlock_netdata` in `docker-compose.yml` and update the
  docker-compose configuration test to require the new name.
- Enable sudo password handling via credentials by adding a stored sudo secret, exposing it through
  job and job template payloads, and covering the flow with form, model, and view tests.
- Restrict the job template description to a single-line text input, locking the widget with a form
  test and rerunning `scripts/lint.sh` plus `scripts/test_ssherlock.sh`.
- Require target host group descriptions to use a single-line input, guarded by a form widget test
  and validated by `scripts/lint.sh` and `scripts/test_ssherlock.sh`.
- Add clearer credential and security profile form affordances (private key placeholder, sudo
  privilege-escalation helper copy, and security rules help/placeholder split) while removing the
  button-like "New entry" badge styling, validated with targeted form/view tests, `scripts/lint.sh`,
  and `scripts/test_ssherlock.sh`.

## 2025-11-22
- Guard runner job loop against unexpected exceptions by marking jobs failed, updating status, and
  emitting failure metrics instead of crashing the worker, covered by new unit tests.
- Provide a safe `LlmApi` string fallback when no base URL is set so Bedrock configurations render
  without raising errors, with Django model coverage.
- Preserve separation between stdout and stderr in runner SSH command output so logs and model
  prompts keep error text distinct, with a regression test for combined output.
- Prevent over-assignment of pending jobs by locking wallets during funding checks to avoid
  concurrent claims when balances are low, with runner API coverage.

## 2025-11-21
- Moved security profiles into the Inventory dropdown while placing Job Templates beside Jobs on the
  navbar, refreshed Help/README copy to match, updated Django nav tests, and reran `scripts/lint.sh`
  plus `scripts/test_ssherlock.sh`.
- Compressed completed job logs with zstd fast presets, falling back to transparent decompression
  for full-log views and SSE streams, compressing on terminal status updates, deleting plaintext
  copies, and reran `scripts/lint.sh`, `scripts/test_ssherlock.sh`, plus
  `scripts/test_ssherlock_runner.sh`.
- Added a dropdown caret to the Account button so it visually matches the Inventory trigger,
  covered by a Django navbar regression test alongside the Inventory dropdown JS test.
- Grouped credential, bastion host, target host, and target host group links into a single
  Inventory navbar dropdown with JS handling and Django nav regression coverage to keep Jobs/Job
  Templates visible.
- Capped the job and job template target-host selectors with a scrollable max height so long host
  lists no longer stretch the form, and added Django view tests to lock the styling.
- Added a dedicated help/user guide page with global header/footer links, now simplified to
  the core flow (account → target host → optional bastion → credentials → optional security
  profile → job) with matching copy updates that drop dashboard/LLM references and refreshed
  credential list guidance.
- Aligned the Netdata docker-compose service with the expected container name to satisfy the
  monitoring setup tests.
- Moved Job Templates ahead of Jobs in the authenticated navbar and refreshed object list
  descriptions for security profiles, target hosts, jobs, and job templates.
- Enabled shift-click range selection on job target host checkboxes to speed multi-host
  selection, covered by a Selenium regression test, and attempted
  `scripts/test_ssherlock_selenium.sh` plus direct Selenium test runs (blocked by live
  server bind permissions in the local environment).
- Added target host groups with Django model, form, CRUD views, and admin registration so users can bundle hosts for reuse.
- Updated job and job template forms/UI to separate target host groups from individual hosts, auto-select group members, and allow per-host overrides with supporting JS.
- Expanded factories and test coverage for job creation, templates, models, forms, and CRUD flows to validate host group behaviors.

## 2025-11-20
- Aligned docker-compose service key ordering so shared fields (including `restart`) appear
  consistently across services to simplify maintenance.
- Added a Netdata monitoring container to docker-compose with host PID/network, required
  capabilities, host mounts, and persistent volumes, backed by Django tests asserting the
  service/volume wiring, and reran `scripts/lint.sh`, `scripts/test_ssherlock.sh
  tests.test_netdata_setup`, plus `scripts/test_ssherlock.sh`.
- Hardened SQLite for production by defaulting the test database to a file-backed path, applying
  env-driven WAL, synchronous, and busy-timeout pragmas on every SQLite connection via a new app
  hook, covering the behavior with Django tests, and reran `scripts/lint.sh` plus
  `scripts/test_ssherlock.sh`.
- Marked every Docker Compose volume with explicit read-only/read-write modes so litestream can
  sync the SQLite database, the server can write static assets and the Gunicorn socket, nginx can
  communicate over the socket, and the ACME/cert paths stay read-only.
- Added a Litestream sidecar targeting Google Cloud Storage with GCS-aware Docker Compose wiring,
  replication config/entrypoint for SQLite restores, Django tests covering the config artefacts,
  and reran `scripts/test_ssherlock.sh`.
- Fixed the shared script environment setup to prefer the in-repo virtualenv, invoked linters/test
  coverage via the venv python modules (adding yamllint), added a Django regression test covering
  the script helpers, skipped codespell on TODO.md, and reran `scripts/lint.sh`,
  `scripts/test_ssherlock.sh`, plus `scripts/test_ssherlock_runner.sh`.
- Added Google Cloud Storage-backed job log backups powered by an Ansible-managed systemd timer,
  oneshot service, environment file, and hardened shell archive/uploader with daily/monthly/yearly
  retention controls, wired molecule verification for the script/units, and attempted
  `molecule test -s default` plus `scripts/lint.sh` (blocked by a missing Docker daemon and the
  local python/codespell commands).

## 2025-11-19
- Added a Django signal that deletes job logs whenever jobs are removed, covered the
  behavior with a regression test that deletes a user owning a log file, updated the
  user cleanup service to rely on signal-driven file removal, and reran
  `scripts/lint.sh`, `scripts/test_ssherlock.sh`, plus `scripts/test_ssherlock_runner.sh`.
- Ensured deleting an account purges all user-owned resources by adding a cleanup service
  that deletes job logs alongside the cascading ORM objects, wired the account view to use
  it, covered the regression with Django tests, and reran `scripts/lint.sh`,
  `scripts/test_ssherlock.sh`, plus `scripts/test_ssherlock_runner.sh`.
- Added dedicated privacy policy and terms of service views with Tailwind templates, a shared
  footer component that links to the disclosures site-wide, Django tests covering the legal
  routes and footer links, and reran `scripts/lint.sh`, `scripts/test_ssherlock.sh`, plus
  `scripts/test_ssherlock_runner.sh`.
- Added `SSHERLOCK_LEGAL_*` settings plus helpers so privacy/terms copy, contact emails, and
  governing law data come from environment-provided dates, and covered the overrides with new
  Django tests before rerunning the lint and server/runner suites.
- Removed the legal data-retention knob so logs are preserved indefinitely unless a user
  requests deletion, simplified the privacy template/case to reflect that change, and updated
  the Docker Compose service to stop exposing the unused env var.
- Expanded the default Content Security Policy to include the CDN origins used by jQuery,
  DataTables, and HTMX so local development pages load scripts/styles without console errors,
  added a production-settings test asserting the policy contains those hosts, and reran
  `scripts/lint.sh` plus `scripts/test_ssherlock.sh`.
- Restored the bastion toggle behavior on job + template forms by tagging the shared add/edit
  forms with a `data-object-form` scope, pointing the toggle's `hx-include` selector at all
  inputs within that scope so CSRF tokens and user entries persist, locking the markup with
  Django form + view tests, and reran `scripts/lint.sh` plus `scripts/test_ssherlock.sh`.
- Fixed the job form's Max runner steps control by attaching the dark-theme widget styling to
  the declared form field, added a regression test that asserts the widget stays styled, and
  reran `scripts/lint.sh` plus `scripts/test_ssherlock.sh`.
- Prevented the login and MFA flows from redirecting to the disabled dashboard by adding a
  Django regression test that covers the SHOW_DASHBOARD=False login path, routing both
  authentication endpoints through a shared helper that falls back to the jobs list, and reran
  `scripts/lint.sh` plus `scripts/test_ssherlock.sh`.
- Shifted the landing-page login CTA into a persistent top-right nav actions block so mobile
  visitors always see it, matched the styling to the former hero login button (grey treatment),
  removed the redundant hero CTA, added a Django test that asserts the `nav-auth-actions` wrapper
  contains the login link, and reran `scripts/lint.sh` plus `scripts/test_ssherlock.sh`.

## 2025-11-18
- Prefixed every server and runner configuration env var with `SSHERLOCK_`, renaming the LLM feature-flag inputs, dashboard toggle, Gunicorn tuning knobs, Docker entrypoint wiring, healthchecks, and nginx template plus Docker Compose definitions, refreshed the Django tests covering these toggles, and reran `scripts/lint.sh`, `scripts/test_ssherlock.sh`, plus `scripts/test_ssherlock_runner.sh`.
- Added the `SHOW_DASHBOARD` env flag so operators can hide the runner dashboard, short-circuiting the home view when disabled, adjusting the login redirect, context processor, and landing/home templates to drop dashboard links, covering both enabled/disabled states with Django tests, and rerunning `scripts/lint.sh` plus `scripts/test_ssherlock.sh`.
- Hid the job/job-template LLM select when admins disable `ALLOW_USER_DEFINED_LLM_API` by fixing the template guard plus job-template include branch, added Django view regression tests for both forms plus dashboard nav/table coverage that assert the controls return when the flag is enabled, and reran `scripts/lint.sh`, `scripts/test_ssherlock.sh`, plus `scripts/test_ssherlock_runner.sh`.
- Fixed the job detail status badge by passing the expected metadata into the template include, added a Django regression test that asserts the badge renders the current status text, and reran `scripts/lint.sh`, `scripts/test_ssherlock.sh`, plus `scripts/test_ssherlock_runner.sh`.
- Restyled the job form's "Select all" target host control to match the button styling used on job logs, added a Django view regression test that inspects the rendered markup, and reran `scripts/lint.sh`, `scripts/test_ssherlock.sh`, plus `scripts/test_ssherlock_runner.sh`.
- Fixed the target-host “Select all” control by correcting the script header syntax, added a static asset regression test to ensure the JavaScript stays parseable, and reran `scripts/lint.sh`, `scripts/test_ssherlock.sh`, plus `scripts/test_ssherlock_runner.sh`.
- Converted credential, bastion host, target host, and LLM API description fields to single-line inputs, added Django form tests to lock the widgets, and reran `scripts/lint.sh`, `scripts/test_ssherlock.sh`, plus `scripts/test_ssherlock_runner.sh`.
- Moved the billing navbar link into the account dropdown, added Django regression tests for the dropdown structure/aria metadata, refreshed the navbar JavaScript to close on outside clicks with accurate `aria-expanded` handling, taught the script to initialize even when loaded after `DOMContentLoaded`, ensured the dropdown anchors below the trigger button, and reran `scripts/lint.sh`, `scripts/test_ssherlock.sh`, plus `scripts/test_ssherlock_runner.sh`.
- Added reusable job templates so operators can save job configurations and rerun them later by introducing the `JobTemplate` model/migration, form, CRUD wiring, HTMX handling, dedicated list/run views, navbar/link updates, template UI, and Django tests for form validation, CRUD routing, and template launches, then reran lint plus both the server and runner test suites.
- Fixed the `ALLOW_USER_DEFINED_LLM_API` flag by reading the canonical env var (with a legacy fallback), added Django regression tests that ensure the navbar link and jobs table columns disappear when user-defined LLMs are disabled, and reran `scripts/lint.sh` plus `scripts/test_ssherlock.sh`.
- Block the server from starting when `ALLOW_USER_DEFINED_LLM_API` is `false` without a `GLOBAL_LLM_API_CONFIG`, raising `ImproperlyConfigured`, locking the behavior down with a production-settings test, and rerunning `scripts/lint.sh` plus `scripts/test_ssherlock.sh`.

## 2025-11-17
- Added optional description metadata to credentials, bastion hosts, target hosts, and LLM API configs by extending the models/migration, CRUD forms, templates, listings, and factories, plus covering the new inputs with Django form + helper tests before rerunning lint and the server test suite.
- Added a per-job runner step cap (default 50) by persisting `max_steps` on jobs, surfacing the control in the creation form/detail view, sending the value to the runner, enforcing the timeout after each LLM-to-SSH loop, and rerunning lint plus both the Django and runner test suites.
- Relocated the sign-out control next to the account button, added a profile icon, and covered the navbar structure with a Django regression test before rerunning lint plus both server and runner suites.
- Clarified the job creation form copy by capitalizing the LLM API/Target Hosts labels, adding a descriptive instructions help text and placeholder, and covering the behavior with a Django view test.
- Turned every job detail object (hosts, credentials, bastions, LLMs, security profiles) into blue edit links via a shared template partial, updated the view context, and added a focused Django test before rerunning the lint and both server/runner test suites.
- Enabled retriggering completed jobs by centralizing retryable status definitions on the Job model, reusing them across the retry view, SSE metadata, and job list template, adding Django tests for the new pending transition, and rerunning lint along with both the server and runner suites.

## 2025-11-16
- Added a Django admin regression test that asserts every Simplectl model is registered and exposed the previously missing onboarding, MFA, audit log, runner heartbeat, and security profile models with focused admin classes and search/read-only treatments.

## 2025-11-14
- Enabled social sign-in scaffolding by adding django-allauth, env-driven provider metadata,
  CSP-safe login buttons, and Django tests so admins can toggle Google/GitHub/Facebook/Apple
  logins without duplicating configuration across the server and templates.
- Added the `ALLOW_USER_TO_DEFINE_LLM_API` feature flag plus the `GLOBAL_LLM_API_CONFIG`
  JSON env var so administrators can centrally manage the provider, automatically inject the
  config into runner payloads, and hide the LLM API UI (navbar, forms, CRUD views) when desired,
  covering the new flows with Django unit tests and documenting the settings in the deployment guide.
- Adjusted lint-sensitive helpers by moving the `llm_api_config` import ahead of local models in
  `ssherlock_server.forms` and documenting the lazy `LlmApi` import so pylint no longer complains.
- Reworked the Prometheus helpers for both the server and runner to use dataclass-backed
  `metrics_state`/`runner_metrics_state`, renamed the middleware view resolver helper, and
  updated the associated tests so instrumentation patches stay within public helpers.

## 2025-11-13
- Expanded the runner's pytest suite with new coverage for health checks, API fallbacks, metrics helpers, Bedrock adapter plumbing, gather_facts failures, and runner conversation/charging utilities, then reran `scripts/test_ssherlock_runner.sh` and `scripts/lint.sh` to lock in the higher coverage.
- Implemented the end-to-end credit purchase flow by adding a billing service, Django form, checkout view/template, wallet crediting logic, landing/account/nav CTAs, and regression tests so teams can actually buy usage-based credit packs from the UI.
- Seed every new wallet with 25 starter credits by adding a shared constant, updating
  the wallet default/migration, refreshing Django + template logic, and extending the
  landing page tests so the pricing copy automatically matches the funded balance.
- Removed inaccurate mentions of Slack support and priority runner capacity from the
  paid-tier marketing copy so the landing page only promises available features.
- Refreshed the logged-out landing page with a pricing section and free-tier
  100-credit allowance, buy-credits CTA, and Django tests that lock in the new
  content.
- Hardened the runner metrics test double for `HttpPostHandler` by mirroring a real
  logging handler's level semantics so `run_job` instrumentation can execute without
  raising when Prometheus metrics assertions run.
- Added Prometheus-powered metrics to the Django control plane with env-driven settings, a request
  timing middleware, secure `/metrics` endpoint, and job lifecycle counters backed by new tests.
- Introduced runner telemetry by exposing a Prometheus exporter, instrumenting job polling and run
  durations, and wiring the new helpers into the job loop with pytest coverage.
- Extended both requirements files and config helpers so the new observability stack is installable
  everywhere while keeping lint/test scripts green.
- Extended the Django and pytest suites to cover Bedrock session defaults, billing form choice wiring, billing services, metrics helpers, CSP/metrics middleware, HTMX fragments, and job creation edge cases so the modules called out in the latest coverage report now run at 99% coverage.
- Added targeted account/resend/MFA tests plus runner API and object CRUD error-path exercises to catch the remaining regressions and documented the new coverage lift here after running `scripts/lint.sh` and `scripts/test_ssherlock.sh`.

## 2025-11-10
- Cleared lint failures by adding the YAML document start to `docker-compose.yml`
  and folding the CSP default for readability.
- Documented Gunicorn's lowercase settings, reordered the production settings test
  imports, and added CSP middleware docstrings so linting and pydocstyle pass.
- Finalized production Django settings with secure cookies, optional HTTPS enforcement, CSP middleware, structured logging, email backend/env plumbing, and health-check thresholds guarded by new unit tests.
- Hardened both Docker images by switching to multi-stage builds, dropping privileges, defining persistent volume mounts, and wiring healthchecks, with Django and pytest coverage that enforces the hardened spec for each Dockerfile.
- Added Python-based healthcheck probes for the Gunicorn socket and runner server connectivity so orchestration platforms can detect unhealthy containers without custom shell glue.
- Containerized the Django server with a production Dockerfile + gunicorn entrypoint, refactored settings to load secrets/hosts/database config from env vars, and backed the helpers with new Django unit tests.
- Rebuilt the `ssherlock` Ansible role to load Docker archives, run the container, manage persistent volumes, and proxy traffic through nginx while keeping molecule happy even when containers are skipped.
- Overhauled the deployment workflow and script so CI builds the server image, ships it to the target host over SCP, and runs the updated Ansible play to load and restart the containerized service.
- Added a top-level `docker-compose.yml` that builds the single Simplectl server image and runs it alongside nginx, sharing the gunicorn socket, persistent data, job logs, and static assets so local runs mirror the legacy systemd topology without duplicating containers.
- Layered TLS termination onto the nginx ingress with ACME challenge routing, bind-mounted certificate paths, and an Ansible-managed certbot script + hardened systemd timer so renewals happen automatically and the dockerized nginx container restarts whenever new keys deploy.
- Recreated the gunicorn and nginx configurations as container-friendly assets, wired the entrypoint to support migrations/static collection before launch, and ensured socket directories are provisioned automatically.
- Silence lint failures by removing unused imports from server form/view tests and documenting targeted pylint disables for Django ORM managers, protected helper assertions, and shared fixture scaffolding so flake8/pylint complete without warnings.

## 2025-11-08
- Split the monolithic server view and form test modules into scoped files (accounts, jobs, objects, widgets, etc.), renamed every test file to the `test_ssherlock_*_<detail>.py` scheme, and kept lint/tests green so discovery stays fast and feature areas remain isolated.
- Adjust login throttling copy so cooldown failures still remind users to verify, smooth MFA secret validation, and extend Django unit coverage for OTP forms, onboarding throttling, wallet helpers, and job status streams to keep regressions out.
- Clarify login gating copy when resend throttling blocks new emails, handle invalid MFA secrets gracefully, and add Django/pytest coverage for OTP normalization, onboarding service cooldowns, wallet math, and account views to lock in the fixes.
- Broaden model and service regression tests to cover wallet snapshots, MFA/onboarding string helpers, and assume-role defaults so the highlighted coverage gaps stay closed.
- Implement TOTP-based MFA with enrollment and challenge views, backup code generation, account-page management, new templates/forms/utils, and Django tests that cover login gating, challenge success/failure, and setup/disable flows so onboarding enforces multi-factor security.
- Add email verification with onboarding profiles, tokenized verification links, resend workflows, and login gating, wiring the status into the account dashboard and covering the flows with Django tests.
- Introduce structured audit logging for credential CRUD and job lifecycle events via a dedicated service/model so every sensitive operation is immutably recorded and verified by new tests.
- Improve `runner_api` coverage with new Django tests that exercise terminal status short-circuits, malformed payload rejection, optimistic job-claim retries, insufficient-credit logging, command summary truncation, and `charge_command` error paths so the runner endpoints stay hardened against the highlighted gaps.
- Tighten the credit ledger by clamping negative wallet math, rejecting negative job batches, and sanitizing command snippets, pairing the improvements with Django tests that lock in the new validation.
- Enhance the job log service to mention the failing job in raised exceptions, add coverage for the optional locking path, and back the behavior with targeted unit tests.
- Expand job stream, LLM form, and model coverage to hit the uncovered branches while adding regression tests that guard SSE fragment composition and assume-role defaults.
- Delete the abandoned monolithic `ssherlock_server/views.py` so the package shim remains the canonical view surface and coverage stops flagging the unused module.

## 2025-11-07
- Stand up a credit ledger with wallets and transactions, block job creation when balances are insufficient, enforce funding at runner claim time, surface wallet summaries in the UI, and cover the ledger service, job views, and runner APIs with new regression tests.
- Charge wallets one credit per SSH command by adding a runner-facing `charge_command` API, server-side debits tied to command metadata, runner billing calls with graceful failure handling, and updated Django/pytest coverage to lock in the new billing semantics.
- Auto-summarize runner conversation history once context usage exceeds 85% so the loop logs the action, rebuilds the prompt from the condensed summary, and keep coverage via new runner orchestration tests.
- Return 200 responses when the job queue is empty, teach the runner client to ignore those payloads, and extend server plus runner tests so idle polling stays quiet.
- Add a select-all control to the job creation form so operators can target every host with one click, and extend the view tests to lock in the new UI affordance.
- Move the select-all JavaScript into a standalone static asset, reference it from the add-job view, and assert the fragment loads it via Django tests to keep inline scripts out of templates.
- Mark empty SSH replies in the job log with an explicit "[empty]" placeholder during execution so operators can distinguish silent commands, and add runner coverage to enforce the behavior.
- Ensure the runner Dockerfile copies the full package and executes the module entrypoint so containerized runs load the same orchestrator code path enforced by the runner tests.

## 2025-11-06
- Replace the manual object CRUD endpoints with class-based Django generics, fold shared form context into mixins, and separate HTMX fragments into a dedicated module.
- Refresh server URL routing and tests to assert the new generic view wiring, covering list/add/edit/delete resolution while keeping regression suites green.
- Introduce a dedicated job log service that centralizes initialization and timestamped appends with filesystem locking, refactoring job creation and runner log endpoints to rely on it.
- Extend server test coverage for the new log service, runner API error handling, and job creation messaging so log persistence failures surface immediately.
- Define `Job.Status` using Django `TextChoices`, update the runner APIs to consume the canonical values, and restore Django choice validation across forms, job claiming helpers, and status transitions.
- Add a regression test that compares the model status choices with the API-accepted statuses to guard against vocabulary drift.
- Enrich runner host facts with platform, CPU, memory, and interpreter data.
- Add virtualization, service manager, scheduler, and group mapping details to the prompt.
- Extend gather_facts unit tests to cover the new categories and verify normalization.
- Extract runner adapters for LLM providers, SSH execution, and security-profile evaluation, refactor the runner orchestration to rely on them, and expand the runner test suite to cover the new abstractions.
- Introduce a ConversationManager service so runner dialog state, context warnings, and host-fact prompt updates stay encapsulated, simplifying the interaction loop and adding direct tests for the new helper.

## 2025-11-04
- Expand Django test coverage across forms, models, template filters, job streaming helpers, and runner API edge cases, pushing the server test suite to 99% coverage for the highlighted modules.
- Add focused runner API regression tests for heartbeat failures, terminal status transitions, optimistic job claiming retries, and invalid payload handling while exercising JSON normalization helpers directly.
- Retire the legacy monolithic `ssherlock_server/views.py` module so the package shim is the single canonical view implementation.
- Scope object edit/delete and job management views to the authenticated user and add Django tests preventing cross-user access to those endpoints.
- Ensure runner job requests atomically claim jobs using row locks or conditional updates and add a Django regression test to prevent duplicate claims.
- Split the monolithic Django view module into `dashboard`, `object_crud`, `runner_api`, and `account` packages while re-exporting the legacy interface to keep URLs and tests stable.
- Centralize form mappings and table presentation metadata in `ssherlock_server.utils`, extend unit coverage for the new helpers, and refresh server view tests to patch the correct modules.
- Carve out job creation, lifecycle, and log streaming views into `views/jobs.py`, update module structure tests, and keep URL imports resilient via the package shim.

## 2025-11-03
- Wire the job creation form with an HTMX-driven bastion toggle and fragment, mirroring the credential/LLM API patterns so only the necessary fields render, and extend view tests to cover the dynamic flow.
- Filter runner HTTP log streaming to drop third-party INFO records and add regression coverage so only Simplectl messages reach the control plane.
- Update the runner Dockerfile to launch the package via `python -m` so imports resolve correctly inside the container and align tests with the new entrypoint.
- Point the runner Docker image build script at the canonical Dockerfile under `ssherlock_runner/` to avoid copying outdated duplicates.
- Refactor host fact gathering into `gather_facts.py`, invoke it from the runner to append summaries, and log fact failures while covering the new module with unit tests.
- Emit the full system prompt at debug level after host facts are injected so job logs show the gathered context when verbose logging is requested.
- Replace the runner test tiktoken dependency with a deterministic stub to keep token counting offline and unblock the full test suite.

## 2025-11-02
- Gate the runner security profile failure instruction behind jobs that provide a profile, require an echo explanation before emitting the failure token, and expose a builder helper plus regression tests to lock the behavior.
- Fix the runner Dockerfile to ship the full package, adjust the build script to copy it, and add a regression test to enforce the contract.
- Refactor the runner pytest suite into module-aligned files with shared fixtures, ensuring coverage follows `api`, `conversation`, `job_loop`, `keys`, `runner`, and the legacy entrypoint while leaving compatibility stubs for the deprecated aggregators.
- Restore the runner conversation fallback test by importing the module for monkeypatching so linting succeeds.
- Narrow the runner SSH connectivity exception handling and document test doubles so pylint passes.
- Lock `update_job_status` to the API module by removing the package re-export, dropping the runner wrapper, and covering the constraint with a runner API test.

## 2025-11-01
- Unblock pylint by bootstrapping Django during linting and exposing the virtualenv site-packages path.
- Expand runner unit coverage to exercise API logging fallbacks, token counting fallback, key tempfile failure paths, job loop error handling, and the legacy entrypoint execution.
- Keep job creation prerequisite alerts as single-line strings to respect UI layout and style limits.
- Add Django regression tests ensuring job add errors stay single strings for each missing prerequisite.
- Mark runner jobs failed when SSH connections or commands raise by centralizing status updates.
- Extend the runner pytest suite with edge-case coverage for Bedrock payload parsing, security profile decision handling, bastion auth fallbacks, and cleanup logging to reach 100% coverage.

## 2025-10-31
- Hardened runner job retrieval: use explicit model manager accessors, surface database fetch failures with JSON 500s, and return 404 payloads when job status lookups miss.
- Split server CRUD view tests into focused suites, introduced shared job form payload helpers, and added validation coverage for malformed runner payloads and API edge cases.
- Exposed a public `is_creation` hook on the LLM API form, tightened runner-facing JSON validation paths, and updated Django tests to exercise the new behaviour.
- Streamlined Selenium infrastructure by auto-configuring the test environment, adding signup/login helpers, and trimming duplicate UI flows in the authentication suite.
- Modularize the Simplectl runner into dedicated config, API, job loop, key management, conversation, and core runner modules while leaving the legacy entrypoint as a thin wrapper.
- Fold the runner job orchestration helpers into the job loop module to keep polling, execution, and logging concerns co-located.
- Centralize the security profile system prompt in `config.py` and update tests to assert the shared constant is used when evaluating commands.
- Realign the runner unit suite with the new package layout, updating mocks for module-local dependencies and preserving logging behavior expectations.
- Adjust job status SSE polling to use a 5s cadence for active jobs and a 30s cadence once jobs finish, keeping the stream alive and adding generator regression tests to enforce the behaviour.
- Relocate `build_initial_log_entries` into the streaming services module so log preprocessing lives alongside the SSE helpers.

## 2025-10-27
- Teach the runner to instruct the LLM to emit ERROR DUE TO SECURITY PROFILE when no compliant commands remain, fail the job on that signal, log ---JOB-FINISHED---, and cover the flow with unit tests.
- Display security profile descriptions in the list datatable instead of the raw rules string and lock the regression with a Django view test.
- Return detailed runner security profile denial messages so blocked commands respond with formatted reasons and expand the unit suite to enforce the behavior.

## 2025-10-26
- Refactor the Selenium suite into modular test modules with shared helpers and environment coverage so each file stays under 500 lines.
- Introduce shared Django test factories and refactor server test suites to reuse them, trimming duplication and verifying the helpers with dedicated tests.

## 2025-10-25
- Harden Selenium job status polling to ignore stale rows and lock the behavior with a regression test.
- Swap the LLM API form toggles to HTMX-driven partials, add a dedicated fragment view, and cover the behavior with Django tests.
- Ignore blank job-log lines in the SSE stream so live updates match the finalized log rendering and cover the regression with a Django test.
- Reuse the SSE log fragment renderer for initial loads and tighten the log container styling so job logs render without padded whitespace, adding utils and view coverage to lock in the behavior.
- Replace the job detail SSE JavaScript with HTMX SSE partials so actions, status, and stream indicators update without bespoke scripts.
- Emit HTML fragments from the log and status stream generators, centralize status styling helpers, and expand view/utility tests to cover the new HTMX flows.
- Pull streaming generators and status metadata helpers into `ssherlock_server/services/job_streams.py` so utils.py only carries general-purpose helpers.

## 2025-10-24
- Add a Live Log copy-to-clipboard control on the job detail page and assert its presence with a view test.
- Split the Live Log clipboard handler into its own static script for clearer responsibilities.
- Separate job detail styling helpers from SSE logic into dedicated client scripts for maintainability.
- Reorganize frontend JavaScript into ES module entries with lazy-loaded page bundles, API/UI submodules, and a single app bootstrap.
- Restore object list deletion prompts with modular controllers and add node-based tests for the confirmation flow.
- Add the security profile form, list view, and navbar entry with server tests to cover creation, listing, and validation flows.
- Allow jobs to reference optional security profiles, update creation flows to accept the selection, and assert model/form/view behavior with new tests.
- Gate runner command execution behind security profile evaluation, prompting the LLM for compliance checks and blocking violations with corresponding unit tests.

## 2025-10-19
- Render job log timestamps in grey by parsing stored entries server-side, update the client renderer, and cover the behavior with view and utility tests.
- Expand server test suites to exercise uncovered form, model, utility, and view branches (credential editing, Bedrock auth permutations, job log SSE flows, runner helpers, and account management) to raise coverage.
- Mark unreachable target hosts as failed in the runner and warn on empty job fetches
  so status updates and logs capture request failures.
- Stop treating completed job-log SSE streams as failures by handling server close events on the client and suppressing reconnect attempts after completion.
- Ensure job logs append the completion sentinel only once by idempotently finalizing the marker on the server and preventing the runner from sending duplicate failure updates.
- Fix Selenium job flows to use visible option text, dismiss the account success popup before password changes, and seed missing credential fixtures to keep UI tests stable.
- Stream job status updates and toggle cancel/retry controls in real time using SSE on the job detail page, covering the flow with view tests.
- Add `SSHERLOCK_ALLOW_USER_SIGNUP` to disable public registrations, block the signup view when set, expose the flag to templates, and cover both enabled/disabled cases in settings and account view tests.

## 2025-10-18
- Refresh the landing hero, feature grid, and CTA treatments so public marketing surfaces match the modern glassmorphism styling.
- Modernize login and signup flows with the refreshed card layout and button styling so auth pages align with the dashboard aesthetic.
- Align Selenium object-create/edit submit selectors with the new button markup so UI flows click the correct controls again.
- Refresh the dashboard navbar treatment with pill highlights and consistent account styling.
- Rebuild the account settings page with unified cards, modern form styling, and safer destructive prompts.
- Restyle object create/edit flows and the job detail view to match the refreshed dashboard language.
- Align inventory and job DataTables with the dashboard theme using a shared initializer and refreshed docs.
- Sort the Jobs table newest-first via Django and DataTables defaults, add Selenium coverage to guard the behavior, and document the change for operators.
- Restore the home dashboard context so runner counts and recent jobs populate again, unblocking the server view regression test.
- Ship a green shield favicon, reference it from the base template, and expose it through the PWA manifest for consistent branding.
- Serve the PWA manifest via Django staticfiles to eliminate Selenium 404 warnings and verify coverage with static asset tests.
- Restore the previous email address on account update failures, quiet noisy stack traces, and assert the regression in view tests.
- Catch unexpected update-email failures so the account page surfaces the error instead of crashing and added logging for future debugging.
- Fix LLM API form creation checks so OpenAI keys and Bedrock secrets remain required during new submissions.
- Annotate all Python modules with path-and-purpose comments to align with new documentation requirements.
- Extend path-and-purpose annotations to shell scripts, front-end assets, and container tooling.
- Harden runner private-key tempfile handling to tolerate patched `mkstemp` signatures and guarantee cleanup on write failures.
- Reload the job detail view when the SSE log stream errors so users do not see raw SSE failures in the log feed.
- Surface runner heartbeat metrics and DataTables on the home dashboard by recording request-job heartbeats, styling runner health cards, and covering the flow with view tests.
- Center the object deletion confirmation overlay by restoring flex layout on the modal container so destructive prompts render correctly.

## 2025-10-17
- Delay job form required-field validation messages until after submission by rendering the GET view with an unbound `JobForm` and covering the regression with a view test.
- Tidy lint automation by scoping codespell skips, forcing single-process pylint caching locally, and refreshing docstrings/tests that were blocking `scripts/run_linting.sh`.
- Highlight job-log lines containing “SSH reply was summarized to” with bold blue styling to emphasize summarized SSH replies in the UI.
- Add AWS Bedrock support: extend LLM API models/forms, UI toggles, and runner logic for provider-aware payloads with validation and tests.
- Ensure `scripts/run_linting.sh` runs every linter and aggregates failures instead of exiting on the first error.
- Publish `docs/USER_GUIDE.md` for operators and `docs/DEPLOYMENT_GUIDE.md` for self-managed installations.
- Expand selenium smoke coverage to validate AWS Bedrock LLM API creation across all auth methods.
- Allow nullable `base_url` and `api_key` fields on LLM APIs so Bedrock providers persist cleanly.
