# Simplectl

Simplectl is a lightweight server management platform: a Django control plane plus a Go agent that
runs on each host to report metrics and execute signed jobs.

## Architecture

Simplectl is comprised of a Django web app and outbound-only agents on each host.

- Control plane:
  - Inventory, metrics, jobs, and audit logs stored in SQLite.
  - UI for host status, host details, command runs, and package updates.
  - API endpoints for agent enrollment, metrics ingest, and job dispatch.
- Agent:
  - Two loops (metrics + control) running in a single Go daemon.
  - Polls for work, executes idempotent jobs, streams logs, and reports status.
  - Stores local state for last jobs and backoff metadata.

## Layout

```
.
├── README.md
├── ansible/                    # Deployment playbooks and roles
├── conf/                       # Linting and project configs
├── simplectl/                  # Django project (server)
│   ├── manage.py
│   ├── simplectl/              # Django project settings, wsgi, asgi
│   └── simplectl_server/       # Django app: models, views, templates, static
├── simplectl_agent/            # Go agent module
├── scripts/                    # Helper scripts (see below)
```

## Development

Dependencies:
- Python 3.12
- Go 1.22+
- Docker (optional, for containerized server)

Setup the repo:

1. Clone and enter the repo:
   ```bash
   git clone https://github.com/your-org/Simplectl.git
   cd Simplectl
   ```
2. Create a Python venv and install dependencies:
   ```bash
   python3.12 -m venv venv
   . ./venv/bin/activate
   pip install -r requirements.txt
   pip install -r requirements_test.txt
   ```
3. Start the server in development mode:
   ```bash
   bash ./scripts/start_simplectl.sh
   ```
4. Create an admin user:
   ```bash
   source ./venv/bin/activate
   python simplectl/manage.py createsuperuser
   ```

## Agent Setup

1. Copy your enrollment token from the Account page.
2. Install the agent on a target host:
   ```bash
   curl https://simplectl.io/install.sh | bash "YOUR_TOKEN"
   ```
   For self-hosted installs, set `SIMPLECTL_SERVER_URL` to your domain.
   If you host the agent binary elsewhere, set `SIMPLECTL_AGENT_DOWNLOAD_URL` as well.
3. The script writes `/etc/simplectl/agent.json`, installs `simplectl-agent.service`,
   and starts the agent.

For local testing (no systemd), you can run the agent directly:

```bash
SIMPLECTL_SERVER_URL=http://localhost:8000 \
SIMPLECTL_IDENTITY_TOKEN=token_here \
bash ./scripts/run_simplectl_agent_locally.sh
```

## Tests

- Server tests:
  ```bash
  bash ./scripts/test_simplectl.sh
  ```
- Agent tests:
  ```bash
  bash ./scripts/test_simplectl_agent.sh
  ```
