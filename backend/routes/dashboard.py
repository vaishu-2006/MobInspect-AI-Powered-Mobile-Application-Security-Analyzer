from flask import Blueprint, current_app, jsonify, request

from backend import database

bp = Blueprint("dashboard", __name__)


@bp.get("/api/history")
def history():
    scans = database.list_scans(
        current_app.config["DATABASE_PATH"],
        search=request.args.get("search", "").strip()[:100],
        platform=request.args.get("platform", "").strip()[:20],
        status=request.args.get("status", "").strip()[:20],
        limit=200,
    )
    items = []
    for scan in scans:
        item = database.decode_result(scan)
        result = item.pop("result", None)
        item["application_name"] = (
            result.get("application", {}).get("name") if result else item["original_name"]
        )
        item["security_score"] = result.get("security_score") if result else None
        item["total_findings"] = result.get("total_findings") if result else None
        item.pop("mobsf_hash", None)
        items.append(item)
    return jsonify(scans=items)


@bp.get("/api/dashboard")
def dashboard():
    stats = database.dashboard_stats(current_app.config["DATABASE_PATH"])
    scans = database.list_scans(current_app.config["DATABASE_PATH"], limit=8)
    return jsonify(
        applications_scanned=stats["applications_scanned"],
        total_vulnerabilities=stats["total_vulnerabilities"],
        severity_counts=stats["severity_counts"],
        average_security_score=stats["average_security_score"],
        recent_scans=[
            {
                "scan_id": scan["scan_id"],
                "filename": scan["original_name"],
                "platform": scan["platform"],
                "status": scan["status"],
                "created_at": scan["created_at"],
                "security_score": (
                    (database.decode_result(scan).get("result") or {}).get("security_score")
                    if scan["status"] == "completed"
                    else None
                ),
            }
            for scan in scans
        ],
    )
