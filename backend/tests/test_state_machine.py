from app.services.case_service import ALLOWED_TRANSITIONS, CLOSED
from app.core.enums import CaseStatus


def test_all_statuses_have_rules():
    assert set(ALLOWED_TRANSITIONS) == set(CaseStatus.ALL)


def test_closed_is_terminal():
    for c in CLOSED: assert ALLOWED_TRANSITIONS[c] == set()


def test_happy_path_allowed():
    path = ["RESULT_RECORDED", "PATIENT_NOTIFIED", "PATIENT_ACKNOWLEDGED", "CONSULTATION_PENDING", "CONSULTED", "CONFIRMATORY_TEST_PENDING", "CONFIRMATORY_TEST_DONE",
            "REFERRAL_PENDING", "REFERRAL_ACCEPTED", "APPOINTMENT_BOOKED", "APPOINTMENT_MISSED", "RECOVERY_IN_PROGRESS", "APPOINTMENT_BOOKED", "APPOINTMENT_ATTENDED",
            "TREATMENT_OR_SURVEILLANCE_STARTED", "CLOSED_COMPLETED"]
    for a, b in zip(path, path[1:]): assert b in ALLOWED_TRANSITIONS[a], (a, b)


def test_disallowed():
    assert "APPOINTMENT_ATTENDED" not in ALLOWED_TRANSITIONS["PATIENT_NOTIFIED"]
    assert "REFERRAL_ACCEPTED" not in ALLOWED_TRANSITIONS["RESULT_RECORDED"]
