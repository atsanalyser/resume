from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
import uuid
from datetime import datetime
from database import get_db
from models import User, Application
from auth import get_current_user

router = APIRouter(prefix="/api/applications", tags=["applications"])

STATUS_PIPELINE = [
    "saved", "applied", "screening", "interview_1",
    "interview_2", "interview_final", "offer",
    "accepted", "rejected", "ghosted", "withdrawn"
]

STATUS_LABELS = {
    "saved": "Saved",
    "applied": "Applied",
    "screening": "Screening",
    "interview_1": "Interview Round 1",
    "interview_2": "Interview Round 2",
    "interview_final": "Final Interview",
    "offer": "Offer Received",
    "accepted": "Accepted 🎉",
    "rejected": "Rejected",
    "ghosted": "Ghosted",
    "withdrawn": "Withdrawn"
}

STATUS_COLORS = {
    "saved": "slate",
    "applied": "blue",
    "screening": "purple",
    "interview_1": "amber",
    "interview_2": "amber",
    "interview_final": "orange",
    "offer": "green",
    "accepted": "emerald",
    "rejected": "red",
    "ghosted": "slate",
    "withdrawn": "slate"
}

class ApplicationCreate(BaseModel):
    company_name: str
    job_title: str
    job_url: Optional[str] = None
    job_description: Optional[str] = None
    ats_system: Optional[str] = None
    match_score: Optional[int] = None
    resume_id: Optional[str] = None
    cover_letter_id: Optional[str] = None
    salary_range: Optional[str] = None
    remote_type: Optional[str] = None
    company_size: Optional[str] = None
    excitement_level: Optional[int] = None
    notes: Optional[str] = None
    next_action: Optional[str] = None
    next_action_date: Optional[str] = None

class ApplicationUpdate(BaseModel):
    status: Optional[str] = None
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    job_url: Optional[str] = None
    match_score: Optional[int] = None
    resume_id: Optional[str] = None
    cover_letter_id: Optional[str] = None
    notes: Optional[str] = None
    next_action: Optional[str] = None
    next_action_date: Optional[str] = None
    applied_date: Optional[str] = None
    interview_date: Optional[str] = None
    offer_date: Optional[str] = None
    offer_amount: Optional[str] = None
    salary_range: Optional[str] = None
    excitement_level: Optional[int] = None

def format_application(app: Application) -> dict:
    return {
        "id": app.id,
        "company_name": app.company_name,
        "job_title": app.job_title,
        "job_url": app.job_url,
        "ats_system": app.ats_system,
        "match_score": app.match_score,
        "status": app.status,
        "status_label": STATUS_LABELS.get(app.status, app.status),
        "status_color": STATUS_COLORS.get(app.status, "slate"),
        "resume_id": app.resume_id,
        "cover_letter_id": app.cover_letter_id,
        "applied_date": app.applied_date.isoformat() if app.applied_date else None,
        "interview_date": app.interview_date.isoformat() if app.interview_date else None,
        "offer_date": app.offer_date.isoformat() if app.offer_date else None,
        "offer_amount": app.offer_amount,
        "notes": app.notes,
        "next_action": app.next_action,
        "next_action_date": app.next_action_date.isoformat() if app.next_action_date else None,
        "salary_range": app.salary_range,
        "remote_type": app.remote_type,
        "company_size": app.company_size,
        "excitement_level": app.excitement_level,
        "created_at": app.created_at.isoformat(),
        "updated_at": app.updated_at.isoformat(),
    }

@router.post("/")
def create_application(
    data: ApplicationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    next_action_dt = None
    if data.next_action_date:
        try:
            next_action_dt = datetime.fromisoformat(data.next_action_date)
        except: pass
    
    app = Application(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        company_name=data.company_name,
        job_title=data.job_title,
        job_url=data.job_url,
        job_description=data.job_description,
        ats_system=data.ats_system,
        match_score=data.match_score,
        resume_id=data.resume_id,
        cover_letter_id=data.cover_letter_id,
        salary_range=data.salary_range,
        remote_type=data.remote_type,
        company_size=data.company_size,
        excitement_level=data.excitement_level,
        notes=data.notes,
        next_action=data.next_action,
        next_action_date=next_action_dt
    )
    db.add(app)
    db.commit()
    db.refresh(app)
    
    from services.gamification_service import record_score_event
    record_score_event(db, current_user.id, "application_added")
    
    return format_application(app)

@router.get("/")
def list_applications(
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Application).filter(Application.user_id == current_user.id)
    if status:
        query = query.filter(Application.status == status)
    apps = query.order_by(Application.updated_at.desc()).all()
    return [format_application(a) for a in apps]

@router.get("/analytics")
def get_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    apps = db.query(Application).filter(
        Application.user_id == current_user.id
    ).all()
    
    total = len(apps)
    if total == 0:
        return {
            "total": 0, "by_status": {}, "response_rate": 0,
            "interview_rate": 0, "offer_rate": 0,
            "avg_match_score": 0, "top_ats_systems": [],
            "applications_this_week": 0, "pipeline_summary": []
        }
    
    by_status = {}
    for app in apps:
        by_status[app.status] = by_status.get(app.status, 0) + 1
    
    applied = sum(1 for a in apps if a.status not in ["saved", "withdrawn"])
    interviews = sum(1 for a in apps if a.status in [
        "interview_1", "interview_2", "interview_final", "offer", "accepted"
    ])
    offers = sum(1 for a in apps if a.status in ["offer", "accepted"])
    
    scores = [a.match_score for a in apps if a.match_score]
    avg_score = sum(scores) / len(scores) if scores else 0
    
    ats_counts = {}
    for a in apps:
        if a.ats_system:
            ats_counts[a.ats_system] = ats_counts.get(a.ats_system, 0) + 1
    top_ats = sorted(ats_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    
    from datetime import timedelta
    week_ago = datetime.utcnow() - timedelta(days=7)
    this_week = sum(1 for a in apps if a.created_at >= week_ago)
    
    pipeline = [
        {
            "status": status,
            "label": STATUS_LABELS.get(status, status),
            "count": by_status.get(status, 0),
            "color": STATUS_COLORS.get(status, "slate")
        }
        for status in ["applied", "screening", "interview_1", 
                       "interview_2", "interview_final", "offer", "accepted"]
    ]
    
    return {
        "total": total,
        "by_status": by_status,
        "response_rate": round((interviews / applied * 100) if applied > 0 else 0, 1),
        "interview_rate": round((interviews / applied * 100) if applied > 0 else 0, 1),
        "offer_rate": round((offers / applied * 100) if applied > 0 else 0, 1),
        "avg_match_score": round(avg_score, 1),
        "top_ats_systems": [{"system": k, "count": v} for k, v in top_ats],
        "applications_this_week": this_week,
        "pipeline_summary": pipeline
    }

@router.get("/{app_id}")
def get_application(
    app_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    app = db.query(Application).filter(
        Application.id == app_id,
        Application.user_id == current_user.id
    ).first()
    if not app:
        raise HTTPException(status_code=404, detail="Not found")
    return format_application(app)

@router.put("/{app_id}")
def update_application(
    app_id: str,
    data: ApplicationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    app = db.query(Application).filter(
        Application.id == app_id,
        Application.user_id == current_user.id
    ).first()
    if not app:
        raise HTTPException(status_code=404, detail="Not found")
    
    update_data = data.dict(exclude_unset=True)
    date_fields = ["applied_date", "interview_date", "offer_date", "next_action_date"]
    
    for field, value in update_data.items():
        if field in date_fields and value:
            try:
                setattr(app, field, datetime.fromisoformat(value))
            except: pass
        else:
            setattr(app, field, value)
    
    app.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(app)
    return format_application(app)

@router.delete("/{app_id}")
def delete_application(
    app_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    app = db.query(Application).filter(
        Application.id == app_id,
        Application.user_id == current_user.id
    ).first()
    if not app:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(app)
    db.commit()
    return {"message": "Deleted"}
