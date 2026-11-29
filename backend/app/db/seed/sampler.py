"""Draw realistic screening values from stored quantile tables, then rejection-sample to a target actionability level.
TARGET_MIX is a DEMO assumption (not prevalence)."""
import json, os
import numpy as np
from app.services.interpretation_service import interpret

D = json.load(open(os.path.join(os.path.dirname(__file__), "distributions.json")))
TARGET_MIX = {"NORMAL": .50, "ROUTINE_FOLLOWUP": .25, "PRIORITY": .20, "URGENT": .05}


def _draw(rng, table: dict, tail=False) -> float:
    qs = np.array([float(k) for k in table]); vs = np.array(list(table.values()))
    u = rng.uniform(.9, 1.0) if tail else rng.random()
    if u > qs[-1]:   # extrapolate beyond the 99th percentile
        return float(vs[-1] + (vs[-1] - vs[-3]) * (u - qs[-1]) / (1 - qs[-1]) * 2.0)
    return float(np.interp(u, qs, vs))


def _raw(rng, code: str, level: str, tail: bool):
    if code == "DIABETES":
        if rng.random() < .2:
            return {"test_type": "RBS", "rbs": int(np.clip(_draw(rng, D["glucose_pima"], tail) * 1.1 + rng.normal(0, 8), 40, 650))}
        return {"test_type": "HBA1C", "hba1c": round(float(np.clip(_draw(rng, D["hba1c"], tail) + rng.normal(0, .3), 3.5, 17)), 1)}
    if code == "HYPERTENSION":
        sbp, dbp = _draw(rng, D["sbp"], tail), _draw(rng, D["dbp"], tail)
        return {"sbp": int(np.clip(sbp, 70, 250)), "dbp": int(np.clip(min(dbp, sbp - 15), 40, 150))}
    if code == "CERVICAL_CANCER":
        return {"NORMAL": {"method": "VIA", "result": "NEGATIVE"}, "ROUTINE_FOLLOWUP": {"method": "HPV_DNA", "result": "HPV_POSITIVE_NORMAL_CYTOLOGY"},
                "PRIORITY": {"method": "VIA", "result": "POSITIVE"} if rng.random() < .65 else {"method": "PAP", "result": "ABNORMAL_CELLS"},
                "URGENT": {"method": "PAP", "result": "HIGH_GRADE"}}[level]
    raise ValueError(code)


def sample_for_level(rng, program, level: str) -> dict:
    code = program.code if hasattr(program, "code") else program["program_code"]
    for _ in range(3000):
        raw = _raw(rng, code, level, tail=level in ("PRIORITY", "URGENT") and rng.random() < .7)
        if interpret(program, raw).level == level: return raw
    raise RuntimeError(f"could not sample {code}/{level}")


def pick_level(rng) -> str:
    return rng.choice(list(TARGET_MIX), p=list(TARGET_MIX.values()))
