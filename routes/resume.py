import json
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.utils import secure_filename

from models import AnalysisResult, JobRole, Recommendation, Resume, ResumeSkill, Skill, db
from routes.auth import login_required
from services.analysis_engine import analyze_resume
from services.resume_parser import ResumeParserError, extract_text_from_resume

resume_bp = Blueprint("resume", __name__)


def normalize_analysis_details(details):
    details.setdefault("detected_skills", [])
    details.setdefault("matched_skills", [])
    details.setdefault("missing_skills", [])
    details.setdefault("partial_matches", [])
    details.setdefault("career_recommendations", [])
    details.setdefault("learning_recommendations", [])
    details.setdefault("improvement_suggestions", [])
    details.setdefault("strengths", ["Resume text was extracted successfully."])
    details.setdefault("ats_reasons", [])
    details.setdefault("skill_gap", [])
    details.setdefault("component_scores", {})
    details.setdefault("score_explanation", {"positive_signals": [], "risk_flags": [], "weak_skill_evidence": []})
    details.setdefault("quality_flags", [])
    details.setdefault("links", {"linkedin": False, "github": False, "portfolio": False, "any": False})
    details.setdefault("bullet_quality", {"total": 0, "action_bullets": 0, "metric_bullets": 0, "short_bullets": 0, "long_bullets": 0})
    details.setdefault("skill_evidence", {})
    details.setdefault("action_verb_count", 0)
    details.setdefault(
        "ai_feedback",
        {
            "enabled": False,
            "summary": "",
            "overall_assessment": "",
            "strengths": [],
            "weaknesses": [],
            "ats_notes": [],
            "action_plan": [],
            "rewrite_suggestions": [],
            "role_fit_notes": [],
            "keyword_recommendations": [],
            "interview_questions": [],
            "error": "Add GEMINI_API_KEY in .env to enable Gemini AI feedback.",
        },
    )
    details.setdefault("contact", {"name": "Not detected", "email": "Not detected", "phone": "Not detected"})
    details.setdefault("target_name", "General role")
    details.setdefault("tfidf_similarity", 0)
    details.setdefault("word_count", 0)
    details.setdefault("measurable_achievements", 0)
    details.setdefault("resume_score", 0)
    details.setdefault("ats_score", 0)
    details.setdefault("job_match_score", 0)
    details.setdefault("resume_band", "Needs review")
    details.setdefault("ats_band", "Needs review")
    details.setdefault("job_match_band", "Needs review")
    details.setdefault(
        "action_plan",
        [{"title": "Run a fresh analysis", "detail": "Upload the resume again to generate the latest action plan and dashboard insights."}],
    )
    return details


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in current_app.config["ALLOWED_EXTENSIONS"]


def save_analysis(resume, job_role_id=None, job_description="", custom_role_name=""):
    result = analyze_resume(
        resume.extracted_text,
        job_role_id=job_role_id,
        job_description=job_description,
        custom_role_name=custom_role_name,
    )
    for skill_name in result["detected_skills"]:
        skill = Skill.query.filter_by(skill_name=skill_name).first()
        already_saved = skill and ResumeSkill.query.filter_by(resume_id=resume.id, skill_id=skill.id).first()
        if skill and not already_saved:
            db.session.add(ResumeSkill(resume_id=resume.id, skill_id=skill.id, confidence=1.0))

    analysis = AnalysisResult(
        resume_id=resume.id,
        job_role_id=int(job_role_id) if job_role_id else None,
        resume_score=result["resume_score"],
        ats_score=result["ats_score"],
        job_match_score=result["job_match_score"],
        details_json=json.dumps(result),
    )
    db.session.add(analysis)

    for item in result["learning_recommendations"][:6]:
        db.session.add(Recommendation(user_id=resume.user_id, recommendation=item))

    return analysis


@resume_bp.route("/dashboard")
@login_required
def dashboard():
    resumes = Resume.query.filter_by(user_id=session["user_id"]).order_by(Resume.upload_date.desc()).all()
    latest = resumes[0] if resumes else None
    latest_analysis = latest.analyses[-1] if latest and latest.analyses else None
    latest_details = normalize_analysis_details(json.loads(latest_analysis.details_json)) if latest_analysis else None
    return render_template(
        "dashboard.html",
        resumes=resumes,
        latest=latest,
        analysis=latest_analysis,
        details=latest_details,
    )


@resume_bp.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    roles = JobRole.query.order_by(JobRole.role_name).all()
    if request.method == "POST":
        file = request.files.get("resume")
        job_role_id = request.form.get("job_role_id") or None
        job_description = request.form.get("job_description", "").strip()
        custom_role_name = request.form.get("custom_role_name", "").strip()

        if not file or not file.filename:
            flash("Please choose a resume file.", "danger")
            return render_template("upload.html", roles=roles)
        if not allowed_file(file.filename):
            flash("Only PDF, DOCX, TXT, JPG, PNG, and WEBP resumes are allowed.", "danger")
            return render_template("upload.html", roles=roles)

        upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
        upload_dir.mkdir(exist_ok=True)
        database_dir = Path(current_app.root_path) / "database"
        database_dir.mkdir(exist_ok=True)
        safe_name = secure_filename(file.filename)
        stored_name = f"{uuid4().hex}_{safe_name}"
        file_path = upload_dir / stored_name
        file.save(file_path)

        try:
            extracted_text = extract_text_from_resume(file_path)
        except ResumeParserError as exc:
            file_path.unlink(missing_ok=True)
            flash(str(exc), "danger")
            return render_template("upload.html", roles=roles)

        resume = Resume(
            user_id=session["user_id"],
            file_name=safe_name,
            stored_file_name=stored_name,
            extracted_text=extracted_text,
        )
        db.session.add(resume)
        db.session.flush()

        try:
            analysis = save_analysis(resume, job_role_id, job_description, custom_role_name)
        except RuntimeError as exc:
            db.session.rollback()
            file_path.unlink(missing_ok=True)
            flash(str(exc), "danger")
            return render_template("upload.html", roles=roles)
        db.session.commit()
        flash("Resume uploaded successfully. Real analysis report is ready.", "success")
        return redirect(url_for("resume.analysis", analysis_id=analysis.id))

    error = request.args.get("error")
    if error:
        flash(error, "danger")
    return render_template("upload.html", roles=roles)


@resume_bp.route("/analysis/<int:analysis_id>")
@login_required
def analysis(analysis_id):
    analysis_result = AnalysisResult.query.get_or_404(analysis_id)
    if analysis_result.resume.user_id != session["user_id"]:
        flash("You cannot access another user's analysis.", "danger")
        return redirect(url_for("resume.dashboard"))
    details = normalize_analysis_details(json.loads(analysis_result.details_json))
    roles = JobRole.query.order_by(JobRole.role_name).all()
    return render_template("analysis.html", analysis=analysis_result, details=details, roles=roles)


@resume_bp.route("/resume/<int:resume_id>/reanalyze", methods=["POST"])
@login_required
def reanalyze(resume_id):
    resume = Resume.query.get_or_404(resume_id)
    if resume.user_id != session["user_id"]:
        flash("You cannot analyze another user's resume.", "danger")
        return redirect(url_for("resume.dashboard"))

    job_role_id = request.form.get("job_role_id") or None
    job_description = request.form.get("job_description", "").strip()
    custom_role_name = request.form.get("custom_role_name", "").strip()
    try:
        analysis = save_analysis(resume, job_role_id, job_description, custom_role_name)
    except RuntimeError as exc:
        db.session.rollback()
        flash(str(exc), "danger")
        return redirect(url_for("resume.analysis", analysis_id=resume.analyses[-1].id) if resume.analyses else url_for("resume.dashboard"))
    db.session.commit()
    flash("Fresh analysis created for the selected role.", "success")
    return redirect(url_for("resume.analysis", analysis_id=analysis.id))


@resume_bp.route("/profile")
@login_required
def profile():
    resumes = Resume.query.filter_by(user_id=session["user_id"]).count()
    recommendations = Recommendation.query.filter_by(user_id=session["user_id"]).order_by(Recommendation.created_at.desc()).limit(8).all()
    return render_template("profile.html", resume_count=resumes, recommendations=recommendations)
