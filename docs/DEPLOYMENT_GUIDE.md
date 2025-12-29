# SSHerlock Self-Managed Deployment Guide

## Introduction

This guide walks platform and infrastructure engineers through deploying SSHerlock in a
self-managed environment. It covers sizing, infrastructure prerequisites, secure configuration,
automation runner setup, upgrades, and ongoing operations.

## Reference Architecture

- **Control plane (Django)**: Hosts the web UI, REST API, database migrations, and background tasks.
- **Database**: PostgreSQL 14+ (or compatible) running in high-availability mode for production.
- **Runner (Python agent)**: Container or VM-based service that executes jobs against target hosts.
- **Static asset delivery**: Nginx (or similar) serving collected static files and handling TLS.
  This includes the `/static/site.webmanifest` manifest fetched by browsers during UI tests.

The control plane communicates outbound to the runner and LLM providers. The runner requires network
access to target hosts, bastions, and LLM endpoints.

## Planning and Sizing

- **Users**: Estimate concurrent operators to size web workers (2-4 Gunicorn workers per CPU core).
- **Jobs**: For bursty workloads, allow CPU/memory headroom for the runner and queue processing.
- **Storage**:
  - Database: retain at least 30 days of job history; plan for 10 GB per 1,000 jobs with detailed
    logs.
  - Logs: centralise in ELK or cloud logging if retention requirements exceed local disk capacity.
- **Network**: Provide low-latency connectivity from control plane to runner and runner to targets.
- **Availability**: Deploy at least two instances (control plane and runner) behind load balancers
  for production resilience.

## Prerequisites

- Linux host (Ubuntu 22.04 LTS or RHEL 9 recommended) with sudo access.
- Python 3.12 and pip available.
- Docker Engine 24+ and Docker Compose v2 for runner container deployment.
- PostgreSQL server reachable with credentials and SSL enforced.
- Reverse proxy (Nginx 1.22+ or equivalent).
- TLS certificates (Let's Encrypt, internal PKI, or ACM).
- SMTP credentials for email notifications (optional but recommended).

## Preparing the Control Plane Host

1. **System packages**
   ```bash
   sudo apt update
   sudo apt install -y build-essential python3.12 python3.12-venv python3.12-dev \
     libpq-dev git nginx
   ```

2. **Dedicated user**
   ```bash
   sudo adduser --system --group simplectl
   sudo mkdir -p /opt/simplectl
   sudo chown simplectl:simplectl /opt/simplectl
   ```

3. **Clone repository**
   ```bash
   sudo -u simplectl git clone https://your-git-host/SSHerlock.git /opt/simplectl/app
   ```

4. **Create Python virtual environment**
   ```bash
   sudo -u simplectl python3.12 -m venv /opt/simplectl/venv
   sudo -u simplectl /opt/simplectl/venv/bin/pip install --upgrade pip
   sudo -u simplectl /opt/simplectl/venv/bin/pip install -r /opt/simplectl/app/requirements.txt
   ```

## Database Setup

1. Create database and user:
   ```sql
   CREATE DATABASE simplectl;
   CREATE USER simplectl_app WITH PASSWORD 'strong-password';
   GRANT ALL PRIVILEGES ON DATABASE simplectl TO simplectl_app;
   ```

2. Ensure `pg_hba.conf` permits SSL connections from the control plane host.

3. Run migrations:
   ```bash
   cd /opt/simplectl/app
   sudo -u simplectl /opt/simplectl/venv/bin/python manage.py migrate
   sudo -u simplectl /opt/simplectl/venv/bin/python manage.py createsuperuser
   ```

## Application Service (Gunicorn + Systemd)

Create `/etc/systemd/system/simplectl.service`:

```
[Unit]
Description=SSHerlock Django Service
After=network.target

[Service]
User=simplectl
Group=simplectl
WorkingDirectory=/opt/simplectl/app
Environment="DJANGO_SETTINGS_MODULE=simplectl.settings"
EnvironmentFile=/opt/simplectl/app/.env
ExecStart=/opt/simplectl/venv/bin/gunicorn simplectl.wsgi:application \
  --workers 4 --bind unix:/run/simplectl.sock --timeout 120
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Enable the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now simplectl
```

## Nginx Configuration

Create `/etc/nginx/sites-available/simplectl`:

```
server {
    listen 80;
    server_name your-simplectl-domain;

    location /.well-known/acme-challenge/ {
        root /var/www/html;
    }

    location / {
        return 301 https://$host$request_uri;
    }
}

server {
    listen 443 ssl http2;
    server_name your-simplectl-domain;

    ssl_certificate /etc/letsencrypt/live/your-simplectl-domain/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-simplectl-domain/privkey.pem;

    access_log /var/log/nginx/simplectl.access.log;
    error_log /var/log/nginx/simplectl.error.log;

    location /static/ {
        alias /opt/simplectl/app/static/;
        add_header Cache-Control "public, max-age=31536000, immutable";
    }

    location /media/ {
        alias /opt/simplectl/app/media/;
    }

    location / {
        proxy_pass http://unix:/run/simplectl.sock;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable and test:

```bash
sudo ln -s /etc/nginx/sites-available/simplectl /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

Use Certbot or an internal PKI to issue and renew certificates.

## LLM API Configuration Modes

- `SIMPLECTL_ALLOW_USER_DEFINED_LLM_API` (default: `true`): keep enabled to expose the full LLM API CRUD experience to every tenant. Set to `false` when you want to centrally manage the provider and hide the UI.
- `SIMPLECTL_GLOBAL_LLM_API_CONFIG`: required whenever user-defined LLM APIs are disabled. Provide a single JSON object mirroring the `LlmApi` fields (provider, base_url, api_key, AWS overrides, etc.). Example for an OpenAI compatible endpoint:
  ```bash
  export SIMPLECTL_GLOBAL_LLM_API_CONFIG='{"provider": "openai", "base_url": "https://llm.internal/v1", "api_key": "sk-admin-token"}'
  ```
  When populated, every job automatically uses this configuration and the navbar/job form omit all LLM API selectors.

## Runner Deployment

### Local Docker Runner

1. Build the image:
   ```bash
   cd /opt/simplectl/app
   bash ./scripts/build_simplectl_runner_docker_image.sh
   ```
2. Start locally:
   ```bash
   bash ./scripts/run_simplectl_runner_locally.sh
   ```
3. Confirm logs appear in `simplectl_runner_job_logs/` and the control plane shows a healthy runner.

### Production Runner

- Deploy the container to your orchestrator (Kubernetes, ECS, Nomad, or bare Docker).
- Provide environment variables:
  - `SIMPLECTL_SERVER_DOMAIN` (e.g., `simplectl.example.com:443`)
  - `SIMPLECTL_SERVER_PROTOCOL` (set to `https` in production)
  - `SIMPLECTL_SERVER_RUNNER_TOKEN` (matches the token configured on the server)
  - Optional tuning: `SIMPLECTL_RUNNER_LOG_LEVEL`, `SIMPLECTL_ENVIRONMENT_NAME`
  - Metrics (optional): `SIMPLECTL_RUNNER_METRICS_ENABLED`, `SIMPLECTL_RUNNER_METRICS_PORT`
  - LLM defaults (optional): `SIMPLECTL_LLM_MODEL`, `SIMPLECTL_TOKEN_ENCODING_MODEL`, `SIMPLECTL_BEDROCK_MAX_TOKENS`
  - Network proxy variables for outbound traffic.
- Configure auto-scaling based on job queue depth. Example with systemd:
  - Create a watcher script that polls queue metrics and starts additional containers up to a limit.
  - Scale down after inactivity to conserve resources.
- Ensure runner hosts trust the control plane TLS certificate.

## Security Hardening

- Enforce HTTPS only; redirect all HTTP traffic.
- Store secrets in a vault (HashiCorp Vault, AWS Secrets Manager) and inject at runtime.
- Rotate Django secret key and database credentials periodically.
- Enable database-level TLS and require certificate verification.
- Run `bash ./scripts/lint.sh` during CI to catch security issues (codespell, yamllint, flake8,
  pylint, pydocstyle).
- Configure firewall rules: allow inbound 443 to control plane, restrict SSH to admin jump hosts,
  and permit runner-to-target traffic only.
- Enable audit logging in Django admin and centralise logs.

## Backups and Disaster Recovery

- Database: nightly logical backups (`pg_dump`) with point-in-time recovery if using WAL archiving.
- Static/media: sync to object storage (AWS S3, GCS) using lifecycle policies.
- Configuration: version control environment files (sans secrets) and Nginx configs.
- Runner: ephemeral; redeploy via container orchestrator using IaC templates.
- DR test: rehearse restore procedures quarterly.

## Monitoring and Observability

- Metrics:
  - Export Gunicorn metrics via StatsD or Prometheus exporters.
  - Monitor database connections, slow queries, and disk utilisation.
- Logs:
  - Forward Gunicorn, Django, Nginx, and runner logs to a central platform (ELK, Datadog, Splunk).
- Alerts:
  - Threshold on job failure rate, runner heartbeat delays, and HTTP 5xx responses.
  - Create runbook entries for common alerts in your on-call documentation.

## Upgrade Procedure

1. Pull latest code:
   ```bash
   cd /opt/simplectl/app
   sudo -u simplectl git fetch --all
   sudo -u simplectl git checkout <target-release-tag>
   ```
2. Install dependencies:
   ```bash
   sudo -u simplectl /opt/simplectl/venv/bin/pip install -r requirements.txt
   ```
3. Apply migrations:
   ```bash
   sudo -u simplectl /opt/simplectl/venv/bin/python manage.py migrate
   ```
4. Collect static assets if required.
5. Restart services:
   ```bash
   sudo systemctl restart simplectl
   sudo systemctl reload nginx
   ```
6. Upgrade runner image and roll out using your orchestrator.
7. Verify health checks, run regression tests, and monitor logs.

## Rolling Back

- Keep tagged releases and database backups.
- To roll back:
  - Restore application code to previous tag.
  - Restore database from snapshot (if schema changed).
  - Restart services.
- Validate access and run smoke tests.

## Troubleshooting

- **500 errors**: Check Gunicorn logs (`journalctl -u simplectl`) and Django logs under
  `/opt/simplectl/app/logs/`.
- **Static files missing**: Confirm `collectstatic` output and Nginx aliases.
- **Runner not connecting**:
  - Validate environment variables.
  - Confirm network routes and TLS handshake.
  - Check for clock skew affecting authentication tokens.
- **Database connection failures**: Verify credentials, TLS configuration, and security groups.
- **TLS renewal issues**: Inspect Certbot logs and ensure port 80 is reachable for challenges.

## Appendix: Helpful Commands

- Run linting: `bash ./scripts/lint.sh`
- Run server tests: `bash ./scripts/test_simplectl.sh`
- Run runner tests: `bash ./scripts/test_simplectl_runner.sh`
- Tail logs:
  - `journalctl -u simplectl -f`
  - `sudo tail -f /var/log/nginx/simplectl.access.log`
- Manage users:
  ```bash
  sudo -u simplectl /opt/simplectl/venv/bin/python manage.py createsuperuser
  sudo -u simplectl /opt/simplectl/venv/bin/python manage.py changepassword <username>
  ```
