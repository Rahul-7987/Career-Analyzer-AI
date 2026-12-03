from models import JobRole, JobRoleSkill, Skill, User, db

SKILLS = {
    "Programming": ["Python", "Java", "C++", "JavaScript", "HTML", "CSS", "SQL", "PHP"],
    "Framework": ["Flask", "Django", "React", "Spring Boot", "Bootstrap", "Node.js"],
    "Tools": ["Git", "Docker", "AWS", "Linux", "Excel", "Power BI", "Tableau"],
    "AI/Data": ["Machine Learning", "Data Analysis", "Pandas", "NumPy", "Statistics", "Data Visualization"],
    "Concepts": ["REST API", "OOP", "DBMS", "DSA"],
}

ROLES = {
    "Python Developer": {
        "description": "Build backend applications and APIs using Python frameworks and databases.",
        "required": ["Python", "SQL", "Git", "Flask", "REST API"],
        "preferred": ["Django", "Docker", "AWS", "Linux"],
    },
    "Java Developer": {
        "description": "Develop enterprise applications using Java, Spring Boot, SQL, and API concepts.",
        "required": ["Java", "SQL", "Git", "Spring Boot", "OOP"],
        "preferred": ["Docker", "AWS", "REST API"],
    },
    "Full Stack Developer": {
        "description": "Create frontend and backend web applications with database integration.",
        "required": ["HTML", "CSS", "JavaScript", "SQL", "Git", "REST API"],
        "preferred": ["React", "Flask", "Node.js", "Docker"],
    },
    "Frontend Developer": {
        "description": "Build responsive user interfaces using HTML, CSS, JavaScript, and frontend frameworks.",
        "required": ["HTML", "CSS", "JavaScript", "Git"],
        "preferred": ["React", "Bootstrap"],
    },
    "Backend Developer": {
        "description": "Build server-side logic, APIs, database models, and secure web services.",
        "required": ["Python", "SQL", "Git", "REST API", "DBMS"],
        "preferred": ["Flask", "Django", "Docker", "AWS"],
    },
    "Data Analyst": {
        "description": "Analyze data, create reports, and build dashboards for business insights.",
        "required": ["SQL", "Excel", "Python", "Data Analysis", "Statistics"],
        "preferred": ["Pandas", "Power BI", "Tableau", "Data Visualization"],
    },
    "Data Scientist": {
        "description": "Apply statistics, machine learning, and data processing to solve analytical problems.",
        "required": ["Python", "Statistics", "Machine Learning", "Pandas", "SQL"],
        "preferred": ["NumPy", "Data Visualization", "Tableau"],
    },
    "Machine Learning Engineer": {
        "description": "Develop machine learning workflows and deploy ML-powered applications.",
        "required": ["Python", "Machine Learning", "Pandas", "NumPy", "Git"],
        "preferred": ["Docker", "AWS", "REST API"],
    },
    "Software Developer": {
        "description": "Design, code, test, and maintain software applications using programming fundamentals.",
        "required": ["Java", "Python", "SQL", "Git", "DSA", "OOP"],
        "preferred": ["REST API", "Docker"],
    },
    "Web Developer": {
        "description": "Create dynamic web applications using frontend, backend, and database technologies.",
        "required": ["HTML", "CSS", "JavaScript", "SQL", "Git"],
        "preferred": ["Bootstrap", "Flask", "PHP"],
    },
}


def seed_defaults():
    for category, names in SKILLS.items():
        for name in names:
            if not Skill.query.filter_by(skill_name=name).first():
                db.session.add(Skill(skill_name=name, category=category))
    db.session.flush()

    for role_name, data in ROLES.items():
        role = JobRole.query.filter_by(role_name=role_name).first()
        if not role:
            role = JobRole(role_name=role_name, description=data["description"])
            db.session.add(role)
            db.session.flush()
            for skill_type in ("required", "preferred"):
                for skill_name in data[skill_type]:
                    skill = Skill.query.filter_by(skill_name=skill_name).first()
                    db.session.add(JobRoleSkill(job_role_id=role.id, skill_id=skill.id, skill_type=skill_type))

    admin = User.query.filter_by(email="admin@example.com").first()
    if not admin:
        admin = User(name="Admin", email="admin@example.com", is_admin=True)
        admin.set_password("admin123")
        db.session.add(admin)

    db.session.commit()
