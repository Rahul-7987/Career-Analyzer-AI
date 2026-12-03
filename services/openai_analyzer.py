import json
import os


AI_REPORT_DEFAULT = {
    "enabled": False,
    "resume_score": None,
    "ats_score": None,
    "job_match_score": None,
    "component_scores": {},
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
    "error": "",
}


def _fallback_feedback(reason):
    report = dict(AI_REPORT_DEFAULT)
    report["error"] = reason
    return report


def _clean_list(value, limit=5):
    if not isinstance(value, list):
        return []
    cleaned = []
    for item in value:
        if isinstance(item, str) and item.strip():
            cleaned.append(item.strip())
        elif isinstance(item, dict):
            title = str(item.get("title", "")).strip()
            detail = str(item.get("detail", "")).strip()
            if title and detail:
                cleaned.append(f"{title}: {detail}")
            elif title:
                cleaned.append(title)
            elif detail:
                cleaned.append(detail)
        if len(cleaned) >= limit:
            break
    return cleaned


def _clean_action_plan(value, limit=5):
    cleaned = []
    for item in value if isinstance(value, list) else []:
        if isinstance(item, dict):
            title = str(item.get("title", "")).strip()
            detail = str(item.get("detail", "")).strip()
            if title and detail:
                cleaned.append({"title": title, "detail": detail})
            elif title:
                cleaned.append({"title": title, "detail": title})
        elif isinstance(item, str) and item.strip():
            cleaned.append({"title": item.strip(), "detail": item.strip()})
        if len(cleaned) >= limit:
            break
    return cleaned


def _clean_score(value):
    try:
        return max(0, min(100, round(float(value))))
    except (TypeError, ValueError):
        return None


def _clean_component_scores(value):
    if not isinstance(value, dict):
        return {}
    cleaned = {}
    for key, score in value.items():
        label = str(key).strip()
        clean_score = _clean_score(score)
        if label and clean_score is not None:
            cleaned[label] = clean_score
    return cleaned


def _parse_json_response(text):
    if not text:
        return {}
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        text = text[start : end + 1]
    return json.loads(text)


def _friendly_openai_error(exc):
    message = str(exc)
    lowered = message.lower()
    if "insufficient_quota" in lowered or "quota" in lowered or "rate limit" in lowered:
        return "OpenAI quota or billing limit reached. Check your OpenAI billing/credits, then try again."
    if "invalid_api_key" in lowered or "incorrect api key" in lowered or "unauthorized" in lowered:
        return "OpenAI API key is invalid. Update OPENAI_API_KEY in .env, then restart the app."
    return message


def _selected_ai_provider():
    provider = os.getenv("AI_PROVIDER", "auto").strip().lower()
    if provider in {"openai", "gemini"}:
        return provider
    if os.getenv("GEMINI_API_KEY", "").strip():
        return "gemini"
    return "openai"


def _friendly_gemini_error(exc):
    message = str(exc)
    lowered = message.lower()
    if "api_key" in lowered or "permission" in lowered or "unauthenticated" in lowered:
        return "Gemini API key is invalid or not allowed. Update GEMINI_API_KEY in .env, then restart the app."
    if "quota" in lowered or "rate limit" in lowered or "resource exhausted" in lowered:
        return "Gemini API quota or billing limit reached. Check your Google AI Studio/Cloud quota, then try again."
    return message


def _create_json_response(client, model, prompt):
    try:
        return client.responses.create(
            model=model,
            input=prompt,
            text={"format": {"type": "json_object"}},
            temperature=0.2,
        )
    except TypeError:
        return client.responses.create(
            model=model,
            input=prompt,
            temperature=0.2,
        )


def _create_gemini_json_response(prompt):
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        return _fallback_feedback("Gemini support is not installed. Run pip install -r requirements.txt to enable AI feedback.")

    model = os.getenv("GEMINI_MODEL", "gemini-3.6-flash").strip() or "gemini-3.6-flash"
    try:
        client = genai.Client(api_key=os.getenv("GEMINI_API_KEY", "").strip())
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                response_mime_type="application/json",
            ),
        )
        return response.text
    except Exception as exc:
        raise RuntimeError(_friendly_gemini_error(exc)) from exc


def get_ai_resume_feedback(resume_text, analysis, match, enabled=True):
    if not enabled:
        return _fallback_feedback("AI analysis was skipped by the backend.")

    resume_excerpt = resume_text[:6000]
    prompt = f"""
You are a strict resume reviewer, ATS analyst, and technical recruiter for Indian college students and early-career candidates.
Return only valid JSON. Give a real evidence-based review, not motivational/generic feedback.

Rules:
- Use only facts visible in the resume text and the scoring context below.
- Do not invent degrees, companies, marks, project names, dates, links, or achievements.
- If a skill is listed but there is no project/experience proof, mark it as weak evidence.
- If the resume is short, generic, missing metrics, or missing target-role skills, say that clearly.
- Keep strengths honest; do not list more strengths than the resume actually proves.
- Rewrite suggestions must be truthful templates the candidate can adapt, not fake results.
- Overall assessment should explain why the current score is high, medium, or low.

Target role: {match.get("target_name", "General role")}
Resume score: {analysis.get("resume_score", "N/A")}
ATS score: {analysis.get("ats_score", "N/A")}
Job match score: {match.get("job_match_score", "N/A")}
Detected skills: {", ".join(analysis.get("detected_skills", [])[:20]) or "None"}
Matched skills: {", ".join(match.get("matched_skills", [])[:20]) or "None"}
Missing skills: {", ".join(match.get("missing_skills", [])[:20]) or "None"}
Resume word count: {analysis.get("word_count", "N/A")}
Measurable achievement signals: {analysis.get("measurable_achievements", "N/A")}
Score components: {json.dumps(analysis.get("component_scores", {}))}
Quality flags: {json.dumps(analysis.get("quality_flags", []))}
Bullet quality: {json.dumps(analysis.get("bullet_quality", {}))}
Links detected: {json.dumps(analysis.get("links", {}))}
Skill evidence: {json.dumps(analysis.get("skill_evidence", {}))}

JSON shape:
{{
  "resume_score": 0-100,
  "ats_score": 0-100,
  "job_match_score": 0-100,
  "component_scores": {{
    "Contact information": 0-10,
    "Resume length": 0-10,
    "Resume structure": 0-15,
    "Skills": 0-15,
    "Role fit": 0-25,
    "Achievements": 0-10,
    "Keywords": 0-10,
    "Delivery proof": 0-5
  }},
  "summary": "2 sentence evidence-based review with the biggest reason for the score",
  "overall_assessment": "short final verdict with score justification",
  "strengths": ["specific strength directly visible in resume text", "..."],
  "weaknesses": ["specific weakness, missing proof, or weak target-role evidence", "..."],
  "ats_notes": ["specific ATS readability, section, keyword, or parsing note", "..."],
  "action_plan": [
    {{"title": "highest priority fix", "detail": "what exact section/bullet/keyword evidence to add and why it matters"}}
  ],
  "rewrite_suggestions": ["truthful bullet template based on existing resume evidence or a section improvement", "..."],
  "role_fit_notes": ["target-role fit observation tied to matched/missing skills", "..."],
  "keyword_recommendations": ["keyword or phrase to add only if truthful", "..."],
  "interview_questions": ["interview question based on a resume project, skill, or missing proof", "..."]
}}

Resume text:
{resume_excerpt}
""".strip()

    try:
        if _selected_ai_provider() == "gemini":
            if not os.getenv("GEMINI_API_KEY", "").strip():
                return _fallback_feedback("Add GEMINI_API_KEY in .env to enable Gemini AI feedback.")
            parsed = _parse_json_response(_create_gemini_json_response(prompt))
        else:
            api_key = os.getenv("OPENAI_API_KEY", "").strip()
            if not api_key:
                return _fallback_feedback("Add OPENAI_API_KEY in .env to enable AI feedback.")
            try:
                from openai import OpenAI
            except ImportError:
                return _fallback_feedback("Install dependencies with pip install -r requirements.txt to enable AI feedback.")

            model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
            client = OpenAI(api_key=api_key, timeout=float(os.getenv("AI_FEEDBACK_TIMEOUT_SECONDS", "45")))
            response = _create_json_response(client, model, prompt)
            parsed = _parse_json_response(response.output_text)
    except Exception as exc:
        if _selected_ai_provider() == "gemini":
            return _fallback_feedback(f"AI feedback unavailable: {_friendly_gemini_error(exc)}")
        return _fallback_feedback(f"AI feedback unavailable: {_friendly_openai_error(exc)}")

    report = {
        "enabled": True,
        "resume_score": _clean_score(parsed.get("resume_score")),
        "ats_score": _clean_score(parsed.get("ats_score")),
        "job_match_score": _clean_score(parsed.get("job_match_score")),
        "component_scores": _clean_component_scores(parsed.get("component_scores")),
        "summary": str(parsed.get("summary", "")).strip(),
        "overall_assessment": str(parsed.get("overall_assessment", "")).strip(),
        "strengths": _clean_list(parsed.get("strengths"), limit=5),
        "weaknesses": _clean_list(parsed.get("weaknesses"), limit=5),
        "ats_notes": _clean_list(parsed.get("ats_notes"), limit=5),
        "action_plan": _clean_action_plan(parsed.get("action_plan"), limit=5),
        "rewrite_suggestions": _clean_list(parsed.get("rewrite_suggestions"), limit=6),
        "role_fit_notes": _clean_list(parsed.get("role_fit_notes"), limit=5),
        "keyword_recommendations": _clean_list(parsed.get("keyword_recommendations"), limit=8),
        "interview_questions": _clean_list(parsed.get("interview_questions"), limit=5),
        "error": "",
    }
    if not report["summary"]:
        report["summary"] = "AI reviewed the resume, but did not return a summary."
    return report
