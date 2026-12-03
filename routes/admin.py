import json
from collections import Counter

from flask import Blueprint, flash, redirect, render_template, request, url_for

from models import AnalysisResult, JobRole, JobRoleSkill, Resume, Skill, User, db
from routes.auth import admin_required

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/")
@admin_required
def dashboard():
    analyses = AnalysisResult.query.order_by(AnalysisResult.analysis_date.desc()).all()
    score_totals = {
        "Resume": round(sum(item.resume_score for item in analyses) / len(analyses)) if analyses else 0,
        "ATS": round(sum(item.ats_score for item in analyses) / len(analyses)) if analyses else 0,
        "Job Match": round(sum(item.job_match_score for item in analyses) / len(analyses)) if analyses else 0,
    }
    skill_categories = Counter(skill.category for skill in Skill.query.all())
    role_skill_counts = {
        role.role_name: len(role.role_skills)
        for role in JobRole.query.order_by(JobRole.role_name).all()
    }
    recent_analyses = analyses[:8]
    trend_labels = [item.analysis_date.strftime("%d %b") for item in reversed(recent_analyses)]
    trend_scores = [item.resume_score for item in reversed(recent_analyses)]
    stats = {
        "users": User.query.count(),
        "resumes": Resume.query.count(),
        "analyses": len(analyses),
        "skills": Skill.query.count(),
        "roles": JobRole.query.count(),
    }
    roles = JobRole.query.order_by(JobRole.role_name).all()
    skills = Skill.query.order_by(Skill.skill_name).all()
    users = User.query.order_by(User.created_at.desc()).limit(10).all()
    recent_uploads = Resume.query.order_by(Resume.upload_date.desc()).limit(8).all()
    recent_reports = []
    for item in recent_analyses:
        details = json.loads(item.details_json)
        recent_reports.append({
            "id": item.id,
            "file_name": item.resume.file_name,
            "user": item.resume.user.name,
            "target": details.get("target_name", "General role"),
            "resume_score": item.resume_score,
            "ats_score": item.ats_score,
            "job_match_score": item.job_match_score,
            "date": item.analysis_date.strftime("%d %b %Y"),
        })
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        roles=roles,
        skills=skills,
        users=users,
        recent_uploads=recent_uploads,
        recent_reports=recent_reports,
        score_totals=score_totals,
        skill_categories=skill_categories,
        role_skill_counts=role_skill_counts,
        trend_labels=trend_labels,
        trend_scores=trend_scores,
    )


@admin_bp.route("/skills", methods=["POST"])
@admin_required
def add_skill():
    skill_name = request.form.get("skill_name", "").strip()
    category = request.form.get("category", "Technical").strip() or "Technical"
    if skill_name and not Skill.query.filter_by(skill_name=skill_name).first():
        db.session.add(Skill(skill_name=skill_name, category=category))
        db.session.commit()
        flash("Skill added.", "success")
    else:
        flash("Skill already exists or name is empty.", "warning")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/roles", methods=["POST"])
@admin_required
def add_role():
    role_name = request.form.get("role_name", "").strip()
    description = request.form.get("description", "").strip()
    required_skills = [s.strip() for s in request.form.get("required_skills", "").split(",") if s.strip()]
    if not role_name or not description:
        flash("Role name and description are required.", "danger")
        return redirect(url_for("admin.dashboard"))
    if JobRole.query.filter_by(role_name=role_name).first():
        flash("Role already exists.", "warning")
        return redirect(url_for("admin.dashboard"))

    role = JobRole(role_name=role_name, description=description)
    db.session.add(role)
    db.session.flush()
    for skill_name in required_skills:
        skill = Skill.query.filter_by(skill_name=skill_name).first()
        if not skill:
            skill = Skill(skill_name=skill_name, category="Technical")
            db.session.add(skill)
            db.session.flush()
        db.session.add(JobRoleSkill(job_role_id=role.id, skill_id=skill.id, skill_type="required"))
    db.session.commit()
    flash("Job role added.", "success")
    return redirect(url_for("admin.dashboard"))
