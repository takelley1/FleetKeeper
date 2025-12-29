// Path: simplectl/simplectl_server/static/scripts/job_list.js
// Description: Initialize the job list DataTable and manage related UI events.
/**
 * Initializes the DataTable for the job list table.
 * This function is called when the document is fully loaded.
 */
$(document).ready(function () {
    initializeThemedDataTable("#job_list_table", {
        order: [[0, 'desc']],
        columnDefs: [
            {
                orderable: false,
                targets: -1,
            },
        ],
    });
});
