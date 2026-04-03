from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from database import get_db
from models import User
from auth import get_current_user

router = APIRouter(prefix="/api/user", tags=["user"])

class VoiceSampleUpdate(BaseModel):
    voice_sample: str

class ProfileUpdate(BaseModel):
    full_name: Optional[str] = None

@router.put("/voice-sample")
def update_voice_sample(
    data: VoiceSampleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    current_user.voice_sample_text = data.voice_sample[:500]
    db.commit()
    return {"message": "Voice sample saved"}

@router.put("/profile")
def update_profile(
    data: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if data.full_name is not None:
        current_user.full_name = data.full_name
    db.commit()
    return {"message": "Profile updated", "full_name": current_user.full_name}

@router.get("/stats")
def get_user_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    from models import AtsScan, HumanizeJob, Resume, Application
    
    scan_count = db.query(AtsScan).filter(AtsScan.user_id == current_user.id).count()
    humanize_count = db.query(HumanizeJob).filter(HumanizeJob.user_id == current_user.id).count()
    resume_count = db.query(Resume).filter(
        Resume.user_id == current_user.id, Resume.is_deleted == False
    ).count()
    app_count = db.query(Application).filter(Application.user_id == current_user.id).count()
    
    return {
        "total_scans": scan_count,
        "total_humanizations": humanize_count,
        "total_resumes": resume_count,
        "total_applications": app_count,
        "monthly_scans_used": current_user.monthly_scan_count,
        "monthly_humanize_used": current_user.monthly_humanize_count,
        "plan_tier": current_user.plan_tier,
    }
