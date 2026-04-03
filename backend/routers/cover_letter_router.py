from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
import json, uuid, os
from datetime import datetime
from database import get_db
from models import User, CoverLetter, Resume
from auth import get_current_user
from services.detection_service import calculate_ai_detection
from services.humanizer_service import humanize_text, extract_keywords_from_text

router = APIRouter(prefix="/api/cover-letters", tags=["cover-letters"])

TONE_PROMPTS = {
    "professional": "formal, professional tone. Confident but not arrogant.",
    "conversational": "warm, conversational tone. Professional but approachable, like talking to a future colleague.",
    "confident": "bold, confident tone. Direct. Makes a strong case without hedging.",
    "enthusiastic": "genuine enthusiasm for the company and role. Shows real excitement without sounding desperate.",
}

class GenerateCoverLetterRequest(BaseModel):
    company_name: str
    job_title: str
    job_description: Optional[str] = ""
    resume_id: Optional[str] = None
    hiring_manager: Optional[str] = ""
    tone: Optional[str] = "professional"
    key_achievements: Optional[List[str]] = []
    why_company: Optional[str] = ""

class CoverLetterCreate(BaseModel):
    company_name: str
    job_title: str
    hiring_manager: Optional[str] = ""
    tone: Optional[str] = "professional"
    content: str
    resume_id: Optional[str] = None
    title: Optional[str] = None

class CoverLetterUpdate(BaseModel):
    content: Optional[str] = None
    title: Optional[str] = None
    hiring_manager: Optional[str] = None
    tone: Optional[str] = None

@router.post("/generate")
async def generate_cover_letter(
    data: GenerateCoverLetterRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Generate a complete cover letter using Claude AI."""
    
    # Get resume content if provided
    resume_content = ""
    if data.resume_id:
        resume = db.query(Resume).filter(
            Resume.id == data.resume_id,
            Resume.user_id == current_user.id
        ).first()
        if resume:
            import json as json_lib
            content = json_lib.loads(resume.content_json or "{}")
            
            # Build a text summary of the resume for context
            parts = []
            contact = content.get("contact", {})
            if contact.get("name"):
                parts.append(f"Candidate: {contact['name']}")
            
            summary = content.get("summary", "")
            if summary:
                parts.append(f"Summary: {summary}")
            
            for exp in content.get("experience", [])[:3]:
                parts.append(
                    f"Experience: {exp.get('title')} at {exp.get('company')} "
                    f"({exp.get('start_date')} - {exp.get('end_date', 'Present')})"
                )
                for bullet in exp.get("bullets", [])[:3]:
                    parts.append(f"  - {bullet}")
            
            skills = content.get("skills", {})
            all_skills = []
            for skill_list in skills.values():
                all_skills.extend(skill_list)
            if all_skills:
                parts.append(f"Key Skills: {', '.join(all_skills[:15])}")
            
            resume_content = "\n".join(parts)
    
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    tone_desc = TONE_PROMPTS.get(data.tone or "professional", TONE_PROMPTS["professional"])
    achievements_str = "\n".join(f"- {a}" for a in (data.key_achievements or [])[:5])
    
    if not api_key or "placeholder" in api_key.lower():
        # Demo mode
        demo_content = f"""Dear {data.hiring_manager or 'Hiring Manager'},

I'm writing to apply for the {data.job_title} position at {data.company_name}. Having spent years building expertise in relevant technical areas, I'm excited about the opportunity to bring that experience to your team.

{f"What draws me to {data.company_name} specifically: {data.why_company}" if data.why_company else f"I've long admired {data.company_name}'s work and believe my background is a strong match for what you're looking for."}

In my previous roles, I've consistently delivered strong results. I take pride in shipping quality work on time and collaborating well across teams.

I'd welcome the chance to discuss how I can contribute to {data.company_name}. Thank you for your time and consideration.

Best regards,
{current_user.full_name or 'Your Name'}"""
        
        return {
            "content": demo_content,
            "demo_mode": True,
            "ai_detection_score": 72.0
        }
    
    import anthropic
    client = anthropic.Anthropic(api_key=api_key)
    
    prompt = f"""Write a compelling cover letter for this job application.

ROLE: {data.job_title} at {data.company_name}
HIRING MANAGER: {data.hiring_manager or 'Hiring Manager'}
TONE: {tone_desc}

{f'JOB DESCRIPTION HIGHLIGHTS:\n{data.job_description[:1500]}' if data.job_description else ''}

{f'CANDIDATE BACKGROUND:\n{resume_content}' if resume_content else ''}

{f'KEY ACHIEVEMENTS TO HIGHLIGHT:\n{achievements_str}' if achievements_str else ''}

{f'WHY THIS COMPANY:\n{data.why_company}' if data.why_company else ''}

COVER LETTER RULES:
- 3 paragraphs: Opening hook, Value proof, Closing call-to-action
- Opening: Strong, specific hook. NOT "I am writing to apply for..."
- Middle: 2-3 specific achievements with metrics. Show don't tell.
- Closing: Confident, specific next step request
- Length: 250-350 words
- Use contractions naturally (I'm, I've, I'd)
- Vary sentence length (short punchy sentences mixed with longer ones)
- NO AI vocabulary: no "leverage", "robust", "comprehensive", "utilize", 
  "facilitate", "furthermore", "moreover", "in conclusion", "delve"
- Sound like a real human wrote this, not a robot
- Address specific things about the company/role if job description provided
- First person throughout

Output the cover letter text only. No "Subject:" line. 
Start directly with "Dear {data.hiring_manager or 'Hiring Manager'},"."""
    
    message = client.messages.create(
        model="claude-3-haiku-20240307",
        max_tokens=1000,
        messages=[{"role": "user", "content": prompt}]
    )
    
    generated_content = message.content[0].text.strip()
    
    # Check AI detection score
    detection = calculate_ai_detection(generated_content)
    
    # Auto-humanize if score is high
    if detection["score"] > 45:
        keywords = extract_keywords_from_text(
            data.job_description or "" + " " + resume_content
        )
        humanize_result = await humanize_text(
            text=generated_content,
            keywords_to_preserve=keywords,
            voice_sample=current_user.voice_sample_text,
            section_type="cover_letter"
        )
        final_content = humanize_result["output"]
        after_detection = calculate_ai_detection(final_content)
        final_score = after_detection["score"]
    else:
        final_content = generated_content
        final_score = detection["score"]
    
    return {
        "content": final_content,
        "demo_mode": False,
        "ai_detection_score": final_score,
        "was_humanized": detection["score"] > 45
    }

@router.post("/")
def create_cover_letter(
    data: CoverLetterCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    detection = calculate_ai_detection(data.content)
    
    cl = CoverLetter(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        resume_id=data.resume_id,
        title=data.title or f"{data.job_title} at {data.company_name}",
        company_name=data.company_name,
        job_title=data.job_title,
        hiring_manager=data.hiring_manager,
        tone=data.tone,
        content=data.content,
        ai_detection_score=detection["score"]
    )
    db.add(cl)
    db.commit()
    db.refresh(cl)
    
    return {
        "id": cl.id,
        "title": cl.title,
        "company_name": cl.company_name,
        "job_title": cl.job_title,
        "content": cl.content,
        "ai_detection_score": cl.ai_detection_score,
        "created_at": cl.created_at.isoformat()
    }

@router.get("/")
def list_cover_letters(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    letters = db.query(CoverLetter).filter(
        CoverLetter.user_id == current_user.id
    ).order_by(CoverLetter.updated_at.desc()).all()
    
    return [{
        "id": l.id,
        "title": l.title,
        "company_name": l.company_name,
        "job_title": l.job_title,
        "tone": l.tone,
        "ai_detection_score": l.ai_detection_score,
        "is_humanized": l.is_humanized,
        "created_at": l.created_at.isoformat(),
        "updated_at": l.updated_at.isoformat()
    } for l in letters]

@router.get("/{letter_id}")
def get_cover_letter(
    letter_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    letter = db.query(CoverLetter).filter(
        CoverLetter.id == letter_id,
        CoverLetter.user_id == current_user.id
    ).first()
    if not letter:
        raise HTTPException(status_code=404, detail="Cover letter not found")
    return {
        "id": letter.id, "title": letter.title,
        "company_name": letter.company_name, "job_title": letter.job_title,
        "hiring_manager": letter.hiring_manager, "tone": letter.tone,
        "content": letter.content, "resume_id": letter.resume_id,
        "ai_detection_score": letter.ai_detection_score,
        "created_at": letter.created_at.isoformat()
    }

@router.put("/{letter_id}")
def update_cover_letter(
    letter_id: str,
    data: CoverLetterUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    letter = db.query(CoverLetter).filter(
        CoverLetter.id == letter_id,
        CoverLetter.user_id == current_user.id
    ).first()
    if not letter:
        raise HTTPException(status_code=404, detail="Not found")
    
    if data.content is not None:
        letter.content = data.content
        detection = calculate_ai_detection(data.content)
        letter.ai_detection_score = detection["score"]
    if data.title is not None: letter.title = data.title
    if data.hiring_manager is not None: letter.hiring_manager = data.hiring_manager
    if data.tone is not None: letter.tone = data.tone
    letter.updated_at = datetime.utcnow()
    db.commit()
    return {"message": "Updated", "ai_detection_score": letter.ai_detection_score}

@router.delete("/{letter_id}")
def delete_cover_letter(
    letter_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    letter = db.query(CoverLetter).filter(
        CoverLetter.id == letter_id,
        CoverLetter.user_id == current_user.id
    ).first()
    if not letter:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(letter)
    db.commit()
    return {"message": "Deleted"}
