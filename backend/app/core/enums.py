"""Single source of enums (mirrored to contracts/enums.json). Plain-string constants."""


def _enum(name, *vals):
    return type(name, (), {**{v: v for v in vals}, "ALL": list(vals)})


Role = _enum("Role", "PATIENT", "CLINICIAN", "COORDINATOR", "SCREENING_WORKER", "ADMIN")
Language = _enum("Language", "en", "ta", "hi")
Channel = _enum("Channel", "APP", "SMS", "VOICE_CALL", "WHATSAPP", "COORDINATOR_CALL", "COMMUNITY_WORKER_VISIT")
OrgType = _enum("OrgType", "SCREENING_CENTRE", "LAB", "PRIMARY_CARE", "HOSPITAL", "SPECIALIST_CLINIC")
ProgramCode = _enum("ProgramCode", "DIABETES", "HYPERTENSION", "CERVICAL_CANCER", "BREAST_CANCER")
ActionabilityLevel = _enum("ActionabilityLevel", "NORMAL", "ROUTINE_FOLLOWUP", "PRIORITY", "URGENT")
CaseStatus = _enum(
    "CaseStatus", "RESULT_RECORDED", "PATIENT_NOTIFIED", "PATIENT_ACKNOWLEDGED", "CONSULTATION_PENDING",
    "CONSULTED", "CONFIRMATORY_TEST_PENDING", "CONFIRMATORY_TEST_DONE", "REFERRAL_PENDING",
    "REFERRAL_ACCEPTED", "APPOINTMENT_BOOKED", "APPOINTMENT_MISSED", "RECOVERY_IN_PROGRESS",
    "APPOINTMENT_ATTENDED", "TREATMENT_OR_SURVEILLANCE_STARTED", "CLOSED_COMPLETED",
    "CLOSED_NOT_ACTIONABLE", "CLOSED_PATIENT_DECLINED", "CLOSED_UNREACHABLE", "CLOSED_TRANSFERRED",
    "CLOSED_OTHER")
NotificationStatus = _enum("NotificationStatus", "QUEUED", "SENT", "DELIVERED", "READ", "ACKNOWLEDGED", "FAILED")
ConsultType = _enum("ConsultType", "PATIENT_CLINICIAN", "CLINICIAN_CLINICIAN")
ConsultMode = _enum("ConsultMode", "TELE", "IN_PERSON", "ASYNC_MESSAGE")
ConsultStatus = _enum("ConsultStatus", "REQUESTED", "SCHEDULED", "COMPLETED", "CANCELLED", "NO_SHOW")
ReferralStatus = _enum("ReferralStatus", "PENDING", "ACCEPTED", "REJECTED", "EXPIRED", "COMPLETED", "CANCELLED")
AppointmentStatus = _enum("AppointmentStatus", "OFFERED", "BOOKED", "ATTENDED", "MISSED", "CANCELLED", "RESCHEDULED")
AppointmentType = _enum("AppointmentType", "CONFIRMATORY_TEST", "SPECIALIST_CONSULT", "TREATMENT", "SURVEILLANCE")
AlertType = _enum("AlertType", "URGENT_RESULT", "OVERDUE_STEP", "UNASSIGNED_CASE", "REFERRAL_REJECTED",
                  "PATIENT_UNREACHABLE", "HIGH_DROPOFF_RISK", "BOTTLENECK")
AlertSeverity = _enum("AlertSeverity", "INFO", "WARNING", "CRITICAL")
AlertStatus = _enum("AlertStatus", "OPEN", "ACKNOWLEDGED", "RESOLVED")
BarrierCategory = _enum("BarrierCategory", "DISTANCE", "COST", "WORK_TIMING", "LANGUAGE", "FEAR_STIGMA",
                        "FAMILY_CARE_DUTY", "FORGOT", "TRANSPORT", "NOT_UNDERSTOOD", "PROVIDER_UNAVAILABLE", "OTHER")
InterventionType = _enum("InterventionType", "SMS_REMINDER", "VOICE_CALL", "COORDINATOR_CALL",
                         "COMMUNITY_WORKER_VISIT", "RESCHEDULE_OFFER", "NEARER_PROVIDER_OFFER", "TELECONSULT_OFFER",
                         "COST_SUPPORT_INFO", "LANGUAGE_SWITCH", "EVENING_SLOT_OFFER", "TRANSPORT_HELP")
InterventionStatus = _enum("InterventionStatus", "PLANNED", "EXECUTED", "SUCCEEDED", "FAILED", "SKIPPED")
ClosureEvidence = _enum("ClosureEvidence", "PATIENT_ATTENDED_SPECIALIST", "TREATMENT_STARTED",
                        "SURVEILLANCE_SCHEDULED", "NORMAL_CONFIRMATORY_RESULT", "PATIENT_DECLINED_DOCUMENTED",
                        "UNREACHABLE_AFTER_ATTEMPTS", "TRANSFERRED_OUT", "CLINICIAN_OVERRIDE")

STATUS_ORDER = list(CaseStatus.ALL)
CLOSED_STATUSES = [s for s in CaseStatus.ALL if s.startswith("CLOSED_")]

STATUS_LABELS = {
    "RESULT_RECORDED": "Result recorded", "PATIENT_NOTIFIED": "Patient informed",
    "PATIENT_ACKNOWLEDGED": "Patient acknowledged", "CONSULTATION_PENDING": "Consultation pending",
    "CONSULTED": "Consulted", "CONFIRMATORY_TEST_PENDING": "Confirmatory test pending",
    "CONFIRMATORY_TEST_DONE": "Confirmatory test done", "REFERRAL_PENDING": "Referral awaiting acceptance",
    "REFERRAL_ACCEPTED": "Referral accepted", "APPOINTMENT_BOOKED": "Appointment booked",
    "APPOINTMENT_MISSED": "Appointment missed", "RECOVERY_IN_PROGRESS": "Recovery in progress",
    "APPOINTMENT_ATTENDED": "Appointment attended", "TREATMENT_OR_SURVEILLANCE_STARTED": "Care started",
    "CLOSED_COMPLETED": "Closed – completed", "CLOSED_NOT_ACTIONABLE": "Closed – not actionable",
    "CLOSED_PATIENT_DECLINED": "Closed – patient declined", "CLOSED_UNREACHABLE": "Closed – unreachable",
    "CLOSED_TRANSFERRED": "Closed – transferred", "CLOSED_OTHER": "Closed – other",
}


def all_enums() -> dict:
    out = {}
    for n, v in list(globals().items()):
        if isinstance(v, type) and hasattr(v, "ALL") and n[0].isupper():
            out[n] = v.ALL
    out["status_labels"] = STATUS_LABELS
    out["status_order"] = STATUS_ORDER
    return out
