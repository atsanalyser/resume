import os
import resend

resend.api_key = os.getenv("RESEND_API_KEY", "")
FROM_EMAIL = "ResumeAI <hello@resumeai-app.com>"

def send_welcome_email(to_email: str, name: str):
    if not resend.api_key:
        print(f"Mock email: Welcome {name} sent to {to_email}")
        return
        
    html = f"""
    <div style="font-family: sans-serif; max-width: 600px; margin: 0 auto; color: #333;">
        <h2>Welcome to ResumeAI, {name}! 🎉</h2>
        <p>We're thrilled to have you on board. ResumeAI is designed to help you bypass ATS robots and land more interviews.</p>
        <p>Here are your next steps:</p>
        <ol>
            <li><strong>Run an ATS Scan</strong>: See how your current resume performs.</li>
            <li><strong>Fix Critical Errors</strong>: Use our AI to fix missing keywords and formatting.</li>
            <li><strong>Humanize</strong>: Make sure your new resume and cover letters sound natural.</li>
        </ol>
        <p>Log in <a href="https://resumeai-app.com/login">here</a> to get started.</p>
        <br/>
        <p>Cheers,<br/>The ResumeAI Team</p>
    </div>
    """
    try:
        res = resend.Emails.send({
            "from": FROM_EMAIL,
            "to": to_email,
            "subject": "Welcome to ResumeAI! 🎉",
            "html": html
        })
        print(f"Sent welcome email: {res}")
    except Exception as e:
        print(f"Failed to send welcome email: {e}")

def send_upgrade_email(to_email: str, name: str, plan: str):
    if not resend.api_key:
        print(f"Mock email: Upgrade {name} to {plan} sent to {to_email}")
        return
        
    html = f"""
    <div style="font-family: sans-serif; max-width: 600px; margin: 0 auto; color: #333;">
        <h2>You're now a {plan.capitalize()} member! 🚀</h2>
        <p>Hi {name},</p>
        <p>Thanks for upgrading your ResumeAI account! Your new limits have been applied immediately.</p>
        <p>You can now scan, build, and humanize without restrictions to supercharge your job search.</p>
        <p>Go to your <a href="https://resumeai-app.com/dashboard">dashboard</a> to put those new powers to work.</p>
        <br/>
        <p>Cheers,<br/>The ResumeAI Team</p>
    </div>
    """
    try:
        resend.Emails.send({
            "from": FROM_EMAIL,
            "to": to_email,
            "subject": f"Your ResumeAI {plan.capitalize()} Upgrade is Complete",
            "html": html
        })
    except Exception as e:
        print(f"Failed to send upgrade email: {e}")
