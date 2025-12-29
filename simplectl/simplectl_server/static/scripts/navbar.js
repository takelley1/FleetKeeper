// Path: simplectl/simplectl_server/static/scripts/navbar.js
// Description: Toggle navbar dropdown visibility and manage related events.

const initializeNavbarDropdown = () => {
    const dropdowns = [];

    const closeAll = (activePanel = null) => {
        dropdowns.forEach((dropdown) => {
            if (!activePanel || dropdown.panel !== activePanel) {
                dropdown.close();
            }
        });
    };

    const setupDropdown = (buttonId, dropdownId) => {
        const trigger = document.getElementById(buttonId);
        const panel = document.getElementById(dropdownId);

        if (!trigger || !panel) {
            return null;
        }

        const close = () => {
            if (panel.classList.contains('hidden')) {
                return;
            }
            panel.classList.add('hidden');
            trigger.setAttribute('aria-expanded', 'false');
        };

        const open = () => {
            if (!panel.classList.contains('hidden')) {
                return;
            }
            closeAll(panel);
            panel.classList.remove('hidden');
            trigger.setAttribute('aria-expanded', 'true');
        };

        const toggle = () => {
            if (panel.classList.contains('hidden')) {
                open();
            } else {
                close();
            }
        };

        trigger.addEventListener('click', (event) => {
            event.preventDefault();
            event.stopPropagation();
            toggle();
        });

        return { trigger, panel, close };
    };

    const accountDropdown = setupDropdown('accountButton', 'accountDropdown');
    const inventoryDropdown = setupDropdown('inventoryButton', 'inventoryDropdown');

    if (accountDropdown) {
        dropdowns.push(accountDropdown);
    }
    if (inventoryDropdown) {
        dropdowns.push(inventoryDropdown);
    }

    if (dropdowns.length === 0) {
        return;
    }

    document.addEventListener('click', (event) => {
        const clickedInsideDropdown = dropdowns.some(
            (dropdown) => dropdown.panel.contains(event.target) || dropdown.trigger.contains(event.target),
        );

        if (!clickedInsideDropdown) {
            closeAll();
        }
    });

    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') {
            closeAll();
        }
    });
};

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initializeNavbarDropdown);
} else {
    initializeNavbarDropdown();
}
