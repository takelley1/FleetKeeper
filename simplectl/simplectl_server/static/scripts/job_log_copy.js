// Path: simplectl/simplectl_server/static/scripts/job_log_copy.js
// Description: Handle copying the job log to the clipboard with graceful fallbacks.

(function () {
  const jobLogContainer = document.getElementById("job-log");
  const copyButton = document.getElementById("job-log-copy-button");
  if (!copyButton || !jobLogContainer) {
    return;
  }

  const defaultLabel =
    copyButton.getAttribute("data-default-label") || copyButton.textContent.trim();
  const successLabel = copyButton.getAttribute("data-success-label") || "Copied";
  const errorLabel = copyButton.getAttribute("data-error-label") || "Copy Failed";
  const resetDelay = 2000;
  let resetTimeoutId = null;

  function collectJobLogText() {
    const lines = Array.from(jobLogContainer.querySelectorAll(".log-line"));
    if (lines.length === 0) {
      return jobLogContainer.textContent.trim();
    }
    return lines
      .map((lineEl) => {
        const timestampEl = lineEl.querySelector(".job-log-timestamp");
        const messageEl = lineEl.querySelector(".job-log-message");
        if (timestampEl || messageEl) {
          const parts = [];
          if (timestampEl) {
            parts.push(timestampEl.textContent.trim());
          }
          if (messageEl) {
            parts.push(messageEl.textContent.trimStart());
          }
          return parts.join(parts.length > 1 ? " " : "");
        }
        return lineEl.textContent.trim();
      })
      .join("\n");
  }

  async function writeTextToClipboard(text) {
    if (!text) {
      throw new Error("Job log is empty.");
    }
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      await navigator.clipboard.writeText(text);
      return;
    }
    const textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.setAttribute("readonly", "");
    textarea.style.position = "absolute";
    textarea.style.left = "-9999px";
    document.body.appendChild(textarea);
    textarea.select();
    try {
      const successful = document.execCommand("copy");
      if (!successful) {
        throw new Error("Copy command was unsuccessful.");
      }
    } finally {
      document.body.removeChild(textarea);
    }
  }

  function setButtonLabel(label) {
    copyButton.textContent = label;
  }

  function scheduleReset() {
    if (resetTimeoutId) {
      window.clearTimeout(resetTimeoutId);
    }
    resetTimeoutId = window.setTimeout(() => {
      copyButton.disabled = false;
      setButtonLabel(defaultLabel);
      resetTimeoutId = null;
    }, resetDelay);
  }

  setButtonLabel(defaultLabel);

  copyButton.addEventListener("click", async function handleCopyClick() {
    copyButton.disabled = true;
    try {
      const logText = collectJobLogText();
      await writeTextToClipboard(logText);
      setButtonLabel(successLabel);
    } catch (err) {
      console.error("Failed to copy job log to clipboard.", err);
      setButtonLabel(errorLabel);
    } finally {
      scheduleReset();
    }
  });
})();
