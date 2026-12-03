# AI-Powered Resume & Career Gap Analyzer

MCA 3rd-semester minor project built with Flask, MySQL-ready SQLAlchemy models, PDF/image resume parsing, Gemini AI scoring, ATS compatibility estimation, job matching, skill-gap analysis, career recommendations, and a responsive Bootstrap/Chart.js dashboard.

## Architecture

The project is split into simple modules that are easy to explain in a viva:

- `app.py` creates the Flask app, registers routes, creates tables, and seeds demo data.
- `models/` contains database tables and relationships for users, resumes, skills, job roles, analysis results, and recommendations.
- `routes/` contains authentication, user dashboard/upload/analysis pages, and admin pages.
- `services/resume_parser.py` extracts text from PDF/DOCX/TXT files and uses Gemini OCR for scanned PDFs or resume images.
- `services/nlp_analyzer.py` extracts contact details, sections, keywords, and configured skills.
- `services/ats_checker.py` provides local guardrail signals for Gemini AI scoring.
- `services/job_matcher.py` compares resume skills with role/JD skills using dictionary matching plus cosine similarity.
- `services/skill_gap.py` categorizes target skills as strong, moderate, beginner, or missing.
- `services/recommender.py` produces learning suggestions and role recommendations from predefined mappings.
- `templates/` and `static/` build the responsive UI and charts.

## Development Approach

The system uses practical, explainable NLP plus Gemini AI analysis. A resume file is converted to text, cleaned, and analyzed with rule-based extraction. If a PDF is scanned or the user uploads a resume image, the parser can use Gemini OCR to extract readable resume text from page images. Skills are matched against a configurable database. Job matching uses two signals: exact skill overlap and cosine similarity between resume text and role/JD text. Gemini generates the final resume score, ATS estimate, job match score, and candidate-facing resume report, including strengths, weaknesses, ATS notes, action plan, rewrite suggestions, role-fit notes, keywords, and interview questions. With `REQUIRE_AI_ANALYSIS=1`, analysis fails clearly if Gemini is unavailable instead of silently using local fallback scores. To use scikit-learn TF-IDF similarity, set `USE_SKLEARN=1` in `.env`.

The deeper analysis also checks whether skills are backed by project or experience evidence, whether bullets use action verbs, whether measurable outcomes are present, whether GitHub/LinkedIn/portfolio links are available, and which quality risks capped the score. This makes the report stricter than a basic keyword counter.

## Local Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python app.py
```

Open `http://127.0.0.1:5000`.

By default the project runs in SQLite demo mode. To use MySQL, create a database and set this in `.env`:

```env
DATABASE_URL=mysql+pymysql://root:password@localhost/resume_analyzer
```

Optional scikit-learn TF-IDF matching:

```env
USE_SKLEARN=1
```

Gemini-powered OCR and resume report:

```env
AI_PROVIDER=gemini
REQUIRE_AI_ANALYSIS=1
GEMINI_API_KEY=your_google_ai_studio_key_here
GEMINI_MODEL=gemini-3.6-flash
GEMINI_OCR_MODEL=gemini-3.6-flash
OPENAI_OCR_MAX_PAGES=4
AI_FEEDBACK_TIMEOUT_SECONDS=45
```

Keep API keys only in `.env`. `run.bat` forces Gemini mode and validates `GEMINI_API_KEY` before starting the app.

You can also inspect the full MySQL schema in `database/schema_mysql.sql`.

## Demo Accounts

- Admin email: `admin@example.com`
- Admin password: `admin123`

Create normal users from the Register page.

## Main Workflow

1. Register or log in.
2. Upload a PDF, DOCX, TXT, JPG, PNG, or WEBP resume. Scanned PDFs and images are supported when an AI provider key is configured.
3. Select a target job role or paste a job description.
4. The system extracts text and detects contact details, sections, keywords, and skills.
5. OpenAI or Gemini generates the Resume Score, estimated ATS Score, Job Match Score, and detailed AI Resume Report.
6. If the AI provider is unavailable, the app falls back to local guardrail scoring and shows the provider error in the report.
7. Results appear in cards, tables, badges, and Chart.js charts.

## Scoring

AI scoring is guided by:

- Contact information: 8
- Resume length: 8
- Resume structure: 16
- Skills with project/experience evidence: 16
- Target role fit: 24
- Measurable achievements: 12
- Keywords: 8
- Delivery proof through projects or experience: 8

The AI reviews the extracted resume text plus these guardrail signals, then returns the final Resume Score, ATS estimate, Job Match Score, score breakdown, strengths, weaknesses, ATS notes, action plan, rewrite suggestions, role-fit notes, keywords, and interview questions.

ATS Score is an AI estimate guided by ATS-readable sections, parseable contact details, target-role keyword coverage, resume length, formatting indicators, and measurable impact. It does not guarantee real ATS acceptance.

## Testing Ideas

- Upload a valid PDF with skills and sections.
- Upload a resume image and confirm AI OCR extracts readable resume text.
- Upload an unsupported file and confirm validation.
- Upload a scanned PDF and confirm AI OCR extracts readable resume text.
- Try logging out and accessing another user's analysis URL.
- Add skills and roles from Admin Dashboard.

## Documentation Topics

Use these headings in the final college report:

- Abstract
- Introduction
- Problem Statement
- Objectives
- Existing System
- Proposed System
- Scope
- Functional and Non-functional Requirements
- Software and Hardware Requirements
- System Architecture
- Use Case Diagram, DFD, ER Diagram
- Database Design
- Module Description
- AI/NLP Methodology
- Algorithms
- Screenshots
- Testing
- Results
- Limitations
- Future Scope
- Conclusion
- References

## Future Scope

- Multilingual analysis
- Advanced semantic matching
- Job portal integration
- Personalized learning paths
- Resume template generation
- Interview preparation from resume content
- More advanced ML models
