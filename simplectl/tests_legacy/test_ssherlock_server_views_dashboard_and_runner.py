# Path: simplectl/tests_legacy/test_ssherlock_server_views_dashboard_and_runner.py
# Description: Cover dashboard, landing, and runner helper view behaviours.
"""Validate dashboard and runner helper views."""

import datetime
import json
import re
import subprocess
from pathlib import Path

from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from simplectl_server import views as server_views
from simplectl_server.models import Job, RunnerHeartbeat
from tests import factories


class RunnerHelperTests(TestCase):
    """Tests for runner helper utilities in views."""

    def setUp(self):
        """Set up the test case."""
        self.factory = RequestFactory()

    def test_derive_runner_identifier_defaults_to_unknown(
        self,
    ):
        """Ensure the runner identifier defaults to 'unknown-runner'."""
        request = self.factory.get("/request_job")
        request.headers = {}
        request.META = {}
        identifier = server_views._derive_runner_identifier(request)
        self.assertEqual(identifier, "unknown-runner")

    def test_get_runner_statuses_identifies_healthy_runner(
        self,
    ):
        """Ensure `_get_runner_statuses` identifies a healthy runner."""
        recent = timezone.now()
        RunnerHeartbeat.objects.create(
            runner_identifier="runner-1",
            last_seen=recent,
            last_ip_address="127.0.0.1",
        )
        statuses, counts = server_views._get_runner_statuses()
        self.assertEqual(counts["healthy"], 1)
        self.assertEqual(statuses[0]["identifier"], "runner-1")


class TestHomeView(TestCase):
    """Tests for the home view."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            username="testuser",
            email="testuser@example.com",
            password="password",
        )

    def test_home_view_authenticated(self):
        """Test home view while authenticated returns 200."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "home.html")

    def test_home_view_not_authenticated(self):
        """Test home view while not authenticated redirects to login page."""
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/home")

    def test_home_view_context_includes_runner_and_jobs(self):
        """Ensure the dashboard context surfaces runner health and recent jobs."""
        self.client.login(username="testuser", password="password")
        RunnerHeartbeat.record_heartbeat("runner-one", "10.0.0.1", "pytest-agent")
        heartbeat = RunnerHeartbeat.objects.get(runner_identifier="runner-one")
        heartbeat.last_seen = timezone.now() - datetime.timedelta(minutes=10)
        heartbeat.save(update_fields=["last_seen"])

        llm_api = factories.create_llm_api(
            base_url="https://llm.example.com",
            api_key="token",
            user=self.user,
        )
        target = factories.create_target_host(
            hostname="host.internal",
            port=22,
            user=self.user,
        )
        factories.create_job(
            status=Job.Status.PENDING,
            llm_api=llm_api,
            instructions="Run diagnostics",
            user=self.user,
            target_hosts=[target],
        )

        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        counts = response.context["runner_counts"]
        self.assertEqual(counts["total"], 1)
        self.assertEqual(counts["healthy"], 0)
        self.assertEqual(counts["unhealthy"], 1)

        statuses = response.context["runner_statuses"]
        self.assertEqual(len(statuses), 1)
        self.assertFalse(statuses[0]["is_healthy"])
        self.assertEqual(statuses[0]["identifier"], "runner-one")

        recent_jobs = response.context["recent_jobs"]
        self.assertEqual(len(recent_jobs), 1)

    @override_settings(SHOW_DASHBOARD=True)
    def test_home_view_respects_dashboard_flag_enabled(self):
        """Ensure the home view renders normally when the flag is enabled."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "home.html")

    @override_settings(SHOW_DASHBOARD=False)
    def test_home_view_returns_404_when_dashboard_disabled(self):
        """Ensure the home view is inaccessible when the dashboard flag is False."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 404)

    def test_home_nav_shows_llm_link_when_feature_enabled(self):
        """Ensure the navbar exposes LLM controls when the feature flag is True."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        llm_url = reverse("llm_api_list")
        self.assertIn(f'href="{llm_url}"', content)
        self.assertIn(">LLM APIs<", content)

    def test_home_nav_renders_for_authenticated_user(self):
        """Ensure the home page shows the full navbar when logged in."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn('data-testid="nav-inventory-button"', content)
        self.assertIn('data-testid="nav-account-button"', content)
        self.assertIn('data-testid="nav-logout-button"', content)

    @override_settings(
        ALLOW_USER_DEFINED_LLM_API=False,
        GLOBAL_LLM_API_CONFIG={
            "provider": "openai",
            "base_url": "https://admin-llm",
            "api_key": "admin-token",
        },
    )
    def test_home_nav_hides_llm_link_when_user_llm_disabled(self):
        """Ensure the navbar omits LLM links when the feature is disabled."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        llm_url = reverse("llm_api_list")
        self.assertNotIn(f'href="{llm_url}"', content)
        self.assertNotIn(">LLM APIs<", content)

    def test_home_nav_displays_account_icon_and_logout_button(self):
        """Ensure the navbar renders the account icon and inline sign-out action."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn('data-testid="nav-account-button"', content)
        self.assertIn('data-testid="nav-account-icon"', content)
        self.assertIn('data-testid="nav-logout-button"', content)
        logout_index = content.index('data-testid="nav-logout-button"')
        dropdown_index = content.index('id="accountDropdown"')
        self.assertLess(logout_index, dropdown_index)

    def test_home_nav_places_billing_link_in_account_dropdown(self):
        """Ensure the billing entry is rendered inside the account dropdown."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        dropdown_markup = self._extract_markup(
            content,
            'id="accountDropdown"',
            "</div>",
        )
        billing_url = reverse("billing_checkout")
        self.assertIn('data-testid="nav-dropdown-billing-link"', dropdown_markup)
        self.assertIn(f'href="{billing_url}"', dropdown_markup)

    def test_home_nav_account_button_declares_dropdown_relationship(self):
        """Ensure the account button exposes aria metadata for the dropdown toggle."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        button_markup = self._extract_markup(
            content,
            'id="accountButton"',
            "</button>",
        )
        self.assertIn('aria-haspopup="true"', button_markup)
        self.assertIn('aria-expanded="false"', button_markup)
        self.assertIn('aria-controls="accountDropdown"', button_markup)

    def test_inventory_nav_highlight_on_list_page(self):
        """Highlight the inventory button when viewing an inventory list."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("target_host_list"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        button_markup = self._extract_markup(
            content,
            'id="inventoryButton"',
            "</button>",
        )
        self.assertIn("bg-green-600/15", button_markup)

    def test_inventory_nav_highlight_on_add_page(self):
        """Highlight the inventory button when creating an inventory object."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("add_object", args=["target_host"]))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        button_markup = self._extract_markup(
            content,
            'id="inventoryButton"',
            "</button>",
        )
        self.assertIn("bg-green-600/15", button_markup)

    def test_home_nav_dropdown_positions_below_account_button(self):
        """Ensure the dropdown is positioned beneath the trigger button."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        dropdown_markup = self._extract_markup(
            content,
            'id="accountDropdown"',
            "</div>",
        )
        self.assertIn("top-full", dropdown_markup)

    def test_home_nav_account_button_has_dropdown_icon(self):
        """Ensure the account button includes a dropdown caret for consistency."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        button_markup = self._extract_markup(
            content,
            'id="accountButton"',
            "</button>",
        )
        self.assertIn('data-testid="nav-account-caret"', button_markup)
        self.assertIn("M6 8l4 4 4-4", button_markup)

    def test_home_nav_places_job_templates_next_to_jobs(self):
        """Ensure job templates sit on the primary navbar beside Jobs."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        template_url = reverse("job_template_list")
        dropdown_markup = self._extract_markup(
            content,
            'data-testid="nav-inventory-dropdown"',
            "</div>",
        )
        self.assertNotIn(f'href="{template_url}"', dropdown_markup)
        jobs_url = reverse("job_list")
        jobs_index = content.index(f'href="{jobs_url}"')
        template_index = content.index(f'href="{template_url}"')
        self.assertLess(template_index, jobs_index)
        self.assertIn(">Job Templates<", content)

    def test_home_nav_places_security_profiles_in_inventory_dropdown_only(self):
        """Ensure security profiles live exclusively under the inventory dropdown."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        security_profiles_url = reverse("security_profile_list")
        dropdown_markup = self._extract_markup(
            content,
            'data-testid="nav-inventory-dropdown"',
            "</div>",
        )
        remaining_content = content.replace(dropdown_markup, "")
        self.assertIn(f'href="{security_profiles_url}"', dropdown_markup)
        self.assertIn(">Security Profiles<", dropdown_markup)
        self.assertIn(
            'data-testid="nav-inventory-security-profiles"',
            dropdown_markup,
        )
        self.assertNotIn(f'href="{security_profiles_url}"', remaining_content)
        self.assertNotIn(">Security Profiles<", remaining_content)

    def test_home_nav_groups_inventory_links_under_dropdown(self):
        """Ensure inventory links reside under a dedicated dropdown trigger."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")

        button_markup = self._extract_markup(
            content,
            'data-testid="nav-inventory-button"',
            "</button>",
        )
        self.assertIn("Inventory", button_markup)
        self.assertIn('aria-haspopup="true"', button_markup)
        self.assertIn('aria-controls="inventoryDropdown"', button_markup)
        self.assertIn('aria-expanded="false"', button_markup)

        dropdown_markup = self._extract_markup(
            content,
            'data-testid="nav-inventory-dropdown"',
            "</div>",
        )
        expected_inventory_links = (
            (
                "credential_list",
                "Credentials",
                'data-testid="nav-inventory-credentials"',
            ),
            (
                "bastion_host_list",
                "Bastion Hosts",
                'data-testid="nav-inventory-bastions"',
            ),
            (
                "target_host_list",
                "Target Hosts",
                'data-testid="nav-inventory-target-hosts"',
            ),
            (
                "target_host_group_list",
                "Target Host Groups",
                'data-testid="nav-inventory-target-groups"',
            ),
            (
                "security_profile_list",
                "Security Profiles",
                'data-testid="nav-inventory-security-profiles"',
            ),
        )
        for url_name, label, test_id in expected_inventory_links:
            link_url = reverse(url_name)
            self.assertIn(f'href="{link_url}"', dropdown_markup)
            self.assertIn(f">{label}<", dropdown_markup)
            self.assertIn(test_id, dropdown_markup)

    @override_settings(ALLOW_USER_DEFINED_LLM_API=False)
    def test_home_jobs_table_hides_llm_columns_when_feature_disabled(self):
        """Ensure the dashboard table hides LLM columns when the feature flag is False."""
        self.client.login(username="testuser", password="password")
        llm_api = factories.create_llm_api(
            base_url="https://hidden-llm.example.com",
            api_key="token",
            user=self.user,
        )
        target = factories.create_target_host(
            hostname="table-host",
            port=22,
            user=self.user,
        )
        factories.create_job(
            status=Job.Status.PENDING,
            llm_api=llm_api,
            instructions="Check table output",
            user=self.user,
            target_hosts=[target],
        )

        response = self.client.get(reverse("home"))

        content = response.content.decode("utf-8")
        self.assertNotIn(
            '<th scope="col" class="px-2 py-3">LLM API</th>',
            content,
        )
        self.assertNotIn("https://hidden-llm.example.com", content)

    def test_home_jobs_table_displays_llm_columns_when_feature_enabled(self):
        """Ensure the dashboard table shows LLM metadata while the flag is enabled."""
        self.client.login(username="testuser", password="password")
        llm_api = factories.create_llm_api(
            base_url="https://visible-llm.example.com",
            api_key="token",
            user=self.user,
        )
        target = factories.create_target_host(
            hostname="table-visible-host",
            port=22,
            user=self.user,
        )
        factories.create_job(
            status=Job.Status.PENDING,
            llm_api=llm_api,
            instructions="Ensure table shows column",
            user=self.user,
            target_hosts=[target],
        )
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn(
            '<th scope="col" class="px-2 py-3">LLM API</th>',
            content,
        )
        self.assertIn("https://visible-llm.example.com", content)

    def test_navbar_script_toggles_inventory_dropdown(self):
        """Ensure the navbar JS opens and closes the inventory dropdown."""
        script_path = (
            Path(__file__).resolve().parent.parent
            / "simplectl_server/static/scripts/navbar.js"
        )
        script_content = script_path.read_text(encoding="utf-8")
        node_script = f"""
const elements = new Map();
class ClassList {{
  constructor(initial = []) {{
    this.set = new Set(initial);
  }}
  contains(cls) {{
    return this.set.has(cls);
  }}
  add(cls) {{
    this.set.add(cls);
  }}
  remove(cls) {{
    this.set.delete(cls);
  }}
}}
class Element {{
  constructor(id) {{
    this.id = id;
    this.events = {{}};
    this.attributes = {{}};
    this.classList = new ClassList();
  }}
  addEventListener(name, handler) {{
    this.events[name] = handler;
  }}
  setAttribute(name, value) {{
    this.attributes[name] = value;
  }}
  contains(target) {{
    return target === this;
  }}
}}
const inventoryButton = new Element('inventoryButton');
const inventoryDropdown = new Element('inventoryDropdown');
inventoryDropdown.classList.add('hidden');
elements.set('inventoryButton', inventoryButton);
elements.set('inventoryDropdown', inventoryDropdown);
const document = {{
  readyState: 'loading',
  getElementById: (id) => elements.get(id) || null,
  addEventListener: (name, handler) => {{
    if (name === 'DOMContentLoaded') {{
      handler();
    }}
  }},
}};
global.document = document;
const scriptContent = {json.dumps(script_content)};
(0, eval)(scriptContent);
if (!inventoryButton.events.click) {{
  throw new Error('click handler missing');
}}
inventoryButton.events.click({{
  preventDefault: () => {{}},
  stopPropagation: () => {{}},
  target: inventoryButton,
}});
if (inventoryDropdown.classList.contains('hidden')) {{
  throw new Error('dropdown did not open');
}}
if (inventoryButton.attributes['aria-expanded'] !== 'true') {{
  throw new Error('aria-expanded not set to true');
}}
inventoryButton.events.click({{
  preventDefault: () => {{}},
  stopPropagation: () => {{}},
  target: inventoryButton,
}});
if (!inventoryDropdown.classList.contains('hidden')) {{
  throw new Error('dropdown did not close');
}}
if (inventoryButton.attributes['aria-expanded'] !== 'false') {{
  throw new Error('aria-expanded not set to false');
}}
"""
        result = subprocess.run(
            ["node", "-e", node_script],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"Node test failed: {result.stderr or result.stdout}",
        )

    def _extract_markup(
        self,
        html_content: str,
        anchor: str,
        closing_tag: str,
    ) -> str:
        """Return the substring that starts at the anchor and ends after the closing tag."""
        self.assertIn(anchor, html_content)
        start_index = html_content.index(anchor)
        end_index = html_content.index(closing_tag, start_index) + len(closing_tag)
        return html_content[start_index:end_index]


class TestLandingView(TestCase):
    """Tests for the landing view."""

    def test_landing_view(self):
        """Test landing view returns 200."""
        response = self.client.get(reverse("landing"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "landing.html")

    def test_landing_view_includes_pricing_content(self):
        """Ensure the landing page surfaces pricing details for logged-out users."""
        response = self.client.get(reverse("landing"))
        content = response.content.decode("utf-8")
        login_url = reverse("login")
        checkout_url = reverse("billing_checkout")
        self.assertIn('data-testid="nav-pricing-link"', content)
        self.assertIn('data-testid="landing-plan-free"', content)
        self.assertIn('data-testid="landing-plan-scale"', content)
        self.assertIn("25 credits included", content)
        self.assertIn('data-testid="landing-buy-credits"', content)
        self.assertIn(f'href="{login_url}?next={checkout_url}"', content)
        self.assertNotIn("Priority runner capacity", content)
        self.assertNotIn("Slack support", content)
        self.assertIn("Usage-based credit packs", content)
        self.assertIn("Email support", content)

    def test_landing_login_button_renders_in_nav_actions(self):
        """Ensure the nav login CTA lives inside the persistent auth actions block."""
        response = self.client.get(reverse("landing"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        nav_pattern = re.compile(
            r'data-testid="nav-auth-actions".+data-testid="nav-login-link"',
            re.DOTALL,
        )
        self.assertRegex(
            content,
            nav_pattern,
            msg="Expected nav-auth-actions to contain nav-login-link for logged-out visitors.",
        )
        self.assertIn(
            "bg-white/10 px-5 py-3 text-sm font-semibold text-gray-200",
            content,
        )
        self.assertNotIn('data-testid="landing-cta-login"', content)

    def test_landing_buy_credits_links_to_checkout_when_authenticated(self):
        """Ensure authenticated visitors go straight to the billing checkout."""
        user = factories.create_user(email="billing@example.com")
        self.client.force_login(user)
        response = self.client.get(reverse("landing"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        checkout_url = reverse("billing_checkout")
        self.assertIn(f'href="{checkout_url}"', content)

    def test_landing_surfaces_indie_admin_cta_and_examples(self):
        """Ensure the landing page highlights indie admin CTA and concrete tasks."""
        response = self.client.get(reverse("landing"))
        content = response.content.decode("utf-8")
        self.assertIn("Built for indie sysadmins and lean DevOps teams", content)
        self.assertIn('data-testid="landing-cta-primary"', content)
        self.assertIn('data-testid="landing-cta-secondary"', content)
        self.assertIn("Patch a zero-day without touching YAML", content)
        self.assertIn("Harden SSH with MFA and key rotation", content)
        self.assertIn("Ship a blue-green deploy on a single node", content)
        self.assertIn("Fast start (≈5 minutes)", content)
        self.assertIn("Controls that keep you safe", content)
        self.assertIn("Which LLMs can I use?", content)
        self.assertIn("Do I need agents on servers?", content)

    def test_landing_renders_full_nav_for_authenticated_users(self):
        """Ensure the root landing page surfaces the authenticated navbar when logged in."""
        user = factories.create_user(username="rootnav", email="rootnav@example.com")
        self.client.force_login(user)
        response = self.client.get(reverse("landing"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn('data-testid="nav-inventory-button"', content)
        self.assertIn('data-testid="nav-account-button"', content)
        self.assertIn('data-testid="nav-logout-button"', content)
