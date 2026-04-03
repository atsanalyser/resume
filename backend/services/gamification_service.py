from sqlalchemy.orm import Session
from models import User, ScoreHistory, UserStreak, Notification
from datetime import datetime, timedelta
import json, uuid

ACHIEVEMENTS = {
    "first_scan": {
        "title": "First Scan Complete",
        "body": "You ran your first ATS scan. Your score journey has begun!",
        "icon": "🎯"
    },
    "score_50": {
        "title": "Halfway There",
        "body": "Your resume hit 50/100 ATS score. Keep optimizing!",
        "icon": "🌟"
    },
    "score_75": {
        "title": "Interview Territory",
        "body": "ATS score above 75! You're now in the top 30% of applicants.",
        "icon": "🚀"
    },
    "score_90": {
        "title": "Elite Status",
        "body": "ATS score above 90! Your resume is interview-ready.",
        "icon": "🏆"
    },
    "first_humanize": {
        "title": "Human Touch Applied",
        "body": "You humanized your first text. AI detection dropped!",
        "icon": "✨"
    },
    "humanize_master": {
        "title": "Humanizer Master",
        "body": "10 humanizations complete. Your content sounds genuinely human.",
        "icon": "🎭"
    },
    "streak_3": {
        "title": "3-Day Streak",
        "body": "3 days in a row! Consistency is the key to getting hired.",
        "icon": "🔥"
    },
    "streak_7": {
        "title": "7-Day Streak",
        "body": "A full week of job search hustle. You're unstoppable.",
        "icon": "⚡"
    },
    "first_application": {
        "title": "Application Sent",
        "body": "First application tracked. Your job search is officially on.",
        "icon": "📨"
    },
    "interview_booked": {
        "title": "Interview Secured!",
        "body": "Your optimized resume worked. Go crush that interview!",
        "icon": "🎉"
    },
    "resume_built": {
        "title": "Resume Builder",
        "body": "First ATS-safe resume created. Download and apply with confidence.",
        "icon": "📄"
    },
}

def record_score_event(
    db: Session,
    user_id: str,
    event_type: str,
    score_value: float = None,
    metadata: dict = None
):
    """Record a score/activity event and trigger achievement checks."""
    event = ScoreHistory(
        id=str(uuid.uuid4()),
        user_id=user_id,
        event_type=event_type,
        score_value=score_value,
        metadata_json=json.dumps(metadata or {})
    )
    db.add(event)
    
    # Update streak
    update_streak(db, user_id)
    
    # Check achievements
    check_achievements(db, user_id, event_type, score_value)
    
    db.commit()

def update_streak(db: Session, user_id: str):
    """Update user's activity streak."""
    streak = db.query(UserStreak).filter(
        UserStreak.user_id == user_id
    ).first()
    
    now = datetime.utcnow()
    today = now.date()
    
    if not streak:
        streak = UserStreak(
            id=str(uuid.uuid4()),
            user_id=user_id,
            current_streak=1,
            longest_streak=1,
            last_activity_date=now,
            total_sessions=1
        )
        db.add(streak)
        return
    
    streak.total_sessions += 1
    
    if streak.last_activity_date:
        last_date = streak.last_activity_date.date()
        days_diff = (today - last_date).days
        
        if days_diff == 0:
            pass  # Same day, no streak change
        elif days_diff == 1:
            # Consecutive day — extend streak
            streak.current_streak += 1
            if streak.current_streak > streak.longest_streak:
                streak.longest_streak = streak.current_streak
            
            # Streak milestone notifications
            if streak.current_streak == 3:
                create_notification(db, user_id, "streak", ACHIEVEMENTS["streak_3"])
            elif streak.current_streak == 7:
                create_notification(db, user_id, "streak", ACHIEVEMENTS["streak_7"])
            elif streak.current_streak % 5 == 0:
                create_notification(db, user_id, "streak", {
                    "title": f"{streak.current_streak}-Day Streak! 🔥",
                    "body": f"You've been job searching for {streak.current_streak} days straight. That's dedication.",
                    "icon": "🔥"
                })
        else:
            # Streak broken
            streak.current_streak = 1
    
    streak.last_activity_date = now

def check_achievements(
    db: Session, 
    user_id: str, 
    event_type: str,
    score_value: float = None
):
    """Check and award achievements based on events."""
    
    # Count events for this user
    total_scans = db.query(ScoreHistory).filter(
        ScoreHistory.user_id == user_id,
        ScoreHistory.event_type == "ats_scan"
    ).count()
    
    total_humanize = db.query(ScoreHistory).filter(
        ScoreHistory.user_id == user_id,
        ScoreHistory.event_type == "humanize"
    ).count()
    
    # First scan achievement
    if event_type == "ats_scan" and total_scans == 1:
        create_notification(db, user_id, "score_milestone", 
                          ACHIEVEMENTS["first_scan"])
    
    # ATS score milestones
    if event_type == "ats_scan" and score_value is not None:
        if score_value >= 90:
            # Check if we haven't notified this before
            existing = db.query(Notification).filter(
                Notification.user_id == user_id,
                Notification.title == ACHIEVEMENTS["score_90"]["icon"] + " " + ACHIEVEMENTS["score_90"]["title"]
            ).first()
            if not existing:
                create_notification(db, user_id, "score_milestone",
                                  ACHIEVEMENTS["score_90"])
        elif score_value >= 75:
            existing = db.query(Notification).filter(
                Notification.user_id == user_id,
                Notification.title == ACHIEVEMENTS["score_75"]["icon"] + " " + ACHIEVEMENTS["score_75"]["title"]
            ).first()
            if not existing:
                create_notification(db, user_id, "score_milestone",
                                  ACHIEVEMENTS["score_75"])
        elif score_value >= 50:
            existing = db.query(Notification).filter(
                Notification.user_id == user_id,
                Notification.title == ACHIEVEMENTS["score_50"]["icon"] + " " + ACHIEVEMENTS["score_50"]["title"]
            ).first()
            if not existing:
                create_notification(db, user_id, "score_milestone",
                                  ACHIEVEMENTS["score_50"])
    
    # Humanize achievements
    if event_type == "humanize" and total_humanize == 1:
        create_notification(db, user_id, "score_milestone",
                          ACHIEVEMENTS["first_humanize"])
    if event_type == "humanize" and total_humanize == 10:
        create_notification(db, user_id, "score_milestone",
                          ACHIEVEMENTS["humanize_master"])
    
    # Application achievements
    if event_type == "application_added":
        total_apps = db.query(ScoreHistory).filter(
            ScoreHistory.user_id == user_id,
            ScoreHistory.event_type == "application_added"
        ).count()
        if total_apps == 1:
            create_notification(db, user_id, "score_milestone",
                              ACHIEVEMENTS["first_application"])
    
    if event_type == "interview_got":
        create_notification(db, user_id, "score_milestone",
                          ACHIEVEMENTS["interview_booked"])

def create_notification(
    db: Session,
    user_id: str,
    notif_type: str,
    achievement: dict,
    action_url: str = None
):
    """Create a notification for the user."""
    notif = Notification(
        id=str(uuid.uuid4()),
        user_id=user_id,
        type=notif_type,
        title=achievement.get("icon", "") + " " + achievement["title"],
        body=achievement["body"],
        action_url=action_url
    )
    db.add(notif)

def get_user_level(total_scans: int, total_humanize: int, 
                   streak: int, apps: int) -> dict:
    """Calculate user's gamification level."""
    points = (total_scans * 10) + (total_humanize * 15) + (streak * 5) + (apps * 20)
    
    levels = [
        {"level": 1, "title": "Job Seeker", "min_points": 0, "icon": "🌱"},
        {"level": 2, "title": "Applicant", "min_points": 50, "icon": "📝"},
        {"level": 3, "title": "Optimizer", "min_points": 150, "icon": "⚡"},
        {"level": 4, "title": "ATS Expert", "min_points": 300, "icon": "🎯"},
        {"level": 5, "title": "Interview Machine", "min_points": 600, "icon": "🚀"},
        {"level": 6, "title": "Career Champion", "min_points": 1000, "icon": "🏆"},
    ]
    
    current_level = levels[0]
    next_level = levels[1]
    
    for i, level in enumerate(levels):
        if points >= level["min_points"]:
            current_level = level
            next_level = levels[i + 1] if i + 1 < len(levels) else level
    
    progress_to_next = 0
    if next_level != current_level:
        range_points = next_level["min_points"] - current_level["min_points"]
        earned_points = points - current_level["min_points"]
        progress_to_next = min(100, int((earned_points / range_points) * 100))
    else:
        progress_to_next = 100
    
    return {
        "points": points,
        "current_level": current_level,
        "next_level": next_level,
        "progress_to_next": progress_to_next,
    }
