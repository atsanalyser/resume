from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from database import create_all_tables
from routers.auth_router import router as auth_router
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import os
import logging

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create all tables on startup
    create_all_tables()
    yield

app = FastAPI(
    title="ResumeAI API",
    version="1.0.0",
    lifespan=lifespan
)

ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:3001",
    "https://resumeai-app.com",
    "https://www.resumeai-app.com"
]

if os.getenv("ALLOWED_ORIGINS"):
    ALLOWED_ORIGINS.extend([o.strip() for o in os.getenv("ALLOWED_ORIGINS").split(",") if o.strip()])

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "path": request.url.path, "status": exc.status_code}
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"detail": "Validation Error", "errors": exc.errors()}
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logging.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Our team has been notified."}
    )

# Include routers
from routers import auth_router, scanner_router, humanizer_router, user_router, resume_router, cover_letter_router, application_router, billing_router, gamification_router

app.include_router(auth_router.router)
app.include_router(scanner_router.router)
app.include_router(humanizer_router.router)
app.include_router(user_router.router)
app.include_router(resume_router.router)
app.include_router(cover_letter_router.router)
app.include_router(application_router.router)
app.include_router(billing_router.router)
app.include_router(gamification_router.router)

@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}

# Stub routers for later steps
@app.post("/api/humanize")
async def humanize_stub(): 
    return {"message": "Coming in next step"}
