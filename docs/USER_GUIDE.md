# Simplectl User Guide

## Purpose and Audience

This guide explains how operators can use Simplectl to orchestrate host automation.
The control plane lives in Django, while a Python runner executes jobs on target hosts.
Follow the workflows below to manage inventory, credentials, large language model providers, and job automation end to end.

## System Overview

- **Data flow**:
  1. User creates or updates inventory in the UI.
  2. User submits a job that references inventory and an LLM API.
  3. Control plane enqueues the job for the runner and streams logs back to the UI.
  4. Runner reports completion status, summaries, and artifacts.

## Prerequisites

- A provisioned Simplectl deployment (see `docs/DEPLOYMENT_GUIDE.md` for installation).
- A managed identity within the Django admin or self-service signup
- Network access to the control plane and (if using self-hosted runner) SSH access to target hosts.
- Access to OpenAI or AWS Bedrock credentials for LLM API configuration.

## Getting Access

1. Request an account from your platform administrator or sign up via the public registration page.
2. Sign in at `https://<your-simplectl-host>/login/`.
3. Use the navigation bar to confirm you can access Jobs, Inventory, Credentials, and LLM APIs.

## Navigating the Interface

- **Dashboard**: Shows recent jobs, status summaries, and runner health. Refreshes automatically.
- **Jobs**: Lists active and historical jobs. Newest entries appear first so recent automation stays visible. Use filters to find jobs by status, target host, or submitted user.
  Clicking a job opens the job detail view with live logs.
- **Target Hosts**: Manage hosts with hostnames and descriptive tags.
- **Credentials**: Store SSH credentials (password or key).
- **LLM APIs**: Configure access to OpenAI or AWS Bedrock.

## Creating Your First Job

Jobs combine inventory, credentials, and an LLM API. Complete the following steps:

1. **Prepare inventory**
   - Add target hosts (`Objects -> Target Hosts -> Add`).
   - Give each host a friendly name, and hostname or IP.
2. **Create credentials**
   - Navigate to `Objects -> Credentials -> Add`.
   - Choose password-based or SSH key-based credentials.
3. **Configure LLM API**
   - Open `Objects -> LLM APIs -> Add`.
   - Select provider:
     - For OpenAI: supply base URL (or default `https://api.openai.com/v1`) and API key.
     - For AWS Bedrock: set region, model ID, and authentication method (default chain, access keys,
       or assume role). Provide only the fields required for the chosen auth strategy.
4. **Start the job**
   - Click `Jobs -> Start Job`.
   - Select target hosts (multi-select supported), credential, and LLM API.
   - Set the prompt.
   - Submit the job.
5. **Monitor progress**
   - The job detail view streams logs, including runner events and summaries.
   - Status badges update live: Pending, Running, Completed, Failed, Context Exceeded, or Canceled.

## Managing Jobs

- **Filtering**: Use search and status filters to locate jobs quickly. The table defaults to newest jobs at the top.
- **Actions**:
  - Cancel a running job via the job detail toolbar.
  - Retry eligible jobs with the "Retry Job" button, adjusting inputs if needed before resubmitting.
- **Log view**:
  - Highlights key events (SSH summarised replies, errors).

## Configuring LLM APIs

1. **OpenAI Configuration**
   - Enter a descriptive name (e.g., "Prod OpenAI GPT-4").
   - Supply base URL if using Azure or a proxy.
   - Paste API key (masked in UI; stored encrypted).
   - Optionally set default prompt parameters (temperature, max tokens) if exposed by your version.

2. **AWS Bedrock Configuration**
   - Choose provider "AWS Bedrock".
   - Required fields: AWS region (e.g., `us-east-1`) and model ID (e.g., `anthropic.claude-3-haiku`).
   - Select authentication method:
     - Default credentials chain: optionally specify AWS profile name.
     - Access keys: provide access key ID, secret access key, and optional session token.
     - Assume role: provide role ARN and optional session name or external ID.
   - Optional endpoint URL overrides private VPC endpoints.
   - Provide Bedrock Anthropics version when using Claude models.
   - Store generation defaults as JSON (e.g., `{"temperature": 0.1}`) to simplify job prompts.

- **Security Practices**
  - Use least-privilege IAM policies.
  - Rotate secrets regularly and update stored versions.
  - Avoid storing production credentials in development environments.

## Runner Operations

- Check runner health via the dashboard. The runner card deck summarizes total, healthy, and unhealthy runners, and the accompanying DataTable shows each runner's identifier, IP address, last heartbeat, and health status (healthy when the runner contacts `/request_job` within five minutes).
- To run a local runner for testing:
  1. Install Docker.
  2. Execute `bash ./scripts/build_simplectl_runner_docker_image.sh`.
  3. Start the runner with `bash ./scripts/run_simplectl_runner_locally.sh`.
  4. Monitor logs in the terminal or via `simplectl_runner_job_logs/`.
- Ensure the runner has outbound access to targets and LLM endpoints.
- For production, refer to the deployment guide to run the runner in containers or managed compute.

## Notifications and Reporting

- Job summaries show high-level outcomes and any manual tasks required.
- Export job logs or results:
  - API endpoints allow integration with SIEM or ticketing systems.
