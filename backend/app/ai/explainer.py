"""Template-first multilingual explainer with guardrails. LLM rewrite is optional and always falls back."""
import json
import os
import re
from app.ai import llm_adapter

_T = None
BLOCK = [r"diagnos", r"you have (cancer|diabetes|hypertension|a tumou?r)", r"\b\d+(\.\d+)?\s?(mg|ml|mcg|units?)\b",
         r"metformin|insulin|amlodipine|atenolol|tamoxifen|glimepiride|telmisartan"]
LANGS = ("en", "ta", "hi")


def T() -> dict:
    global _T
    if _T is None:
        with open(os.path.join(os.path.dirname(__file__), "templates", "templates.json"), encoding="utf-8") as f:
            _T = json.load(f)
    return _T


def guardrail_check(text: str) -> bool:
    return not any(re.search(p, text, re.I) for p in BLOCK)


def _lang(l): return l if l in LANGS else "en"


def _fmt_deadline(d, lang):
    if d is None: return "the due date"
    return d.strftime("%d %b") if lang == "en" else d.strftime("%d/%m")


def _base_ctx(ctx, lang):
    t = T()
    lvl = ctx.get("level", "ROUTINE_FOLLOWUP")
    return {"name": ctx.get("name", ""), "program": t["program_names"].get(ctx.get("program_code", "DIABETES"), t["program_names"]["DIABETES"])[lang],
            "level_phrase": t["level_phrase"][lvl][lang], "next_step": t["next_step"][lvl][lang],
            "deadline": _fmt_deadline(ctx.get("deadline"), lang), "contact": ctx.get("contact", ""), "org": ctx.get("org", ""),
            "when": ctx.get("when", ""), "offer": ""}


def render(template_key: str, language: str, ctx: dict) -> str:
    lang = _lang(language)
    t, c = T(), _base_ctx(ctx, _lang(language))
    lvl = ctx.get("level", "ROUTINE_FOLLOWUP")
    if template_key == "result_notice":
        kind = "normal" if lvl == "NORMAL" else "urgent" if lvl == "URGENT" else "standard"
        tpl = t["notice"][kind][lang]
    elif template_key == "recovery_offer":
        c["offer"] = t["offers"].get(ctx.get("intervention_type", "SMS_REMINDER"), t["offers"]["SMS_REMINDER"])[lang]
        tpl = t["recovery_offer"][lang]
    else:
        tpl = t[template_key][lang]
    text = tpl.format(**c)
    if not guardrail_check(text):
        text = t["notice"]["standard"]["en"].format(**_base_ctx(ctx, "en"))   # safe fallback
    return text


def render_notice(ctx: dict, language: str) -> str:
    return render("result_notice", language, ctx)


def reading_level(text: str) -> str:
    words = text.split()
    if not words: return "EASY"
    avg = sum(len(w) for w in words) / len(words)
    return "EASY" if len(words) <= 60 and avg <= 6.5 else "MODERATE"


def llm_rewrite(text: str, language: str) -> str:
    client = llm_adapter.get_client()
    if isinstance(client, llm_adapter.NullClient): return text
    try:
        out = client.complete("Rewrite for a low-literacy reader in the same language. Keep every fact, date and phone number. "
                              "Never add a diagnosis, medicine or dose. Output only the text.", text).strip()
        return out if out and guardrail_check(out) and len(out.split()) <= 120 else text
    except Exception:
        return text


def explain_case(ctx: dict, language: str) -> dict:
    lang = _lang(language)
    lvl = ctx.get("level", "ROUTINE_FOLLOWUP")
    text = llm_rewrite(render("app_explainer", lang, ctx), lang)
    t = T()
    return {
        "language": lang, "text": text, "audio_url": None, "reading_level": reading_level(text),
        "urgency_phrase": t["level_phrase"][lvl][lang], "next_step": t["next_step"][lvl][lang],
        "steps": t["steps"][lvl][lang],
        "comprehension": {"question": t["comprehension"]["question"][lang], "correct": "VISIT_DOCTOR",
                          "options": [{"key": k, "label": v[lang]} for k, v in t["comprehension"]["options"].items()]},
    }
