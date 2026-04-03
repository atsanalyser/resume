# ResumeAI — Beat ATS. Sound Human.

ResumeAI is a modern, full-stack application designed to help job seekers bypass Applicant Tracking Systems (ATS) while maintaining a natural, human-sounding tone. It combines AI-powered analysis, keyword optimization, and a sleek, responsive UI.

## 🚀 Features

- **ATS Scanner**: Score your resume against industry-standard ATS algorithms.
- **AI Humanizer**: Rewrite robotically generated bullet points to sound like they were written by a top-tier professional.
- **Resume Builder**: Choose from ATS-optimized templates that are guaranteed not to be auto-rejected.
- **Smart Analytics**: Track your job application progress with a built-in Kanban board.
- **Gamification**: Earn badges and track your progress as you land more interviews.

## 🛠️ Tech Stack

### Frontend
- **Framework**: Next.js 15+ (App Router)
- **Styling**: Tailwind CSS
- **Components**: Lucide Icons, Custom Premium Design System
- **Animation**: Framer Motion / SVG Masks

### Backend
- **Framework**: FastAPI (Python 3.13+)
- **Database**: PostgreSQL (Production) / SQLite (Local)
- **ORM**: SQLAlchemy
- **Authentication**: JWT with Refresh Tokens
- **Integrations**: 
  - **Anthropic Claude**: AI resume analysis and humanization.
  - **Resend**: Transactional emails (Welcome, Billing).
  - **Stripe**: Subscription management (Monthly, Annual, Lifetime).

## 📦 Getting Started

### Prerequisites
- Node.js 20+
- Python 3.12+
- Stripe & Resend API Keys

### Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd resumeai
   ```

2. **Backend Setup:**
   ```bash
   cd backend
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   # Configure .env based on .env.example
   uvicorn main:app --reload
   ```

3. **Frontend Setup:**
   ```bash
   cd frontend
   npm install
   # Configure .env.local
   npm run dev
   ```

## 📄 License

Proprietary — All rights reserved.
