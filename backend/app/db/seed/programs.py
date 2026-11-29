"""Program pathway configs. ALL THRESHOLDS ARE DEMO VALUES — configurable, pending clinical governance validation."""

def _sla(urgent, priority, routine):
    keys = ["notify", "ack", "consult", "confirm_test", "referral_accept", "appointment", "closure"]
    return {"URGENT": dict(zip(keys, urgent)), "PRIORITY": dict(zip(keys, priority)), "ROUTINE_FOLLOWUP": dict(zip(keys, routine))}


STD_SLA = _sla((1, 4, 24, 48, 12, 72, 720), (6, 24, 72, 168, 48, 168, 1080), (24, 72, 168, 336, 72, 336, 1080))
EVID = ["PATIENT_ATTENDED_SPECIALIST", "TREATMENT_STARTED", "SURVEILLANCE_SCHEDULED", "NORMAL_CONFIRMATORY_RESULT"]

DIABETES = {
    "program_code": "DIABETES",
    "display_name": {"en": "Diabetes screening", "ta": "நீரிழிவு பரிசோதனை", "hi": "मधुमेह जाँच"},
    "input_fields": [
        {"key": "test_type", "label": "Test type", "type": "select", "options": ["HBA1C", "RBS", "FBS"], "required": True},
        {"key": "hba1c", "label": "HbA1c (%)", "type": "number", "min": 3, "max": 18, "step": 0.1, "show_if": {"test_type": "HBA1C"}},
        {"key": "rbs", "label": "Random blood sugar (mg/dL)", "type": "number", "min": 30, "max": 700, "show_if": {"test_type": "RBS"}},
        {"key": "fbs", "label": "Fasting blood sugar (mg/dL)", "type": "number", "min": 30, "max": 700, "show_if": {"test_type": "FBS"}},
        {"key": "symptoms", "label": "Symptoms present", "type": "multiselect",
         "options": ["EXCESS_THIRST", "FREQUENT_URINATION", "BLURRED_VISION", "WEIGHT_LOSS", "VOMITING", "DROWSINESS"]},
    ],
    "rules": [
        {"id": "D_URGENT_1", "if": "hba1c>=12 OR rbs>=400 OR (rbs>=300 AND symptoms contains VOMITING)", "level": "URGENT", "reason_key": "diab.urgent.very_high"},
        {"id": "D_PRIORITY_1", "if": "hba1c>=9 OR rbs>=300 OR fbs>=200", "level": "PRIORITY", "reason_key": "diab.priority.high"},
        {"id": "D_ROUTINE_1", "if": "(hba1c>=6.5 AND hba1c<9) OR (fbs>=126 AND fbs<200) OR (rbs>=200 AND rbs<300)", "level": "ROUTINE_FOLLOWUP", "reason_key": "diab.routine.elevated"},
        {"id": "D_NORMAL", "if": "else", "level": "NORMAL", "reason_key": "diab.normal"},
    ],
    "confirmatory_test_required": True,
    "confirmatory_test_name": "Fasting plasma glucose + HbA1c (lab)",
    "confirmatory_skip_if_levels": [],
    "referral": {"specialty": "ENDOCRINOLOGY_OR_PHYSICIAN", "required_for_levels": ["PRIORITY", "URGENT"], "primary_care_manageable_levels": ["ROUTINE_FOLLOWUP"]},
    "sla_hours": STD_SLA, "closure_evidence_any_of": EVID, "auto_consult_levels": ["PRIORITY", "URGENT"], "create_case_for_normal": True,
}

HYPERTENSION = {
    "program_code": "HYPERTENSION",
    "display_name": {"en": "Blood pressure screening", "ta": "இரத்த அழுத்தப் பரிசோதனை", "hi": "ब्लड प्रेशर जाँच"},
    "input_fields": [
        {"key": "sbp", "label": "Systolic BP (mmHg)", "type": "number", "min": 60, "max": 260, "step": 1, "required": True},
        {"key": "dbp", "label": "Diastolic BP (mmHg)", "type": "number", "min": 30, "max": 160, "step": 1, "required": True},
        {"key": "symptoms", "label": "Symptoms present", "type": "multiselect", "options": ["CHEST_PAIN", "SEVERE_HEADACHE", "BREATHLESSNESS", "VISION_CHANGE"]},
    ],
    "rules": [
        {"id": "H_URGENT_1", "if": "sbp>=180 OR dbp>=120", "level": "URGENT", "reason_key": "htn.urgent.crisis"},
        {"id": "H_PRIORITY_1", "if": "sbp>=160 OR dbp>=100", "level": "PRIORITY", "reason_key": "htn.priority.stage2"},
        {"id": "H_ROUTINE_1", "if": "sbp>=140 OR dbp>=90", "level": "ROUTINE_FOLLOWUP", "reason_key": "htn.routine.elevated"},
        {"id": "H_NORMAL", "if": "else", "level": "NORMAL", "reason_key": "htn.normal"},
    ],
    "confirmatory_test_required": True,
    "confirmatory_test_name": "Repeat BP on 2 separate days / ambulatory BP",
    "confirmatory_skip_if_levels": [],
    "referral": {"specialty": "CARDIOLOGY_OR_PHYSICIAN", "required_for_levels": ["PRIORITY", "URGENT"], "primary_care_manageable_levels": ["ROUTINE_FOLLOWUP"]},
    "sla_hours": STD_SLA, "closure_evidence_any_of": EVID, "auto_consult_levels": ["PRIORITY", "URGENT"], "create_case_for_normal": True,
}

CERVICAL = {
    "program_code": "CERVICAL_CANCER",
    "display_name": {"en": "Cervical cancer screening", "ta": "கர்ப்பப்பை வாய் பரிசோதனை", "hi": "गर्भाशय ग्रीवा जाँच"},
    "input_fields": [
        {"key": "method", "label": "Screening method", "type": "select", "options": ["VIA", "PAP", "HPV_DNA"], "required": True},
        {"key": "result", "label": "Result", "type": "select",
         "options": ["NEGATIVE", "POSITIVE", "ABNORMAL_CELLS", "HIGH_GRADE", "HPV_POSITIVE_NORMAL_CYTOLOGY"], "required": True},
    ],
    "rules": [
        {"id": "C_URGENT_1", "if": "result==HIGH_GRADE", "level": "URGENT", "reason_key": "cx.urgent.high_grade"},
        {"id": "C_PRIORITY_1", "if": "result==POSITIVE OR result==ABNORMAL_CELLS", "level": "PRIORITY", "reason_key": "cx.priority.positive"},
        {"id": "C_ROUTINE_1", "if": "result==HPV_POSITIVE_NORMAL_CYTOLOGY", "level": "ROUTINE_FOLLOWUP", "reason_key": "cx.routine.hpv"},
        {"id": "C_NORMAL", "if": "else", "level": "NORMAL", "reason_key": "cx.normal"},
    ],
    "confirmatory_test_required": True,
    "confirmatory_test_name": "Colposcopy ± biopsy",
    "confirmatory_skip_if_levels": [],
    "referral": {"specialty": "GYNAECOLOGY_ONCOLOGY", "required_for_levels": ["PRIORITY", "URGENT"], "primary_care_manageable_levels": []},
    "sla_hours": STD_SLA, "closure_evidence_any_of": EVID, "auto_consult_levels": ["PRIORITY", "URGENT"], "create_case_for_normal": True,
}

BREAST = {
    "program_code": "BREAST_CANCER",
    "display_name": {"en": "Breast cancer screening", "ta": "மார்பகப் பரிசோதனை", "hi": "स्तन कैंसर जाँच"},
    "input_fields": [
        {"key": "method", "label": "Method", "type": "select", "options": ["CBE", "MAMMOGRAPHY"], "required": True},
        {"key": "birads", "label": "BI-RADS (0-6)", "type": "number", "min": 0, "max": 6, "step": 1, "required": True},
    ],
    "rules": [
        {"id": "B_URGENT_1", "if": "birads>=4", "level": "URGENT", "reason_key": "bc.urgent.birads45"},
        {"id": "B_PRIORITY_1", "if": "birads==0 OR birads==3", "level": "PRIORITY", "reason_key": "bc.priority.birads03"},
        {"id": "B_NORMAL", "if": "else", "level": "NORMAL", "reason_key": "bc.normal"},
    ],
    "confirmatory_test_required": True, "confirmatory_test_name": "Diagnostic imaging + biopsy", "confirmatory_skip_if_levels": [],
    "referral": {"specialty": "BREAST_SURGERY", "required_for_levels": ["PRIORITY", "URGENT"], "primary_care_manageable_levels": []},
    "sla_hours": STD_SLA, "closure_evidence_any_of": EVID, "auto_consult_levels": ["PRIORITY", "URGENT"], "create_case_for_normal": True,
}

PROGRAMS = [
    ("DIABETES", "Diabetes screening", True, DIABETES),
    ("HYPERTENSION", "Hypertension screening", True, HYPERTENSION),
    ("CERVICAL_CANCER", "Cervical cancer screening", True, CERVICAL),
    ("BREAST_CANCER", "Breast cancer screening (stretch, config-only)", False, BREAST),
]

REASON_TEXT = {
    "diab.urgent.very_high": "HbA1c ≥ 12 % or very high blood sugar", "diab.priority.high": "HbA1c ≥ 9 % or high blood sugar",
    "diab.routine.elevated": "Blood sugar in elevated range", "diab.normal": "Within normal range",
    "htn.urgent.crisis": "BP ≥ 180 systolic or ≥ 120 diastolic", "htn.priority.stage2": "BP ≥ 160/100",
    "htn.routine.elevated": "BP ≥ 140/90", "htn.normal": "BP below 140/90",
    "cx.urgent.high_grade": "High-grade abnormality reported", "cx.priority.positive": "Screening test positive / abnormal cells",
    "cx.routine.hpv": "HPV positive with normal cytology", "cx.normal": "Negative screening result",
    "bc.urgent.birads45": "BI-RADS 4-6", "bc.priority.birads03": "BI-RADS 0 or 3", "bc.normal": "BI-RADS 1-2",
}
