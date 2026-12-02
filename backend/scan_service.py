import json
import threading

from backend import database

SEVERITY_ALIASES = {
    "critical": "Critical",
    "high": "High",
    "warning": "Medium",
    "medium": "Medium",
    "moderate": "Medium",
    "info": "Informational",
    "informative": "Informational",
    "informational": "Informational",
    "notice": "Informational",
    "low": "Low",
}

SEVERITY_WEIGHTS = {"Critical": 20, "High": 10, "Medium": 5, "Low": 2, "Informational": 0}


def _severity(value):
    return SEVERITY_ALIASES.get(str(value or "").strip().lower())


def _finding_text(value):
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    return ""


def normalize_report(report, original_name, platform, created_at, max_findings=2000):
    findings = []
    seen = set()

    def walk(node, path=()):
        if len(findings) >= max_findings:
            return
        if isinstance(node, dict):
            severity_value = node.get("severity") or node.get("risk") or node.get("level")
            description = (
                _finding_text(node.get("description"))
                or _finding_text(node.get("details"))
                or _finding_text(node.get("issue"))
                or _finding_text(node.get("message"))
            )
            title = (
                _finding_text(node.get("title"))
                or _finding_text(node.get("name"))
                or _finding_text(node.get("finding"))
                or (str(path[-1]).replace("_", " ").strip() if path else "")
            )
            normalized_severity = _severity(severity_value)
            if normalized_severity and (description or title):
                severity = normalized_severity
                location = (
                    _finding_text(node.get("file_path"))
                    or _finding_text(node.get("file"))
                    or _finding_text(node.get("component"))
                    or _finding_text(node.get("location"))
                    or ""
                )
                recommendation = (
                    _finding_text(node.get("recommendation"))
                    or _finding_text(node.get("remediation"))
                    or _finding_text(node.get("solution"))
                    or ""
                )
                detail = description or title
                dedupe_key = (title, detail, location, severity)
                if dedupe_key not in seen:
                    seen.add(dedupe_key)
                    findings.append(
                        {
                            "title": title or "MobSF finding",
                            "severity": severity,
                            "description": detail,
                            "component": location,
                            "recommendation": recommendation,
                            "category": str(path[0]).replace("_", " ").title() if path else "Finding",
                        }
                    )
            for key, value in node.items():
                if key.lower() not in {"metadata", "report", "appsec"}:
                    walk(value, path + (str(key),))
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, path + (str(index),))

    walk(report)
    counts = {severity: 0 for severity in SEVERITY_WEIGHTS}
    for finding in findings:
        counts[finding["severity"]] += 1
    deductions = sum(counts[name] * weight for name, weight in SEVERITY_WEIGHTS.items())
    return {
        "application": {
            "name": report.get("app_name") or original_name,
            "package": report.get("package_name") or report.get("bundle_id") or "Not reported by MobSF",
            "version": report.get("version_name") or report.get("version") or "Not reported by MobSF",
            "platform": platform,
        },
        "scanned_at": created_at,
        "security_score": max(0, 100 - deductions),
        "score_method": "100 minus 20 per critical, 10 per high, 5 per medium, and 2 per low MobSF finding; informational findings do not reduce the score.",
        "counts": counts,
        "total_findings": len(findings),
        "findings": findings,
    }


def start_scan(app, scan_id):
    worker = threading.Thread(target=_run_scan, args=(app, scan_id), daemon=True)
    worker.start()


def _run_scan(app, scan_id):
    with app.app_context():
        config = app.config
        scan = database.get_scan(config["DATABASE_PATH"], scan_id)
        if not scan:
            return
        database.update_scan(config["DATABASE_PATH"], scan_id, status="scanning", error_message=None)
        try:
            from backend.mobsf_service import MobSFClient

            client = MobSFClient(
                config["MOBSF_URL"], config["MOBSF_API_KEY"], config["MOBSF_TIMEOUT"]
            )
            scan_hash, raw_report = client.upload_and_scan(
                scan["stored_path"],
                scan["original_name"],
                "apk" if scan["platform"] == "Android" else "ios",
            )
            normalized = normalize_report(
                raw_report,
                scan["original_name"],
                scan["platform"],
                scan["created_at"],
                config["MAX_REPORT_FINDINGS"],
            )
            database.update_scan(
                config["DATABASE_PATH"],
                scan_id,
                status="completed",
                mobsf_hash=scan_hash,
                result_json=json.dumps(normalized),
            )
        except Exception as exc:
            from backend.mobsf_service import MobSFError

            message = str(exc) if isinstance(exc, MobSFError) else "The scan could not be completed."
            if not isinstance(exc, MobSFError):
                app.logger.exception("Unexpected error while scanning %s", scan_id)
            database.update_scan(
                config["DATABASE_PATH"],
                scan_id,
                status="failed",
                error_message=message,
            )
