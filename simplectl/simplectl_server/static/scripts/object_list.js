// Path: simplectl/simplectl_server/static/scripts/object_list.js
// Description: Manage object list DataTable behaviors and deletion prompts.

/**
 * Initializes the DataTable for the object list table.
 * This function is called when the document is fully loaded.
 */
$(document).ready(function () {
    initializeThemedDataTable("#object_list_table", {
        order: [],
        columnDefs: [
            {
                orderable: false,
                targets: -1,
            },
        ],
    });

    // Toggle the install command visibility on the Hosts list.
    const installToggle = document.querySelector('[data-install-command-toggle]');
    const installContainer = document.querySelector('[data-install-command-container]');
    if (installToggle && installContainer) {
        installToggle.addEventListener('click', function () {
            const isHidden = installContainer.classList.contains('hidden');
            if (isHidden) {
                installContainer.classList.remove('hidden');
                installToggle.setAttribute('aria-expanded', 'true');
                installToggle.textContent = 'Hide';
            } else {
                installContainer.classList.add('hidden');
                installToggle.setAttribute('aria-expanded', 'false');
                installToggle.textContent = 'Show';
            }
        });
    }

    // The generic list view renders only a single DataTable at a time.
});

/**
 * Displays a custom confirmation popup for deleting an object.
 * @param {string} objectName - The name of the object to delete.
 * @param {string} deleteUrl - The URL to redirect to for deletion.
 */
function showConfirmationPopup(objectName, deleteUrl) {
    // Set the confirmation message with the object name
    $('#confirmationMessage').text(`Are you sure you want to delete this ${objectName}?`);
    $('#confirmButton').off('click').on('click', function () {
        window.location.href = deleteUrl;
    });
    // Show the confirmation popup
    $('#confirmationPopup').removeClass('hidden');
}

/**
 * Hides the confirmation popup when the cancel button is clicked.
 */
$('#cancelButton').on('click', function () {
    $('#confirmationPopup').addClass('hidden');
});
