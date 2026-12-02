import uuid

from flask import Blueprint, current_app, jsonify, request
from werkzeug.utils import secure_filename

from backend import database

bp = Blueprint("upload", __name__)
ALLOWED_EXTENSIONS = {".apk": "Android", ".ipa": "iOS"}


@bp.post("/api/upload")
def upload():
    uploaded = request.files.get("file")
    if uploaded is None or not uploaded.filename:
        return jsonify(error="Choose an APK or IPA file to upload."), 400
    original_name = uploaded.filename.replace("\\", "/").rsplit("/", 1)[-1]
    suffix = "." + original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    platform = ALLOWED_EXTENSIONS.get(suffix)
    if not platform:
        return jsonify(error="Unsupported file type. Upload an .apk or .ipa file."), 415
    safe_name = secure_filename(original_name)
    if not safe_name or safe_name in {".", ".."}:
        return jsonify(error="The uploaded filename is invalid."), 400
    scan_id = str(uuid.uuid4())
    path = current_app.config["UPLOAD_DIR"] / (scan_id + suffix)
    try:
        uploaded.save(path)
        if path.stat().st_size == 0:
            path.unlink(missing_ok=True)
            return jsonify(error="The uploaded file is empty."), 400
        database.create_scan(
            current_app.config["DATABASE_PATH"],
            scan_id,
            original_name,
            path,
            platform,
        )
    except OSError:
        path.unlink(missing_ok=True)
        current_app.logger.exception("Unable to persist uploaded file")
        return jsonify(error="The file could not be saved. Check server storage configuration."), 500
    return jsonify(
        scan_id=scan_id,
        filename=original_name,
        platform=platform,
        status="uploaded",
        message="Upload complete. Start a MobSF scan when ready.",
    ), 201
