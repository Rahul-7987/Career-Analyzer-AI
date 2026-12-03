import os

from services.ats_checker import ats_score
from services.job_matcher import compare_with_role
from services.nlp_analyzer import analyze_text
from services.openai_analyzer import get_ai_resume_feedback
from services.recommender import career_recommendations, learning_recommendations
from services.skill_gap import build_skill_gap


def component_scores(analysis, match=None):
    sections = analysis["sections"]
    word_count = analysis["word_count"]
    contact_complete = analysis["contact"]["email"] != "Not detected" and analysis["contact"]["phone"] != "Not detected"
    measurable_hits = analysis["measurable_achievements"]
    skill_count = len(analysis["detected_skills"])
    action_verbs = analysis.get("action_verb_count", 0)
    role_match = match["job_match_score"] if match else 0
    role_skill_coverage = len(match["matched_skills"]) / max(len(match["target_skills"]), 1) if match else 0
    has_delivery_proof = sections["projects"] or sections["experience"]
    proof_skill_count = sum(1 for item in analysis.get("skill_evidence", {}).values() if item.get("proof"))
    bullet_quality = analysis.get("bullet_quality", {})
    metric_bullet_ratio = bullet_quality.get("metric_bullets", 0) / max(bullet_quality.get("total", 0), 1)
    link_score = (2 if analysis.get("links", {}).get("linkedin") else 0) + (2 if analysis.get("links", {}).get("github") else 0)

    scores = {
        "Contact information": 8 if contact_complete else 4 if analysis["contact"]["email"] != "Not detected" or analysis["contact"]["phone"] != "Not detected" else 0,
        "Resume length": 8 if 350 <= word_count <= 750 else 6 if 250 <= word_count <= 900 else 3 if 150 <= word_count <= 1100 else 0,
        "Resume structure": (
            (4 if sections["education"] else 0)
            + (5 if sections["projects"] else 0)
            + (5 if sections["experience"] else 0)
            + (1 if sections["certifications"] else 0)
            + (1 if sections["achievements"] else 0)
        ),
        "Skills": min(skill_count * 1.2, 8) + min(proof_skill_count * 1.4, 8),
        "Role fit": min(role_match * 0.18 + role_skill_coverage * 6, 24),
        "Achievements": min(measurable_hits * 2.5, 8) + min(action_verbs, 3) + (1 if metric_bullet_ratio >= 0.25 else 0),
        "Keywords": min(len(analysis["keywords"]) * 0.2, 3) + min(role_skill_coverage * 4, 4) + min(link_score, 2),
        "Delivery proof": 8 if sections["projects"] and sections["experience"] else 5 if has_delivery_proof else 0,
    }
    return {key: round(value) for key, value in scores.items()}


def calculate_resume_score(analysis, match):
    components = component_scores(analysis, match)
    base_score = sum(components.values())

    penalties = 0
    missing_required_count = len(match["missing_skills"])
    penalties += min(missing_required_count * 2, 16)

    if analysis["word_count"] < 250:
        penalties += 12
    if len(analysis["detected_skills"]) < 4:
        penalties += 10
    if not analysis["sections"]["projects"] and not analysis["sections"]["experience"]:
        penalties += 12
    if analysis["measurable_achievements"] == 0:
        penalties += 8
    if analysis["contact"]["email"] == "Not detected" or analysis["contact"]["phone"] == "Not detected":
        penalties += 6
    if sum(1 for item in analysis.get("skill_evidence", {}).values() if item.get("proof")) < 3:
        penalties += 6

    score = base_score - penalties
    caps = [92]
    if match["job_match_score"] < 40:
        caps.append(72)
    if match["job_match_score"] < 25:
        caps.append(60)
    if missing_required_count >= 5:
        caps.append(74)
    if not analysis["sections"]["projects"] and not analysis["sections"]["experience"]:
        caps.append(65)
    if analysis["word_count"] < 250:
        caps.append(68)
    if analysis["measurable_achievements"] == 0:
        caps.append(78)
    if sum(1 for item in analysis.get("skill_evidence", {}).values() if item.get("proof")) < 3:
        caps.append(76)

    return max(5, min(round(score), min(caps))), components


def weak_skill_evidence(analysis):
    return sorted(
        skill
        for skill, evidence in analysis.get("skill_evidence", {}).items()
        if evidence.get("mentioned") and not evidence.get("proof")
    )


def score_explanation(analysis, match, components):
    flags = list(analysis.get("quality_flags", []))
    if match["missing_skills"]:
        flags.append("Missing target-role skills: " + ", ".join(match["missing_skills"][:5]) + ".")
    weak_skills = weak_skill_evidence(analysis)
    if weak_skills:
        flags.append("Skills listed without project/experience proof: " + ", ".join(weak_skills[:6]) + ".")
    if match["job_match_score"] < 40:
        flags.append("Target-role match is weak, so the final resume score is capped.")

    positives = []
    top_components = sorted(components.items(), key=lambda item: item[1], reverse=True)[:3]
    for name, value in top_components:
        if value > 0:
            positives.append(f"{name} contributed {value} points.")
    if analysis.get("links", {}).get("github"):
        positives.append("GitHub link was detected, which helps verify project work.")
    if analysis["measurable_achievements"] >= 2:
        positives.append("Measurable impact signals were detected in the resume.")

    return {
        "positive_signals": positives[:5],
        "risk_flags": flags[:8],
        "weak_skill_evidence": weak_skills[:10],
    }


def score_band(score):
    if score >= 80:
        return "Strong"
    if score >= 60:
        return "Good"
    if score >= 40:
        return "Needs work"
    return "High improvement needed"


def strengths(analysis, match):
    items = []
    sections = analysis["sections"]
    contact = analysis["contact"]
    proof_skill_count = sum(1 for item in analysis.get("skill_evidence", {}).values() if item.get("proof"))
    if proof_skill_count >= 4:
        items.append(f"{proof_skill_count} skills appear inside project or experience evidence, not only in the skills list.")
    elif len(analysis["detected_skills"]) >= 6:
        items.append(f"Detected {len(analysis['detected_skills'])} configured skills, but some need stronger project or experience proof.")
    if sections["projects"]:
        items.append("Project section is present, which helps recruiters verify practical work.")
    if sections["experience"]:
        items.append("Experience section is present, which improves recruiter confidence.")
    if contact["email"] != "Not detected" and contact["phone"] != "Not detected":
        items.append("Email and phone are easy for ATS systems to capture.")
    if analysis.get("links", {}).get("github"):
        items.append("GitHub link is present for project verification.")
    if match["matched_skills"]:
        items.append(f"Matched target skills include {', '.join(match['matched_skills'][:5])}.")
    return items[:5] or ["Resume text was extracted successfully and can now be improved against a target role."]


def action_plan(analysis, match):
    actions = []
    missing_required = match["missing_skills"][:4]
    if missing_required:
        actions.append({
            "title": "Close required skill gaps",
            "detail": "Add evidence for " + ", ".join(missing_required) + " through projects, coursework, internships, or certifications.",
        })
    if analysis["sections"]["projects"]:
        actions.append({
            "title": "Make project bullets measurable",
            "detail": "For each project, mention problem, tech stack, your responsibility, and one result such as speed, accuracy, users, or scale.",
        })
    else:
        actions.append({
            "title": "Add a strong projects section",
            "detail": "Include 2-3 role-relevant projects with GitHub links, tools used, and measurable outcomes.",
        })
    if analysis["word_count"] < 250:
        actions.append({
            "title": "Add more role evidence",
            "detail": "Resume looks short. Expand projects, achievements, technical skills, and education details.",
        })
    elif analysis["word_count"] > 900:
        actions.append({
            "title": "Tighten resume length",
            "detail": "Resume may be long for ATS review. Remove repeated bullets and keep the most role-relevant proof.",
        })
    if analysis["contact"]["email"] == "Not detected" or analysis["contact"]["phone"] == "Not detected":
        actions.append({
            "title": "Fix contact header",
            "detail": "Place name, phone, professional email, LinkedIn, and GitHub/portfolio at the top.",
        })
    if analysis["measurable_achievements"] < 2:
        actions.append({
            "title": "Add numbers to prove impact",
            "detail": "Use metrics such as percentage improvement, users, response time, accuracy, revenue, or team size.",
        })
    weak_skills = weak_skill_evidence(analysis)[:4]
    if weak_skills:
        actions.append({
            "title": "Prove listed skills inside bullets",
            "detail": "Mention where you used " + ", ".join(weak_skills) + " in a project, internship, coursework, or deployment.",
        })
    actions.append({
        "title": "Mirror target-role language",
        "detail": "Use exact role keywords naturally in Skills, Projects, and Experience so ATS and recruiters see the fit quickly.",
    })
    return actions[:5]


def improvement_suggestions(analysis, missing_skills):
    suggestions = []
    sections = analysis["sections"]
    if missing_skills:
        suggestions.append("Add or learn missing target-role skills: " + ", ".join(missing_skills[:5]) + ".")
    if not sections["projects"]:
        suggestions.append("Add 2-3 academic or personal projects with tools used and measurable outcomes.")
    if not sections["certifications"]:
        suggestions.append("Add relevant certifications or course completion details.")
    if not sections["experience"]:
        suggestions.append("Add internship, freelance, volunteer, or lab work experience where applicable.")
    if analysis["contact"]["email"] == "Not detected" or analysis["contact"]["phone"] == "Not detected":
        suggestions.append("Include a professional email address and phone number at the top.")
    if analysis["measurable_achievements"] < 2:
        suggestions.append("Add measurable impact in bullets instead of only listing responsibilities.")
    weak_skills = weak_skill_evidence(analysis)
    if weak_skills:
        suggestions.append("Back up listed skills with evidence: " + ", ".join(weak_skills[:5]) + ".")
    suggestions.append("Use clear section headings such as Skills, Education, Projects, Experience, and Certifications.")
    suggestions.append("Add measurable achievements, for example performance improvement, users served, or project accuracy.")
    return suggestions[:7]


def analyze_resume(text, job_role_id=None, job_description="", custom_role_name=""):
    analysis = analyze_text(text)
    match = compare_with_role(text, analysis["detected_skills"], job_role_id, job_description, custom_role_name)
    baseline_resume_score, baseline_components = calculate_resume_score(analysis, match)
    baseline_ats, ats_reasons = ats_score(text, analysis, match["target_skills"])
    gap = build_skill_gap(
        analysis["detected_skills"],
        match["target_skills"],
        match["matched_skills"],
        match["missing_skills"],
    )
    scoring_context = {
        **analysis,
        "resume_score": baseline_resume_score,
        "ats_score": baseline_ats,
        "component_scores": baseline_components,
    }
    ai_feedback = get_ai_resume_feedback(text, scoring_context, match, enabled=True)

    require_ai = os.getenv("REQUIRE_AI_ANALYSIS", "1").strip().lower() not in {"0", "false", "no"}
    if require_ai and (not ai_feedback.get("enabled") or ai_feedback.get("error")):
        reason = ai_feedback.get("error") or "Gemini did not return a valid AI analysis."
        raise RuntimeError(f"Gemini AI analysis failed: {reason}")

    ai_is_ready = ai_feedback.get("enabled") and not ai_feedback.get("error")
    resume_score = ai_feedback.get("resume_score") if ai_is_ready and ai_feedback.get("resume_score") is not None else baseline_resume_score
    ats = ai_feedback.get("ats_score") if ai_is_ready and ai_feedback.get("ats_score") is not None else baseline_ats
    job_match_score = ai_feedback.get("job_match_score") if ai_is_ready and ai_feedback.get("job_match_score") is not None else match["job_match_score"]
    components = ai_feedback.get("component_scores") if ai_is_ready and ai_feedback.get("component_scores") else baseline_components
    explanation = score_explanation(analysis, {**match, "job_match_score": job_match_score}, components)
    report_strengths = ai_feedback.get("strengths") or strengths(analysis, match)
    report_action_plan = ai_feedback.get("action_plan") or action_plan(analysis, match)
    report_ats_reasons = ai_feedback.get("ats_notes") or ats_reasons
    report_improvements = (
        ai_feedback.get("weaknesses")
        or ai_feedback.get("rewrite_suggestions")
        or improvement_suggestions(analysis, match["missing_skills"])
    )

    return {
        **analysis,
        **match,
        "resume_score": resume_score,
        "component_scores": components,
        "score_explanation": explanation,
        "ats_score": ats,
        "ats_reasons": report_ats_reasons,
        "resume_band": score_band(resume_score),
        "ats_band": score_band(ats),
        "job_match_score": job_match_score,
        "job_match_band": score_band(job_match_score),
        "strengths": report_strengths,
        "action_plan": report_action_plan,
        "skill_gap": gap,
        "learning_recommendations": learning_recommendations(match["missing_skills"]),
        "career_recommendations": career_recommendations(analysis["detected_skills"]),
        "improvement_suggestions": report_improvements,
        "ai_feedback": ai_feedback,
    }
