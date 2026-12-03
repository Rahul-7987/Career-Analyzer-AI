import re
from collections import Counter

from models import Skill

SECTION_KEYWORDS = {
    "education": ["education", "degree", "university", "college", "b.tech", "mca", "bca", "graduation"],
    "projects": ["project", "projects", "github", "developed", "implemented"],
    "experience": ["experience", "internship", "worked", "employment", "company"],
    "certifications": ["certification", "certificate", "certified", "course"],
    "achievements": ["achievement", "award", "rank", "hackathon"],
}

ACTION_VERBS = {
    "achieved", "automated", "built", "collaborated", "created", "deployed", "designed",
    "developed", "implemented", "improved", "increased", "integrated", "led", "managed",
    "optimized", "reduced", "solved", "tested",
}

PROOF_SECTIONS = {"projects", "experience"}


def normalize(text):
    return re.sub(r"[^a-z0-9+#.]+", " ", text.lower())


def extract_contact_info(text):
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
    phone = re.search(r"(?:(?:\+91[\s-]?)|0)?[6-9]\d{9}", re.sub(r"[\s-]", "", text))
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    name = lines[0] if lines else "Not detected"
    if len(name.split()) > 5 or "resume" in name.lower():
        name = "Not detected"
    return {
        "name": name,
        "email": email.group(0) if email else "Not detected",
        "phone": phone.group(0) if phone else "Not detected",
    }


def detect_sections(text):
    lowered = text.lower()
    sections = {}
    for section, keywords in SECTION_KEYWORDS.items():
        heading_match = any(
            re.search(rf"(?im)^\s*(?:{re.escape(keyword)}|{re.escape(keyword).title()})\s*:?\s*$", text)
            for keyword in keywords
        )
        keyword_match = any(keyword in lowered for keyword in keywords)
        sections[section] = heading_match or keyword_match
    return sections


def split_resume_lines(text):
    return [line.strip(" \t-•*|") for line in text.splitlines() if line.strip(" \t-•*|")]


def extract_section_text(text):
    lines = text.splitlines()
    section_text = {section: [] for section in SECTION_KEYWORDS}
    current = None
    heading_lookup = {
        keyword: section
        for section, keywords in SECTION_KEYWORDS.items()
        for keyword in keywords
    }

    for raw_line in lines:
        line = raw_line.strip()
        normalized_line = normalize(line).strip()
        matched_heading = None
        for keyword, section in heading_lookup.items():
            if normalized_line == normalize(keyword).strip():
                matched_heading = section
                break
        if matched_heading:
            current = matched_heading
            continue
        if current and line:
            section_text[current].append(line)

    return {section: "\n".join(values).strip() for section, values in section_text.items()}


def extract_skills(text):
    normalized = normalize(text)
    skills = []
    for skill in Skill.query.order_by(Skill.skill_name).all():
        pattern = r"(?<!\w)" + re.escape(skill.skill_name.lower()) + r"(?!\w)"
        if re.search(pattern, normalized):
            skills.append(skill.skill_name)
    return sorted(set(skills))


def skill_evidence_map(text, detected_skills, section_text):
    full_text = normalize(text)
    proof_text = normalize("\n".join(section_text.get(section, "") for section in PROOF_SECTIONS))
    evidence = {}
    for skill in detected_skills:
        normalized_skill = normalize(skill).strip()
        evidence[skill] = {
            "mentioned": bool(re.search(rf"(?<!\w){re.escape(normalized_skill)}(?!\w)", full_text)),
            "proof": bool(proof_text and re.search(rf"(?<!\w){re.escape(normalized_skill)}(?!\w)", proof_text)),
        }
    return evidence


def extract_keywords(text, limit=20):
    words = re.findall(r"[a-zA-Z][a-zA-Z+#.]{2,}", text.lower())
    stopwords = {
        "and", "the", "for", "with", "from", "that", "this", "are", "was", "were", "have",
        "has", "using", "use", "project", "resume", "skills", "experience", "education"
    }
    counts = Counter(word for word in words if word not in stopwords)
    return [word for word, _count in counts.most_common(limit)]


def count_measurable_achievements(text):
    metric_patterns = [
        r"\b\d+(?:\.\d+)?\s?%",
        r"\b\d+\+?\s+(?:users|clients|customers|students|projects|apis|dashboards|reports|pages|modules)\b",
        r"\b(?:increased|reduced|improved|optimized|automated|saved|decreased|boosted)\b",
    ]
    lowered = text.lower()
    return sum(len(re.findall(pattern, lowered)) for pattern in metric_patterns)


def count_action_verbs(text):
    words = set(normalize(text).split())
    return len(words.intersection(ACTION_VERBS))


def extract_links(text):
    links = {
        "linkedin": bool(re.search(r"linkedin\.com", text, re.I)),
        "github": bool(re.search(r"github\.com", text, re.I)),
        "portfolio": bool(re.search(r"https?://|www\.", text, re.I)),
    }
    links["any"] = any(links.values())
    return links


def bullet_quality(text):
    lines = split_resume_lines(text)
    bullet_like = [
        line for line in text.splitlines()
        if re.match(r"^\s*(?:[-*•]|\d+[.)])\s+", line)
    ]
    content_lines = bullet_like or lines
    action_bullets = 0
    metric_bullets = 0
    short_bullets = 0
    long_bullets = 0

    for line in content_lines:
        normalized_line = normalize(line)
        if any(verb in normalized_line.split() for verb in ACTION_VERBS):
            action_bullets += 1
        if count_measurable_achievements(line):
            metric_bullets += 1
        words = line.split()
        if len(words) < 5:
            short_bullets += 1
        if len(words) > 32:
            long_bullets += 1

    return {
        "total": len(content_lines),
        "action_bullets": action_bullets,
        "metric_bullets": metric_bullets,
        "short_bullets": short_bullets,
        "long_bullets": long_bullets,
    }


def quality_flags(analysis):
    flags = []
    sections = analysis["sections"]
    contact = analysis["contact"]
    bullets = analysis["bullet_quality"]

    if contact["email"] == "Not detected" or contact["phone"] == "Not detected":
        flags.append("Contact header is incomplete.")
    if analysis["word_count"] < 250:
        flags.append("Resume is too short for a strong review.")
    elif analysis["word_count"] > 900:
        flags.append("Resume may be too long for fast recruiter screening.")
    if not sections["projects"]:
        flags.append("Project section is missing or not clearly labelled.")
    if not sections["experience"]:
        flags.append("Experience/internship section is missing or not clearly labelled.")
    if analysis["measurable_achievements"] < 2:
        flags.append("Very few measurable outcomes were found.")
    if analysis["links"]["github"] is False and sections["projects"]:
        flags.append("Projects are present but GitHub proof is missing.")
    if bullets["total"] and bullets["metric_bullets"] / max(bullets["total"], 1) < 0.2:
        flags.append("Most bullets do not show numbers, scale, or impact.")
    if bullets["short_bullets"] >= 4:
        flags.append("Several bullets look too short to prove real contribution.")
    return flags[:8]


def analyze_text(text):
    sections = detect_sections(text)
    section_text = extract_section_text(text)
    detected_skills = extract_skills(text)
    analysis = {
        "contact": extract_contact_info(text),
        "sections": sections,
        "section_text": section_text,
        "detected_skills": detected_skills,
        "keywords": extract_keywords(text),
        "measurable_achievements": count_measurable_achievements(text),
        "action_verb_count": count_action_verbs(text),
        "links": extract_links(text),
        "bullet_quality": bullet_quality(text),
        "skill_evidence": skill_evidence_map(text, detected_skills, section_text),
        "word_count": len(text.split()),
    }
    analysis["quality_flags"] = quality_flags(analysis)
    return analysis
