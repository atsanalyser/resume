from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime

# Auth schemas
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None
    
    @validator('password')
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters')
        return v

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: str
    full_name: Optional[str]
    plan_tier: str
    created_at: datetime
    monthly_scan_count: int
    monthly_humanize_count: int
    monthly_generate_count: int
    
    class Config:
        orm_mode = True
        from_attributes = True

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse

class TokenRefresh(BaseModel):
    refresh_token: str

class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    voice_sample_text: Optional[str] = None

# Resume schemas
class ResumeCreate(BaseModel):
    title: str = "My Resume"
    template_id: str = "classic"
    content_json: str = "{}"

class ResumeResponse(BaseModel):
    id: str
    title: str
    template_id: str
    created_at: datetime
    updated_at: datetime
    last_ats_score: Optional[int]
    last_ai_detection_score: Optional[float]
    content_json: str
    
    class Config:
        orm_mode = True
        from_attributes = True

# ATS scan schemas
class AtsScanRequest(BaseModel):
    resume_text: str
    job_description: str
    job_url: Optional[str] = None
    resume_id: Optional[str] = None

class AtsScanResponse(BaseModel):
    id: str
    match_score: int
    detected_ats_system: str
    matched_keywords: list
    missing_required: list
    formatting_issues: list
    skill_suggestions: list
    score_breakdown: dict
    created_at: datetime
    
    class Config:
        orm_mode = True
        from_attributes = True

# Humanize schemas
class HumanizeRequest(BaseModel):
    text: str
    preserve_keywords: Optional[list] = []
    voice_sample: Optional[str] = None
    resume_id: Optional[str] = None

class HumanizeResponse(BaseModel):
    id: str
    input_text: str
    output_text: str
    ai_detection_before: float
    ai_detection_after: float
    status: str
    
    class Config:
        orm_mode = True
        from_attributes = True

# Application schemas
class ApplicationCreate(BaseModel):
    company_name: str
    job_title: str
    job_url: Optional[str] = None
    ats_system: Optional[str] = None
    resume_id: Optional[str] = None

class ApplicationUpdate(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None
    next_action: Optional[str] = None
    next_action_date: Optional[datetime] = None
    match_score_at_apply: Optional[int] = None

    class Config:
        orm_mode = True
        from_attributes = True
