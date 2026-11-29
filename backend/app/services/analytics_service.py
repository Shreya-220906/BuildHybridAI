"""Read-only analytics. *_pct fields are percentages (0-100); summary closure/appointment/referral rates are 0-1 fractions (UI multiplies by 100). Only patients with consent_analytics=true are included."""
import statistics as st
from collections import defaultdict
from sqlalchemy import select
from app.core import clock
from app.db.models import (Appointment, BarrierReport, Case, CaseEvent, Intervention, Organization, Patient, ProviderStat, Referral)
from app.services import evaluation, sla_service

RANK = {"PATIENT_NOTIFIED": 1, "PATIENT_ACKNOWLEDGED": 2, "CONSULTATION_PENDING": 2, "CONSULTED": 3, "CONFIRMATORY_TEST_PENDING": 3, "CONFIRMATORY_TEST_DONE": 3,
        "REFERRAL_PENDING": 4, "REFERRAL_ACCEPTED": 4, "APPOINTMENT_BOOKED": 5, "APPOINTMENT_MISSED": 5, "RECOVERY_IN_PROGRESS": 5, "APPOINTMENT_ATTENDED": 6,
        "TREATMENT_OR_SURVEILLANCE_STARTED": 6, "CLOSED_COMPLETED": 7, "CLOSED_NOT_ACTIONABLE": 7}
STAGES = [("notified", "Notified"), ("acknowledged", "Acknowledged"), ("consulted", "Consulted"), ("referred", "Referred"), ("booked", "Booked"),
          ("attended", "Attended"), ("closed", "Closed")]


def _med(v): return round(st.median(v), 1) if v else None
def _p90(v): s = sorted(v); return round(s[min(len(s) - 1, int(len(s) * .9))], 1) if v else None
def _h(a, b): return (a - b).total_seconds() / 3600


def _load(db, f: dict):
    q = select(Case).join(Patient, Patient.id == Case.patient_id).where(Patient.consent_analytics.is_(True))
    if f.get("program_code"): q = q.where(Case.program.has(code=f["program_code"]))
    if f.get("org_id"): q = q.where(Case.origin_org_id == f["org_id"])
    if f.get("from"): q = q.where(Case.opened_at >= f["from"])
    if f.get("to"): q = q.where(Case.opened_at <= f["to"])
    cases = list(db.scalars(q))
    ids = {c.id for c in cases}
    ev = defaultdict(list)
    for e in db.scalars(select(CaseEvent).order_by(CaseEvent.occurred_at)):
        if e.case_id in ids: ev[e.case_id].append(e)
    return cases, ev


def _first(evs, to=None, et=None):
    for e in evs:
        if (to and e.to_status == to) or (et and e.event_type == et): return e.occurred_at
    return None


def summary(db, f):
    cases, ev = _load(db, f)
    act = [c for c in cases if c.actionability != "NORMAL"]
    closed = [c for c in cases if c.status.startswith("CLOSED_")]
    ca = [c for c in act if c.status.startswith("CLOSED_")]
    now = clock.now()
    opn = [c for c in act if not c.status.startswith("CLOSED_")]
    m = defaultdict(list)
    for c in act:
        e = ev[c.id]
        for k, t in (("to_notification", _first(e, "PATIENT_NOTIFIED")), ("to_ack", _first(e, "PATIENT_ACKNOWLEDGED")), ("to_consult", _first(e, "CONSULTED") or _first(e, et="CONSULT_COMPLETED")),
                     ("to_referral_accept", _first(e, "REFERRAL_ACCEPTED")), ("to_appointment", _first(e, "APPOINTMENT_BOOKED")),
                     ("to_treatment", _first(e, "TREATMENT_OR_SURVEILLANCE_STARTED")), ("to_closure", c.closed_at)):
            if t: m[k].append(_h(t, c.opened_at))
    ids = {c.id for c in cases}
    appts = [a for a in db.scalars(select(Appointment)) if a.case_id in ids]
    att, mis = sum(a.status == "ATTENDED" for a in appts), sum(a.status == "MISSED" for a in appts)
    refs = [r for r in db.scalars(select(Referral)) if r.case_id in ids and r.status != "CANCELLED"]
    keys = ["to_notification", "to_ack", "to_consult", "to_referral_accept", "to_appointment", "to_treatment", "to_closure"]
    return {"total_cases": len(cases), "open_cases": len(cases) - len(closed), "closed_cases": len(closed),
            "closure_rate": round(len(ca) / len(act), 3) if act else 0.0,
            "urgent_open": sum(c.is_urgent for c in opn), "overdue_open": sum(1 for c in opn if sla_service.overdue_hours(c, now) > 0),
            "unassigned_open": sum(1 for c in opn if not c.owner_user_id), "median_hours": {k: _med(m[k]) for k in keys},
            "appointment_completion_rate": round(att / (att + mis), 3) if att + mis else 0.0,
            "referral_completion_rate": round(sum(r.status == "COMPLETED" for r in refs) / len(refs), 3) if refs else 0.0,
            "unresolved_actionable": sum(1 for c in opn if (now - c.opened_at).days > 45), "rate_unit": "closure_rate, appointment_completion_rate, referral_completion_rate are 0-1 fractions"}


def funnel(db, f):
    cases, ev = _load(db, f)
    act = [c for c in cases if c.actionability != "NORMAL"]
    mx = []
    for c in act:
        r = max([RANK.get(e.to_status, 0) for e in ev[c.id]] + [RANK.get(c.status, 0)])
        mx.append(r)
    counts = [sum(1 for r in mx if r >= i) for i in range(1, 8)]
    return {"stages": [{"status_group": k, "label": l, "count": counts[i], "drop_pct": round(100 * (1 - counts[i] / counts[i - 1]), 1) if i and counts[i - 1] else 0.0}
                       for i, (k, l) in enumerate(STAGES)]}


def delays(db, f):
    cases, ev = _load(db, f)
    steps = {s: [] for s in ("notify", "ack", "consult", "confirm_test", "referral_accept", "appointment", "closure")}
    def add(step, c, a, b):
        if a and b:
            steps[step].append((_h(b, a), sla_service.sla_hours(c.program.pathway_config, c.actionability, step)))
    for c in cases:
        if c.actionability == "NORMAL": continue
        e = ev[c.id]
        add("notify", c, c.opened_at, _first(e, "PATIENT_NOTIFIED")); add("ack", c, _first(e, "PATIENT_NOTIFIED"), _first(e, "PATIENT_ACKNOWLEDGED"))
        add("consult", c, _first(e, "PATIENT_ACKNOWLEDGED"), _first(e, "CONSULTED") or _first(e, et="CONSULT_COMPLETED"))
        add("confirm_test", c, _first(e, et="TEST_ORDERED"), _first(e, et="TEST_RESULT_RECORDED"))
        add("referral_accept", c, _first(e, et="REFERRAL_CREATED"), _first(e, "REFERRAL_ACCEPTED"))
        add("appointment", c, _first(e, "REFERRAL_ACCEPTED"), _first(e, "APPOINTMENT_BOOKED")); add("closure", c, c.opened_at, c.closed_at)
    out = []
    for s, v in steps.items():
        d = [x[0] for x in v]
        out.append({"step": s, "median_hours": _med(d), "p90_hours": _p90(d), "sla_hours": _med([x[1] for x in v]), "breach_pct": round(100 * sum(1 for a, b in v if a > b) / len(v), 1) if v else 0.0, "n": len(v)})
    return {"by_step": out}


def dropoff_reasons(db, f):
    cases, _ = _load(db, f)
    ids = {c.id for c in cases}
    bs = [b for b in db.scalars(select(BarrierReport)) if b.case_id in ids]
    tot = len(bs) or 1
    cats = defaultdict(list)
    for b in bs: cats[b.category].append(b)
    rows = [{"category": k, "count": len(v), "pct": round(100 * len(v) / tot, 1), "resolved_pct": round(100 * sum(x.resolved for x in v) / len(v), 1)} for k, v in cats.items()]
    return {"barriers": sorted(rows, key=lambda r: -r["count"])}


def bottlenecks(db, f):
    orgs = {o.id: o for o in db.scalars(select(Organization))}
    stats = list(db.scalars(select(ProviderStat)))
    by_service = defaultdict(list)
    for s in stats: by_service[s.service].append(s)
    prov, insights = [], []
    for svc, rows in by_service.items():
        pend, wait = [r.pending_referrals for r in rows], [r.avg_wait_days for r in rows]
        mp, mw = st.median(pend), st.median(wait)
        mad = max(st.median([abs(x - mp) for x in pend]), 1)
        for r in rows:
            high = r.pending_referrals > mp + 1.5 * mad and len(rows) > 1 or r.avg_wait_days > 2 * mw and len(rows) > 1
            med = r.pending_referrals > mp + .75 * mad or r.avg_wait_days > 1.5 * mw
            sev = "HIGH" if high else "MEDIUM" if med else "LOW"
            prov.append({"org_id": r.org_id, "org_name": orgs[r.org_id].name, "service": svc, "pending_referrals": r.pending_referrals, "avg_wait_days": round(r.avg_wait_days, 1),
                         "acceptance_rate": round(r.referral_acceptance_rate, 2), "severity": sev})
            if sev == "HIGH":
                insights.append(f"{orgs[r.org_id].name} – {svc.title()} has {r.pending_referrals} pending referrals (median {mp:.0f}) and a {r.avg_wait_days:.0f}-day average wait; consider diverting referrals.")
    cases, ev = _load(db, f)
    per = defaultdict(list)
    for c in cases:
        if c.actionability == "NORMAL": continue
        t = _first(ev[c.id], "PATIENT_NOTIFIED")
        if t: per[c.origin_org_id].append((_h(t, c.opened_at), sla_service.sla_hours(c.program.pathway_config, c.actionability, "notify")))
    centres = []
    for oid, v in per.items():
        if orgs[oid].org_type not in ("SCREENING_CENTRE", "PRIMARY_CARE"): continue
        med = _med([x[0] for x in v]); dl = round(100 * sum(1 for a, b in v if a > b) / len(v), 1)
        centres.append({"org_id": oid, "org_name": orgs[oid].name, "median_result_notify_hours": med, "delayed_pct": dl})
        if dl > 40: insights.append(f"{orgs[oid].name} notifies patients after a median of {med:.0f}h; {dl:.0f}% of notices breach the SLA.")
    prov.sort(key=lambda p: ({"HIGH": 0, "MEDIUM": 1, "LOW": 2}[p["severity"]], -p["pending_referrals"]))
    return {"providers": prov, "screening_centres": sorted(centres, key=lambda c: -c["delayed_pct"]), "insights": insights}


def interventions(db, f):
    cases, _ = _load(db, f)
    ids = {c.id for c in cases}
    ivs = [i for i in db.scalars(select(Intervention)) if i.case_id in ids and i.status in ("EXECUTED", "SUCCEEDED", "FAILED")]
    def grp(key):
        g = defaultdict(list)
        for i in ivs: g[getattr(i, key)].append(i)
        return [{key: k, "executed": len(v), "success_rate": round(100 * sum(1 for x in v if x.outcome_success) / max(1, sum(1 for x in v if x.outcome_success is not None)), 1)} for k, v in g.items()]
    missed = [c for c in cases if any(e for e in [1] if db.scalar(select(Appointment.id).where(Appointment.case_id == c.id, Appointment.status == "MISSED")))]
    rec = [c for c in missed if c.status in ("APPOINTMENT_BOOKED", "APPOINTMENT_ATTENDED", "TREATMENT_OR_SURVEILLANCE_STARTED", "CLOSED_COMPLETED")]
    return {"by_type": sorted(grp("type"), key=lambda r: -r["executed"]), "by_channel": sorted(grp("channel"), key=lambda r: -r["executed"]),
            "before_after": {"cases_with_missed_appointment": len(missed), "recovered_to_care": len(rec), "recovery_rate_pct": round(100 * len(rec) / len(missed), 1) if missed else 0.0,
                             "note": "Observed on simulated history; baseline arm assumes no recovery (see /analytics/evaluation)"}}


def _age_band(a): return "<40" if a < 40 else "40-54" if a < 55 else "55+"


def fairness(db, f):
    cases, ev = _load(db, f)
    act = [c for c in cases if c.actionability != "NORMAL"]
    out = []
    for dim, fn in (("language", lambda p: p.preferred_language), ("sex", lambda p: p.sex), ("district", lambda p: p.district), ("age_band", lambda p: _age_band(p.age_years))):
        g = defaultdict(list)
        for c in act: g[fn(c.patient)].append(c)
        groups = []
        for k, cs in sorted(g.items()):
            nn = [(_h(t, c.opened_at), sla_service.sla_hours(c.program.pathway_config, c.actionability, "notify")) for c in cs if (t := _first(ev[c.id], "PATIENT_NOTIFIED"))]
            ttc = [_h(t, c.opened_at) for c in cs if (t := _first(ev[c.id], "APPOINTMENT_ATTENDED") or _first(ev[c.id], "TREATMENT_OR_SURVEILLANCE_STARTED"))]
            groups.append({"key": k, "cases": len(cs), "notified_in_sla_pct": round(100 * sum(1 for a, b in nn if a <= b) / len(nn), 1) if nn else 0.0,
                           "closed_pct": round(100 * sum(c.status.startswith("CLOSED_") for c in cs) / len(cs), 1), "median_time_to_care_hours": _med(ttc)})
        big = [x for x in groups if x["cases"] >= 10]
        gap = round(max(x["closed_pct"] for x in big) - min(x["closed_pct"] for x in big), 1) if len(big) > 1 else 0.0
        out.append({"dimension": dim, "groups": groups, "max_gap_pct_points": gap, "flagged": gap > 10})
    return out


def evaluation_(db, f): return evaluation.load()
