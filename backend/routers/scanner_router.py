from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
import json, re, os
from database import get_db
from models import User, AtsScan
from auth import get_current_user, get_optional_user

router = APIRouter(prefix="/api/scanner", tags=["scanner"])

# =====================================================================
# ATS SYSTEM DETECTION
# =====================================================================

ATS_PATTERNS = {
    "workday": ["workday.com", "myworkdayjobs.com", "wd1.myworkdayjobs", 
                "wd3.myworkdayjobs", "wd5.myworkdayjobs"],
    "greenhouse": ["greenhouse.io", "boards.greenhouse.io", "grnh.se"],
    "lever": ["lever.co", "jobs.lever.co"],
    "taleo": ["taleo.net", "oracle.com/taleo", "tbe.taleo.net"],
    "icims": ["icims.com", "careers.icims.com"],
    "bamboohr": ["bamboohr.com", "app.bamboohr.com"],
    "smartrecruiters": ["smartrecruiters.com", "jobs.smartrecruiters.com"],
    "jobvite": ["jobvite.com", "hire.jobvite.com"],
    "workable": ["workable.com", "apply.workable.com"],
    "ashby": ["ashbyhq.com", "jobs.ashbyhq.com"],
}

ATS_DESCRIPTIONS = {
    "workday": "Workday ATS — Used by Fortune 500 companies (Apple, Google, Netflix). Strict formatting rules.",
    "greenhouse": "Greenhouse ATS — Used by tech companies (Airbnb, Stripe, Figma). Good parser, allows modern formatting.",
    "lever": "Lever ATS — Used by startups and scaleups (OpenAI, Notion). Favors LinkedIn-style formatting.",
    "taleo": "Taleo (Oracle) ATS — Used by large enterprises (Goldman Sachs, GE). Most problematic parser — strict rules.",
    "icims": "iCIMS ATS — Used by large enterprises. Sensitive to fonts and special characters.",
    "bamboohr": "BambooHR ATS — Used by mid-size companies. Forgiving parser, standard formatting works well.",
    "smartrecruiters": "SmartRecruiters — Modern ATS with semantic NLP matching. Integrates with Google for Jobs.",
    "jobvite": "Jobvite ATS — Used by mid-market companies. Tracks keyword density — stuffing is penalized.",
    "workable": "Workable ATS — Popular with SMBs. Good semantic matching, forgiving of minor formatting issues.",
    "ashby": "Ashby ATS — Used by modern tech startups. Excellent parser, best formatting flexibility.",
    "universal": "Universal ATS Rules — Optimizing for the strictest ATS standards (safe for all systems).",
}

def detect_ats_from_url(url: str) -> str:
    if not url:
        return "universal"
    url_lower = url.lower()
    for ats_name, patterns in ATS_PATTERNS.items():
        for pattern in patterns:
            if pattern in url_lower:
                return ats_name
    return "universal"

# =====================================================================
# KEYWORD EXTRACTION ENGINE (No external API needed for this)
# =====================================================================

# Comprehensive tech skills database
TECH_SKILLS = {
    "programming": ["python", "javascript", "typescript", "java", "c++", "c#", "go", 
                   "rust", "ruby", "php", "swift", "kotlin", "scala", "r", "matlab",
                   "perl", "bash", "powershell", "dart", "elixir", "clojure"],
    "frontend": ["react", "react.js", "next.js", "vue", "vue.js", "angular", "svelte",
                "html", "css", "tailwind", "sass", "webpack", "vite", "redux",
                "graphql", "rest api", "restful", "typescript", "javascript"],
    "backend": ["node.js", "fastapi", "django", "flask", "express", "spring boot",
               "rails", "laravel", "fastify", "nestjs", "postgresql", "mysql",
               "mongodb", "redis", "elasticsearch", "rabbitmq", "kafka"],
    "cloud": ["aws", "azure", "gcp", "google cloud", "docker", "kubernetes",
             "terraform", "ansible", "ci/cd", "jenkins", "github actions",
             "cloudformation", "lambda", "ec2", "s3", "rds"],
    "data": ["sql", "pandas", "numpy", "tensorflow", "pytorch", "scikit-learn",
            "spark", "hadoop", "tableau", "power bi", "dbt", "airflow",
            "machine learning", "deep learning", "nlp", "computer vision"],
    "soft_skills": ["leadership", "communication", "teamwork", "problem-solving",
                   "collaboration", "project management", "agile", "scrum",
                   "cross-functional", "stakeholder management", "mentoring"],
    "tools": ["git", "github", "gitlab", "jira", "confluence", "notion",
             "figma", "postman", "vs code", "intellij", "xcode"],
}

# Flatten all skills into a searchable list
ALL_SKILLS = []
SKILL_CATEGORIES = {}
for category, skills in TECH_SKILLS.items():
    for skill in skills:
        ALL_SKILLS.append(skill.lower())
        SKILL_CATEGORIES[skill.lower()] = category

# Skill graph — related skills inference
SKILL_GRAPH = {
    "react": ["typescript", "redux", "next.js", "graphql", "rest api", "html", "css"],
    "react.js": ["typescript", "redux", "next.js", "graphql", "rest api"],
    "python": ["pandas", "numpy", "sql", "django", "fastapi", "machine learning"],
    "machine learning": ["python", "tensorflow", "pytorch", "scikit-learn", "sql", "pandas"],
    "node.js": ["javascript", "typescript", "express", "rest api", "mongodb", "postgresql"],
    "aws": ["docker", "kubernetes", "terraform", "ci/cd", "linux", "python"],
    "docker": ["kubernetes", "linux", "aws", "ci/cd", "bash"],
    "postgresql": ["sql", "python", "redis", "docker"],
    "kubernetes": ["docker", "aws", "terraform", "linux", "ci/cd"],
    "django": ["python", "postgresql", "rest api", "html", "css"],
    "java": ["spring boot", "sql", "maven", "git", "aws"],
    "typescript": ["javascript", "react", "node.js", "git"],
    "sql": ["postgresql", "mysql", "python", "data analysis"],
    "tensorflow": ["python", "machine learning", "numpy", "pandas", "deep learning"],
    "pytorch": ["python", "machine learning", "numpy", "pandas", "deep learning"],
    "data analysis": ["sql", "python", "pandas", "excel", "tableau"],
    "agile": ["scrum", "jira", "project management", "kanban"],
    "leadership": ["project management", "communication", "stakeholder management"],
}

def extract_keywords_from_text(text: str) -> dict:
    text_lower = text.lower()
    found = {}
    
    for category, skills in TECH_SKILLS.items():
        found_in_category = []
        for skill in skills:
            pattern = r'\b' + re.escape(skill.lower()) + r'\b'
            if re.search(pattern, text_lower):
                found_in_category.append(skill)
        if found_in_category:
            found[category] = found_in_category
    
    return found

def infer_skill_suggestions(resume_skills: list, job_skills: list) -> list:
    suggestions = []
    all_resume_skills = [s.lower() for s in resume_skills]
    all_job_skills = [s.lower() for s in job_skills]
    
    for skill in all_resume_skills:
        related = SKILL_GRAPH.get(skill, [])
        for related_skill in related:
            if (related_skill not in all_resume_skills and 
                related_skill in all_job_skills and
                related_skill not in suggestions):
                suggestions.append(related_skill)
    
    return suggestions[:8]

def check_formatting_issues(resume_text: str, ats_system: str) -> list:
    issues = []
    text_lower = resume_text.lower()
    
    if len(resume_text) < 200:
        issues.append({
            "type": "content",
            "severity": "high",
            "issue": "Resume is very short",
            "fix": "Add more detail to your work experience and skills sections"
        })
    
    if len(resume_text) > 8000:
        issues.append({
            "type": "length",
            "severity": "medium", 
            "issue": "Resume may be too long",
            "fix": "For most roles, keep your resume to 1-2 pages (roughly 3,000-6,000 characters)"
        })
    
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    if not re.search(email_pattern, resume_text):
        issues.append({
            "type": "contact",
            "severity": "high",
            "issue": "No email address detected",
            "fix": "Add your email address to the contact section"
        })
    
    standard_headers = ["experience", "education", "skills"]
    missing_headers = []
    for header in standard_headers:
        if header not in text_lower:
            missing_headers.append(header.title())
    
    if missing_headers:
        issues.append({
            "type": "structure",
            "severity": "high",
            "issue": f"Missing standard section headers: {', '.join(missing_headers)}",
            "fix": f"Add sections titled exactly: {', '.join(missing_headers)}. ATS systems look for these exact words."
        })
    
    year_pattern = r'\b(19|20)\d{2}\b'
    years_found = re.findall(year_pattern, resume_text)
    if len(years_found) < 2:
        issues.append({
            "type": "dates",
            "severity": "medium",
            "issue": "Few or no dates detected in work history",
            "fix": "Add start and end dates (Month Year format) to all work experience entries"
        })
    
    number_pattern = r'\b\d+[%$KkMm]?\b'
    numbers_found = re.findall(number_pattern, resume_text)
    if len(numbers_found) < 3:
        issues.append({
            "type": "impact",
            "severity": "medium",
            "issue": "Few quantified achievements found",
            "fix": "Add specific numbers and metrics: 'Increased revenue by 34%' beats 'Increased revenue significantly'"
        })
    
    if ats_system in ["workday", "taleo", "icims"]:
        special_chars = ["•", "→", "◆", "▪", "✓", "✗", "►"]
        found_special = [c for c in special_chars if c in resume_text]
        if found_special:
            issues.append({
                "type": "formatting",
                "severity": "medium" if ats_system == "workday" else "high",
                "issue": f"Special characters found that {ats_system.title()} may misread: {' '.join(found_special)}",
                "fix": "Replace special bullets with standard hyphens (-) or asterisks (*)"
            })
    
    if ats_system == "taleo":
        if not any(h in text_lower for h in ["work experience", "professional experience", "experience"]):
            issues.append({
                "type": "structure",
                "severity": "high",
                "issue": "Taleo requires section titled 'Work Experience' or 'Experience'",
                "fix": "Rename your experience section to exactly 'Work Experience'"
            })
    
    return issues

def calculate_ats_score(
    resume_keywords: dict,
    jd_keywords: dict, 
    resume_text: str,
    jd_text: str,
    ats_system: str,
    formatting_issues: list
) -> dict:
    scores = {}
    
    all_jd_skills = []
    for skills in jd_keywords.values():
        all_jd_skills.extend(skills)
    
    all_resume_skills = []
    for skills in resume_keywords.values():
        all_resume_skills.extend(skills)
    
    all_resume_lower = [s.lower() for s in all_resume_skills]
    all_jd_lower = [s.lower() for s in all_jd_skills]
    
    matched = [s for s in all_jd_lower if s in all_resume_lower]
    missing = [s for s in all_jd_lower if s not in all_resume_lower]
    
    keyword_score = 0
    if all_jd_lower:
        match_ratio = len(matched) / len(all_jd_lower)
        keyword_score = min(40, int(match_ratio * 40))
    else:
        keyword_score = 20
    
    scores["keyword_match"] = {
        "score": keyword_score, 
        "max": 40,
        "label": "Keyword Match",
        "matched_keywords": matched[:20],
        "missing_keywords": missing[:20],
    }
    
    title_score = 0
    common_titles = ["engineer", "developer", "manager", "analyst", "designer",
                    "scientist", "architect", "lead", "director", "specialist",
                    "coordinator", "consultant", "administrator"]
    
    jd_lower = jd_text.lower()
    resume_lower = resume_text.lower()
    
    title_matches = 0
    for title in common_titles:
        if title in jd_lower and title in resume_lower:
            title_matches += 1
    
    if title_matches >= 2:
        title_score = 20
    elif title_matches == 1:
        title_score = 12
    else:
        title_score = 5
    
    scores["job_title"] = {
        "score": title_score,
        "max": 20,
        "label": "Job Title Match"
    }
    
    high_severity = sum(1 for i in formatting_issues if i.get("severity") == "high")
    medium_severity = sum(1 for i in formatting_issues if i.get("severity") == "medium")
    
    formatting_score = 15 - (high_severity * 4) - (medium_severity * 2)
    formatting_score = max(0, formatting_score)
    
    scores["formatting"] = {
        "score": formatting_score,
        "max": 15,
        "label": "ATS Formatting"
    }
    
    edu_keywords = ["bachelor", "master", "phd", "mba", "degree", "b.s.", "m.s.", 
                   "b.a.", "m.a.", "bs", "ms", "ba", "ma", "doctorate"]
    
    jd_has_edu_req = any(k in jd_lower for k in edu_keywords)
    resume_has_edu = any(k in resume_lower for k in edu_keywords)
    
    if jd_has_edu_req and resume_has_edu:
        edu_score = 10
    elif not jd_has_edu_req:
        edu_score = 10
    elif resume_has_edu:
        edu_score = 7
    else:
        edu_score = 2
    
    scores["education"] = {
        "score": edu_score,
        "max": 10,
        "label": "Education Match"
    }
    
    year_pattern = r'\b(19|20)\d{2}\b'
    resume_years = re.findall(year_pattern, resume_text)
    
    exp_score = 5
    if len(resume_years) >= 4:
        exp_score = 15
    elif len(resume_years) >= 2:
        exp_score = 10
    elif len(resume_years) >= 1:
        exp_score = 7
    
    yoe_pattern = r'(\d+)\+?\s*years?\s*(of\s*)?(experience|exp)'
    jd_yoe_match = re.search(yoe_pattern, jd_lower)
    if jd_yoe_match:
        required_years = int(jd_yoe_match.group(1))
        if resume_years:
            resume_year_ints = [int(y) for y in resume_years]
            year_span = max(resume_year_ints) - min(resume_year_ints)
            if year_span >= required_years:
                exp_score = min(15, exp_score + 3)
    
    scores["experience"] = {
        "score": exp_score,
        "max": 15,
        "label": "Experience Match"
    }
    
    total = sum(s["score"] for s in scores.values())
    total = max(5, min(100, total))
    
    if ats_system == "taleo" and high_severity > 0:
        total = max(5, total - 10)
    
    return {
        "total": total,
        "breakdown": scores,
        "matched_keywords": matched,
        "missing_keywords": missing,
    }

async def enhance_keywords_with_ai(
    resume_text: str, 
    jd_text: str, 
    ats_system: str
) -> dict:
    api_key = os.getenv("OPENAI_API_KEY", "")
    
    if not api_key or api_key == "placeholder":
        return {
            "resume_keywords": extract_keywords_from_text(resume_text),
            "jd_keywords": extract_keywords_from_text(jd_text),
            "ai_enhanced": False
        }
    
    try:
        import openai
        client = openai.AsyncOpenAI(api_key=api_key)
        
        prompt = f"""Analyze this resume and job description. Extract ALL relevant skills, 
technologies, and keywords. Be comprehensive.

RESUME:
{resume_text[:3000]}

JOB DESCRIPTION:
{jd_text[:2000]}

Respond ONLY with valid JSON in this exact format:
{{
  "resume_skills": ["skill1", "skill2", ...],
  "jd_required_skills": ["skill1", "skill2", ...],
  "jd_preferred_skills": ["skill1", "skill2", ...],
  "missing_critical": ["skill1", "skill2", ...],
  "suggestions": ["skill you might have but didn't mention", ...]
}}"""
        
        response = await client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=800
        )
        
        result = json.loads(response.choices[0].message.content)
        return {
            "resume_keywords": {"ai_extracted": result.get("resume_skills", [])},
            "jd_keywords": {
                "required": result.get("jd_required_skills", []),
                "preferred": result.get("jd_preferred_skills", [])
            },
            "missing_critical": result.get("missing_critical", []),
            "suggestions": result.get("suggestions", []),
            "ai_enhanced": True
        }
    
    except Exception as e:
        print(f"OpenAI keyword extraction failed, using local: {e}")
        return {
            "resume_keywords": extract_keywords_from_text(resume_text),
            "jd_keywords": extract_keywords_from_text(jd_text),
            "ai_enhanced": False
        }

FREE_SCAN_LIMIT = 3

def check_and_increment_scan_count(user: User, db: Session) -> bool:
    if user.plan_tier in ["pro", "lifetime"]:
        return True
    
    from datetime import datetime
    now = datetime.utcnow()
    if user.scan_reset_date.month != now.month or user.scan_reset_date.year != now.year:
        user.monthly_scan_count = 0
        user.scan_reset_date = now
    
    if user.monthly_scan_count >= FREE_SCAN_LIMIT:
        return False
    
    user.monthly_scan_count += 1
    db.commit()
    return True

class ScanRequest(BaseModel):
    resume_text: str
    job_description: str
    job_url: Optional[str] = None

@router.post("/analyze")
async def analyze_resume(
    data: ScanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_optional_user)
):
    if len(data.resume_text.strip()) < 50:
        raise HTTPException(status_code=400, detail="Resume text is too short")
    if len(data.job_description.strip()) < 30:
        raise HTTPException(status_code=400, detail="Job description is too short")
    
    if current_user:
        allowed = check_and_increment_scan_count(current_user, db)
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail={
                    "message": "Monthly scan limit reached",
                    "limit": FREE_SCAN_LIMIT,
                    "upgrade_required": True
                }
            )
    
    ats_system = detect_ats_from_url(data.job_url or "")
    ats_description = ATS_DESCRIPTIONS.get(ats_system, ATS_DESCRIPTIONS["universal"])
    
    keyword_data = await enhance_keywords_with_ai(
        data.resume_text, 
        data.job_description,
        ats_system
    )
    
    resume_kw = keyword_data["resume_keywords"]
    jd_kw = keyword_data["jd_keywords"]
    
    formatting_issues = check_formatting_issues(data.resume_text, ats_system)
    
    if keyword_data.get("ai_enhanced"):
        all_resume_skills = resume_kw.get("ai_extracted", [])
        jd_required = jd_kw.get("required", [])
        jd_preferred = jd_kw.get("preferred", [])
        matched = [s for s in jd_required + jd_preferred 
                  if s.lower() in [r.lower() for r in all_resume_skills]]
        missing = [s for s in jd_required 
                  if s.lower() not in [r.lower() for r in all_resume_skills]]
    else:
        all_resume_skills = [s for skills in resume_kw.values() for s in skills]
        all_jd_skills = [s for skills in jd_kw.values() for s in skills]
        matched = [s for s in all_jd_skills 
                  if s.lower() in [r.lower() for r in all_resume_skills]]
        missing = [s for s in all_jd_skills 
                  if s.lower() not in [r.lower() for r in all_resume_skills]]
    
    score_data = calculate_ats_score(
        resume_kw, jd_kw,
        data.resume_text, data.job_description,
        ats_system, formatting_issues
    )
    
    skill_suggestions = infer_skill_suggestions(all_resume_skills, 
                        all_jd_skills if not keyword_data.get("ai_enhanced") 
                        else jd_kw.get("required", []) + jd_kw.get("preferred", []))
    
    if current_user:
        scan = AtsScan(
            user_id=current_user.id,
            resume_text=data.resume_text[:5000],
            job_description=data.job_description[:3000],
            job_url=data.job_url,
            detected_ats_system=ats_system,
            match_score=score_data["total"],
            keyword_analysis=json.dumps({
                "matched": matched,
                "missing": missing,
                "all_resume": all_resume_skills,
            }),
            formatting_issues=json.dumps(formatting_issues),
            skill_suggestions=json.dumps(skill_suggestions)
        )
        db.add(scan)
        db.commit()
        
        from services.gamification_service import record_score_event
        record_score_event(
            db, current_user.id, "ats_scan",
            score_value=score_data["total"],
            metadata={"ats_system": ats_system}
        )
    
    return {
        "score": score_data["total"],
        "ats_system": ats_system,
        "ats_description": ats_description,
        "score_breakdown": score_data["breakdown"],
        "matched_keywords": matched[:25],
        "missing_keywords": missing[:25],
        "formatting_issues": formatting_issues,
        "skill_suggestions": skill_suggestions,
        "ai_enhanced": keyword_data.get("ai_enhanced", False),
        "scans_remaining": (
            max(0, FREE_SCAN_LIMIT - current_user.monthly_scan_count) 
            if current_user and current_user.plan_tier == "free" 
            else None
        ),
        "resume_keyword_count": len(all_resume_skills),
        "jd_keyword_count": len(all_jd_skills if not keyword_data.get("ai_enhanced") 
                                else jd_kw.get("required", []) + jd_kw.get("preferred", [])),
    }

@router.get("/history")
def get_scan_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    scans = (db.query(AtsScan)
             .filter(AtsScan.user_id == current_user.id)
             .order_by(AtsScan.created_at.desc())
             .limit(20)
             .all())
    
    return [{
        "id": s.id,
        "score": s.match_score,
        "ats_system": s.detected_ats_system,
        "created_at": s.created_at.isoformat(),
        "job_url": s.job_url,
    } for s in scans]
