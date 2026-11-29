from sqlalchemy import select
from app.ai import explainer
from app.core.errors import NotFound
from app.db.models import Program


def list_programs(db): return list(db.scalars(select(Program)))


def get_config(db, code: str) -> Program:
    p = db.scalar(select(Program).where(Program.code == code))
    if not p: raise NotFound("PROGRAM_NOT_FOUND", f"Program {code} not found")
    return p


def public_view(p: Program) -> dict:
    cfg = p.pathway_config
    ex = {l: explainer.render("result_notice", l, {"name": "{name}", "program_code": p.code, "level": "PRIORITY", "contact": "{contact}"}) for l in ("en", "ta", "hi")}
    return {"code": p.code, "name": p.name, "is_active": p.is_active, "display_name": cfg["display_name"], "input_fields": cfg["input_fields"],
            "explainer_preview": ex, "confirmatory_test_name": cfg["confirmatory_test_name"], "sla_hours": cfg["sla_hours"],
            "thresholds_note": "Demo thresholds – configurable, to be validated by clinical governance"}
