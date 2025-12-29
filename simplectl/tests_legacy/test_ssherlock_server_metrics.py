# Path: simplectl/tests_legacy/test_ssherlock_server_metrics.py
# Description: Validate Prometheus metrics instrumentation for the Simplectl server.
"""Ensure the server exposes metrics with HTTP and job lifecycle labels."""

from __future__ import annotations

import json
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from simplectl_server import metrics as server_metrics
from simplectl_server.models import Job
from tests import factories

from .test_simplectl_server_views_shared import SIMPLECTL_SERVER_RUNNER_TOKEN

METRICS_CONFIG = {
    "enabled": True,
    "token": "metrics-token",
    "environment": "test-suite",
}


class MetricsEndpointTests(TestCase):
    """Cover the Prometheus scrape endpoint and request instrumentation."""

    def setUp(self) -> None:
        """Reset the registry before each test to ensure clean counters."""
        server_metrics.reset_registry_for_testing()

    def _metrics_headers(self) -> dict[str, str]:
        """Return the Authorization header required for scraping metrics."""
        return {"HTTP_AUTHORIZATION": f"Bearer {METRICS_CONFIG['token']}"}

    @override_settings(METRICS_SETTINGS=dict(METRICS_CONFIG))
    def test_metrics_endpoint_requires_bearer_token(self) -> None:
        """Ensure scraper calls without the configured token are rejected."""
        response = self.client.get(reverse("metrics"))

        self.assertEqual(response.status_code, 403)

    @override_settings(METRICS_SETTINGS={**METRICS_CONFIG, "enabled": False})
    def test_metrics_endpoint_disabled_returns_not_found(self) -> None:
        """Ensure the endpoint is unreachable when metrics are disabled."""
        response = self.client.get(reverse("metrics"))

        self.assertEqual(response.status_code, 404)

    @override_settings(METRICS_SETTINGS={"enabled": True, "token": ""})
    @mock.patch("simplectl_server.views.metrics.LOGGER")
    def test_metrics_endpoint_warns_when_token_missing(self, mock_logger) -> None:
        """Ensure a missing token logs a warning and blocks the scrape."""
        response = self.client.get(reverse("metrics"))

        self.assertEqual(response.status_code, 403)
        mock_logger.warning.assert_called_once()

    @override_settings(METRICS_SETTINGS=dict(METRICS_CONFIG))
    def test_http_requests_update_metrics_labels(self) -> None:
        """Verify request instrumentation emits counters per method/view/status."""
        self.client.get(reverse("landing"))

        response = self.client.get(reverse("metrics"), **self._metrics_headers())

        body = response.content.decode("utf-8")
        expected_line = (
            'simplectl_http_requests_total{environment="test-suite",method="GET",'
            'status="200",view="landing"} 1.0'
        )
        self.assertIn(expected_line, body)

    @override_settings(METRICS_SETTINGS=dict(METRICS_CONFIG))
    def test_job_status_updates_increment_metrics(self) -> None:
        """Ensure job lifecycle changes increment the transition counter."""
        job = factories.create_job(status=Job.Status.PENDING)
        update_url = reverse("update_job_status", args=[job.id])
        response = self.client.post(
            update_url,
            data=json.dumps({"status": Job.Status.RUNNING}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )
        self.assertEqual(response.status_code, 200)

        metrics_response = self.client.get(
            reverse("metrics"),
            **self._metrics_headers(),
        )

        self.assertIn(
            'simplectl_job_transitions_total{environment="test-suite",status="Running"} 1.0',
            metrics_response.content.decode("utf-8"),
        )

    @override_settings(METRICS_SETTINGS=dict(METRICS_CONFIG))
    def test_request_job_updates_queue_depth_gauge(self) -> None:
        """Ensure job queue depth is tracked when runners request work."""
        factories.create_job(status=Job.Status.PENDING)
        api_response = self.client.get(
            reverse("request_job"),
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )
        self.assertEqual(api_response.status_code, 200)

        metrics_response = self.client.get(
            reverse("metrics"),
            **self._metrics_headers(),
        )

        self.assertIn(
            'simplectl_job_queue_depth{environment="test-suite"} 0.0',
            metrics_response.content.decode("utf-8"),
        )


class MetricsHelperTests(TestCase):
    """Cover module-level helper behaviors for fine-grained coverage."""

    def setUp(self) -> None:
        """Ensure a predictable registry for each helper test."""
        server_metrics.reset_registry_for_testing()

    @override_settings(METRICS_SETTINGS={"enabled": False})
    def test_observe_http_request_noop_when_disabled(self) -> None:
        """Ensure instrumentation short-circuits when metrics are disabled."""
        with (
            mock.patch.object(
                server_metrics.metrics_state,
                "http_request_counter",
                mock.Mock(),
            ) as request_counter,
            mock.patch.object(
                server_metrics.metrics_state,
                "http_request_latency",
                mock.Mock(),
            ) as latency_histogram,
        ):
            server_metrics.observe_http_request(
                method="post",
                view="sample",
                status_code=201,
                duration_seconds=-5,
            )

        request_counter.labels.assert_not_called()
        latency_histogram.labels.assert_not_called()

    @override_settings(METRICS_SETTINGS={"enabled": True})
    def test_require_setup_initializes_handles(self) -> None:
        """Ensure the setup helper initializes missing handles."""
        server_metrics.metrics_state.http_request_counter = None
        server_metrics.metrics_state.job_transitions_counter = None

        self.assertTrue(server_metrics._require_setup())
        self.assertIsNotNone(server_metrics.metrics_state.http_request_counter)
        self.assertIsNotNone(server_metrics.metrics_state.job_transitions_counter)

    @override_settings(METRICS_SETTINGS={"enabled": False})
    def test_require_setup_disabled_returns_false(self) -> None:
        """Ensure setup helper short-circuits when metrics are disabled."""
        self.assertFalse(server_metrics._require_setup())

    @override_settings(METRICS_SETTINGS={"enabled": True})
    def test_require_setup_skips_when_handles_present(self) -> None:
        """Ensure setup helper returns when some handles are already set."""
        server_metrics.metrics_state.http_request_counter = None
        server_metrics.metrics_state.job_transitions_counter = mock.Mock()

        self.assertTrue(server_metrics._require_setup())

    @override_settings(METRICS_SETTINGS=dict(METRICS_CONFIG))
    def test_record_job_transition_observes_duration(self) -> None:
        """Ensure successful durations are emitted to the histogram."""
        with (
            mock.patch.object(
                server_metrics.metrics_state,
                "job_transitions_counter",
                mock.Mock(),
            ) as counter,
            mock.patch.object(
                server_metrics.metrics_state,
                "job_duration_seconds",
                mock.Mock(),
            ) as histogram,
        ):
            server_metrics.record_job_transition("Completed", 2.5)

        counter.labels.assert_called_once()
        histogram.labels.assert_called_once()
        histogram.labels.return_value.observe.assert_called_once_with(2.5)

    @override_settings(METRICS_SETTINGS={"enabled": False})
    def test_update_job_queue_depth_noop_when_disabled(self) -> None:
        """Ensure the gauge is untouched when metrics are disabled."""
        with mock.patch.object(
            server_metrics.metrics_state,
            "job_queue_gauge",
            mock.Mock(),
        ) as gauge:
            server_metrics.update_job_queue_depth(7)

        gauge.labels.assert_not_called()
