// Path: simplectl/simplectl_server/static/scripts/home.js
// Description: Initialize DataTables for the Simplectl dashboard tables.

/**
 * Initialize DataTables for dashboard tables when present.
 */
$(document).ready(function () {
    const hostsTable = $('#recent_hosts_table');
    if (hostsTable.length > 0) {
        hostsTable.DataTable({
            paging: false,
            searching: false,
            info: false,
            order: [[0, 'desc']],
        });
    }

});
