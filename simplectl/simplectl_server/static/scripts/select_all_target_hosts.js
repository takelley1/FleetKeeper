// Path: simplectl/simplectl_server/static/scripts/select_all_target_hosts.js
// Description: Handle select-all and shift-click range selection for target host checkboxes on the job form.
(function () {
  if (window.sherlockSelectAllTargetHostsInitialized) {
    return;
  }
  window.sherlockSelectAllTargetHostsInitialized = true;

  const getFormFields = function () {
    return document.getElementById("job-form-fields");
  };

  const getTargetHostCheckboxes = function () {
    const formFields = getFormFields();
    if (!formFields) {
      return [];
    }
    const nodes = formFields.querySelectorAll("input[name='target_host']");
    return Array.prototype.slice.call(nodes);
  };

  const getTargetHostGroupCheckboxes = function () {
    const formFields = getFormFields();
    if (!formFields) {
      return [];
    }
    const nodes = formFields.querySelectorAll("input[name='target_host_group']");
    return Array.prototype.slice.call(nodes);
  };

  const applyGroupSelection = function (groupCheckbox) {
    const memberIdsRaw = groupCheckbox.getAttribute("data-target-host-ids") || "";
    const memberIds = memberIdsRaw
      .split(",")
      .map(function (value) {
        return value.trim();
      })
      .filter(function (value) {
        return value.length > 0;
      });
    if (memberIds.length === 0) {
      return;
    }
    const checkboxes = getTargetHostCheckboxes();
    memberIds.forEach(function (memberId) {
      const targetCheckbox = checkboxes.find(function (checkbox) {
        return checkbox.value === memberId;
      });
      if (targetCheckbox) {
        targetCheckbox.checked = true;
      }
    });
  };

  let lastClickedCheckbox = null;

  // Listen for clicks on the select-all trigger so HTMX swaps remain compatible.
  document.addEventListener("click", function (event) {
    const trigger = event.target.closest("[data-testid='select-all-target-hosts']");
    if (!trigger) {
      return;
    }

    const checkboxes = getTargetHostCheckboxes();
    checkboxes.forEach(function (checkbox) {
      checkbox.checked = true;
    });
  });

  document.addEventListener("click", function (event) {
    const checkbox = event.target.closest("input[name='target_host']");
    if (!checkbox) {
      return;
    }

    const formFields = getFormFields();
    if (!formFields || !formFields.contains(checkbox)) {
      return;
    }

    const checkboxes = getTargetHostCheckboxes();
    if (event.shiftKey && lastClickedCheckbox) {
      const currentIndex = checkboxes.indexOf(checkbox);
      const lastIndex = checkboxes.indexOf(lastClickedCheckbox);
      if (currentIndex !== -1 && lastIndex !== -1) {
        const shouldCheck = checkbox.checked;
        const startIndex = Math.min(currentIndex, lastIndex);
        const endIndex = Math.max(currentIndex, lastIndex);
        for (let index = startIndex; index <= endIndex; index += 1) {
          checkboxes[index].checked = shouldCheck;
        }
      }
    }

    lastClickedCheckbox = checkbox;
  });

  document.addEventListener("change", function (event) {
    const groupCheckbox = event.target.closest("input[name='target_host_group']");
    if (!groupCheckbox) {
      return;
    }
    const formFields = getFormFields();
    if (!formFields || !formFields.contains(groupCheckbox)) {
      return;
    }
    if (groupCheckbox.checked) {
      applyGroupSelection(groupCheckbox);
    }
  });

  const targetHostGroups = getTargetHostGroupCheckboxes();
  targetHostGroups.forEach(function (checkbox) {
    if (checkbox.checked) {
      applyGroupSelection(checkbox);
    }
  });
})();
