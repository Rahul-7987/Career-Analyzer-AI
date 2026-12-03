def build_skill_gap(resume_skills, target_skills, matched_skills, missing_skills):
    resume_set = set(resume_skills)
    matched_set = set(matched_skills)
    missing_set = set(missing_skills)
    report = []
    for skill in sorted(set(target_skills)):
        if skill in matched_set:
            level = "Strong"
            priority = "Maintain"
        elif skill in resume_set:
            level = "Moderate"
            priority = "Practice"
        elif skill in missing_set:
            level = "Missing"
            priority = "High Priority"
        else:
            level = "Beginner"
            priority = "Medium Priority"
        report.append({"skill": skill, "level": level, "priority": priority})
    return report
