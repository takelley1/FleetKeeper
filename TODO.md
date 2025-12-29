- agnostic cron job runner and manager. one control plane. simple agent on servers receives jobs from control plane and runs them, sends logs to contorl plane

## Todo


- examine the CTA landing page wording, update FAQ
- add help page section for job schedules
- team and organizational accounts with RBAC
- create a contact email for users to reach
- look for bugs in the code base
- SMTP using google SMTP for emailing users
- configure the authentication token for the runners to access the simplectl server job queue
- include a blog that can also xpost to linkedin

MANUAL TESTING
- User email verification when signing up
- User MFA
- User purchasing credits
- Job stopping if no credits remain
- User changing password and email
- User signin with Google / social accounts
- Review the help page text

HOSTING
- OVHCloud
- google cloud run for runners
- google container storage for litestream and job log backups


TODO TO GET TO PROD
- [ ] Integrate payments provider (Stripe Checkout/Portal, webhook handling, product-to-credit mapping, invoices/refunds, minimal customer data storage).
- [ ] Update UI/UX for credit visibility and purchase flow plus admin credit tooling.
- [ ] Ensure 1 credit per job exists when a job is started, or else the job won't start and fails immediately
- [ ] Fix runner so as many as we want can be spawned. runner times out after checking for a job for a few minutes and exist. run on GCP cloud runner
    - talk to chatgpt about the architecture
- [ ] Add support email


LOW
- [ ] Create a user-accessible API for creating resources and running jobs
- [ ] Improve job log formatting, including if the security profile denies a command
- [ ] MCP server support.
- [ ] Upgrade to Python3.13 to support uuid7
- [ ] Use SSE to send completed, stopped, duration timestamps when a job finishes to the view job screen without having the user refresh the page
- [ ] Notify users by email when their jobs have failed.
- [ ] Allow sudo credentials to be specified for target hosts
- [ ] Add automatic alerts that send to me with debug info when there's an exception anywhere, including a local javascript exception on a user's browser
- [ ] How can I be alerted when there's a server exceptin somewhere?
- [ ] Fix file usage functions in views.py using more django-ish conventions, following Django 5 docs.
