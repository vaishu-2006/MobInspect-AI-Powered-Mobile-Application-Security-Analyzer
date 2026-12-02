from flask import Blueprint, current_app, jsonify

from backend import database
from backend.mobsf_service import MobSFClient
from backend.scan_service import start_scan

bp = Blueprint("scan", __name__)


@bp.post("/api/scan")
def start():
    from flask import request

    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object containing scan_id is required."), 400
    scan_id = payload.get("scan_id")
    if not isinstance(scan_id, str) or not scan_id:
        return jsonify(error="A scan_id from a successful upload is required."), 400
    scan = database.get_scan(current_app.config["DATABASE_PATH"], scan_id)
    if not scan:
        return jsonify(error="Upload not found. Upload the application before scanning."), 404
    if scan["status"] in {"scanning", "completed"}:
        return jsonify(error="This upload has already been scanned or is being scanned."), 409
    if not MobSFClient(
        current_app.config["MOBSF_URL"],
        current_app.config["MOBSF_API_KEY"],
        current_app.config["MOBSF_TIMEOUT"],
    ).configured:
        return jsonify(
            error="MobSF is not configured. Set MOBSF_URL and MOBSF_API_KEY in the backend .env file."
        ), 503
    database.update_scan(current_app.config["DATABASE_PATH"], scan_id, status="scanning")
    start_scan(current_app._get_current_object(), scan_id)
    return jsonify(scan_id=scan_id, status="scanning", message="MobSF scan started."), 202


@bp.get("/api/scan/<scan_id>")
def status(scan_id):
    scan = database.get_scan(current_app.config["DATABASE_PATH"], scan_id)
    if not scan:
        return jsonify(error="Scan not found."), 404
    payload = {
        "scan_id": scan_id,
        "filename": scan["original_name"],
        "platform": scan["platform"],
        "status": scan["status"],
        "created_at": scan["created_at"],
    }
    if scan["status"] == "failed":
        payload["error"] = scan["error_message"]
    return jsonify(payload)


@bp.get("/api/results/<scan_id>")
def results(scan_id):
    scan = database.get_scan(current_app.config["DATABASE_PATH"], scan_id)
    if not scan:
        return jsonify(error="Scan not found."), 404
    if scan["status"] == "failed":
        return jsonify(error=scan["error_message"] or "The scan failed."), 502
    if scan["status"] != "completed":
        return jsonify(error="Results are not available until the scan completes.", status=scan["status"]), 409
    result = database.decode_result(scan)
    return jsonify(result.get("result"))
