(function () {
  const input = document.getElementById("app-file");
  const dropzone = document.getElementById("dropzone");
  const preview = document.getElementById("file-preview");
  const scanButton = document.getElementById("scan-button");
  const progress = document.getElementById("upload-progress");
  let selected = null;
  let activeRequest = false;
  let maxUploadMb = 500;
  let maxBytes = maxUploadMb * 1024 * 1024;
  document.getElementById("max-upload-size").textContent = Math.floor(maxBytes / 1024 / 1024) + " MB";
  function setMaxUploadMb(value) {
    maxUploadMb = Number(value) || 500;
    maxBytes = maxUploadMb * 1024 * 1024;
    document.getElementById("max-upload-size").textContent = maxUploadMb + " MB";
  }

  function setFile(file) {
    if (!file) return;
    const extension = file.name.split(".").pop().toLowerCase();
    if (!["apk", "ipa"].includes(extension)) {
      window.MobInspect.showToast("Unsupported file type. Select an .apk or .ipa file.", "error");
      return;
    }
    if (file.size === 0) {
      window.MobInspect.showToast("This file is empty. Select a valid application package.", "error");
      return;
    }
    if (file.size > maxBytes) {
      window.MobInspect.showToast("File exceeds the " + maxUploadMb + " MB upload limit.", "error");
      return;
    }
    selected = file;
    document.getElementById("file-name").textContent = file.name;
    document.getElementById("file-size").textContent = (file.size / (1024 * 1024)).toFixed(2) + " MB · " + extension.toUpperCase();
    preview.classList.remove("hidden");
    scanButton.disabled = false;
  }

  function clearFile() {
    selected = null;
    input.value = "";
    preview.classList.add("hidden");
    progress.classList.add("hidden");
    scanButton.disabled = true;
  }

  function pollScan(scanId) {
    scanButton.disabled = true;
    document.getElementById("progress-label").textContent = "MobSF analysis in progress…";
    document.getElementById("progress-value").textContent = "Analyzing";
    document.getElementById("progress-bar").style.width = "100%";
    window.MobInspect.api("/api/scan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scan_id: scanId })
    }).then(function () {
      window.MobInspect.showToast("Scan started. MobSF is analyzing your application.", "success");
      const poll = window.setInterval(async function () {
        try {
          const status = await window.MobInspect.api("/api/scan/" + encodeURIComponent(scanId));
          if (status.status === "completed") {
            window.clearInterval(poll);
            activeRequest = false;
            clearFile();
            window.MobInspect.showToast("MobSF scan completed. Your report is ready.", "success");
            location.hash = "results/" + scanId;
          } else if (status.status === "failed") {
            window.clearInterval(poll);
            activeRequest = false;
            scanButton.disabled = false;
            document.getElementById("progress-label").textContent = "Scan failed";
            document.getElementById("progress-value").textContent = "Error";
            window.MobInspect.showToast(status.error || "MobSF could not complete the scan.", "error");
          }
        } catch (error) {
          window.clearInterval(poll);
          activeRequest = false;
          scanButton.disabled = false;
          window.MobInspect.showToast(error.message, "error");
        }
      }, 2500);
    }).catch(function (error) {
      activeRequest = false;
      scanButton.disabled = false;
      window.MobInspect.showToast(error.message, "error");
    });
  }

  input.addEventListener("change", function () { setFile(input.files[0]); });
  document.getElementById("remove-file").addEventListener("click", clearFile);
  ["dragenter", "dragover"].forEach(function (eventName) {
    dropzone.addEventListener(eventName, function (event) { event.preventDefault(); dropzone.classList.add("drag-over"); });
  });
  ["dragleave", "drop"].forEach(function (eventName) {
    dropzone.addEventListener(eventName, function (event) { event.preventDefault(); dropzone.classList.remove("drag-over"); });
  });
  dropzone.addEventListener("drop", function (event) { setFile(event.dataTransfer.files[0]); });

  scanButton.addEventListener("click", function () {
    if (!selected || activeRequest) return;
    activeRequest = true;
    scanButton.disabled = true;
    progress.classList.remove("hidden");
    document.getElementById("progress-label").textContent = "Uploading securely…";
    const form = new FormData();
    form.append("file", selected);
    const request = new XMLHttpRequest();
    request.open("POST", "/api/upload");
    request.upload.addEventListener("progress", function (event) {
      if (!event.lengthComputable) return;
      const percentage = Math.round(event.loaded / event.total * 100);
      document.getElementById("progress-value").textContent = percentage + "%";
      document.getElementById("progress-bar").style.width = percentage + "%";
    });
    request.addEventListener("load", function () {
      let payload;
      try { payload = JSON.parse(request.responseText); } catch (_error) { payload = {}; }
      if (request.status < 200 || request.status >= 300) {
        activeRequest = false;
        scanButton.disabled = false;
        window.MobInspect.showToast(payload.error || "Upload failed. Please try again.", "error");
        return;
      }
      pollScan(payload.scan_id);
    });
    request.addEventListener("error", function () {
      activeRequest = false;
      scanButton.disabled = false;
      window.MobInspect.showToast("Upload failed because the backend could not be reached.", "error");
    });
    request.send(form);
  });
  window.MobUpload = { setMaxUploadMb: setMaxUploadMb };
})();
