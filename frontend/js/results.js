(function () {
  let currentResult;
  const escape = function (value) { return window.MobInspect.escapeHtml(value); };
  const severities = ["Critical", "High", "Medium", "Low", "Informational"];

  function showEmpty(message) {
    document.getElementById("results-content").classList.add("hidden");
    document.getElementById("results-empty").classList.remove("hidden");
    document.getElementById("download-report").classList.add("hidden");
    document.querySelector("#results-empty p").textContent = message || "Complete a scan or select a completed assessment from your history to review its findings.";
  }

  function renderFindings() {
    if (!currentResult) return;
    const severity = document.getElementById("finding-severity").value;
    const category = document.getElementById("finding-category").value;
    const findings = currentResult.findings.filter(function (finding) {
      return (!severity || finding.severity === severity) && (!category || finding.category === category);
    });
    const list = document.getElementById("findings-list");
    if (!findings.length) {
      list.innerHTML = '<div class="findings-empty">' + (currentResult.findings.length ? "No findings match these filters." : "MobSF reported no findings in the returned report. This does not guarantee that the application is free of vulnerabilities.") + "</div>";
      return;
    }
    list.innerHTML = findings.map(function (finding) {
      return '<article class="finding-card"><div class="finding-title-row"><span class="severity-badge ' + escape(finding.severity.toLowerCase()) + '">' + escape(finding.severity) + '</span><h3>' + escape(finding.title) + '</h3></div><div class="finding-meta">' + escape(finding.category) + '</div><p class="finding-description">' + escape(finding.description) + '</p>' + (finding.component ? '<div class="finding-component"><b>Affected component:</b>' + escape(finding.component) + '</div>' : "") + (finding.recommendation ? '<div class="finding-recommendation"><b>Recommended remediation:</b>' + escape(finding.recommendation) + "</div>" : "") + "</article>";
    }).join("");
  }

  function render(result, scanId) {
    currentResult = result;
    document.getElementById("results-empty").classList.add("hidden");
    document.getElementById("results-content").classList.remove("hidden");
    document.getElementById("download-report").classList.remove("hidden");
    document.getElementById("result-name").textContent = result.application.name;
    document.getElementById("result-package").textContent = result.application.package + " · " + result.application.version;
    document.getElementById("result-platform").textContent = result.application.platform;
    document.getElementById("result-date").textContent = new Date(result.scanned_at).toLocaleString();
    document.getElementById("result-score").textContent = result.security_score + "/100";
    document.getElementById("result-total").textContent = result.total_findings;
    document.getElementById("finding-counts").innerHTML = severities.map(function (severity) {
      return '<div class="finding-count-card"><span><i class="severity-dot ' + escape(severity.toLowerCase()) + '"></i>' + escape(severity) + '</span><b>' + (result.counts[severity] || 0) + "</b></div>";
    }).join("");
    const categorySelect = document.getElementById("finding-category");
    const categories = Array.from(new Set(result.findings.map(function (finding) { return finding.category; }))).sort();
    categorySelect.innerHTML = '<option value="">All categories</option>' + categories.map(function (item) { return '<option value="' + escape(item) + '">' + escape(item) + "</option>"; }).join("");
    document.getElementById("finding-severity").value = "";
    document.getElementById("finding-category").value = "";
    document.getElementById("download-report").onclick = function () { window.location.href = "/api/report/" + encodeURIComponent(scanId); };
    renderFindings();
  }

  async function loadFromHash() {
    const scanId = location.hash.split("/")[1];
    if (!scanId) {
      showEmpty();
      return;
    }
    try {
      const result = await window.MobInspect.api("/api/results/" + encodeURIComponent(scanId));
      render(result, scanId);
    } catch (error) {
      showEmpty(error.message);
    }
  }

  document.getElementById("finding-severity").addEventListener("change", renderFindings);
  document.getElementById("finding-category").addEventListener("change", renderFindings);
  window.MobResults = { loadFromHash: loadFromHash };
})();
