(function () {
  const escape = function (value) { return window.MobInspect.escapeHtml(value); };
  let debounceTimer;

  function formatDate(value) {
    return value ? new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "—";
  }

  async function load() {
    const query = new URLSearchParams();
    const search = document.getElementById("history-search").value.trim();
    const platform = document.getElementById("history-platform").value;
    const status = document.getElementById("history-status").value;
    if (search) query.set("search", search);
    if (platform) query.set("platform", platform);
    if (status) query.set("status", status);
    const body = document.getElementById("history-scans");
    try {
      const data = await window.MobInspect.api("/api/history?" + query.toString());
      if (!data.scans.length) {
        body.innerHTML = '<tr><td colspan="7" class="empty-row">No assessments match your filters.</td></tr>';
        return;
      }
      body.innerHTML = data.scans.map(function (scan) {
        const completed = scan.status === "completed";
        const score = scan.security_score;
        const scoreClass = score == null ? "" : score >= 80 ? "" : score >= 50 ? "medium" : "low";
        return '<tr><td><span class="app-name-cell"><span class="app-mini-icon"><i class="fa-solid fa-mobile-screen-button"></i></span>' + escape(scan.application_name) + '</span></td><td><span class="platform-label">' + escape(scan.platform) + '</span></td><td>' + escape(formatDate(scan.created_at)) + '</td><td>' + (score == null ? "—" : '<span class="score-chip ' + scoreClass + '">' + score + "/100</span>") + '</td><td>' + (scan.total_findings == null ? "—" : scan.total_findings) + '</td><td><span class="status-pill ' + escape(scan.status) + '">' + escape(scan.status) + '</span></td><td>' + (completed ? '<button class="action-link" data-result="' + escape(scan.scan_id) + '">Report</button><a class="action-link" href="/api/report/' + encodeURIComponent(scan.scan_id) + '" aria-label="Download PDF report"><i class="fa-solid fa-file-arrow-down"></i></a>' : "") + '</td></tr>';
      }).join("");
      body.querySelectorAll("[data-result]").forEach(function (button) {
        button.addEventListener("click", function () { location.hash = "results/" + button.dataset.result; });
      });
    } catch (error) {
      body.innerHTML = '<tr><td colspan="7" class="empty-row">' + escape(error.message) + "</td></tr>";
    }
  }

  document.getElementById("history-search").addEventListener("input", function () {
    window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(load, 250);
  });
  document.getElementById("history-platform").addEventListener("change", load);
  document.getElementById("history-status").addEventListener("change", load);
  window.MobHistory = { load: load };
})();
