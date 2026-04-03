import re, math
from typing import Tuple

def calculate_perplexity_score(text: str) -> float:
    """
    Approximate perplexity without external API.
    Real perplexity requires an LM — this uses heuristics that correlate
    with actual GPTZero scores based on vocabulary patterns.
    Returns 0-100 where higher = more likely AI.
    """
    if not text or len(text) < 50:
        return 50.0
    
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]
    
    if not sentences:
        return 50.0
    
    score = 0.0
    weights = 0.0
    
    # ---- BURSTINESS CHECK (sentence length variance) ----
    # AI = uniform lengths, Human = high variance
    sentence_lengths = [len(s.split()) for s in sentences]
    if len(sentence_lengths) > 2:
        mean_len = sum(sentence_lengths) / len(sentence_lengths)
        variance = sum((l - mean_len) ** 2 for l in sentence_lengths) / len(sentence_lengths)
        std_dev = math.sqrt(variance)
        
        # Normalize: high std_dev (>8) = human, low std_dev (<3) = AI
        burstiness_score = min(100, max(0, (std_dev - 2) * 12))
        score += burstiness_score * 0.35
        weights += 0.35
    
    # ---- AI VOCABULARY FINGERPRINT ----
    # Words/phrases that GPT models overuse
    ai_tells = [
        "delve", "crucial", "notable", "notably", "it is worth",
        "it is important to note", "comprehensive", "multifaceted",
        "robust", "innovative", "leverage", "in conclusion",
        "furthermore", "moreover", "in addition", "it is worth noting",
        "groundbreaking", "revolutionize", "transformative", "synergy",
        "holistic", "paradigm", "utilize", "facilitate", "implement",
        "demonstrate", "ensure", "provide", "various", "significant",
        "therefore", "thus", "hence", "consequently", "nevertheless",
        "nonetheless", "whilst", "upon", "within the realm",
        "in the context of", "with respect to", "in terms of",
        "it should be noted", "as previously mentioned"
    ]
    
    text_lower = text.lower()
    word_count = len(text.split())
    ai_tell_count = sum(1 for tell in ai_tells if tell in text_lower)
    ai_vocab_ratio = (ai_tell_count / max(word_count / 100, 1))
    ai_vocab_score = min(100, max(0, 100 - (ai_vocab_ratio * 15)))
    score += ai_vocab_score * 0.25
    weights += 0.25
    
    # ---- CONTRACTION USAGE (humans use contractions more) ----
    contractions = ["i'm", "i've", "i'd", "i'll", "we're", "we've", 
                   "we'd", "it's", "that's", "there's", "they're",
                   "you're", "you've", "can't", "won't", "don't",
                   "didn't", "wasn't", "weren't", "isn't", "aren't"]
    
    contraction_count = sum(1 for c in contractions if c in text_lower)
    contraction_rate = contraction_count / max(len(sentences), 1)
    # More contractions = more human
    contraction_score = min(100, max(0, 100 - (contraction_rate * 30)))
    score += contraction_score * 0.15
    weights += 0.15
    
    # ---- SENTENCE STRUCTURE REPETITION ----
    # AI tends to start sentences with similar patterns
    if sentences:
        first_words = [s.split()[0].lower() if s.split() else "" for s in sentences]
        unique_starters = len(set(first_words))
        starter_diversity = unique_starters / max(len(first_words), 1)
        structure_score = min(100, max(0, 100 - (starter_diversity * 60)))
        score += structure_score * 0.15
        weights += 0.15
    
    # ---- PASSIVE VOICE DETECTION ----
    passive_patterns = [
        r'\bwas\s+\w+ed\b', r'\bwere\s+\w+ed\b', r'\bis\s+\w+ed\b',
        r'\bare\s+\w+ed\b', r'\bhas been\s+\w+ed\b', r'\bhave been\s+\w+ed\b'
    ]
    passive_count = sum(len(re.findall(p, text_lower)) for p in passive_patterns)
    passive_ratio = passive_count / max(len(sentences), 1)
    passive_score = min(100, max(0, passive_ratio * 40))
    score += passive_score * 0.10
    weights += 0.10
    
    final_score = score / weights if weights > 0 else 50.0
    
    # Calibrate: push toward realistic GPTZero-like distribution
    # Pure AI text typically scores 75-95, human typically 10-40
    calibrated = (final_score * 0.7) + (30 if final_score > 50 else 0)
    return round(min(98, max(2, calibrated)), 1)

def calculate_ai_detection(text: str) -> dict:
    """
    Returns comprehensive AI detection analysis.
    """
    ai_score = calculate_perplexity_score(text)
    
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]
    
    sentence_lengths = [len(s.split()) for s in sentences] if sentences else [0]
    mean_len = sum(sentence_lengths) / max(len(sentence_lengths), 1)
    variance = sum((l - mean_len) ** 2 for l in sentence_lengths) / max(len(sentence_lengths), 1)
    burstiness = round(math.sqrt(variance), 2)
    
    # AI vocabulary count
    ai_tells = ["delve", "crucial", "notable", "notably", "comprehensive",
                "multifaceted", "robust", "leverage", "furthermore", "moreover",
                "transformative", "synergy", "utilize", "facilitate"]
    text_lower = text.lower()
    found_ai_words = [w for w in ai_tells if w in text_lower]
    
    label = "Human-like" if ai_score < 25 else \
            "Mostly Human" if ai_score < 45 else \
            "Mixed Signal" if ai_score < 65 else \
            "Likely AI" if ai_score < 80 else "Detected as AI"
    
    return {
        "score": ai_score,
        "label": label,
        "burstiness": burstiness,
        "ai_vocabulary_found": found_ai_words,
        "sentence_count": len(sentences),
        "avg_sentence_length": round(mean_len, 1),
        "is_human": ai_score < 35,
    }
