from sqlalchemy import Column, String, Integer, Boolean, DateTime, Float, Text, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from uuid import uuid4
from database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    full_name = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    plan_tier = Column(String, default="free")  # free, pro, lifetime
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=True)  # skip email verify for now
    stripe_customer_id = Column(String, nullable=True)
    stripe_subscription_id = Column(String, nullable=True)
    monthly_scan_count = Column(Integer, default=0)
    monthly_humanize_count = Column(Integer, default=0)
    monthly_generate_count = Column(Integer, default=0)
    last_active_at = Column(DateTime, nullable=True)
    voice_sample_text = Column(Text, nullable=True)
    deletion_requested_at = Column(DateTime, nullable=True)
    scan_reset_date = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    resumes = relationship("Resume", back_populates="user")
    ats_scans = relationship("AtsScan", back_populates="user")
    humanize_jobs = relationship("HumanizeJob", back_populates="user")
    applications = relationship("Application", back_populates="user")

class Resume(Base):
    __tablename__ = "resumes"
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    title = Column(String, default="My Resume")
    template_id = Column(String, default="classic")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_deleted = Column(Boolean, default=False)
    content_json = Column(Text, default="{}")  # JSON string
    last_ats_score = Column(Integer, nullable=True)
    last_ai_detection_score = Column(Float, nullable=True)
    is_public = Column(Boolean, default=False)
    public_slug = Column(String, nullable=True, unique=True)
    view_count = Column(Integer, default=0)
    
    user = relationship("User", back_populates="resumes")
    versions = relationship("ResumeVersion", back_populates="resume")

class ResumeVersion(Base):
    __tablename__ = "resume_versions"
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    resume_id = Column(String, ForeignKey("resumes.id"), nullable=False)
    version_number = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    content_snapshot = Column(Text, default="{}")
    ats_score = Column(Integer, nullable=True)
    ai_detection_score = Column(Float, nullable=True)
    change_summary = Column(String, nullable=True)
    
    resume = relationship("Resume", back_populates="versions")

class AtsScan(Base):
    __tablename__ = "ats_scans"
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    resume_id = Column(String, ForeignKey("resumes.id"), nullable=True)
    resume_text = Column(Text, nullable=True)
    job_description = Column(Text, nullable=False)
    job_url = Column(String, nullable=True)
    detected_ats_system = Column(String, default="universal")
    match_score = Column(Integer, default=0)
    keyword_analysis = Column(Text, default="{}")   # JSON
    formatting_issues = Column(Text, default="[]")  # JSON
    skill_suggestions = Column(Text, default="[]")  # JSON
    score_breakdown = Column(Text, default="{}")    # JSON
    created_at = Column(DateTime, default=datetime.utcnow)
    
    user = relationship("User", back_populates="ats_scans")

class HumanizeJob(Base):
    __tablename__ = "humanize_jobs"
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    resume_id = Column(String, ForeignKey("resumes.id"), nullable=True)
    input_text = Column(Text, nullable=False)
    output_text = Column(Text, nullable=True)
    section_type = Column(String, default="general")
    keywords_preserved = Column(Text, default="[]")
    ai_detection_before = Column(Float, nullable=True)
    ai_detection_after = Column(Float, nullable=True)
    passes_required = Column(Integer, default=1)
    model_used = Column(String, default="claude-sonnet-4-20250514")
    tokens_used = Column(Integer, default=0)
    cost_usd = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="pending")  # pending, complete, failed
    
    user = relationship("User", back_populates="humanize_jobs")

class CoverLetter(Base):
    __tablename__ = "cover_letters"
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    resume_id = Column(String, ForeignKey("resumes.id"), nullable=True)
    title = Column(String, default="Cover Letter")
    company_name = Column(String, nullable=False)
    job_title = Column(String, nullable=False)
    hiring_manager = Column(String, nullable=True)
    tone = Column(String, default="professional")
    content = Column(Text, nullable=False, default="")
    ai_detection_score = Column(Float, nullable=True)
    is_humanized = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)

class Application(Base):
    __tablename__ = "applications"
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    resume_id = Column(String, ForeignKey("resumes.id"), nullable=True)
    cover_letter_id = Column(String, ForeignKey("cover_letters.id"), nullable=True)
    company_name = Column(String, nullable=False)
    job_title = Column(String, nullable=False)
    job_url = Column(String, nullable=True)
    job_description = Column(Text, nullable=True)
    ats_system = Column(String, nullable=True)
    match_score = Column(Integer, nullable=True)
    status = Column(String, default="saved")
    # Status values: saved, applied, screening, interview_1, interview_2,
    #                interview_final, offer, accepted, rejected, ghosted, withdrawn
    applied_date = Column(DateTime, nullable=True)
    interview_date = Column(DateTime, nullable=True)
    offer_date = Column(DateTime, nullable=True)
    offer_amount = Column(String, nullable=True)
    notes = Column(Text, nullable=True)
    next_action = Column(String, nullable=True)
    next_action_date = Column(DateTime, nullable=True)
    company_size = Column(String, nullable=True)
    salary_range = Column(String, nullable=True)
    remote_type = Column(String, nullable=True)
    excitement_level = Column(Integer, nullable=True)  # 1-5
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)
    
    user = relationship("User", back_populates="applications")

class ScoreHistory(Base):
    __tablename__ = "score_history"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    event_type = Column(String, nullable=False)
    score_value = Column(Float, nullable=True)
    metadata_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=datetime.utcnow)

class UserStreak(Base):
    __tablename__ = "user_streaks"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), unique=True, nullable=False)
    current_streak = Column(Integer, default=0)
    longest_streak = Column(Integer, default=0)
    last_activity_date = Column(DateTime, nullable=True)
    total_sessions = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

class Notification(Base):
    __tablename__ = "notifications"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    type = Column(String, nullable=False)
    title = Column(String, nullable=False)
    body = Column(String, nullable=False)
    action_url = Column(String, nullable=True)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
