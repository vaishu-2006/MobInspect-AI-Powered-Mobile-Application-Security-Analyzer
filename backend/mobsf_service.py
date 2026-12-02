import requests


class MobSFError(Exception):
    """Safe, user-facing MobSF integration error."""


class MobSFClient:
    def __init__(self, base_url, api_key, timeout=600):
        self.base_url = (base_url or "").rstrip("/")
        self.api_key = api_key or ""
        self.timeout = timeout

    @property
    def configured(self):
        return bool(self.base_url and self.api_key)

    def _headers(self):
        if not self.configured:
            raise MobSFError(
                "MobSF is not configured. Set MOBSF_URL and MOBSF_API_KEY in the backend .env file."
            )
        return {"Authorization": self.api_key}

    def _request(self, method, path, **kwargs):
        timeout = kwargs.pop("timeout", self.timeout)
        try:
            response = requests.request(
                method,
                self.base_url + path,
                headers=self._headers(),
                timeout=timeout,
                **kwargs
            )
        except requests.Timeout as exc:
            raise MobSFError("MobSF did not respond before the configured timeout.") from exc
        except requests.RequestException as exc:
            raise MobSFError("Could not connect to the configured MobSF server.") from exc
        if not response.ok:
            if response.status_code in (401, 403):
                raise MobSFError("MobSF rejected the API key. Check MOBSF_API_KEY.")
            if response.status_code == 404:
                raise MobSFError("The configured MobSF API endpoint was not found.")
            raise MobSFError(
                "MobSF request failed with HTTP {}.".format(response.status_code)
            )
        try:
            return response.json()
        except ValueError as exc:
            raise MobSFError("MobSF returned an unexpected response.") from exc

    def check_health(self):
        self._request("GET", "/api/v1/scans", timeout=min(self.timeout, 10))
        return True

    def upload_and_scan(self, file_path, filename, scan_type):
        try:
            with open(file_path, "rb") as file_handle:
                upload = self._request(
                    "POST",
                    "/api/v1/upload",
                    files={"file": (filename, file_handle)},
                    timeout=self.timeout,
                )
        except OSError as exc:
            raise MobSFError("The uploaded file is no longer available on the server.") from exc
        if not isinstance(upload, dict) or not upload.get("hash"):
            raise MobSFError("MobSF did not return a scan hash for the uploaded file.")

        scan_hash = str(upload["hash"])
        mob_filename = str(upload.get("file_name") or filename)
        scan_response = self._request(
            "POST",
            "/api/v1/scan",
            data={
                "scan_type": scan_type,
                "file_name": mob_filename,
                "hash": scan_hash,
            },
            timeout=self.timeout,
        )
        if isinstance(scan_response, dict) and scan_response.get("error"):
            raise MobSFError("MobSF could not complete the security scan.")

        report = self._request(
            "GET",
            "/api/v1/report_json",
            params={"hash": scan_hash},
            timeout=self.timeout,
        )
        if not isinstance(report, dict) or report.get("error"):
            raise MobSFError("MobSF completed the scan but did not return a valid report.")
        return scan_hash, report
