import os, re, json
import anthropic
from typing import Optional

# AI vocabulary blacklist
AI_VOCABULARY_BLACKLIST = [
    "delve", "delves", "delving",
    "crucial", "crucially", 
    "notable", "notably",
    "it is worth noting", "it is worth mentioning",
    "it is important to note", "it should be noted",
    "comprehensive", "comprehensively",
    "multifaceted", "multi-faceted",
    "robust", "robustly",
    "innovative", "innovatively",
    "leverage", "leveraging", "leveraged",
    "in conclusion", "to conclude",
    "furthermore", "moreover",
    "in addition to", "additionally",
    "nevertheless", "nonetheless",
    "groundbreaking", "revolutionary", "revolutionize",
    "transformative", "paradigm shift",
    "synergy", "synergistic", "holistic",
    "utilize", "utilization", "utilizing",
    "facilitate", "facilitation",
    "demonstrate", "demonstrates",
    "ensure", "ensures", "ensuring",
    "provide", "provides", "providing",
    "implement", "implementation",
    "therefore", "thus", "hence",
    "consequently", "as a result of this",
    "in the realm of", "within the realm",
    "with respect to", "in terms of",
    "it can be seen that", "it is evident that",
]

def build_humanizer_prompt(
    text: str,
    keywords_to_preserve: list,
    voice_sample: Optional[str] = None,
    section_type: str = "general"
) -> str:
    
    kw_list = ", ".join(keywords_to_preserve[:20]) if keywords_to_preserve else "none specified"
    
    voice_instruction = ""
    if voice_sample and len(voice_sample.strip()) > 20:
        voice_instruction = f"""
VOICE MATCHING — match the style of this writing sample:
"{voice_sample}"
Replicate: sentence length patterns, vocabulary level, tone, use of 
first person. Do not copy the content — only the style.
"""
    
    section_instructions = {
        "experience": "This is work experience bullet points. Use strong action verbs. Include specific metrics where logical. Keep ATS keyword density high.",
        "summary": "This is a professional summary. 3-5 sentences. First person. Conversational but professional.",
        "skills": "This is a skills section. Keep it as-is, just remove AI vocabulary if present.",
        "cover_letter": "This is a cover letter. More conversational. Show genuine enthusiasm. First person throughout.",
        "general": "Professional written content. Maintain the structure and meaning."
    }
    
    section_note = section_instructions.get(section_type, section_instructions["general"])
    
    return f"""You are rewriting professional resume/career content to sound authentically human.
Your goal: eliminate AI detection signals while keeping every ATS keyword intact.

SECTION TYPE: {section_type}
{section_note}

{voice_instruction}

STRICT RULES — follow every single one:

1. SENTENCE VARIETY (most important):
   - Short sentences (3-8 words) must appear every 3-4 sentences minimum
   - At least 2 sentences must be over 20 words
   - NEVER write 3 consecutive sentences of similar length
   - Mix: short punchy → longer analytical → short again

2. CONTRACTIONS (use them):
   - Replace "I am" → "I'm", "I have" → "I've", "I would" → "I'd"
   - 2-4 contractions per 100 words feels natural
   - Use in informal transitions but not in formal achievement bullets

3. ACTIVE VOICE ONLY:
   - "I managed" not "was managed by"
   - "I built" not "was built"
   - "I led" not "was responsible for leading"

4. SPECIFIC NUMBERS:
   - Keep ALL existing numbers and metrics exactly as-is
   - If vague impact is described ("significantly improved"), 
     keep it vague but rephrase naturally

5. CONTROLLED IMPERFECTION (makes text human):
   - Occasionally start a sentence with "And" or "But"
   - Use a very short sentence after a long one for emphasis
   - One colloquialism per paragraph is natural

6. VOCABULARY BLACKLIST — NEVER USE ANY OF THESE:
   {', '.join(AI_VOCABULARY_BLACKLIST[:25])}
   
7. ATS KEYWORDS — CRITICAL — NEVER CHANGE THESE:
   These exact terms must appear unchanged in your output: {kw_list}
   Do not rephrase, synonym-replace, or remove any of them.
   You may change words AROUND them but not the keywords themselves.

8. STRUCTURE:
   - Keep the same number of bullet points if input has bullets
   - Keep the same general structure (sections, order)
   - Do NOT add new sections or remove existing ones
   - Do NOT change job titles, company names, dates, or metrics

OUTPUT RULES:
- Output the rewritten text ONLY
- No preamble like "Here is the rewritten version:"
- No explanation after the text
- No markdown formatting unless the input used it
- Same approximate length as input (±15%)

INPUT TEXT TO REWRITE:
{text}"""

async def humanize_text(
    text: str,
    keywords_to_preserve: list = None,
    voice_sample: str = None,
    section_type: str = "general",
    max_passes: int = 2
) -> dict:
    """
    Main humanization function.
    Returns: output text, passes used, success status
    """
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    
    if not api_key or "placeholder" in api_key.lower():
        # Demo mode — return modified text without real API
        demo_output = demo_humanize(text)
        return {
            "output": demo_output,
            "passes": 1,
            "success": True,
            "demo_mode": True,
            "message": "Demo mode — add ANTHROPIC_API_KEY to .env for real humanization"
        }
    
    client = anthropic.Anthropic(api_key=api_key)
    
    current_text = text
    passes_used = 0
    
    for pass_num in range(max_passes):
        passes_used += 1
        
        try:
            prompt = build_humanizer_prompt(
                current_text,
                keywords_to_preserve or [],
                voice_sample,
                section_type
            )
            
            message = client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=4000,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            result = message.content[0].text.strip()
            
            # Clean up any accidental preamble
            prefixes_to_remove = [
                "here is the rewritten", "here's the rewritten",
                "here is a rewritten", "rewritten version:",
                "here is the humanized", "humanized version:"
            ]
            result_lower = result[:100].lower()
            for prefix in prefixes_to_remove:
                if prefix in result_lower:
                    result = result[result_lower.index(prefix) + len(prefix):].strip()
                    # Remove any colon or newline after prefix
                    result = result.lstrip(':\n').strip()
                    break
            
            current_text = result
            
            # Check if second pass is needed (only if first pass still has many AI tells)
            if pass_num == 0 and max_passes > 1:
                from services.detection_service import calculate_ai_detection
                detection = calculate_ai_detection(current_text)
                if detection["score"] < 50:
                    break  # Good enough, skip second pass
        
        except Exception as e:
            print(f"Humanization pass {pass_num + 1} failed: {e}")
            if passes_used == 1:
                return {
                    "output": text,
                    "passes": passes_used,
                    "success": False,
                    "error": str(e)
                }
            break
    
    return {
        "output": current_text,
        "passes": passes_used,
        "success": True,
        "demo_mode": False
    }

def demo_humanize(text: str) -> str:
    """
    Fallback when no API key: apply basic transformations to demonstrate 
    the concept without real AI.
    """
    result = text
    
    # Replace AI vocabulary
    replacements = {
        "delve into": "dig into",
        "delve": "explore",
        "crucial": "key",
        "notable": "worth mentioning",
        "furthermore": "also",
        "moreover": "and",
        "utilize": "use",
        "facilitate": "help",
        "demonstrate": "show",
        "comprehensive": "thorough",
        "leverage": "use",
        "implement": "build",
        "in conclusion": "to wrap up",
        "robust": "strong",
        "innovative": "new",
        "ensure": "make sure",
        "provide": "give",
        "multifaceted": "complex",
        "it is worth noting": "worth noting",
        "it is important to note": "importantly",
        "therefore": "so",
        "thus": "so",
        "hence": "so",
    }
    
    for ai_word, human_word in replacements.items():
        pattern = re.compile(re.escape(ai_word), re.IGNORECASE)
        result = pattern.sub(human_word, result)
    
    # Add a contraction or two (simple transformations)
    result = re.sub(r'\bi am\b', "I'm", result, flags=re.IGNORECASE)
    result = re.sub(r'\bi have\b', "I've", result, flags=re.IGNORECASE)
    result = re.sub(r'\bi would\b', "I'd", result, flags=re.IGNORECASE)
    result = re.sub(r'\bwe are\b', "we're", result, flags=re.IGNORECASE)
    result = re.sub(r'\bit is\b', "it's", result, flags=re.IGNORECASE)
    
    return result

def extract_keywords_from_text(text: str) -> list:
    """Extract ATS keywords from text to preserve during humanization."""
    tech_skills = [
        "python", "javascript", "typescript", "java", "c++", "go", "rust",
        "react", "next.js", "vue", "angular", "node.js", "fastapi", "django",
        "aws", "azure", "gcp", "docker", "kubernetes", "terraform",
        "postgresql", "mysql", "mongodb", "redis", "elasticsearch",
        "machine learning", "deep learning", "nlp", "tensorflow", "pytorch",
        "sql", "pandas", "numpy", "scikit-learn", "spark",
        "agile", "scrum", "ci/cd", "git", "github", "jira",
        "rest api", "graphql", "microservices", "devops", "linux",
    ]
    
    text_lower = text.lower()
    found = []
    for skill in tech_skills:
        if re.search(r'\b' + re.escape(skill) + r'\b', text_lower):
            found.append(skill)
    
    return found
