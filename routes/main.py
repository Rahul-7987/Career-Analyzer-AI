from flask import Blueprint, render_template

from models import JobRole

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def landing():
    roles = JobRole.query.order_by(JobRole.role_name).limit(6).all()
    return render_template("landing.html", roles=roles)
