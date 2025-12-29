# Path: simplectl/tests_legacy/selenium_tests/locators.py
# Description: Legacy test module retained for reference.
"""Stable Selenium locators anchored to data-testid attributes."""

from __future__ import annotations

from selenium.webdriver.common.by import By

Locator = tuple[str, str]

# Navigation and landing page locators.
NAV_SIGNUP_LINK: Locator = (By.CSS_SELECTOR, "[data-testid='nav-signup-link']")
NAV_LOGIN_LINK: Locator = (By.CSS_SELECTOR, "[data-testid='nav-login-link']")
NAV_DASHBOARD_LINK: Locator = (By.CSS_SELECTOR, "[data-testid='nav-dashboard-link']")
NAV_START_JOB_LINK: Locator = (By.CSS_SELECTOR, "[data-testid='nav-start-job-link']")
NAV_SETTINGS_LINK: Locator = (By.CSS_SELECTOR, "[data-testid='nav-settings-link']")
NAV_LOGOUT_BUTTON: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='nav-logout-button']",
)

LANDING_CTA_SIGNUP: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='landing-cta-signup']",
)
LANDING_CTA_START_JOB: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='landing-cta-start-job']",
)
LANDING_CTA_DASHBOARD: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='landing-cta-dashboard']",
)

# Authentication page locators.
LOGIN_FORM: Locator = (By.CSS_SELECTOR, "[data-testid='login-form']")
LOGIN_CANCEL_LINK: Locator = (By.CSS_SELECTOR, "[data-testid='login-cancel-link']")
LOGIN_SUBMIT_BUTTON: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='login-submit-button']",
)
LOGIN_SIGNUP_LINK: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='login-signup-link']",
)

SIGNUP_FORM: Locator = (By.CSS_SELECTOR, "[data-testid='signup-form']")
SIGNUP_CANCEL_LINK: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='signup-cancel-link']",
)
SIGNUP_SUBMIT_BUTTON: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='signup-submit-button']",
)
SIGNUP_LOGIN_LINK: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='signup-login-link']",
)

CREDENTIAL_TYPE_KEY_RADIO: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='credential-type-key']",
)

CREDENTIAL_TYPE_PASSWORD_RADIO: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='credential-type-password']",
)

CREDENTIAL_TYPE_PASSWORD_RADIO: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='credential-type-password']",
)

# Account settings locators.
ACCOUNT_CHANGE_EMAIL_FORM: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='account-change-email-form']",
)
ACCOUNT_CHANGE_EMAIL_SUBMIT: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='account-change-email-submit']",
)
ACCOUNT_CHANGE_PASSWORD_FORM: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='account-change-password-form']",
)
ACCOUNT_CHANGE_PASSWORD_SUBMIT: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='account-change-password-submit']",
)
ACCOUNT_DELETE_TRIGGER: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='account-delete-trigger']",
)
ACCOUNT_DELETE_CANCEL: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='account-delete-cancel']",
)
ACCOUNT_DELETE_CONFIRM: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='account-delete-confirm']",
)
ACCOUNT_SUCCESS_POPUP: Locator = (By.ID, "accountSuccessPopup")
ACCOUNT_SUCCESS_POPUP_OK: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='account-success-popup-ok']",
)

# Shared confirmation popup locators.
CONFIRMATION_CANCEL: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='confirmation-cancel']",
)
CONFIRMATION_CONFIRM: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='confirmation-confirm']",
)

# Job list/detail locators.
JOB_LIST_NEW_JOB_LINK: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='job-list-new-job-link']",
)
JOB_DETAIL_CANCEL_BUTTON: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='job-detail-cancel-button']",
)
JOB_DETAIL_RETRY_BUTTON: Locator = (
    By.CSS_SELECTOR,
    "[data-testid='job-detail-retry-button']",
)


def test_id_locator(test_id: str) -> Locator:
    """Return a locator for a generic data-testid."""
    return By.CSS_SELECTOR, f"[data-testid='{test_id}']"


def add_form_locator(model_type: str) -> Locator:
    """Return the locator for an add form of the given model type."""
    return test_id_locator(f"{model_type}-add-form")


def add_submit_locator(model_type: str) -> Locator:
    """Return the locator for the add form submit button."""
    return test_id_locator(f"{model_type}-add-submit")


def add_cancel_locator(model_type: str) -> Locator:
    """Return the locator for the add form cancel link."""
    return test_id_locator(f"{model_type}-add-cancel")


def add_link_locator(model_type: str) -> Locator:
    """Return the locator for the add link on list pages."""
    return test_id_locator(f"add-{model_type}-link")


def table_row_with_text(text: str) -> Locator:
    """Return a locator that finds a table row containing the provided text."""
    escaped = text.replace("'", "\\'")
    return (
        By.XPATH,
        f"//table//tr[td[contains(normalize-space(.), '{escaped}')]]",
    )


def edit_form_locator(model_type: str) -> Locator:
    """Return the locator for an edit form of the given model type."""
    return test_id_locator(f"{model_type}-edit-form")


def edit_submit_locator(model_type: str) -> Locator:
    """Return the locator for the edit form submit button."""
    return test_id_locator(f"{model_type}-edit-submit")


def edit_cancel_locator(model_type: str) -> Locator:
    """Return the locator for the edit form cancel link."""
    return test_id_locator(f"{model_type}-edit-cancel")


def list_row_locator(model_type: str, object_id: str) -> Locator:
    """Return the locator for a table row representing an object."""
    return test_id_locator(f"{model_type}-row-{object_id}")


def delete_button_locator(model_type: str, object_id: str) -> Locator:
    """Return the locator for a delete button on a row."""
    return test_id_locator(f"delete-{model_type}-{object_id}")


def job_row_locator(job_id: str) -> Locator:
    """Return the locator for a job row."""
    return test_id_locator(f"job-row-{job_id}")


def job_cancel_button_locator(job_id: str) -> Locator:
    """Return the locator for a job cancel button."""
    return test_id_locator(f"job-cancel-button-{job_id}")


def job_retry_button_locator(job_id: str) -> Locator:
    """Return the locator for a job retry button."""
    return test_id_locator(f"job-retry-button-{job_id}")


def target_host_checkbox_locator(host_id: str) -> Locator:
    """Return the locator for a target host checkbox."""
    return test_id_locator(f"target-host-checkbox-{host_id}")
