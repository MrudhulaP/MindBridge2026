"""
MindBridge NLP Engine
Text preprocessing, TF-IDF + keyword concern categorization, explainable matching,
rule-based fallback, and non-diagnostic crisis keyword safety flagging.
Academic prototype — NOT a clinical diagnostic system.
"""
from __future__ import annotations

import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

CONCERN_CATEGORIES = [
    "Academic pressure",
    "Stress",
    "Loneliness",
    "Sleep difficulties",
    "Relationship concerns",
    "Financial concerns",
    "Emotional difficulties",
    "General well-being",
    "Other",
]

CATEGORIES: dict[str, list[str]] = {
    "Academic pressure": [
        "assignments deadlines workload study pressure falling behind grades coursework syllabus",
        "exam test midterm finals marks revision cannot concentrate studying for exams",
        "academic performance cgpa attendance backlog submission stress projects",
    ],
    "Stress": [
        "overwhelmed stressed tense burnt out exhausted pressure too much on my plate",
        "anxious worried nervous racing thoughts panic cannot relax restless",
        "pressure expectations coping burnout daily routine feels too heavy",
    ],
    "Loneliness": [
        "lonely alone isolated no friends disconnected nobody understands me left out",
        "homesick missing family away from home hostel no one to talk to",
        "socially isolated excluded struggling to make friends on campus",
    ],
    "Sleep difficulties": [
        "cannot sleep insomnia sleepless nights waking up tired exhausted fatigue",
        "late night studying irregular sleep schedule nightmares trouble falling asleep",
        "low energy sleepy all day poor sleep quality unrefreshed",
    ],
    "Relationship concerns": [
        "fight with friend roommate conflict breakup partner family tension argument",
        "relationship issues trust communication problems peer conflict",
        "misunderstanding friends family expectations relationship stress",
    ],
    "Financial concerns": [
        "money fees tuition scholarship loan debt financial stress expenses rent",
        "part time job afford hostel fees budget financial burden family income",
        "worried about paying college fees money issues financial pressure",
    ],
    "Emotional difficulties": [
        "sad depressed hopeless empty numb crying low mood overwhelmed emotionally",
        "feeling down worthless unmotivated lost interest struggling emotionally",
        "grief heartbreak emotional pain heavy heart feeling broken",
    ],
    "General well-being": [
        "doing okay managing fine balanced routine positive grateful calm hopeful",
        "looking to improve focus study habits wellness routine healthy lifestyle",
        "checking in normal week mixed feelings seeking general support tips",
    ],
}

_CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "Academic pressure": ["assignment", "assignments", "exam", "exams", "midterm", "final", "grade", "grades", "cgpa", "study", "studying", "deadline", "deadlines", "coursework", "syllabus", "concentrate", "focus", "lecture", "semester"],
    "Stress": ["stress", "stressed", "overwhelmed", "overwhelming", "anxious", "anxiety", "nervous", "worried", "panic", "burnout", "pressure", "tense"],
    "Loneliness": ["lonely", "alone", "isolated", "homesick", "friends", "disconnected", "left out", "nobody", "miss home"],
    "Sleep difficulties": ["sleep", "sleeping", "insomnia", "sleepless", "awake", "tired", "exhausted", "fatigue", "nightmare", "rest"],
    "Relationship concerns": ["relationship", "breakup", "partner", "girlfriend", "boyfriend", "roommate", "parents", "family fight", "argument", "conflict"],
    "Financial concerns": ["money", "fee", "fees", "tuition", "loan", "scholarship", "debt", "financial", "rent", "afford", "expense", "expenses"],
    "Emotional difficulties": ["sad", "depressed", "hopeless", "empty", "numb", "crying", "worthless", "unmotivated", "grief", "heartbreak"],
    "General well-being": ["okay", "fine", "good", "grateful", "calm", "balanced", "routine", "habit", "habits", "motivated"],
}

_AREA_KEYWORDS: dict[str, list[str]] = {
    "Academic workload": ["workload", "assignment", "assignments", "coursework", "homework", "project", "deadline", "deadlines"],
    "Difficulty concentrating": ["concentrate", "focus", "distracted", "attention", "mind wanders", "cannot focus"],
    "Examination pressure": ["exam", "exams", "test", "finals", "midterm", "grade", "grades", "mark", "revision"],
    "Social disconnection": ["lonely", "alone", "isolated", "no friends", "disconnected", "left out"],
    "Emotional exhaustion": ["tired", "exhausted", "drained", "burnout", "burnt out", "fatigue", "overwhelmed"],
    "Sleep difficulties": ["sleep", "sleeping", "insomnia", "awake", "sleepless", "rest"],
    "Anxiety & stress response": ["anxious", "anxiety", "nervous", "worried", "panic", "stress", "stressed"],
    "Low mood": ["sad", "depressed", "hopeless", "empty", "numb", "down", "crying"],
    "Relationship strain": ["roommate", "breakup", "partner", "conflict", "argument", "relationship"],
    "Financial pressure": ["money", "fee", "fees", "loan", "tuition", "financial", "afford", "rent"],
}

_CATEGORY_RECOMMENDATIONS: dict[str, list[str]] = {
    "Academic pressure": ["Study planning & 25-minute focus blocks", "Academic mentoring", "Counsellor consultation"],
    "Stress": ["4-4-4-4 breathing & grounding", "MindBridge Vibes relaxation", "Counsellor consultation"],
    "Loneliness": ["Peer-support circles", "Campus Connect clubs & events", "Counsellor consultation"],
    "Sleep difficulties": ["Sleep hygiene checklist", "Evening mindfulness routine", "Stress reduction guide"],
    "Relationship concerns": ["Peer listener check-in", "Guided reflection prompts", "Counsellor consultation"],
    "Financial concerns": ["Student financial aid & mentoring office", "Stress management tools", "Counsellor consultation"],
    "Emotional difficulties": ["Counsellor consultation", "Peer-support circles", "Guided self-care resources"],
    "General well-being": ["Daily well-being check-ins", "Campus activities", "Mindfulness & focus sessions"],
    "Other": ["Self-help resources", "Peer-support circles", "Counsellor consultation"],
}

_CRISIS_PATTERNS = [
    r"\bsuicid(e|al)\b",
    r"\bkill\s+myself\b",
    r"\bend\s+my\s+life\b",
    r"\bself[-\s]?harm\b",
    r"\bhurt\s+myself\b",
    r"\bwant\s+to\s+die\b",
    r"\bno\s+reason\s+to\s+live\b",
    r"\bnot\s+safe\b",
]

_corpus_labels: list[str] = []
_corpus_texts: list[str] = []
for _label, _phrases in CATEGORIES.items():
    for _phrase in _phrases:
        _corpus_labels.append(_label)
        _corpus_texts.append(_phrase)

_vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
_category_vectors = _vectorizer.fit_transform(_corpus_texts)


def clean_and_tokenize(text: str) -> tuple[str, list[str]]:
    cleaned = re.sub(r"[^a-zA-Z0-9\s']", " ", (text or "").lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    tokens = [tok for tok in cleaned.split() if len(tok) > 1]
    return cleaned, tokens


def detect_crisis_language(text: str) -> bool:
    lowered = (text or "").lower()
    return any(re.search(pattern, lowered) for pattern in _CRISIS_PATTERNS)


def _extract_observed_areas(cleaned_text: str, concern: str) -> list[str]:
    found = [
        area
        for area, keywords in _AREA_KEYWORDS.items()
        if any(kw in cleaned_text for kw in keywords)
    ]
    if not found:
        fallback_map = {
            "Academic pressure": ["Academic workload"],
            "Stress": ["Anxiety & stress response"],
            "Loneliness": ["Social disconnection"],
            "Sleep difficulties": ["Sleep difficulties"],
            "Relationship concerns": ["Relationship strain"],
            "Financial concerns": ["Financial pressure"],
            "Emotional difficulties": ["Low mood"],
            "General well-being": ["General emotional state"],
            "Other": ["Personal reflection"],
        }
        found = fallback_map.get(concern, ["Personal reflection"])
    return found[:4]


def classify_text(text: str) -> dict:
    """
    Combines TF-IDF cosine similarity with transparent keyword matching
    and a rule-based fallback for low-confidence inputs.
    """
    cleaned, tokens = clean_and_tokenize(text)
    crisis_detected = detect_crisis_language(text)

    if not cleaned:
        return {
            "concern": "Other",
            "confidence": 0.0,
            "low_confidence": True,
            "rule_fallback_used": True,
            "matched_terms": [],
            "observed_areas": ["General emotional state"],
            "recommendations": _CATEGORY_RECOMMENDATIONS["Other"],
            "explanation": "No text was provided, so you can select the category that fits best.",
            "crisis_detected": False,
            "safety_resources": None,
        }

    # 1. TF-IDF cosine similarity across category corpus
    vec = _vectorizer.transform([cleaned])
    sims = cosine_similarity(vec, _category_vectors).flatten()

    tfidf_scores: dict[str, float] = {cat: 0.0 for cat in CATEGORIES}
    for idx, sim in enumerate(sims):
        cat = _corpus_labels[idx]
        if float(sim) > tfidf_scores[cat]:
            tfidf_scores[cat] = float(sim)

    # 2. Keyword overlap score & matched terms for explainability
    keyword_hits: dict[str, list[str]] = {}
    combined_scores: dict[str, float] = {}
    for cat, kws in _CATEGORY_KEYWORDS.items():
        hits = [kw for kw in kws if (kw in cleaned or kw in tokens)]
        keyword_hits[cat] = hits
        kw_score = min(len(hits) * 0.16, 0.55)
        combined_scores[cat] = round(min(tfidf_scores.get(cat, 0.0) * 1.15 + kw_score, 0.99), 3)

    best_cat = max(combined_scores, key=lambda k: combined_scores[k])
    confidence = combined_scores[best_cat]
    matched_terms = keyword_hits.get(best_cat, [])[:6]
    low_confidence = confidence < 0.25
    rule_fallback_used = False

    if low_confidence:
        # Rule-based fallback: if any category had a keyword hit, use it; else 'Other'
        hit_cats = [(cat, len(hits)) for cat, hits in keyword_hits.items() if hits]
        if hit_cats:
            hit_cats.sort(key=lambda item: item[1], reverse=True)
            best_cat = hit_cats[0][0]
            matched_terms = keyword_hits[best_cat][:6]
            confidence = max(confidence, 0.24)
            rule_fallback_used = True
        else:
            best_cat = "Other"
            rule_fallback_used = True

    observed_areas = _extract_observed_areas(cleaned, best_cat)
    if matched_terms:
        explanation = (
            f"Matched themes around {', '.join(matched_terms[:3])} "
            f"({best_cat}, confidence {round(confidence * 100)}%)."
        )
    elif rule_fallback_used:
        explanation = "Confidence is low for automatic categorization; please confirm or adjust the category below."
    else:
        explanation = f"Text phrasing aligned closely with {best_cat} support topics."

    safety_resources = None
    if crisis_detected:
        safety_resources = {
            "message": (
                "Your words suggest you may be going through intense distress. MindBridge cannot provide "
                "emergency intervention and counsellors do not monitor submissions continuously. Please reach out "
                "to a trusted person and contact emergency or crisis support immediately."
            ),
            "contacts": [
                {"label": "India National Emergency", "number": "112"},
                {"label": "Tele-MANAS (24/7 Mental Health Helpline, India)", "number": "14416"},
                {"label": "Tele-MANAS Toll-Free", "number": "1-800-891-4416"},
                {"label": "International Suicide & Crisis Lifeline (US/Global)", "number": "988"},
            ],
        }

    return {
        "concern": best_cat,
        "confidence": round(float(confidence), 3),
        "low_confidence": low_confidence,
        "rule_fallback_used": rule_fallback_used,
        "matched_terms": matched_terms,
        "observed_areas": observed_areas,
        "recommendations": _CATEGORY_RECOMMENDATIONS.get(best_cat, _CATEGORY_RECOMMENDATIONS["Other"]),
        "explanation": explanation,
        "crisis_detected": crisis_detected,
        "safety_resources": safety_resources,
    }
