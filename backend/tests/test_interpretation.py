import pytest
from app.db.seed.programs import DIABETES, HYPERTENSION, CERVICAL
from app.services.interpretation_service import interpret
from app.core.errors import AppError


class P:
    def __init__(s, c): s.pathway_config = c


@pytest.mark.parametrize("v,lvl", [(6.4, "NORMAL"), (6.5, "ROUTINE_FOLLOWUP"), (8.9, "ROUTINE_FOLLOWUP"), (9.0, "PRIORITY"), (11.9, "PRIORITY"), (12.0, "URGENT")])
def test_hba1c(v, lvl): assert interpret(P(DIABETES), {"test_type": "HBA1C", "hba1c": v}).level == lvl


@pytest.mark.parametrize("s,d,lvl", [(139, 89, "NORMAL"), (140, 90, "ROUTINE_FOLLOWUP"), (160, 100, "PRIORITY"), (180, 120, "URGENT"), (186, 122, "URGENT")])
def test_bp(s, d, lvl): assert interpret(P(HYPERTENSION), {"sbp": s, "dbp": d}).level == lvl


def test_cervical_and_symptoms():
    assert interpret(P(CERVICAL), {"method": "VIA", "result": "POSITIVE"}).level == "PRIORITY"
    assert interpret(P(DIABETES), {"test_type": "RBS", "rbs": 320, "symptoms": ["VOMITING"]}).level == "URGENT"


def test_validation():
    with pytest.raises(AppError): interpret(P(DIABETES), {"test_type": "HBA1C"})
    with pytest.raises(AppError): interpret(P(DIABETES), {"test_type": "HBA1C", "hba1c": 99})


def test_hidden_fields_never_affect_interpretation():
    # Stale HbA1c left over after switching test type to RBS must be ignored (RBS 100 is NORMAL).
    assert interpret(P(DIABETES), {"test_type": "RBS", "rbs": 100, "hba1c": 14}).level == "NORMAL"
    assert interpret(P(DIABETES), {"test_type": "HBA1C", "hba1c": 7, "rbs": 500}).level == "ROUTINE_FOLLOWUP"


def test_sanitize_inputs_drops_hidden_and_coerces_numbers():
    from app.services.interpretation_service import sanitize_inputs
    out = sanitize_inputs(DIABETES, {"test_type": "RBS", "rbs": "320", "hba1c": 14, "symptoms": [], "bogus": 1})
    assert out == {"test_type": "RBS", "rbs": 320}
    assert sanitize_inputs(HYPERTENSION, {"sbp": "150", "dbp": 95.0}) == {"sbp": 150, "dbp": 95}
