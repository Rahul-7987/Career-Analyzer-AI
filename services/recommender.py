from models import JobRole
from services.job_matcher import role_skill_names

LEARNING_MAP = {
    "Django": "Learn Django fundamentals, models, templates, and REST APIs.",
    "Flask": "Build two Flask CRUD projects and practice routing, forms, and APIs.",
    "Docker": "Learn Docker basics, images, containers, and simple deployment.",
    "AWS": "Start with AWS EC2, S3, IAM basics, and one small deployment.",
    "REST API": "Practice HTTP methods, JSON responses, authentication, and API testing.",
    "Power BI": "Learn dashboards, data modeling, DAX basics, and report publishing.",
    "Tableau": "Practice visual analytics, calculated fields, filters, and dashboard design.",
    "Pandas": "Learn data cleaning, grouping, joins, and CSV/Excel analysis with Pandas.",
    "Statistics": "Revise descriptive statistics, probability, hypothesis testing, and regression basics.",
}


def learning_recommendations(missing_skills):
    return [LEARNING_MAP.get(skill, f"Learn {skill} basics and add a small project using it.") for skill in missing_skills]


def career_recommendations(resume_skills):
    scores = []
    resume_set = set(resume_skills)
    for role in JobRole.query.all():
        required, preferred, optional = role_skill_names(role)
        role_skills = set(required + preferred + optional)
        if not role_skills:
            continue
        required_score = len(resume_set.intersection(required)) / max(len(required), 1) * 70
        extra_score = len(resume_set.intersection(preferred + optional)) / max(len(preferred + optional), 1) * 30
        scores.append({"role": role.role_name, "score": round(required_score + extra_score)})
    return sorted(scores, key=lambda item: item["score"], reverse=True)[:5]
