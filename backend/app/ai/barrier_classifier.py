"""Keyword/phrase lexicon barrier classifier (en/ta/hi + romanised). Low confidence -> OTHER + human review."""
from dataclasses import dataclass

LEX = {
    "DISTANCE": ["far", "distance", "too far", "long way", "தூரம்", "தொலை", "dooram", "thooram", "doorathu", "door", "दूर", "दूरी", "dur "],
    "COST": ["cost", "money", "expensive", "afford", "fees", "costly", "செலவு", "பணம்", "காசு", "panam", "selavu", "kaasu", "paisa", "पैसा", "पैसे", "खर्च", "महंगा", "kharcha"],
    "WORK_TIMING": ["work", "job", "shift", "duty", "busy", "time off", "leave", "boss", "வேலை", "velai", "velaikku", "काम", "kaam", "नौकरी", "छुट्टी"],
    "LANGUAGE": ["language", "translator", "can't speak", "மொழி", "mozhi", "भाषा", "bhasha"],
    "FEAR_STIGMA": ["afraid", "fear", "scared", "shy", "embarrass", "stigma", "what people", "பயம்", "bayam", "payam", "வெட்கம்", "vetkam", "डर", "शर्म", "sharm", "लोग क्या"],
    "FAMILY_CARE_DUTY": ["children", "kids", "family", "mother", "father", "husband", "wife", "caregiver", "குழந்தை", "kulandhai", "அம்மா", "குடும்பம்", "kudumbam", "बच्चे", "bachche", "परिवार", "घर", "देखभाल"],
    "FORGOT": ["forgot", "forget", "slipped my mind", "மறந்து", "marandhu", "maranthu", "भूल", "bhool", "याद नहीं", "yaad nahi"],
    "TRANSPORT": ["bus", "transport", "vehicle", "no ride", "fare", "பேருந்து", "பஸ்", "vandi", "வண்டி", "बस", "गाड़ी", "gaadi", "sawari"],
    "NOT_UNDERSTOOD": ["don't understand", "did not understand", "dont understand", "confused", "unclear", "புரியவில்லை", "puriyala", "puriyavillai", "theriyala", "समझ नहीं", "samajh nahi"],
    "PROVIDER_UNAVAILABLE": ["doctor not there", "no doctor", "was closed", "not available", "cancelled", "no slot", "டாக்டர் இல்லை", "doctor illa", "डॉक्टर नहीं", "band tha", "बंद"],
}
ONE_TAP = {"1": "DISTANCE", "2": "COST", "3": "WORK_TIMING", "4": "LANGUAGE", "5": "FEAR_STIGMA", "6": "FAMILY_CARE_DUTY"}


@dataclass
class BarrierInference:
    category: str
    confidence: float
    matched_keywords: list
    needs_human_review: bool = False


def classify(text: str, lang: str = "en") -> BarrierInference:
    t = (text or "").strip().lower()
    if t in ONE_TAP:
        return BarrierInference(ONE_TAP[t], 1.0, [t])
    scores, hits = {}, {}
    for cat, kws in LEX.items():
        for k in kws:
            if k.lower() in t:
                w = 1.5 if " " in k.strip() else 1.0
                scores[cat] = scores.get(cat, 0) + w
                hits.setdefault(cat, []).append(k.strip())
    if not scores:
        return BarrierInference("OTHER", 0.0, [], True)
    total = sum(scores.values())
    best = max(scores, key=lambda c: (scores[c], c))
    conf = round(scores[best] / total, 2)
    if conf < 0.4:
        return BarrierInference("OTHER", conf, hits[best], True)
    return BarrierInference(best, conf, hits[best], False)


BARRIER_TO_INTERVENTIONS = {
    "DISTANCE": ["NEARER_PROVIDER_OFFER", "TELECONSULT_OFFER", "TRANSPORT_HELP"],
    "COST": ["NEARER_PROVIDER_OFFER", "COST_SUPPORT_INFO", "COORDINATOR_CALL"],
    "WORK_TIMING": ["EVENING_SLOT_OFFER", "TELECONSULT_OFFER", "RESCHEDULE_OFFER"],
    "LANGUAGE": ["LANGUAGE_SWITCH", "COORDINATOR_CALL"],
    "FEAR_STIGMA": ["COORDINATOR_CALL", "COMMUNITY_WORKER_VISIT"],
    "FAMILY_CARE_DUTY": ["TELECONSULT_OFFER", "RESCHEDULE_OFFER"],
    "FORGOT": ["SMS_REMINDER", "VOICE_CALL"],
    "TRANSPORT": ["TRANSPORT_HELP", "NEARER_PROVIDER_OFFER"],
    "NOT_UNDERSTOOD": ["VOICE_CALL", "COORDINATOR_CALL"],
    "PROVIDER_UNAVAILABLE": ["NEARER_PROVIDER_OFFER"],   # + auto re-match referral
    "OTHER": ["COORDINATOR_CALL"],
}
