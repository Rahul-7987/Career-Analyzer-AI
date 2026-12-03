import re
import math
import os
from collections import Counter

from models import JobRole, Skill
from services.nlp_analyzer import normalize


def role_skill_names(role):
    required, preferred, optional = [], [], []
    for item in role.role_skills:
        bucket = item.skill_type.lower()
        if bucket == "required":
            required.append(item.skill.skill_name)
        elif bucket == "preferred":
            preferred.append(item.skill.skill_name)
        else:
            optional.append(item.skill.skill_name)
    return required, preferred, optional


def extract_skills_from_text(text):
    normalized = normalize(text)
    found = []
    for skill in Skill.query.all():
        if re.search(r"(?<!\w)" + re.escape(skill.skill_name.lower()) + r"(?!\w)", normalized):
            found.append(skill.skill_name)
    return sorted(set(found))


def by_normalized_name(skills):
    return {normalize(skill).strip(): skill for skill in skills}


def overlap_score(resume_skills, required, preferred, optional):
    resume_lookup = by_normalized_name(resume_skills)
    required_lookup = by_normalized_name(required)
    preferred_lookup = by_normalized_name(preferred + optional)
    required_hits = set(resume_lookup).intersection(required_lookup)
    preferred_hits = set(resume_lookup).intersection(preferred_lookup)
    required_score = len(required_hits) / max(len(required_lookup), 1) * 75
    preferred_score = len(preferred_hits) / max(len(preferred_lookup), 1) * 25
    return required_score + preferred_score


def infer_best_role(resume_skills):
    best = None
    for role in JobRole.query.all():
        required, preferred, optional = role_skill_names(role)
        score = overlap_score(resume_skills, required, preferred, optional)
        if best is None or score > best["score"]:
            best = {
                "role": role,
                "required": required,
                "preferred": preferred,
                "optional": optional,
                "score": score,
            }
    return best


def text_similarity(left, right):
    if not left.strip() or not right.strip():
        return 0.0
    if os.getenv("USE_SKLEARN", "0") == "1":
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.metrics.pairwise import cosine_similarity

            vectorizer = TfidfVectorizer(stop_words="english")
            vectors = vectorizer.fit_transform([left, right])
            return float(cosine_similarity(vectors[0:1], vectors[1:2])[0][0])
        except Exception:
            pass

    return keyword_cosine_similarity(left, right)


def keyword_cosine_similarity(left, right):
    left_counts = Counter(normalize(left).split())
    right_counts = Counter(normalize(right).split())
    words = set(left_counts).union(right_counts)
    dot = sum(left_counts[word] * right_counts[word] for word in words)
    left_norm = math.sqrt(sum(value * value for value in left_counts.values()))
    right_norm = math.sqrt(sum(value * value for value in right_counts.values()))
    return dot / (left_norm * right_norm) if left_norm and right_norm else 0.0


def sklearn_tfidf_similarity(left, right):
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        vectorizer = TfidfVectorizer(stop_words="english")
        vectors = vectorizer.fit_transform([left, right])
        return float(cosine_similarity(vectors[0:1], vectors[1:2])[0][0])
    except Exception:
        return keyword_cosine_similarity(left, right)


def compare_with_role(resume_text, resume_skills, job_role_id=None, job_description="", custom_role_name=""):
    target_name = "Best-fit role"
    required, preferred, optional = [], [], []
    target_text = job_description
    role_was_inferred = False

    if job_role_id:
        role = JobRole.query.get(int(job_role_id))
        if role:
            target_name = role.role_name
            required, preferred, optional = role_skill_names(role)
            target_text = " ".join([role.description] + required + preferred + optional)
    elif job_description:
        target_name = custom_role_name or "Custom Job Description"
    else:
        best_role = infer_best_role(resume_skills)
        if best_role and best_role["role"]:
            role = best_role["role"]
            target_name = role.role_name
            required = best_role["required"]
            preferred = best_role["preferred"]
            optional = best_role["optional"]
            target_text = " ".join([role.description] + required + preferred + optional)
            role_was_inferred = True

    jd_skills = extract_skills_from_text(job_description) if job_description else []
    target_skills = sorted(set(required + preferred + optional + jd_skills))
    resume_lookup = by_normalized_name(resume_skills)
    target_lookup = by_normalized_name(target_skills)
    required_lookup = by_normalized_name(required + jd_skills)
    matched = sorted(target_lookup[name] for name in set(resume_lookup).intersection(target_lookup))
    missing = sorted(required_lookup[name] for name in set(required_lookup) - set(resume_lookup))
    partial = []

    if "Flask" in resume_skills and "Django" in target_skills:
        partial.append("Flask experience can help you learn Django faster.")
    if "Django" in resume_skills and "Flask" in target_skills:
        partial.append("Django experience can transfer to Flask-based backend work.")

    similarity = text_similarity(resume_text, target_text)

    required_weight = len(required_lookup) or 1
    required_matches = len(set(by_normalized_name(matched)).intersection(required_lookup))
    skill_ratio = required_matches / required_weight
    score = round((skill_ratio * 75) + (similarity * 25))

    return {
        "target_name": target_name,
        "role_was_inferred": role_was_inferred,
        "target_skills": target_skills,
        "matched_skills": matched,
        "missing_skills": missing,
        "partial_matches": partial,
        "tfidf_similarity": round(similarity * 100, 2),
        "job_match_score": min(score, 100),
    }
