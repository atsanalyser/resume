from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, 
                                 HRFlowable, Table, TableStyle)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
import io, json
from typing import Optional

# ATS-SAFE color palette (conservative, professional)
TEMPLATE_CONFIGS = {
    "classic": {
        "name": "Classic Professional",
        "accent_color": colors.HexColor("#1E3A5F"),
        "header_bg": None,
        "font_name": "Helvetica",
        "layout": "single_column",
        "ats_rating": 99,
        "description": "Single column, maximum ATS compatibility"
    },
    "modern": {
        "name": "Modern Clean",
        "accent_color": colors.HexColor("#2563EB"),
        "header_bg": None,
        "font_name": "Helvetica",
        "layout": "single_column",
        "ats_rating": 97,
        "description": "Clean modern look, excellent ATS compatibility"
    },
    "executive": {
        "name": "Executive",
        "accent_color": colors.HexColor("#1F2937"),
        "header_bg": None,
        "font_name": "Times-Roman",
        "layout": "single_column",
        "ats_rating": 98,
        "description": "Traditional executive style, maximum formality"
    },
    "tech": {
        "name": "Tech Minimal",
        "accent_color": colors.HexColor("#059669"),
        "header_bg": None,
        "font_name": "Helvetica",
        "layout": "single_column",
        "ats_rating": 99,
        "description": "Minimal design favored by tech companies"
    },
    "creative": {
        "name": "Creative Professional",
        "accent_color": colors.HexColor("#7C3AED"),
        "header_bg": None,
        "font_name": "Helvetica",
        "layout": "single_column",
        "ats_rating": 95,
        "description": "Distinctive style, still ATS-compatible"
    },
    "graduate": {
        "name": "New Graduate",
        "accent_color": colors.HexColor("#0891B2"),
        "header_bg": None,
        "font_name": "Helvetica",
        "layout": "single_column",
        "ats_rating": 98,
        "description": "Education-first layout for recent grads"
    },
    "career_change": {
        "name": "Career Change",
        "accent_color": colors.HexColor("#DC2626"),
        "header_bg": None,
        "font_name": "Helvetica",
        "layout": "single_column",
        "ats_rating": 96,
        "description": "Skills-first layout for career changers"
    },
    "academic": {
        "name": "Academic / Research",
        "accent_color": colors.HexColor("#374151"),
        "header_bg": None,
        "font_name": "Times-Roman",
        "layout": "single_column",
        "ats_rating": 97,
        "description": "Dense CV-style for academic and research roles"
    }
}

def sanitize_text(text: str) -> str:
    """Remove characters that break PDF rendering."""
    if not text:
        return ""
    # Replace special bullets and arrows with safe alternatives
    replacements = {
        "•": "-", "→": "->", "◆": "-", "▪": "-",
        "✓": "OK", "✗": "X", "►": ">", "–": "-",
        "\u2022": "-", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u2013": "-", "\u2014": "--",
    }
    for char, replacement in replacements.items():
        text = text.replace(char, replacement)
    return text

def build_pdf(content_json: dict, template_id: str = "classic") -> bytes:
    """
    Generate a proper ATS-safe PDF from resume content JSON.
    Returns PDF as bytes.
    """
    config = TEMPLATE_CONFIGS.get(template_id, TEMPLATE_CONFIGS["classic"])
    accent = config["accent_color"]
    font = config["font_name"]
    bold_font = font + "-Bold" if font == "Helvetica" else font + "-Bold"
    
    buffer = io.BytesIO()
    
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.6*inch,
        leftMargin=0.6*inch,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch
    )
    
    story = []
    styles = getSampleStyleSheet()
    
    # ---- CONTACT HEADER ----
    contact = content_json.get("contact", {})
    name = sanitize_text(contact.get("name", "Your Name"))
    
    # Name — large, bold, accent color
    name_style = ParagraphStyle(
        "Name",
        parent=styles["Normal"],
        fontName=bold_font,
        fontSize=20,
        textColor=accent,
        spaceAfter=4,
        alignment=TA_CENTER
    )
    story.append(Paragraph(name, name_style))
    
    # Contact info line
    contact_parts = []
    if contact.get("email"): contact_parts.append(contact["email"])
    if contact.get("phone"): contact_parts.append(contact["phone"])
    if contact.get("location"): contact_parts.append(contact["location"])
    if contact.get("linkedin"): contact_parts.append(contact["linkedin"])
    if contact.get("github"): contact_parts.append(contact["github"])
    if contact.get("portfolio"): contact_parts.append(contact["portfolio"])
    
    if contact_parts:
        contact_style = ParagraphStyle(
            "Contact",
            parent=styles["Normal"],
            fontName=font,
            fontSize=9,
            textColor=colors.HexColor("#374151"),
            spaceAfter=8,
            alignment=TA_CENTER
        )
        story.append(Paragraph(" | ".join(contact_parts), contact_style))
    
    # Divider line
    story.append(HRFlowable(
        width="100%", 
        thickness=1.5, 
        color=accent,
        spaceAfter=8
    ))
    
    # ---- SECTION STYLES ----
    section_header_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Normal"],
        fontName=bold_font,
        fontSize=11,
        textColor=accent,
        spaceAfter=4,
        spaceBefore=10,
        borderPadding=(0, 0, 2, 0),
    )
    
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName=font,
        fontSize=9.5,
        textColor=colors.HexColor("#1F2937"),
        spaceAfter=3,
        leading=14,
    )
    
    bold_body_style = ParagraphStyle(
        "BoldBody",
        parent=styles["Normal"],
        fontName=bold_font,
        fontSize=9.5,
        textColor=colors.HexColor("#111827"),
        spaceAfter=1,
    )
    
    italic_style = ParagraphStyle(
        "Italic",
        parent=styles["Normal"],
        fontName=font + "-Oblique" if "Helvetica" in font else font,
        fontSize=9,
        textColor=colors.HexColor("#6B7280"),
        spaceAfter=2,
    )
    
    bullet_style = ParagraphStyle(
        "Bullet",
        parent=styles["Normal"],
        fontName=font,
        fontSize=9.5,
        textColor=colors.HexColor("#1F2937"),
        spaceAfter=2,
        leftIndent=12,
        bulletIndent=0,
        leading=13,
    )
    
    def add_section_header(title):
        story.append(Paragraph(title.upper(), section_header_style))
        story.append(HRFlowable(
            width="100%",
            thickness=0.5,
            color=colors.HexColor("#D1D5DB"),
            spaceAfter=5
        ))
    
    # ---- SECTIONS — render in order from content_json ----
    section_order = content_json.get("section_order", [
        "summary", "experience", "education", "skills", 
        "projects", "certifications", "awards", "languages"
    ])
    
    # ---- SUMMARY ----
    if "summary" in section_order:
        summary_text = content_json.get("summary", "").strip()
        if summary_text:
            add_section_header("Professional Summary")
            story.append(Paragraph(sanitize_text(summary_text), body_style))
    
    # ---- EXPERIENCE ----
    if "experience" in section_order:
        experience = content_json.get("experience", [])
        if experience:
            add_section_header("Work Experience")
            for job in experience:
                # Company + dates row
                company = sanitize_text(job.get("company", ""))
                title = sanitize_text(job.get("title", ""))
                start = job.get("start_date", "")
                end = job.get("end_date", "Present")
                location = sanitize_text(job.get("location", ""))
                
                # Title bold, then company, then dates right-aligned
                story.append(Paragraph(f"<b>{title}</b>", bold_body_style))
                
                meta_parts = []
                if company: meta_parts.append(company)
                if location: meta_parts.append(location)
                date_str = f"{start} - {end}" if start else end
                
                story.append(Paragraph(
                    f"{' | '.join(meta_parts)}    {date_str}",
                    italic_style
                ))
                
                # Bullet points
                bullets = job.get("bullets", [])
                for bullet in bullets:
                    if bullet.strip():
                        story.append(Paragraph(
                            f"- {sanitize_text(bullet)}", 
                            bullet_style
                        ))
                
                story.append(Spacer(1, 5))
    
    # ---- EDUCATION ----
    if "education" in section_order:
        education = content_json.get("education", [])
        if education:
            add_section_header("Education")
            for edu in education:
                degree = sanitize_text(edu.get("degree", ""))
                school = sanitize_text(edu.get("school", ""))
                grad_year = edu.get("graduation_year", "")
                field = sanitize_text(edu.get("field", ""))
                gpa = edu.get("gpa", "")
                
                story.append(Paragraph(
                    f"<b>{degree}{' in ' + field if field else ''}</b>",
                    bold_body_style
                ))
                
                meta = school
                if grad_year: meta += f"    {grad_year}"
                if gpa: meta += f"  |  GPA: {gpa}"
                
                story.append(Paragraph(meta, italic_style))
                
                honors = edu.get("honors", [])
                for h in honors:
                    story.append(Paragraph(f"- {sanitize_text(h)}", bullet_style))
                
                story.append(Spacer(1, 4))
    
    # ---- SKILLS ----
    if "skills" in section_order:
        skills = content_json.get("skills", {})
        if skills:
            add_section_header("Skills")
            if isinstance(skills, dict):
                for category, skill_list in skills.items():
                    if skill_list:
                        skills_str = ", ".join(skill_list) if isinstance(skill_list, list) else str(skill_list)
                        story.append(Paragraph(
                            f"<b>{sanitize_text(category)}:</b> {sanitize_text(skills_str)}",
                            body_style
                        ))
            elif isinstance(skills, list):
                story.append(Paragraph(
                    ", ".join([sanitize_text(s) for s in skills]),
                    body_style
                ))
    
    # ---- PROJECTS ----
    if "projects" in section_order:
        projects = content_json.get("projects", [])
        if projects:
            add_section_header("Projects")
            for proj in projects:
                proj_name = sanitize_text(proj.get("name", ""))
                proj_tech = sanitize_text(proj.get("technologies", ""))
                proj_url = proj.get("url", "")
                proj_desc = sanitize_text(proj.get("description", ""))
                proj_bullets = proj.get("bullets", [])
                
                header_text = f"<b>{proj_name}</b>"
                if proj_tech: header_text += f"  |  {proj_tech}"
                story.append(Paragraph(header_text, bold_body_style))
                
                if proj_desc:
                    story.append(Paragraph(proj_desc, body_style))
                for bullet in proj_bullets:
                    if bullet.strip():
                        story.append(Paragraph(f"- {sanitize_text(bullet)}", bullet_style))
                
                story.append(Spacer(1, 4))
    
    # ---- CERTIFICATIONS ----
    if "certifications" in section_order:
        certs = content_json.get("certifications", [])
        if certs:
            add_section_header("Certifications")
            for cert in certs:
                name_c = sanitize_text(cert.get("name", ""))
                issuer = sanitize_text(cert.get("issuer", ""))
                year = cert.get("year", "")
                cert_line = name_c
                if issuer: cert_line += f" - {issuer}"
                if year: cert_line += f" ({year})"
                story.append(Paragraph(f"- {cert_line}", bullet_style))
    
    # ---- LANGUAGES ----
    if "languages" in section_order:
        languages = content_json.get("languages", [])
        if languages:
            add_section_header("Languages")
            lang_parts = []
            for lang in languages:
                if isinstance(lang, dict):
                    lang_parts.append(
                        f"{lang.get('language', '')} ({lang.get('proficiency', '')})"
                    )
                else:
                    lang_parts.append(str(lang))
            story.append(Paragraph(", ".join(lang_parts), body_style))
    
    # Build PDF
    doc.build(story)
    buffer.seek(0)
    return buffer.read()
