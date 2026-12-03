from flask import Flask, redirect, url_for

from config import Config
from models import db
from routes.admin import admin_bp
from routes.auth import auth_bp
from routes.main import main_bp
from routes.resume import resume_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(resume_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")

    with app.app_context():
        db.create_all()
        from services.seed_data import seed_defaults

        seed_defaults()

    @app.errorhandler(413)
    def file_too_large(_error):
        return redirect(url_for("resume.upload", error="File is too large. Upload a resume file below 5 MB."))

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


if __name__ == "__main__":
    import os

    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    host = os.getenv("FLASK_RUN_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_RUN_PORT", "5000"))
    create_app().run(host=host, port=port, debug=debug)
