"""All tables (doc 02). Datetimes are naive UTC. JSON columns hold structured blobs."""
from datetime import date, datetime
from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core import clock
from app.db.base import Base, TimestampMixin, new_uuid

S = String
ID = lambda **k: mapped_column(S(36), primary_key=True, default=new_uuid, **k)  # noqa
FK = lambda t, **k: mapped_column(S(36), ForeignKey(t), **k)  # noqa


class Organization(Base, TimestampMixin):
    __tablename__ = "organizations"
    id: Mapped[str] = ID()
    name: Mapped[str] = mapped_column(S(200))
    org_type: Mapped[str] = mapped_column(S(30))
    district: Mapped[str] = mapped_column(S(80))
    city: Mapped[str] = mapped_column(S(80))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    phone: Mapped[str | None] = mapped_column(S(30), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    cost_tier: Mapped[int] = mapped_column(Integer, default=1)
    languages_supported: Mapped[list] = mapped_column(JSON, default=list)
    services: Mapped[list] = mapped_column(JSON, default=list)


class Patient(Base, TimestampMixin):
    __tablename__ = "patients"
    id: Mapped[str] = ID()
    mrn: Mapped[str] = mapped_column(S(30), unique=True)
    full_name: Mapped[str] = mapped_column(S(120), index=True)
    sex: Mapped[str] = mapped_column(S(1))
    date_of_birth: Mapped[date] = mapped_column(Date)
    phone: Mapped[str] = mapped_column(S(30), index=True)
    village_or_area: Mapped[str] = mapped_column(S(120), default="")
    district: Mapped[str] = mapped_column(S(80), default="")
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    preferred_language: Mapped[str] = mapped_column(S(5), default="en")
    preferred_channel: Mapped[str] = mapped_column(S(30), default="SMS")
    alt_channels: Mapped[list] = mapped_column(JSON, default=list)
    literacy_level: Mapped[str | None] = mapped_column(S(10), nullable=True)
    has_smartphone: Mapped[bool] = mapped_column(Boolean, default=False)
    has_caregiver: Mapped[bool] = mapped_column(Boolean, default=False)
    caregiver_name: Mapped[str | None] = mapped_column(S(120), nullable=True)
    caregiver_phone: Mapped[str | None] = mapped_column(S(30), nullable=True)
    occupation_type: Mapped[str] = mapped_column(S(20), default="OTHER")
    monthly_income_band: Mapped[str | None] = mapped_column(S(10), nullable=True)
    consent_notifications: Mapped[bool] = mapped_column(Boolean, default=True)
    consent_share_across_providers: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_analytics: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_recorded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    origin_org_id: Mapped[str | None] = FK("organizations.id", nullable=True)

    @property
    def age_years(self) -> int:
        n, d = clock.now().date(), self.date_of_birth
        return n.year - d.year - ((n.month, n.day) < (d.month, d.day))


class User(Base, TimestampMixin):
    __tablename__ = "users"
    id: Mapped[str] = ID()
    email: Mapped[str] = mapped_column(S(200), unique=True)
    password_hash: Mapped[str] = mapped_column(S(100))
    full_name: Mapped[str] = mapped_column(S(120))
    role: Mapped[str] = mapped_column(S(20))
    org_id: Mapped[str | None] = FK("organizations.id", nullable=True)
    phone: Mapped[str | None] = mapped_column(S(30), nullable=True)
    specialty: Mapped[str | None] = mapped_column(S(60), nullable=True)
    language: Mapped[str] = mapped_column(S(5), default="en")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    patient_id: Mapped[str | None] = FK("patients.id", nullable=True)
    org = relationship("Organization", lazy="joined")


class Program(Base, TimestampMixin):
    __tablename__ = "programs"
    id: Mapped[str] = ID()
    code: Mapped[str] = mapped_column(S(30), unique=True)
    name: Mapped[str] = mapped_column(S(120))
    description: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    pathway_config: Mapped[dict] = mapped_column(JSON)


class Screening(Base, TimestampMixin):
    __tablename__ = "screenings"
    id: Mapped[str] = ID()
    patient_id: Mapped[str] = FK("patients.id", index=True)
    program_id: Mapped[str] = FK("programs.id")
    org_id: Mapped[str] = FK("organizations.id")
    performed_by_user_id: Mapped[str | None] = FK("users.id", nullable=True)
    performed_at: Mapped[datetime] = mapped_column(DateTime)
    raw_values: Mapped[dict] = mapped_column(JSON)
    interpretation: Mapped[dict] = mapped_column(JSON)
    actionability: Mapped[str] = mapped_column(S(20))
    idempotency_key: Mapped[str | None] = mapped_column(S(100), unique=True, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Case(Base, TimestampMixin):
    __tablename__ = "cases"
    id: Mapped[str] = ID()
    case_number: Mapped[str] = mapped_column(S(30), unique=True)
    patient_id: Mapped[str] = FK("patients.id", index=True)
    program_id: Mapped[str] = FK("programs.id")
    screening_id: Mapped[str] = FK("screenings.id")
    origin_org_id: Mapped[str] = FK("organizations.id", index=True)
    current_org_id: Mapped[str] = FK("organizations.id")
    status: Mapped[str] = mapped_column(S(40), index=True)
    actionability: Mapped[str] = mapped_column(S(20))
    is_urgent: Mapped[bool] = mapped_column(Boolean, default=False)
    is_escalated: Mapped[bool] = mapped_column(Boolean, default=False)
    owner_user_id: Mapped[str | None] = FK("users.id", nullable=True, index=True)
    owner_assigned_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    owner_role_required: Mapped[str | None] = mapped_column(S(20), nullable=True)
    follow_up_watcher_id: Mapped[str | None] = FK("users.id", nullable=True)
    current_step_due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    closure_type: Mapped[str | None] = mapped_column(S(40), nullable=True)
    closed_by_user_id: Mapped[str | None] = FK("users.id", nullable=True)
    closure_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_band: Mapped[str | None] = mapped_column(S(10), nullable=True)
    risk_explanation: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    recommended_intervention: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    delay_minutes_total: Mapped[int] = mapped_column(Integer, default=0)
    patient = relationship("Patient", lazy="joined")
    program = relationship("Program", lazy="joined")
    owner = relationship("User", foreign_keys=[owner_user_id], lazy="joined")
    current_org = relationship("Organization", foreign_keys=[current_org_id], lazy="joined")


class CaseEvent(Base, TimestampMixin):
    __tablename__ = "case_events"
    id: Mapped[str] = ID()
    case_id: Mapped[str] = FK("cases.id", index=True)
    event_type: Mapped[str] = mapped_column(S(40))
    from_status: Mapped[str | None] = mapped_column(S(40), nullable=True)
    to_status: Mapped[str | None] = mapped_column(S(40), nullable=True)
    actor_user_id: Mapped[str | None] = FK("users.id", nullable=True)
    actor_type: Mapped[str] = mapped_column(S(10), default="SYSTEM")
    occurred_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    visible_to_patient: Mapped[bool] = mapped_column(Boolean, default=False)
    message_key: Mapped[str] = mapped_column(S(60), default="")


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"
    id: Mapped[str] = ID()
    case_id: Mapped[str] = FK("cases.id", index=True)
    patient_id: Mapped[str] = FK("patients.id", index=True)
    channel: Mapped[str] = mapped_column(S(30))
    language: Mapped[str] = mapped_column(S(5))
    template_key: Mapped[str] = mapped_column(S(40))
    rendered_text: Mapped[str] = mapped_column(Text)
    audio_url: Mapped[str | None] = mapped_column(S(300), nullable=True)
    status: Mapped[str] = mapped_column(S(20))
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    attempt_no: Mapped[int] = mapped_column(Integer, default=1)
    failure_reason: Mapped[str | None] = mapped_column(S(200), nullable=True)
    purpose: Mapped[str] = mapped_column(S(30))


class Consultation(Base, TimestampMixin):
    __tablename__ = "consultations"
    id: Mapped[str] = ID()
    case_id: Mapped[str] = FK("cases.id", index=True)
    consult_type: Mapped[str] = mapped_column(S(30))
    mode: Mapped[str] = mapped_column(S(20))
    status: Mapped[str] = mapped_column(S(20))
    requested_by_user_id: Mapped[str | None] = FK("users.id", nullable=True)
    requested_by_patient: Mapped[bool] = mapped_column(Boolean, default=False)
    from_clinician_id: Mapped[str | None] = FK("users.id", nullable=True)
    to_clinician_id: Mapped[str | None] = FK("users.id", nullable=True, index=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    advice: Mapped[str | None] = mapped_column(Text, nullable=True)
    outcome: Mapped[str | None] = mapped_column(S(40), nullable=True)
    meeting_link: Mapped[str | None] = mapped_column(S(300), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class ConsultMessage(Base, TimestampMixin):
    __tablename__ = "consult_messages"
    id: Mapped[str] = ID()
    consultation_id: Mapped[str] = FK("consultations.id", index=True)
    sender_user_id: Mapped[str | None] = FK("users.id", nullable=True)
    sender_is_patient: Mapped[bool] = mapped_column(Boolean, default=False)
    body: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime] = mapped_column(DateTime)


class ConfirmatoryTest(Base, TimestampMixin):
    __tablename__ = "confirmatory_tests"
    id: Mapped[str] = ID()
    case_id: Mapped[str] = FK("cases.id", index=True)
    test_name: Mapped[str] = mapped_column(S(200))
    ordered_by_user_id: Mapped[str | None] = FK("users.id", nullable=True)
    ordered_at: Mapped[datetime] = mapped_column(DateTime)
    due_by: Mapped[datetime] = mapped_column(DateTime)
    performed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    org_id: Mapped[str | None] = FK("organizations.id", nullable=True)
    result_values: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    result_interpretation: Mapped[str | None] = mapped_column(S(20), nullable=True)
    status: Mapped[str] = mapped_column(S(20), default="ORDERED")


class Referral(Base, TimestampMixin):
    __tablename__ = "referrals"
    id: Mapped[str] = ID()
    case_id: Mapped[str] = FK("cases.id", index=True)
    from_org_id: Mapped[str] = FK("organizations.id")
    from_user_id: Mapped[str | None] = FK("users.id", nullable=True)
    to_org_id: Mapped[str] = FK("organizations.id", index=True)
    to_clinician_id: Mapped[str | None] = FK("users.id", nullable=True)
    specialty_required: Mapped[str] = mapped_column(S(60))
    urgency: Mapped[str] = mapped_column(S(20))
    status: Mapped[str] = mapped_column(S(20), index=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    clinical_summary: Mapped[str] = mapped_column(Text, default="")
    responded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    accept_by: Mapped[datetime] = mapped_column(DateTime)
    matched_by_ai: Mapped[bool] = mapped_column(Boolean, default=False)
    match_explanation: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    parent_referral_id: Mapped[str | None] = FK("referrals.id", nullable=True)


class ProviderSlot(Base, TimestampMixin):
    __tablename__ = "provider_slots"
    id: Mapped[str] = ID()
    org_id: Mapped[str] = FK("organizations.id")
    clinician_id: Mapped[str | None] = FK("users.id", nullable=True)
    service: Mapped[str] = mapped_column(S(60))
    slot_start: Mapped[datetime] = mapped_column(DateTime)
    slot_end: Mapped[datetime] = mapped_column(DateTime)
    mode: Mapped[str] = mapped_column(S(10), default="IN_PERSON")
    is_booked: Mapped[bool] = mapped_column(Boolean, default=False)
    appointment_id: Mapped[str | None] = mapped_column(S(36), nullable=True)
    __table_args__ = (Index("ix_slots_lookup", "org_id", "service", "is_booked", "slot_start"),)


class Appointment(Base, TimestampMixin):
    __tablename__ = "appointments"
    id: Mapped[str] = ID()
    case_id: Mapped[str] = FK("cases.id", index=True)
    patient_id: Mapped[str] = FK("patients.id")
    referral_id: Mapped[str | None] = FK("referrals.id", nullable=True)
    org_id: Mapped[str] = FK("organizations.id")
    clinician_id: Mapped[str | None] = FK("users.id", nullable=True)
    appointment_type: Mapped[str] = mapped_column(S(30))
    status: Mapped[str] = mapped_column(S(20))
    slot_id: Mapped[str | None] = mapped_column(S(36), nullable=True)
    slot_start: Mapped[datetime] = mapped_column(DateTime)
    slot_end: Mapped[datetime] = mapped_column(DateTime)
    offered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    booked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    attended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    missed_marked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reschedule_of_id: Mapped[str | None] = mapped_column(S(36), nullable=True)
    mode: Mapped[str] = mapped_column(S(10), default="IN_PERSON")
    travel_distance_km: Mapped[float] = mapped_column(Float, default=0)
    est_cost_inr: Mapped[int] = mapped_column(Integer, default=0)


class ProviderStat(Base):
    __tablename__ = "provider_stats"
    org_id: Mapped[str] = mapped_column(S(36), ForeignKey("organizations.id"), primary_key=True)
    service: Mapped[str] = mapped_column(S(60), primary_key=True)
    pending_referrals: Mapped[int] = mapped_column(Integer, default=0)
    avg_wait_days: Mapped[float] = mapped_column(Float, default=3)
    referral_acceptance_rate: Mapped[float] = mapped_column(Float, default=0.9)
    median_response_hours: Mapped[float] = mapped_column(Float, default=24)
    next_available_slot: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=clock.now)


class BarrierReport(Base, TimestampMixin):
    __tablename__ = "barrier_reports"
    id: Mapped[str] = ID()
    case_id: Mapped[str] = FK("cases.id", index=True)
    appointment_id: Mapped[str | None] = mapped_column(S(36), nullable=True)
    reported_by: Mapped[str] = mapped_column(S(20))
    category: Mapped[str] = mapped_column(S(30))
    free_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    severity: Mapped[int] = mapped_column(Integer, default=2)
    reported_at: Mapped[datetime] = mapped_column(DateTime)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    inferred_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)


class Intervention(Base, TimestampMixin):
    __tablename__ = "interventions"
    id: Mapped[str] = ID()
    case_id: Mapped[str] = FK("cases.id", index=True)
    barrier_report_id: Mapped[str | None] = FK("barrier_reports.id", nullable=True)
    type: Mapped[str] = mapped_column(S(30))
    channel: Mapped[str] = mapped_column(S(30))
    status: Mapped[str] = mapped_column(S(20))
    planned_at: Mapped[datetime] = mapped_column(DateTime)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    outcome_recorded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    outcome_success: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    recommended_by: Mapped[str] = mapped_column(S(10), default="AI")
    rationale: Mapped[dict] = mapped_column(JSON, default=dict)
    assigned_user_id: Mapped[str | None] = FK("users.id", nullable=True)


class Alert(Base, TimestampMixin):
    __tablename__ = "alerts"
    id: Mapped[str] = ID()
    case_id: Mapped[str | None] = FK("cases.id", nullable=True, index=True)
    org_id: Mapped[str | None] = FK("organizations.id", nullable=True)
    alert_type: Mapped[str] = mapped_column(S(30))
    severity: Mapped[str] = mapped_column(S(10))
    status: Mapped[str] = mapped_column(S(15), default="OPEN")
    title: Mapped[str] = mapped_column(S(300))
    detail: Mapped[str] = mapped_column(Text, default="")
    raised_at: Mapped[datetime] = mapped_column(DateTime)
    acknowledged_by_user_id: Mapped[str | None] = FK("users.id", nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    target_role: Mapped[str] = mapped_column(S(20))
    target_user_id: Mapped[str | None] = FK("users.id", nullable=True)
    __table_args__ = (Index("ix_alert_status_sev", "status", "severity"),)


class AIDecision(Base, TimestampMixin):
    __tablename__ = "ai_decisions"
    id: Mapped[str] = ID()
    case_id: Mapped[str | None] = FK("cases.id", nullable=True, index=True)
    module: Mapped[str] = mapped_column(S(15))
    input_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    output: Mapped[dict] = mapped_column(JSON, default=dict)
    explanation: Mapped[dict] = mapped_column(JSON, default=dict)
    model_version: Mapped[str] = mapped_column(S(40), default="")
    human_action: Mapped[str] = mapped_column(S(12), default="PENDING")
    human_user_id: Mapped[str | None] = FK("users.id", nullable=True)
    human_action_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ChannelBanditStat(Base):
    __tablename__ = "channel_bandit_stats"
    id: Mapped[str] = ID()
    segment_key: Mapped[str] = mapped_column(S(80), index=True)
    channel: Mapped[str] = mapped_column(S(30))
    alpha: Mapped[float] = mapped_column(Float, default=1)
    beta: Mapped[float] = mapped_column(Float, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=clock.now)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = ID()
    user_id: Mapped[str | None] = mapped_column(S(36), nullable=True)
    action: Mapped[str] = mapped_column(S(10))
    entity_type: Mapped[str] = mapped_column(S(30))
    entity_id: Mapped[str] = mapped_column(S(40))
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=clock.now)
    ip: Mapped[str | None] = mapped_column(S(45), nullable=True)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    key: Mapped[str] = mapped_column(S(100), primary_key=True)
    request_hash: Mapped[str] = mapped_column(S(64))
    response_json: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=clock.now)


class SimState(Base):
    __tablename__ = "sim_state"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    sim_now: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    speed_multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    offset_seconds: Mapped[float] = mapped_column(Float, default=0.0)  # extension: clock offset
