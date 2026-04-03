from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
import json, uuid
from datetime import datetime
from database import get_db
from models import User, Resume
from auth import get_current_user
from services.pdf_service import build_pdf, TEMPLATE_CONFIGS

router = APIRouter(prefix="/api/resumes", tags=["resumes"])

FREE_RESUME_LIMIT = 1

class ResumeCreate(BaseModel):
    title: str = "My Resume"
    template_id: str = "classic"
    content_json: dict = {}

class ResumeUpdate(BaseModel):
    title: Optional[str] = None
    template_id: Optional[str] = None
    content_json: Optional[dict] = None

@router.get("/templates")
def get_templates():
    """Return all available templates with metadata."""
    return [
        {
            "id": tid,
            "name": config["name"],
            "ats_rating": config["ats_rating"],
            "description": config["description"],
            "layout": config["layout"],
        }
        for tid, config in TEMPLATE_CONFIGS.items()
    ]

@router.post("/")
def create_resume(
    data: ResumeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Free tier limit
    if current_user.plan_tier == "free":
        existing_count = db.query(Resume).filter(
            Resume.user_id == current_user.id,
            Resume.is_deleted == False
        ).count()
        if existing_count >= FREE_RESUME_LIMIT:
            raise HTTPException(
                status_code=403,
                detail={
                    "message": "Free plan allows 1 resume. Upgrade to Pro for unlimited.",
                    "upgrade_required": True
                }
            )
    
    # Default content structure
    default_content = {
        "contact": {
            "name": current_user.full_name or "",
            "email": current_user.email or "",
            "phone": "",
            "location": "",
            "linkedin": "",
            "github": "",
            "portfolio": ""
        },
        "summary": "",
        "experience": [],
        "education": [],
        "skills": {},
        "projects": [],
        "certifications": [],
        "languages": [],
        "section_order": [
            "summary", "experience", "education", 
            "skills", "projects", "certifications"
        ]
    }
    
    # Merge with provided content
    content = {**default_content, **data.content_json}
    
    resume = Resume(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        title=data.title,
        template_id=data.template_id,
        content_json=json.dumps(content)
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    
    return {
        "id": resume.id,
        "title": resume.title,
        "template_id": resume.template_id,
        "content_json": content,
        "created_at": resume.created_at.isoformat(),
        "last_ats_score": resume.last_ats_score,
    }

@router.get("/")
def list_resumes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    resumes = db.query(Resume).filter(
        Resume.user_id == current_user.id,
        Resume.is_deleted == False
    ).order_by(Resume.updated_at.desc()).all()
    
    return [{
        "id": r.id,
        "title": r.title,
        "template_id": r.template_id,
        "last_ats_score": r.last_ats_score,
        "created_at": r.created_at.isoformat(),
        "updated_at": r.updated_at.isoformat(),
    } for r in resumes]

@router.get("/{resume_id}")
def get_resume(
    resume_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == current_user.id,
        Resume.is_deleted == False
    ).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    
    return {
        "id": resume.id,
        "title": resume.title,
        "template_id": resume.template_id,
        "content_json": json.loads(resume.content_json or "{}"),
        "last_ats_score": resume.last_ats_score,
        "created_at": resume.created_at.isoformat(),
        "updated_at": resume.updated_at.isoformat(),
    }

@router.put("/{resume_id}")
def update_resume(
    resume_id: str,
    data: ResumeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == current_user.id
    ).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    
    if data.title is not None:
        resume.title = data.title
    if data.template_id is not None:
        resume.template_id = data.template_id
    if data.content_json is not None:
        resume.content_json = json.dumps(data.content_json)
    
    resume.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(resume)
    
    return {
        "id": resume.id,
        "title": resume.title,
        "template_id": resume.template_id,
        "content_json": json.loads(resume.content_json or "{}"),
        "updated_at": resume.updated_at.isoformat()
    }

@router.delete("/{resume_id}")
def delete_resume(
    resume_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == current_user.id
    ).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    
    resume.is_deleted = True
    resume.updated_at = datetime.utcnow()
    db.commit()
    return {"message": "Resume deleted"}

@router.post("/{resume_id}/update-ats-score")
def update_ats_score(
    resume_id: str,
    score_data: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == current_user.id
    ).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    
    resume.last_ats_score = score_data.get("score")
    resume.updated_at = datetime.utcnow()
    db.commit()
    return {"message": "ATS score updated"}

@router.get("/{resume_id}/export/pdf")
def export_pdf(
    resume_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == current_user.id,
        Resume.is_deleted == False
    ).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    
    content = json.loads(resume.content_json or "{}")
    
    # Add watermark for free users
    if current_user.plan_tier == "free":
        content["_watermark"] = "Created with ResumeAI — resumeai.com"
    
    try:
        pdf_bytes = build_pdf(content, resume.template_id or "classic")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")
    
    filename = f"{resume.title.replace(' ', '_')}.pdf"
    
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes))
        }
    )

class GenerateSummaryRequest(BaseModel):
    job_title: str
    target_role: str
    years_experience: int = 0
    top_skills: List[str] = []

class GenerateBulletsRequest(BaseModel):
    job_title: str
    company: str
    industry: str = ""
    responsibilities: str = ""

@router.post("/generate-summary")
async def generate_summary(
    data: GenerateSummaryRequest,
    current_user: User = Depends(get_current_user)
):
    """Generate a professional summary using AI."""
    import os
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    
    if not api_key or "placeholder" in api_key.lower():
        # Demo fallback
        return {
            "summary": f"Results-driven {data.job_title} with {data.years_experience}+ years of experience. "
                      f"Proven track record delivering high-impact solutions. "
                      f"Skilled in {', '.join(data.top_skills[:3]) if data.top_skills else 'key technical areas'}. "
                      f"Seeking to bring expertise to a {data.target_role} role.",
            "demo_mode": True
        }
    
    import anthropic
    client = anthropic.Anthropic(api_key=api_key)
    
    skills_str = ", ".join(data.top_skills[:5]) if data.top_skills else "relevant technical skills"
    
    message = client.messages.create(
        model="claude-3-haiku-20240307",
        max_tokens=400,
        messages=[{
            "role": "user",
            "content": f"""Write a professional resume summary (3-4 sentences, ~80 words) for:
Job Title: {data.job_title}
Target Role: {data.target_role}  
Years of Experience: {data.years_experience}
Key Skills: {skills_str}

Rules:
- First person, no "I" (start with the job title or an action)
- Specific and achievement-focused
- No AI vocabulary (no "leverage", "robust", "comprehensive", etc.)
- Ends with what value you bring to the target role
- Natural, human-sounding

Output the summary text only."""
        }]
    )
    
    return {
        "summary": message.content[0].text.strip(),
        "demo_mode": False
    }

@router.post("/generate-bullets")
async def generate_bullets(
    data: GenerateBulletsRequest,
    current_user: User = Depends(get_current_user)
):
    """Generate achievement-focused resume bullets."""
    import os
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    
    if not api_key or "placeholder" in api_key.lower():
        return {
            "bullets": [
                f"Led cross-functional initiatives at {data.company}, delivering measurable improvements",
                f"Developed and maintained key systems as {data.job_title}, reducing operational overhead by 20%",
                f"Collaborated with stakeholders to define requirements and ship features on schedule",
                f"Mentored junior team members and contributed to a culture of technical excellence"
            ],
            "demo_mode": True
        }
    
    import anthropic
    client = anthropic.Anthropic(api_key=api_key)
    
    message = client.messages.create(
        model="claude-3-haiku-20240307",
        max_tokens=600,
        messages=[{
            "role": "user",
            "content": f"""Write 5 strong resume bullet points for this role:
Job Title: {data.job_title}
Company: {data.company}
Industry: {data.industry or 'technology'}
Context: {data.responsibilities or 'general responsibilities for this role'}

Rules:
- Start each with a strong action verb (Led, Built, Reduced, Increased, etc.)
- Include specific metrics where realistic (%, $, time savings, team size)
- NO AI vocabulary (no "leveraged", "robust", "comprehensive", "utilized")
- Each bullet under 20 words
- Natural, human-sounding
- ATS-friendly: no special characters

Output as JSON array: ["bullet 1", "bullet 2", "bullet 3", "bullet 4", "bullet 5"]
JSON only, no other text."""
        }]
    )
    
    import json as json_lib
    try:
        bullets = json_lib.loads(message.content[0].text.strip())
    except:
        bullets = [message.content[0].text.strip()]
    
    return {"bullets": bullets, "demo_mode": False}
