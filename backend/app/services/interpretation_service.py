"""Safe rule evaluator (no eval). Grammar: or := and (OR and)* ; and := cmp (AND cmp)* ;
cmp := atom [(>=|<=|>|<|==|contains) atom] ; atom := number | ident | ( or )"""
import re
from dataclasses import dataclass, field
from app.core.errors import AppError
from app.db.seed.programs import REASON_TEXT

TOKEN = re.compile(r"\s*(>=|<=|==|>|<|\(|\)|[A-Za-z_][A-Za-z0-9_.]*|-?\d+(?:\.\d+)?)")


@dataclass
class Interpretation:
    level: str
    reasons: list[str] = field(default_factory=list)
    rule_id: str = ""
    is_urgent: bool = False
    reason_key: str = ""


def _tokens(s: str) -> list[str]:
    out, pos = [], 0
    s = s.strip()
    while pos < len(s):
        m = TOKEN.match(s, pos)
        if not m:
            raise ValueError(f"bad token at {pos} in rule: {s!r}")
        out.append(m.group(1))
        pos = m.end()
    return out


class _Parser:
    def __init__(self, toks): self.t, self.i = toks, 0
    def peek(self): return self.t[self.i] if self.i < len(self.t) else None
    def take(self): v = self.peek(); self.i += 1; return v
    def parse(self):
        n = self.or_()
        if self.peek() is not None: raise ValueError("trailing tokens")
        return n
    def or_(self):
        n = self.and_()
        while (self.peek() or "").upper() == "OR":
            self.take(); n = ("or", n, self.and_())
        return n
    def and_(self):
        n = self.cmp()
        while (self.peek() or "").upper() == "AND":
            self.take(); n = ("and", n, self.cmp())
        return n
    def cmp(self):
        left = self.atom()
        p = self.peek()
        if p in (">=", "<=", ">", "<", "==") or (p or "").lower() == "contains":
            op = self.take().lower(); return ("cmp", op, left, self.atom())
        return left
    def atom(self):
        t = self.take()
        if t == "(":
            n = self.or_()
            if self.take() != ")": raise ValueError("missing )")
            return n
        if t is None: raise ValueError("unexpected end")
        try: return ("num", float(t))
        except ValueError: return ("id", t)


def _val(node, raw, literal_ok):
    if node[0] == "num": return node[1]
    if node[0] == "id":
        v = raw.get(node[1])
        if v is None and literal_ok: return node[1]
        return v
    return _eval(node, raw)


def _num(v):
    try: return float(v)
    except (TypeError, ValueError): return None


def _eval(node, raw) -> bool:
    k = node[0]
    if k == "or": return _eval(node[1], raw) or _eval(node[2], raw)
    if k == "and": return _eval(node[1], raw) and _eval(node[2], raw)
    if k == "cmp":
        op = node[1]
        left, right = _val(node[2], raw, False), _val(node[3], raw, True)
        if op == "contains": return isinstance(left, (list, str)) and right in left
        if op == "==":
            if left is None: return False
            ln, rn = _num(left), _num(right)
            return ln == rn if ln is not None and rn is not None else str(left) == str(right)
        ln, rn = _num(left), _num(right)
        if ln is None or rn is None: return False
        return {">=": ln >= rn, "<=": ln <= rn, ">": ln > rn, "<": ln < rn}[op]
    v = _val(node, raw, False)
    return bool(v)


_cache: dict[str, tuple] = {}


def evaluate(expr: str, raw: dict) -> bool:
    if expr.strip().lower() == "else": return True
    if expr not in _cache: _cache[expr] = _Parser(_tokens(expr)).parse()
    return bool(_eval(_cache[expr], raw))


def _shown(f: dict, raw: dict) -> bool:
    cond = f.get("show_if")
    return not cond or all(raw.get(k) == v for k, v in cond.items())


def validate_inputs(cfg: dict, raw: dict) -> list[str]:
    errs = []
    for f in cfg["input_fields"]:
        if not _shown(f, raw): continue
        k, v = f["key"], raw.get(f["key"])
        required = f.get("required") or "show_if" in f
        if v in (None, "", []):
            if required: errs.append(f"{f['label']} is required")
            continue
        t = f["type"]
        if t == "number":
            n = _num(v)
            if n is None: errs.append(f"{f['label']} must be a number"); continue
            if "min" in f and n < f["min"] or "max" in f and n > f["max"]:
                errs.append(f"{f['label']} must be between {f.get('min')} and {f.get('max')}")
        elif t == "select" and v not in f["options"]:
            errs.append(f"{f['label']} must be one of {f['options']}")
        elif t == "multiselect" and (not isinstance(v, list) or any(x not in f["options"] for x in v)):
            errs.append(f"{f['label']} has invalid options")
    return errs


def sanitize_inputs(cfg: dict, raw: dict) -> dict:
    """Keep only fields that exist in the program config AND are currently shown (show_if), dropping blanks.
    Number fields are coerced to numbers. This stops a stale hidden value (e.g. an old HbA1c left in the form after
    switching to RBS) from silently changing the interpretation or being stored on the screening."""
    out: dict = {}
    for f in cfg["input_fields"]:
        k = f["key"]
        if not _shown(f, raw): continue
        v = raw.get(k)
        if v in (None, "", []): continue
        if f["type"] == "number":
            n = _num(v)
            v = n if n is not None else v
            if isinstance(v, float) and v.is_integer(): v = int(v)
        out[k] = v
    return out


def interpret(program, raw_values: dict) -> Interpretation:
    cfg = program.pathway_config if hasattr(program, "pathway_config") else program
    errs = validate_inputs(cfg, raw_values)
    if errs: raise AppError("VALIDATION_ERROR", "; ".join(errs), 400, {"errors": errs})
    clean = sanitize_inputs(cfg, raw_values)
    for r in cfg["rules"]:
        if evaluate(r["if"], clean):
            txt = REASON_TEXT.get(r["reason_key"], r["reason_key"])
            return Interpretation(r["level"], [f"{txt} (rule {r['id']})"], r["id"], r["level"] == "URGENT", r["reason_key"])
    return Interpretation("NORMAL", ["No rule matched"], "NONE", False, "")


def validate_only(program, raw_values) -> list[str]:
    return validate_inputs(program.pathway_config, raw_values)
