from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database import get_db
from models import User, ScoreHistory, UserStreak, Notification, Application
from auth import get_current_user
from services.gamification_service import get_user_level
from sqlalchemy import func
import json

router = APIRouter(prefix="/api/gamification", tags=["gamification"])

@router.get("/dashboard")
def get_gamification_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Single endpoint that returns ALL gamification data for the dashboard."""
    
    # Streak data
    streak = db.query(UserStreak).filter(
        UserStreak.user_id == current_user.id
    ).first()
    
    streak_data = {
        "current": streak.current_streak if streak else 0,
        "longest": streak.longest_streak if streak else 0,
        "total_sessions": streak.total_sessions if streak else 0,
    }
    
    # Score history (last 30 ATS scans for chart)
    scan_history = db.query(ScoreHistory).filter(
        ScoreHistory.user_id == current_user.id,
        ScoreHistory.event_type == "ats_scan"
    ).order_by(ScoreHistory.created_at.asc()).limit(30).all()
    
    score_chart_data = [
        {
            "date": s.created_at.strftime("%b %d"),
            "score": s.score_value,
            "metadata": json.loads(s.metadata_json or "{}")
        }
        for s in scan_history
    ]
    
    # AI Detection history
    humanize_history = db.query(ScoreHistory).filter(
        ScoreHistory.user_id == current_user.id,
        ScoreHistory.event_type == "humanize"
    ).order_by(ScoreHistory.created_at.asc()).limit(20).all()
    
    detection_chart_data = [
        {
            "date": s.created_at.strftime("%b %d"),
            "before": json.loads(s.metadata_json or "{}").get("before", 0),
            "after": json.loads(s.metadata_json or "{}").get("after", 0),
        }
        for s in humanize_history
    ]
    
    # Totals
    total_scans = db.query(ScoreHistory).filter(
        ScoreHistory.user_id == current_user.id,
        ScoreHistory.event_type == "ats_scan"
    ).count()
    
    total_humanize = db.query(ScoreHistory).filter(
        ScoreHistory.user_id == current_user.id,
        ScoreHistory.event_type == "humanize"
    ).count()
    
    # Best ATS score ever
    best_score_row = db.query(func.max(ScoreHistory.score_value)).filter(
        ScoreHistory.user_id == current_user.id,
        ScoreHistory.event_type == "ats_scan"
    ).scalar()
    
    # Level calculation
    total_apps = db.query(Application).filter(
        Application.user_id == current_user.id
    ).count()
    
    level_data = get_user_level(
        total_scans, total_humanize,
        streak_data["current"], total_apps
    )
    
    # Unread notifications count
    unread_count = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False
    ).count()
    
    return {
        "streak": streak_data,
        "score_history": score_chart_data,
        "detection_history": detection_chart_data,
        "level": level_data,
        "best_ats_score": best_score_row or 0,
        "total_scans": total_scans,
        "total_humanizations": total_humanize,
        "unread_notifications": unread_count,
    }

@router.get("/notifications")
def get_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    notifs = db.query(Notification).filter(
        Notification.user_id == current_user.id
    ).order_by(Notification.created_at.desc()).limit(20).all()
    
    return [{
        "id": n.id,
        "type": n.type,
        "title": n.title,
        "body": n.body,
        "action_url": n.action_url,
        "is_read": n.is_read,
        "created_at": n.created_at.isoformat()
    } for n in notifs]

@router.post("/notifications/mark-read")
def mark_notifications_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False
    ).update({"is_read": True})
    db.commit()
    return {"message": "All notifications marked as read"}
