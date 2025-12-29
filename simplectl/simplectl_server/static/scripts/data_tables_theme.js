// Path: simplectl/simplectl_server/static/scripts/data_tables_theme.js
// Description: Provide a shared initializer to align DataTables styling with the dashboard theme.

/**
 * Initialize a DataTable with Simplectl theme defaults.
 *
 * Args:
 *   selector (string): jQuery selector for the table to initialize.
 *   options (Object): Optional DataTables configuration overrides.
 *
 * Returns:
 *   DataTables.Api|null: The initialized DataTables instance or null when no table is found.
 */
function initializeThemedDataTable(selector, options) {
    const tableElement = $(selector);
    if (tableElement.length === 0) {
        return null;
    }

    if ($.fn.dataTable.isDataTable(tableElement)) {
        applyDataTableStyling(tableElement);
        return tableElement.DataTable();
    }

    const domLayout =
        "<'dt-toolbar flex flex-col gap-3 " +
        "md:flex-row md:items-center md:justify-between mb-4'" +
        "<'dt-search grow md:grow-0'f>" +
        "<'dt-length text-xs text-gray-400'l>>" +
        "t" +
        "<'dt-footer flex flex-col gap-3 " +
        "md:flex-row md:items-center md:justify-between mt-4 text-xs text-gray-400'ip>";

    const defaultOptions = {
        autoWidth: false,
        stripeClasses: [],
        dom: domLayout,
        language: {
            search: "",
            searchPlaceholder: "Search table...",
            lengthMenu: "Show _MENU_ entries",
            info: "Showing _START_ to _END_ of _TOTAL_ entries",
        },
        pagingType: "simple",
        pageLength: 50,
        columnDefs: [
            {
                targets: "_all",
                className: "text-left",
            },
        ],
        headerCallback: function headerCallback(thead) {
            $(thead)
                .find("th")
                .addClass("text-left");
        },
    };

    const resolvedOptions = $.extend(true, {}, defaultOptions, options);
    const userDrawCallback = resolvedOptions.drawCallback;

    resolvedOptions.drawCallback = function (...args) {
        if (typeof userDrawCallback === "function") {
            userDrawCallback.apply(this, args);
        }
        applyDataTableStyling(tableElement);
    };

    const dataTableInstance = tableElement.DataTable(resolvedOptions);
    applyDataTableStyling(tableElement);
    return dataTableInstance;
}

/**
 * Apply Simplectl theme classes to DataTables controls.
 *
 * Args:
 *   tableElement (jQuery): Table element wrapped by jQuery.
 */
function applyDataTableStyling(tableElement) {
    const wrapper = tableElement.closest(".dataTables_wrapper");
    if (wrapper.length === 0) {
        return;
    }

    const filterContainer = wrapper.find(".dataTables_filter");
    filterContainer.addClass(
        "flex items-center gap-3 text-sm text-gray-400"
    );

    const searchInput = filterContainer.find("input");
    searchInput.addClass(
        [
            "w-full",
            "rounded-md",
            "border",
            "border-white/10",
            "bg-gray-900/70",
            "px-3",
            "py-2",
            "text-sm",
            "text-gray-100",
            "transition",
            "focus:border-emerald-400",
            "focus:outline-none",
            "focus:ring-2",
            "focus:ring-emerald-400/40",
            "md:w-64",
        ].join(" ")
    );

    const lengthContainer = wrapper.find(".dataTables_length");
    lengthContainer.addClass("flex items-center gap-2");

    const lengthSelect = lengthContainer.find("select");
    lengthSelect.addClass(
        [
            "rounded-md",
            "border",
            "border-white/10",
            "bg-gray-900/70",
            "px-2",
            "py-1",
            "text-sm",
            "text-gray-100",
            "transition",
            "focus:border-emerald-400",
            "focus:outline-none",
            "focus:ring-2",
            "focus:ring-emerald-400/40",
        ].join(" ")
    );

    const infoContainer = wrapper.find(".dataTables_info");
    infoContainer.addClass("text-sm text-gray-400");

    const paginateContainer = wrapper.find(".dataTables_paginate");
    paginateContainer.addClass("flex items-center gap-2 text-sm text-gray-400");

    paginateContainer.find(".paginate_button").each(function applyButtonClasses() {
        /**
         * Applies styling classes to each pagination button.
         * @this HTMLElement - The current button element in the iteration.
         */
        const button = $(this);
        button.addClass(
            [
                "rounded-md",
                "border",
                "border-white/10",
                "bg-gray-900/70",
                "px-3",
                "py-1",
                "text-xs",
                "font-semibold",
                "uppercase",
                "tracking-wide",
                "text-gray-100",
                "transition",
                "focus:outline-none",
                "focus-visible:ring-2",
                "focus-visible:ring-emerald-400/40",
            ].join(" ")
        );
        if (button.hasClass("current")) {
            button.addClass(
                "border-emerald-400 bg-emerald-500/15 text-emerald-200"
            );
        }
    });
}
