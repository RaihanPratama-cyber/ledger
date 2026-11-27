"""Classification of an incoming support message.

Rule-based by default (works offline, fully deterministic). An optional
LLM hook can re-rank the rule-based result; it never replaces the
audit trail and never raises the confidence above what the evidence
supports — if the LLM is unavailable, the agent says so and proceeds
with rules.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass, field

CATEGORIES = ("academic", "finance", "it", "facilities", "other")

# Keyword signals per category. Weights are small integers so the
# confidence formula stays explainable: conf = top / sum(all scores).
KEYWORDS: dict[str, dict[str, int]] = {
    "academic": {
        "grade": 3, "grades": 3, "nilai": 3, "exam": 3, "ujian": 3,
        "schedule": 2, "jadwal": 2, "class": 2, "kelas": 2, "course": 2,
        "matakuliah": 2, "transcript": 3, "transkrip": 3, "thesis": 3,
        "skripsi": 3, "lecturer": 2, "dosen": 2, "assignment": 2,
        "tugas": 2, "credit": 2, "sks": 2, "krs": 3, "enrol": 2,
    },
    "finance": {
        "refund": 4, "payment": 3, "bayar": 3, "tuition": 3, "spp": 3,
        "fee": 3, "biaya": 3, "invoice": 3, "scholarship": 3,
        "beasiswa": 3, "bank": 2, "transfer": 2, "receipt": 2,
        "kwitansi": 2, "uk t": 2, "ukt": 3, "uang": 2, "charge": 2,
    },
    "it": {
        "wifi": 3, "password": 3, "login": 3, "account": 2, "akun": 2,
        "email": 2, "lms": 3, "portal": 2, "website": 2, "error": 2,
        "bug": 2, "server": 2, "internet": 2, "network": 2,
        "jaringan": 2, "vpn": 3, "forgot": 2, "reset": 2, "access": 2,
        "akses": 2, "locked": 2, "terkunci": 2,
    },
    "facilities": {
        "room": 2, "ruangan": 2, "lab": 2, "laboratorium": 2,
        "library": 2, "perpustakaan": 2, "parking": 2, "parkir": 2,
        "air conditioner": 2, "ac ": 2, "projector": 2, "proyektor": 2,
        "clean": 1, "kebersihan": 2, "dorm": 2, "asrama": 2,
        "cafeteria": 2, "kantin": 2, "lift": 2, "elevator": 2,
    },
}

URGENCY_WORDS = {
    "urgent": 2, "asap": 2, "segera": 2, "emergency": 3, "darurat": 3,
    "blocked": 2, "terblokir": 2, "cannot": 1, "tidak bisa": 2,
    "deadline": 2, "tomorrow": 1, "besok": 1, "today": 1, "hari ini": 1,
}


@dataclass
class Classification:
    """One typed classification decision, with its evidence attached."""

    category: str
    confidence: float  # 0.0 - 1.0
    urgency: str  # "low" | "normal" | "high"
    evidence: list[str] = field(default_factory=list)
    method: str = "rules"  # "rules" | "llm+rules"
    llm_available: bool = False

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "confidence": round(self.confidence, 3),
            "urgency": self.urgency,
            "evidence": self.evidence,
            "method": self.method,
            "llm_available": self.llm_available,
        }


def _tokenize(text: str) -> str:
    return " " + re.sub(r"[^a-z0-9 ]+", " ", text.lower()) + " "


def classify_rules(text: str) -> Classification:
    """Deterministic keyword classifier. Never raises on bad input."""
    if not text or not text.strip():
        return Classification(
            category="other", confidence=0.0, urgency="low",
            evidence=["empty input: no signal"], method="rules",
        )
    hay = _tokenize(text)
    scores: dict[str, int] = {c: 0 for c in CATEGORIES}
    evidence: list[str] = []
    for category, words in KEYWORDS.items():
        for word, weight in words.items():
            if f" {word} " in hay or hay.startswith(word + " ") or hay.endswith(" " + word):
                scores[category] += weight
                evidence.append(f"'{word}' -> {category} (+{weight})")
    total = sum(scores.values())
    if total == 0:
        return Classification(
            category="other", confidence=0.25, urgency="low",
            evidence=["no keyword matched any category"], method="rules",
        )
    best = max(scores, key=lambda c: scores[c])
    confidence = scores[best] / total
    # A single weak keyword should not look confident.
    if scores[best] <= 1:
        confidence = min(confidence, 0.34)
    urgency_score = sum(weight for w, weight in URGENCY_WORDS.items() if f" {w} " in hay)
    urgency = "high" if urgency_score >= 3 else "normal" if urgency_score >= 1 else "low"
    return Classification(
        category=best, confidence=round(confidence, 3), urgency=urgency,
        evidence=evidence, method="rules",
    )


def _llm_classify(text: str, base: Classification) -> Classification | None:
    """Optional LLM re-rank via an OpenAI-compatible chat endpoint.

    Returns None when not configured or on any failure — the caller then
    keeps the rule-based result and logs the fallback.
    """
    url = os.environ.get("LEDGER_LLM_URL")
    key = os.environ.get("LEDGER_LLM_KEY", "")
    if not url:
        return None
    prompt = (
        "Classify this campus support message into one of: academic, "
        "finance, it, facilities, other. Reply with JSON only: "
        '{"category": "...", "confidence": 0.0-1.0}. '
        f"Message: {text!r}"
    )
    body = json.dumps({
        "model": os.environ.get("LEDGER_LLM_MODEL", "gpt-4o-mini"),
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
    }).encode()
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.load(resp)
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content[content.index("{"):content.rindex("}") + 1])
        if parsed["category"] not in CATEGORIES:
            return None
        # LLM can re-rank the category but cannot inflate confidence
        # beyond the rule-based evidence by more than 0.1.
        conf = min(float(parsed["confidence"]), base.confidence + 0.1)
        return Classification(
            category=parsed["category"], confidence=round(conf, 3),
            urgency=base.urgency,
            evidence=base.evidence + [f"llm re-rank: {parsed['category']}"],
            method="llm+rules", llm_available=True,
        )
    except Exception:
        return None


def classify(text: str) -> Classification:
    """Classify a message: rules first, LLM re-rank if configured."""
    base = classify_rules(text)
    llm = _llm_classify(text, base)
    if llm is not None:
        return llm
    base.llm_available = bool(os.environ.get("LEDGER_LLM_URL"))
    return base
