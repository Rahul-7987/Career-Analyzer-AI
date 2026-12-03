from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    resumes = db.relationship("Resume", backref="user", lazy=True, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Resume(db.Model):
    __tablename__ = "resumes"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    file_name = db.Column(db.String(255), nullable=False)
    stored_file_name = db.Column(db.String(255), nullable=False)
    extracted_text = db.Column(db.Text, nullable=False)
    upload_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    skills = db.relationship("ResumeSkill", backref="resume", cascade="all, delete-orphan")
    analyses = db.relationship("AnalysisResult", backref="resume", cascade="all, delete-orphan")


class Skill(db.Model):
    __tablename__ = "skills"

    id = db.Column(db.Integer, primary_key=True)
    skill_name = db.Column(db.String(120), nullable=False, unique=True)
    category = db.Column(db.String(80), nullable=False, default="Technical")


class ResumeSkill(db.Model):
    __tablename__ = "resume_skills"

    id = db.Column(db.Integer, primary_key=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id"), nullable=False)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id"), nullable=False)
    confidence = db.Column(db.Float, default=1.0)

    skill = db.relationship("Skill")


class JobRole(db.Model):
    __tablename__ = "job_roles"

    id = db.Column(db.Integer, primary_key=True)
    role_name = db.Column(db.String(120), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=False)

    role_skills = db.relationship("JobRoleSkill", backref="job_role", cascade="all, delete-orphan")


class JobRoleSkill(db.Model):
    __tablename__ = "job_role_skills"

    id = db.Column(db.Integer, primary_key=True)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_roles.id"), nullable=False)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id"), nullable=False)
    skill_type = db.Column(db.String(40), nullable=False, default="required")

    skill = db.relationship("Skill")


class AnalysisResult(db.Model):
    __tablename__ = "analysis_results"

    id = db.Column(db.Integer, primary_key=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id"), nullable=False)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_roles.id"), nullable=True)
    resume_score = db.Column(db.Integer, nullable=False)
    ats_score = db.Column(db.Integer, nullable=False)
    job_match_score = db.Column(db.Integer, nullable=False)
    details_json = db.Column(db.Text, nullable=False)
    analysis_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    job_role = db.relationship("JobRole")


class Recommendation(db.Model):
    __tablename__ = "recommendations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id"), nullable=True)
    recommendation = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(40), default="Pending", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    skill = db.relationship("Skill")
