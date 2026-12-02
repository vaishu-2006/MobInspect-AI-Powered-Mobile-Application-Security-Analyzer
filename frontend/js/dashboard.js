(function () {
  const palette = ["#ff6376", "#ffa25d", "#f0c767", "#58d4a1", "#76bfff"];
  let chart;
  const safe = function (value) { return window.MobInspect.escapeHtml(value); };

  function formatDate(value) {
    if (!value) return "—";
    return new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  }

  function renderRecent(scans) {
    const body = document.getElementById("recent-scans");
    if (!scans.length) {
      body.innerHTML = '<tr><td colspan="6" class="empty-row">No scans yet. Upload an application to get started.</td></tr>';
      return;
    }
    body.innerHTML = scans.map(function (scan) {
      const score = scan.security_score;
      const scoreClass = score == null ? "" : score >= 80 ? "" : score >= 50 ? "medium" : "low";
      return '<tr><td><span class="app-name-cell"><span class="app-mini-icon"><i class="fa-solid fa-mobile-screen-button"></i></span>' + safe(scan.filename) + '</span></td><td><span class="platform-label"><i class="fa-brands ' + (scan.platform === "iOS" ? "fa-apple" : "fa-android") + '"></i>' + safe(scan.platform) + '</span></td><td>' + safe(formatDate(scan.created_at)) + '</td><td>' + (score == null ? "—" : '<span class="score-chip ' + scoreClass + '">' + score + '/100</span>') + '</td><td><span class="status-pill ' + safe(scan.status) + '">' + safe(scan.status) + '</span></td><td>' + (scan.status === "completed" ? '<button class="action-link" data-open-result="' + safe(scan.scan_id) + '">View report</button>' : "") + '</td></tr>';
    }).join("");
    body.querySelectorAll("[data-open-result]").forEach(function (button) {
      button.addEventListener("click", function () { location.hash = "results/" + button.dataset.openResult; });
    });
  }

  function renderChart(counts) {
    const severities = ["Critical", "High", "Medium", "Low", "Informational"];
    const values = severities.map(function (severity) { return counts[severity] || 0; });
    const total = values.reduce(function (sum, value) { return sum + value; }, 0);
    document.getElementById("chart-empty").classList.toggle("visible", total === 0);
    const legend = document.getElementById("chart-legend");
    legend.innerHTML = severities.filter(function (_item, index) { return values[index] > 0; }).map(function (item) {
      return '<span><i class="legend-dot" style="background:' + palette[severities.indexOf(item)] + '"></i>' + item + " " + counts[item] + "</span>";
    }).join("");
    if (!window.Chart) return;
    const canvas = document.getElementById("severity-chart");
    if (chart) chart.destroy();
    chart = new Chart(canvas, {
      type: "doughnut",
      data: { labels: severities, datasets: [{ data: total ? values : [1, 0, 0, 0, 0], backgroundColor: total ? palette : ["#24354b"], borderWidth: 0, hoverOffset: 4 }] },
      options: { cutout: "76%", responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false }, tooltip: { enabled: total > 0 } } }
    });
  }

  async function load() {
    try {
      const data = await window.MobInspect.api("/api/dashboard");
      const counts = data.severity_counts || {};
      document.getElementById("metric-scanned").textContent = data.applications_scanned;
      document.getElementById("metric-findings").textContent = data.total_vulnerabilities;
      document.getElementById("metric-critical").textContent = counts.Critical || 0;
      document.getElementById("metric-high").textContent = counts.High || 0;
      document.getElementById("metric-critical-bottom").textContent = counts.Critical || 0;
      document.getElementById("metric-high-bottom").textContent = counts.High || 0;
      document.getElementById("metric-medium").textContent = counts.Medium || 0;
      document.getElementById("metric-low").textContent = counts.Low || 0;
      const average = data.average_security_score;
      document.getElementById("average-score").textContent = average == null ? "—" : average;
      document.getElementById("score-ring").style.background = average == null ? "conic-gradient(#24354b 0deg 360deg)" : "conic-gradient(#42adf8 " + (average * 3.6) + "deg,#1d2c41 " + (average * 3.6) + "deg)";
      renderChart(counts);
      renderRecent(data.recent_scans || []);
    } catch (error) {
      window.MobInspect.showToast(error.message, "error");
    }
  }
  window.MobDashboard = { load: load };
})();
