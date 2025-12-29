// Path: simplectl/simplectl_server/static/scripts/account.js
// Description: Handle account settings modals, popups, and interaction feedback.

/**
 * Displays a success popup with the given message.
 * @param {string} message - The message to display in the popup.
 */
function showSuccessPopup(message) {
    const popup = document.createElement('div');
    popup.id = 'accountSuccessPopup';
    popup.className = 'fixed inset-0 z-30 flex items-center justify-center bg-black/60';

    const innerPopup = document.createElement('div');
    innerPopup.className = 'w-full max-w-md rounded-xl border border-white/10 bg-gray-900 p-6 text-gray-100 shadow-xl backdrop-blur';

    const messageParagraph = document.createElement('p');
    messageParagraph.className = 'text-sm text-gray-200';
    messageParagraph.textContent = message;
    innerPopup.appendChild(messageParagraph);

    const buttonContainer = document.createElement('div');
    buttonContainer.className = 'mt-6 flex justify-end';

    const okButton = document.createElement('button');
    okButton.className = 'inline-flex items-center rounded-lg border border-white/10 bg-emerald-500/15 px-4 py-2 text-sm font-semibold text-emerald-200 transition hover:bg-emerald-500/25 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400/40';
    okButton.textContent = 'OK';
    okButton.setAttribute('data-testid', 'account-success-popup-ok');
    okButton.addEventListener('click', () => popup.remove());
    buttonContainer.appendChild(okButton);

    innerPopup.appendChild(buttonContainer);
    popup.appendChild(innerPopup);
    document.body.appendChild(popup);
}

/**
 * Initializes the success popup display logic on page load.
 * Displays the success message if available.
 */
document.addEventListener('DOMContentLoaded', function () {
    const accountRoot = document.querySelector('[data-account-root]');
    if (!accountRoot) {
        return;
    }

    const deleteButton = document.querySelector('[data-delete-account]');
    if (deleteButton) {
        deleteButton.addEventListener('click', showDeleteAccountPopup);
    }

    const cancelDeleteButton = document.querySelector('[data-cancel-delete]');
    if (cancelDeleteButton) {
        cancelDeleteButton.addEventListener('click', hideDeleteAccountPopup);
    }

    const successMessage = accountRoot.getAttribute('data-success');

    if (successMessage) {
        setTimeout(() => {
            showSuccessPopup(successMessage);
        }, 500);
    }
});

/**
 * Shows the delete account confirmation popup.
 */
function showDeleteAccountPopup() {
    const popup = document.getElementById('deleteAccountPopup');
    if (popup) {
        popup.classList.remove('hidden');
        popup.classList.add('flex');
    }
}

/**
 * Hides the delete account confirmation popup.
 */
function hideDeleteAccountPopup() {
    const popup = document.getElementById('deleteAccountPopup');
    if (popup) {
        popup.classList.add('hidden');
        popup.classList.remove('flex');
    }
}
