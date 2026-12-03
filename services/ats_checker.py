import re

from services.nlp_analyzer import normalize


def ats_score(text, analysis, target_keywords):
    sections = analysis["sections"]
    contact = analysis["contact"]
    reasons = []
    score = 0

    section_score = (
        (5 if sections["education"] else 0)
        + (6 if sections["projects"] else 0)
        + (6 if sections["experience"] else 0)
        + (2 if sections["certifications"] else 0)
        + (1 if sections["achievements"] else 0)
    )
    score += section_score
    reasons.append(f"{round(section_score)}/20 for ATS-readable resume sections.")

    contact_score = 12 if contact["email"] != "Not detected" and contact["phone"] != "Not detected" else 6 if contact["email"] != "Not detected" or contact["phone"] != "Not detected" else 0
    score += contact_score
    reasons.append("Email and phone are parseable." if contact_score == 12 else "Email or phone number is missing.")

    skill_count = len(analysis["detected_skills"])
    proof_skill_count = sum(1 for item in analysis.get("skill_evidence", {}).values() if item.get("proof"))
    normalized_text = f" {normalize(text)} "
    normalized_targets = [normalize(kw).strip() for kw in target_keywords if normalize(kw).strip()]
    keyword_matches = len([kw for kw in normalized_targets if f" {kw} " in normalized_text])
    target_coverage = keyword_matches / max(len(normalized_targets), 1)
    skill_score = min(skill_count * 0.8, 5) + min(proof_skill_count * 1.2, 6) + min(target_coverage * 14, 14)
    score += skill_score
    reasons.append(f"{keyword_matches}/{len(normalized_targets)} target-role keywords matched; {proof_skill_count} skills have project/experience proof.")

    word_count = analysis["word_count"]
    length_score = 12 if 350 <= word_count <= 850 else 8 if 250 <= word_count <= 1000 else 3
    score += length_score
    reasons.append("Resume length is suitable for ATS parsing." if length_score == 12 else "Resume may be too short or too long.")

    special_ratio = len(re.findall(r"[^a-zA-Z0-9\s@.+#,/()%-]", text)) / max(len(text), 1)
    format_score = 11 if special_ratio < 0.025 else 7 if special_ratio < 0.05 else 3
    score += format_score
    reasons.append("Formatting appears ATS-friendly." if format_score >= 7 else "Too many unusual symbols may reduce readability.")

    achievement_score = min(analysis["measurable_achievements"] * 3, 8)
    score += achievement_score
    reasons.append(f"{analysis['measurable_achievements']} measurable impact signals detected.")

    caps = [94]
    if target_keywords and target_coverage < 0.4:
        caps.append(74)
    if target_keywords and target_coverage < 0.25:
        caps.append(62)
    if word_count < 250:
        caps.append(65)
    if not sections["projects"] and not sections["experience"]:
        caps.append(70)
    if contact_score < 12:
        caps.append(78)
    if analysis["measurable_achievements"] == 0:
        caps.append(82)
    if proof_skill_count < 3:
        caps.append(76)

    return max(5, min(round(score), min(caps))), reasons
