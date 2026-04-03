from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
import json, asyncio
from database import get_db
from models import User, HumanizeJob
from auth import get_current_user, get_optional_user
from services.detection_service import calculate_ai_detection
from services.humanizer_service import humanize_text, extract_keywords_from_text

router = APIRouter(prefix="/api/humanizer", tags=["humanizer"])

FREE_HUMANIZE_LIMIT = 3

def check_and_increment_humanize_count(user: User, db: Session) -> bool:
    if user.plan_tier in ["pro", "lifetime"]:
        return True
    
    from datetime import datetime
    now = datetime.utcnow()
    if user.scan_reset_date.month != now.month or user.scan_reset_date.year != now.year:
        user.monthly_humanize_count = 0
        user.scan_reset_date = now
    
    if user.monthly_humanize_count >= FREE_HUMANIZE_LIMIT:
        return False
    
    user.monthly_humanize_count += 1
    db.commit()
    return True

class HumanizeRequest(BaseModel):
    text: str
    section_type: Optional[str] = "general"
    preserve_keywords: Optional[list] = None
    voice_sample: Optional[str] = None

class DetectRequest(BaseModel):
    text: str

@router.post("/detect")
def detect_ai(
    data: DetectRequest,
    current_user = Depends(get_optional_user)
):
    """Analyze text for AI detection signals. Free, no rate limit."""
    if len(data.text.strip()) < 20:
        raise HTTPException(status_code=400, detail="Text too short to analyze")
    
    result = calculate_ai_detection(data.text)
    return result

@router.post("/humanize")
async def humanize(
    data: HumanizeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_optional_user)
):
    if len(data.text.strip()) < 50:
        raise HTTPException(status_code=400, detail="Text too short to humanize")
    
    if len(data.text) > 6000:
        raise HTTPException(status_code=400, detail="Text too long. Maximum 6000 characters.")
    
    # Rate limit check
    if current_user:
        allowed = check_and_increment_humanize_count(current_user, db)
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail={
                    "message": "Monthly humanize limit reached",
                    "limit": FREE_HUMANIZE_LIMIT,
                    "upgrade_required": True
                }
            )
    
    # Get before detection score
    before_detection = calculate_ai_detection(data.text)
    
    # Auto-extract keywords if not provided
    keywords = data.preserve_keywords or extract_keywords_from_text(data.text)
    
    # Run humanization
    result = await humanize_text(
        text=data.text,
        keywords_to_preserve=keywords,
        voice_sample=data.voice_sample,
        section_type=data.section_type or "general",
        max_passes=2
    )
    
    if not result["success"] and not result.get("output"):
        raise HTTPException(status_code=500, detail="Humanization failed. Please try again.")
    
    # Get after detection score
    after_detection = calculate_ai_detection(result["output"])
    
    # Generate diff (word-level changes)
    diff = generate_word_diff(data.text, result["output"])
    
    # Save to DB if logged in
    if current_user:
        job = HumanizeJob(
            user_id=current_user.id,
            input_text=data.text[:3000],
            output_text=result["output"][:3000],
            section_type=data.section_type or "general",
            ai_detection_before=before_detection["score"],
            ai_detection_after=after_detection["score"],
            passes_required=result.get("passes", 1),
            keywords_preserved=json.dumps(keywords[:20]),
            model_used="claude-3-haiku-20240307" if not result.get("demo_mode") else "demo"
        )
        db.add(job)
        db.commit()
        
        from services.gamification_service import record_score_event
        record_score_event(
            db, current_user.id, "humanize",
            metadata={
                "before": before_detection["score"],
                "after": after_detection["score"]
            }
        )
    
    return {
        "output": result["output"],
        "before": before_detection,
        "after": after_detection,
        "improvement": round(before_detection["score"] - after_detection["score"], 1),
        "passes_used": result.get("passes", 1),
        "keywords_preserved": keywords[:20],
        "diff": diff,
        "demo_mode": result.get("demo_mode", False),
        "humanizes_remaining": (
            max(0, FREE_HUMANIZE_LIMIT - current_user.monthly_humanize_count)
            if current_user and current_user.plan_tier == "free"
            else None
        )
    }

def generate_word_diff(original: str, humanized: str) -> list:
    """
    Generate a word-level diff showing what changed.
    Returns list of {word, type: 'unchanged'|'removed'|'added'}
    """
    import difflib
    
    orig_words = original.split()
    new_words = humanized.split()
    
    matcher = difflib.SequenceMatcher(None, orig_words, new_words)
    diff = []
    
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == 'equal':
            for word in orig_words[i1:i2]:
                diff.append({"word": word, "type": "unchanged"})
        elif op == 'replace':
            for word in orig_words[i1:i2]:
                diff.append({"word": word, "type": "removed"})
            for word in new_words[j1:j2]:
                diff.append({"word": word, "type": "added"})
        elif op == 'delete':
            for word in orig_words[i1:i2]:
                diff.append({"word": word, "type": "removed"})
        elif op == 'insert':
            for word in new_words[j1:j2]:
                diff.append({"word": word, "type": "added"})
    
    # Limit to prevent huge responses
    return diff[:500]
