from pathlib import Path

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

from backend.config import Config, ROOT_DIR
from backend.database import init_db
from backend.mobsf_service import MobSFClient, MobSFError
from backend.routes.dashboard import bp as dashboard_bp
from backend.routes.reports import bp as reports_bp
from backend.routes.scan import bp as scan_bp
from backend.routes.upload import bp as upload_bp


def create_app(test_config=None):
    app = Flask(__name__, static_folder=None)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    app.config["UPLOAD_DIR"] = Path(app.config["UPLOAD_DIR"])
    app.config["DATABASE_PATH"] = Path(app.config["DATABASE_PATH"])
    app.config["UPLOAD_DIR"].mkdir(parents=True, exist_ok=True)
    init_db(app.config["DATABASE_PATH"])
    origins = app.config["CORS_ORIGINS"]
    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": [origin.strip() for origin in origins.split(",") if origin.strip()]
            }
        },
    )

    app.register_blueprint(upload_bp)
    app.register_blueprint(scan_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(dashboard_bp)

    @app.get("/api/health")
    def health():
        client = MobSFClient(
            app.config["MOBSF_URL"], app.config["MOBSF_API_KEY"], app.config["MOBSF_TIMEOUT"]
        )
        if not client.configured:
            return jsonify(
                status="degraded",
                backend="ok",
                mobsf="not_configured",
                max_upload_mb=app.config["MAX_UPLOAD_MB"],
            ), 200
        try:
            client.check_health()
            return jsonify(
                status="ok",
                backend="ok",
                mobsf="connected",
                max_upload_mb=app.config["MAX_UPLOAD_MB"],
            ), 200
        except MobSFError:
            return jsonify(
                status="degraded",
                backend="ok",
                mobsf="unreachable",
                max_upload_mb=app.config["MAX_UPLOAD_MB"],
            ), 200

    @app.get("/")
    def index():
        return send_from_directory(str(ROOT_DIR / "frontend"), "index.html")

    @app.get("/<path:filename>")
    def frontend_files(filename):
        frontend = ROOT_DIR / "frontend"
        requested = (frontend / filename).resolve()
        if not requested.is_relative_to(frontend.resolve()) or not requested.is_file():
            return jsonify(error="Not found."), 404
        return send_from_directory(str(frontend), filename)

    @app.errorhandler(413)
    def too_large(_error):
        limit_mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return jsonify(error="File exceeds the {} MB upload limit.".format(limit_mb)), 413

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host="127.0.0.1", port=5000, debug=False)
