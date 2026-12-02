import re

from flask import Blueprint, current_app, jsonify, make_response

from backend import database
from backend.report_service import build_pdf

bp = Blueprint("reports", __name__)


@bp.get("/api/report/<scan_id>")
def report(scan_id):
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", scan_id):
        return jsonify(error="Report not found."), 404
    scan = database.get_scan(current_app.config["DATABASE_PATH"], scan_id)
    if not scan or scan["status"] != "completed":
        return jsonify(error="A completed scan report was not found."), 404
    result = database.decode_result(scan).get("result")
    if not result:
        return jsonify(error="The scan report is unavailable."), 404
    pdf = build_pdf(result)
    response = make_response(pdf.getvalue())
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = 'attachment; filename="mobinspect-{}.pdf"'.format(scan_id[:8])
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
