(function () {
  const views = ["dashboard", "upload", "history", "results", "settings"];
  const titles = { dashboard: "Dashboard", upload: "Upload application", history: "Scan history", results: "Vulnerability reports", settings: "Settings" };
  let toastTimer;

  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (char) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char];
    });
  }

  function showToast(message, type) {
    const toast = document.getElementById("toast");
    toast.textContent = message;
    toast.className = "toast-message show " + (type || "");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () { toast.className = "toast-message"; }, 4800);
  }

  async function api(url, options) {
    const response = await fetch(url, options || {});
    const contentType = response.headers.get("content-type") || "";
    const body = contentType.includes("application/json") ? await response.json() : null;
    if (!response.ok) throw new Error(body && body.error ? body.error : "Request failed. Please try again.");
    return body;
  }

  function navigate() {
    const requested = location.hash.replace(/^#/, "").split("/")[0];
    const view = views.includes(requested) ? requested : "dashboard";
    document.querySelectorAll(".view").forEach(function (element) {
      element.classList.toggle("active", element.id === "view-" + view);
    });
    document.querySelectorAll(".side-nav .nav-link, .settings-link").forEach(function (link) {
      link.classList.toggle("active", link.dataset.view === view);
    });
    document.getElementById("page-title").textContent = titles[view];
    closeMobileMenu();
    if (view === "dashboard" && window.MobDashboard) window.MobDashboard.load();
    if (view === "history" && window.MobHistory) window.MobHistory.load();
    if (view === "results" && window.MobResults) window.MobResults.loadFromHash();
    if (view === "settings") checkHealth();
  }

  async function checkHealth() {
    const sideDot = document.getElementById("connection-dot");
    const sideTitle = document.getElementById("connection-title");
    const sideCopy = document.getElementById("connection-copy");
    const detail = document.getElementById("health-status");
    try {
      const health = await api("/api/health");
      if (health.max_upload_mb) window.MobUpload.setMaxUploadMb(health.max_upload_mb);
      const connected = health.mobsf === "connected";
      sideDot.className = "status-dot " + (connected ? "online" : "offline");
      sideTitle.textContent = connected ? "MobSF connected" : health.mobsf === "not_configured" ? "MobSF not configured" : "MobSF unreachable";
      sideCopy.textContent = connected ? "Ready for authorized scans" : "Configure backend connection";
      if (detail) {
        const dot = detail.querySelector(".status-dot");
        dot.className = "status-dot " + (connected ? "online" : "offline");
        detail.querySelector("b").textContent = connected ? "MobSF is reachable" : health.mobsf === "not_configured" ? "MobSF is not configured" : "MobSF is unreachable";
        detail.querySelector("small").textContent = connected ? "Backend successfully authenticated with the MobSF API" : "Set MOBSF_URL and MOBSF_API_KEY on the backend, then verify connectivity";
      }
    } catch (error) {
      sideDot.className = "status-dot offline";
      sideTitle.textContent = "Backend unreachable";
      sideCopy.textContent = "Unable to check service status";
      if (detail) {
        detail.querySelector(".status-dot").className = "status-dot offline";
        detail.querySelector("b").textContent = "Backend is unreachable";
        detail.querySelector("small").textContent = "Start the Flask backend and try again";
      }
    }
  }

  function closeMobileMenu() {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("mobile-overlay").classList.remove("show");
  }

  document.getElementById("menu-toggle").addEventListener("click", function () {
    document.getElementById("sidebar").classList.toggle("open");
    document.getElementById("mobile-overlay").classList.toggle("show");
  });
  document.getElementById("mobile-overlay").addEventListener("click", closeMobileMenu);
  document.getElementById("refresh-health").addEventListener("click", checkHealth);
  window.addEventListener("hashchange", navigate);
  window.addEventListener("DOMContentLoaded", function () {
    navigate();
    checkHealth();
  });

  window.MobInspect = { api: api, escapeHtml: escapeHtml, showToast: showToast, checkHealth: checkHealth };
})();
