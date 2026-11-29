"""400 SYNTHETIC historical cases. Clinical values from sampler (public distributions); journeys from the hidden behaviour model."""
from datetime import date, timedelta
import numpy as np
from app.ai import explainer, risk_model
from app.ai.behaviour import INTERVENTION_SUCCESS, drop_logit, sigmoid
from app.ai.barrier_classifier import BARRIER_TO_INTERVENTIONS
from app.core import clock
from app.db.base import new_uuid
from app.db.models import (Appointment, BarrierReport, Case, CaseEvent, ConfirmatoryTest, Consultation, Intervention, Notification, Patient, Referral, Screening)
from app.db.seed import sampler
from app.core.geo import distance_km
from app.services.case_service import EVENT_TITLES, NEXT_ACTION  # noqa
from app.services import sla_service

FIRST = ["Murugan", "Selvam", "Kannan", "Priya", "Anitha", "Rajesh", "Kavitha", "Suresh", "Geetha", "Mohan", "Saraswathi", "Velu", "Meena", "Palani", "Valli", "Arjun", "Fatima", "Imran", "Sunita", "Deepak"]
LAST = ["K", "S", "R", "M", "P", "V", "A", "N"]
VIS = {k for k, v in EVENT_TITLES.items() if v[1]}
COST = {1: 50, 2: 350, 3: 900}
SPEC_OF = {"DIABETES": "ENDOCRINOLOGY", "HYPERTENSION": "CARDIOLOGY", "CERVICAL_CANCER": "GYNAECOLOGY_ONCOLOGY"}


def generate(db, rng, ctx, n=400):
    now = clock.now()
    orgs, users, progs = ctx["orgs"], ctx["users"], ctx["programs"]
    fronts = [orgs["phc"], orgs["sc2"], orgs["sc3"]]
    staff = {o.id: {"CLINICIAN": [u for u in users.values() if u.org_id == o.id and u.role == "CLINICIAN"], "COORDINATOR": [u for u in users.values() if u.org_id == o.id and u.role == "COORDINATOR"]} for o in fronts}
    spec_orgs = {s: [o for o in orgs.values() if s in o.services] for s in SPEC_OF.values()}
    doc = lambda o, s: next((u for u in users.values() if u.org_id == o.id and u.specialty == s), None)  # noqa
    forced_A = 34
    seq = 0
    for i in range(n):
        org = fronts[int(rng.choice(3, p=[.5, .25, .25]))]
        code = str(rng.choice(["DIABETES", "HYPERTENSION", "CERVICAL_CANCER"], p=[.4, .4, .2]))
        prog = progs[code]
        sex = "F" if code == "CERVICAL_CANCER" else ("F" if rng.random() < .5 else "M")
        lang = str(rng.choice(["ta", "hi", "en"], p=[.6, .28, .12]))
        age = int(np.clip(rng.normal(48, 11), 30, 80))
        lit = str(rng.choice(["LOW", "MEDIUM", "HIGH"], p=[.4, .4, .2])); sm = rng.random() < .5
        occ = str(rng.choice(["DAILY_WAGE", "FARMER", "HOMEMAKER", "SALARIED", "RETIRED"], p=[.3, .25, .25, .12, .08]))
        lat, lng = org.lat + rng.normal(0, .12), org.lng + rng.normal(0, .12)
        p = Patient(id=new_uuid(), mrn=f"S2C-{100000 + i}", full_name=f"{rng.choice(FIRST)} {rng.choice(LAST)}", sex=sex, date_of_birth=date(now.year - age, 6, 15), phone=f"98{int(rng.integers(10**7, 10**8))}",
                    village_or_area="Village " + str(int(rng.integers(1, 40))), district=org.district, lat=float(lat), lng=float(lng), preferred_language=lang, preferred_channel="SMS" if not sm or rng.random() < .6 else "APP",
                    alt_channels=[], literacy_level=lit, has_smartphone=bool(sm), has_caregiver=bool(rng.random() < .4), occupation_type=occ, monthly_income_band="LOW" if rng.random() < .5 else "MID",
                    consent_notifications=True, consent_share_across_providers=bool(rng.random() < .7), consent_analytics=bool(rng.random() < .92), consent_recorded_at=now, origin_org_id=org.id)
        db.add(p)
        level = sampler.pick_level(rng)
        forced = False
        if forced_A > 0 and code == "DIABETES" and org.id == orgs["phc"].id:
            level, forced, forced_A = "PRIORITY", True, forced_A - 1
        raw = sampler.sample_for_level(rng, prog, level)
        t0 = now - timedelta(hours=float(rng.uniform(8, 24 * 100))) if not forced else now - timedelta(hours=float(rng.uniform(110, 24 * 8)))
        s = Screening(id=new_uuid(), patient_id=p.id, program_id=prog.id, org_id=org.id, performed_by_user_id=None, performed_at=t0, raw_values=raw, interpretation={"level": level}, actionability=level)
        db.add(s)
        seq += 1
        c = Case(id=new_uuid(), case_number=f"C-{now.year}-{seq:06d}", patient_id=p.id, program_id=prog.id, screening_id=s.id, origin_org_id=org.id, current_org_id=org.id,
                 status="RESULT_RECORDED", actionability=level, is_urgent=level == "URGENT", opened_at=t0)
        db.add(c); db.flush()
        evs = []
        t = [t0]
        st = ["RESULT_RECORDED"]

        def go(to, et, delay_h, payload=None, actor=None):
            nt = t[0] + timedelta(hours=float(delay_h))
            if nt > now: return False
            evs.append(CaseEvent(case_id=c.id, event_type=et, from_status=st[0], to_status=to, actor_user_id=actor, actor_type="USER" if actor else "SYSTEM", occurred_at=nt, payload=payload or {}, visible_to_patient=et in VIS, message_key="event." + et.lower()))
            t[0], st[0] = nt, to
            return True

        evs.append(CaseEvent(case_id=c.id, event_type="CASE_OPENED", to_status="RESULT_RECORDED", actor_type="SYSTEM", occurred_at=t0, payload={"actionability": level}, visible_to_patient=True, message_key="event.case_opened"))
        owner = None
        if level != "NORMAL":
            pool = staff[org.id]["CLINICIAN" if level in ("PRIORITY", "URGENT") else "COORDINATOR"]
            owner = pool[int(rng.integers(len(pool)))] if pool else None
        c.owner_user_id, c.owner_role_required = (owner.id if owner else None), ("CLINICIAN" if level in ("PRIORITY", "URGENT") else "COORDINATOR" if level != "NORMAL" else None)
        feats = risk_model.build_features({"patient": p, "program_code": code, "actionability": level, "history": {"nearest_provider_km": min(distance_km(lat, lng, o.lat, o.lng) for o in orgs.values() if o.org_type in ("HOSPITAL", "SPECIALIST_CLINIC"))}})
        nd = float(rng.lognormal(np.log(30 if org.id == orgs["sc2"].id else 3), .5))
        ok = go("PATIENT_NOTIFIED", "NOTIFICATION_SENT", nd, {"channel": p.preferred_channel, "language": lang})
        notif_ack = False
        if ok:
            txt = explainer.render_notice({"name": p.full_name.split()[0], "program_code": code, "level": level, "contact": org.phone}, lang)
            n = Notification(case_id=c.id, patient_id=p.id, channel=p.preferred_channel, language=lang, template_key="result_notice", rendered_text=txt, status="DELIVERED", scheduled_at=t[0], sent_at=t[0], delivered_at=t[0], purpose="URGENT" if level == "URGENT" else "RESULT_NOTICE")
            db.add(n)
        if level == "NORMAL":
            if ok and go("CLOSED_NOT_ACTIONABLE", "CASE_CLOSED", .1, {"closure_type": "CLOSED_NOT_ACTIONABLE", "auto": True, "evidence": []}):
                c.closure_type, c.closed_at, c.closure_note = "CLOSED_NOT_ACTIONABLE", t[0], "Normal screening result – auto-closed"
        elif ok:
            hi_pen = .5 if lang == "hi" else 0.0
            p_ack = float(np.clip(.9 - .12 * (lang == "hi") - .1 * (lit == "LOW") - .05 * (not sm), .4, .95))
            if rng.random() < p_ack and not forced or forced:
                notif_ack = go("PATIENT_ACKNOWLEDGED", "PATIENT_ACKNOWLEDGED", float(rng.lognormal(np.log(10 if sm else 22), .5)))
                if forced: notif_ack = notif_ack or True
            feats["notification_acknowledged"] = int(notif_ack)
            f2 = dict(feats); dropp = float(sigmoid(drop_logit(f2) + hi_pen))
            if notif_ack or forced:
                if st[0] == "PATIENT_ACKNOWLEDGED" or forced:
                    if forced and st[0] == "PATIENT_NOTIFIED": go("PATIENT_ACKNOWLEDGED", "PATIENT_ACKNOWLEDGED", 6)
                    cons_ok = st[0] == "PATIENT_ACKNOWLEDGED" and go("CONSULTATION_PENDING", "CONSULT_REQUESTED", .2) and go("CONSULTED", "CONSULT_COMPLETED", float(rng.lognormal(np.log(30), .5)), {"outcome": "NEEDS_REFERRAL"}, owner.id if owner else None)
                    if cons_ok:
                        outcome = "NEEDS_REFERRAL" if (level == "URGENT" or forced) else str(rng.choice(["NEEDS_CONFIRMATORY_TEST", "NEEDS_REFERRAL", "TREAT_IN_PRIMARY_CARE"], p=[.4, .5, .1]) if level == "PRIORITY" else rng.choice(["NEEDS_CONFIRMATORY_TEST", "TREAT_IN_PRIMARY_CARE", "REASSURE_AND_SURVEIL"], p=[.45, .4, .15]))
                        db.add(Consultation(case_id=c.id, consult_type="PATIENT_CLINICIAN", mode="TELE", status="COMPLETED", to_clinician_id=owner.id if owner else None, completed_at=t[0], outcome=outcome, summary="Synthetic consult"))
                        go_ref = outcome == "NEEDS_REFERRAL"
                        if outcome == "NEEDS_CONFIRMATORY_TEST":
                            if go("CONFIRMATORY_TEST_PENDING", "TEST_ORDERED", .2) and go("CONFIRMATORY_TEST_DONE", "TEST_RESULT_RECORDED", float(rng.lognormal(np.log(60), .5))):
                                abn = rng.random() < .85
                                db.add(ConfirmatoryTest(case_id=c.id, test_name=prog.pathway_config["confirmatory_test_name"], ordered_at=t[0] - timedelta(hours=60), due_by=t[0], performed_at=t[0], result_interpretation="ABNORMAL" if abn else "NORMAL", status="DONE", result_values={}))
                                if not abn:
                                    if go("CLOSED_NOT_ACTIONABLE", "CASE_CLOSED", 12, {"closure_type": "CLOSED_NOT_ACTIONABLE", "evidence": ["NORMAL_CONFIRMATORY_RESULT"]}):
                                        c.closure_type, c.closed_at, c.closure_note = "CLOSED_NOT_ACTIONABLE", t[0], "Confirmatory test normal"
                                elif level in ("PRIORITY", "URGENT"): go_ref = True
                                elif go("TREATMENT_OR_SURVEILLANCE_STARTED", "TREATMENT_STARTED", 24, {"kind": "TREATMENT"}) and rng.random() < .7 and go("CLOSED_COMPLETED", "CASE_CLOSED", 72, {"closure_type": "CLOSED_COMPLETED", "evidence": ["TREATMENT_STARTED"]}):
                                    c.closure_type, c.closed_at, c.closure_note = "CLOSED_COMPLETED", t[0], "Primary-care management started"

                        elif outcome in ("TREAT_IN_PRIMARY_CARE", "REASSURE_AND_SURVEILL"):
                            if go("TREATMENT_OR_SURVEILLANCE_STARTED", "TREATMENT_STARTED", 24, {"kind": "SURVEILLANCE" if outcome.startswith("REASSURE") else "TREATMENT"}) and rng.random() < .75 and go("CLOSED_COMPLETED", "CASE_CLOSED", 72, {"closure_type": "CLOSED_COMPLETED", "evidence": ["TREATMENT_STARTED"]}):
                                c.closure_type, c.closed_at, c.closure_note = "CLOSED_COMPLETED", t[0], "Care started and verified"
                        if go_ref and st[0] in ("CONSULTED", "CONFIRMATORY_TEST_DONE"):
                            spec = SPEC_OF[code]
                            if forced: target = orgs["hospA"]
                            else:
                                w = {"hospA": .5, "hospB": .3}; cand = spec_orgs[spec]
                                weights = np.array([w.get(k, .1) if (o := orgs[k]) in cand else 0 for k in orgs]) if False else None
                                target = cand[int(rng.choice(len(cand), p=[0.5 if o.id == orgs["hospA"].id else 0.2 for o in cand] and np.array([0.5 if o.id == orgs["hospA"].id else 0.25 for o in cand]) / sum(0.5 if o.id == orgs["hospA"].id else 0.25 for o in cand)))]
                            is_A_endo = target.id == orgs["hospA"].id and spec == "ENDOCRINOLOGY"
                            if go("REFERRAL_PENDING", "REFERRAL_CREATED", float(rng.lognormal(np.log(20), .4)), {"to_org": target.name}):
                                ref = Referral(id=new_uuid(), case_id=c.id, from_org_id=org.id, from_user_id=owner.id if owner else None, to_org_id=target.id, specialty_required=spec, urgency="URGENT" if level == "URGENT" else "ROUTINE", status="PENDING", accept_by=t[0] + timedelta(hours=48), matched_by_ai=rng.random() < .5)
                                db.add(ref)
                                rej = rng.random() < (.25 if is_A_endo else .06)
                                delay = 9999 if forced else float(rng.lognormal(np.log(90 if is_A_endo else 18), .5))
                                if not forced and rej and t[0] + timedelta(hours=delay) < now:
                                    ref.status, ref.responded_at, ref.rejection_reason = "REJECTED", t[0] + timedelta(hours=delay), "NO_CAPACITY"
                                    evs.append(CaseEvent(case_id=c.id, event_type="REFERRAL_REJECTED", from_status=st[0], to_status=st[0], actor_type="USER", occurred_at=ref.responded_at, payload={"reason": "NO_CAPACITY"}, visible_to_patient=True, message_key="event.referral_rejected"))
                                    alt = [o for o in cand if o.id != target.id][0]
                                    t[0] = ref.responded_at + timedelta(hours=8)
                                    if t[0] < now:
                                        ref = Referral(id=new_uuid(), case_id=c.id, from_org_id=org.id, to_org_id=alt.id, specialty_required=spec, urgency="ROUTINE", status="PENDING", accept_by=t[0] + timedelta(hours=48), matched_by_ai=True, parent_referral_id=ref.id)
                                        db.add(ref); target, delay = alt, float(rng.lognormal(np.log(18), .4))
                                    else: delay = 9999
                                if delay < 9000 and go("REFERRAL_ACCEPTED", "REFERRAL_ACCEPTED", delay, {}, None):
                                    ref.status, ref.responded_at = "ACCEPTED", t[0]
                                    d = doc(target, spec); c.current_org_id = target.id
                                    if d: ref.to_clinician_id, c.owner_user_id, c.follow_up_watcher_id = d.id, d.id, (owner.id if owner else None)
                                    book(db, rng, c, p, target, spec, ref, feats, hi_pen, go, t, st, now, evs, is_A_endo, sm, users)
        c.status, c.current_step_due_at = st[0], None
        if not st[0].startswith("CLOSED_"):
            step = sla_service.step_for_status(st[0])
            if step: c.current_step_due_at = t[0] + timedelta(hours=sla_service.sla_hours(prog.pathway_config, level if level != "NORMAL" else "ROUTINE_FOLLOWUP", step))
            if step and c.current_step_due_at < now - timedelta(hours=sla_service.sla_hours(prog.pathway_config, level, step)): c.is_escalated = True
        r = risk_model.predict(feats)
        c.risk_score, c.risk_band, c.risk_explanation = r.score, r.band, {"top_factors": r.top_factors, "model_version": r.model_version}
        c.current_org_id = c.current_org_id
        for e in evs: db.add(e)
    db.flush()


def book(db, rng, c, p, target, spec, ref, feats, hi_pen, go, t, st, now, evs, is_A_endo, sm, users):
    wait_d = float(np.clip(rng.normal(12, 3) if is_A_endo else rng.normal(3, 1.5), 1, 25))
    if not go("APPOINTMENT_BOOKED", "APPOINTMENT_BOOKED", float(rng.lognormal(np.log(20 * (1 if sm else 1.5)), .4))): return
    ss = t[0] + timedelta(days=wait_d)
    a = Appointment(id=new_uuid(), case_id=c.id, patient_id=p.id, referral_id=ref.id, org_id=target.id, appointment_type="SPECIALIST_CONSULT", status="BOOKED", slot_start=ss, slot_end=ss + timedelta(minutes=30),
                    booked_at=t[0], mode="IN_PERSON", travel_distance_km=distance_km(p.lat, p.lng, target.lat, target.lng), est_cost_inr=COST[target.cost_tier])
    db.add(a)
    if ss + timedelta(hours=2) > now: return
    miss = rng.random() < sigmoid(drop_logit(feats) + hi_pen)
    t[0] = ss + timedelta(hours=2)
    if not miss:
        a.status, a.attended_at = "ATTENDED", t[0]; ref.status = "COMPLETED"
        if go("APPOINTMENT_ATTENDED", "APPOINTMENT_ATTENDED", 0) and rng.random() < .9 and go("TREATMENT_OR_SURVEILLANCE_STARTED", "TREATMENT_STARTED", 24, {"kind": "TREATMENT"}):
            if rng.random() < .8 and go("CLOSED_COMPLETED", "CASE_CLOSED", 48, {"closure_type": "CLOSED_COMPLETED", "evidence": ["PATIENT_ATTENDED_SPECIALIST", "TREATMENT_STARTED"]}):
                c.closure_type, c.closed_at, c.closure_note = "CLOSED_COMPLETED", t[0], "Verified care started"
        return
    a.status, a.missed_marked_at = "MISSED", t[0]
    go("APPOINTMENT_MISSED", "APPOINTMENT_MISSED", 0)
    w = {"DISTANCE": 1 + feats["distance_to_nearest_provider_km"] / 8, "COST": 1.2 + (p.monthly_income_band == "LOW"), "WORK_TIMING": 1 + 3 * feats["daily_wage_worker"], "LANGUAGE": .4 + 2 * (p.preferred_language == "hi"),
         "FEAR_STIGMA": .6 + (p.sex == "F"), "FAMILY_CARE_DUTY": .6 + (p.sex == "F"), "FORGOT": 1.0, "TRANSPORT": .8 + (feats["distance_to_nearest_provider_km"] > 15), "OTHER": .3}
    cats = list(w); pr = np.array(list(w.values())); cat = str(rng.choice(cats, p=pr / pr.sum()))
    b = BarrierReport(id=new_uuid(), case_id=c.id, appointment_id=a.id, reported_by="PATIENT", category=cat, severity=2, reported_at=t[0] + timedelta(hours=4), inferred_confidence=1.0)
    db.add(b)
    itype = BARRIER_TO_INTERVENTIONS[cat][0]; ok = rng.random() < INTERVENTION_SUCCESS.get(itype, .5)
    ch = "COORDINATOR_CALL" if itype in ("COORDINATOR_CALL", "TRANSPORT_HELP", "COST_SUPPORT_INFO") else "SMS" if not p.has_smartphone else "APP"
    db.add(Intervention(case_id=c.id, barrier_report_id=b.id, type=itype, channel=ch, status="SUCCEEDED" if ok else "FAILED", planned_at=b.reported_at, executed_at=b.reported_at + timedelta(hours=1),
                        outcome_recorded_at=b.reported_at + timedelta(hours=30), outcome_success=bool(ok), recommended_by="AI", rationale={"reasons": ["seeded history"]}))
    b.resolved = bool(ok)
    t[0] = b.reported_at
    go("RECOVERY_IN_PROGRESS", "INTERVENTION_PLANNED", 1)
    if ok and go("APPOINTMENT_BOOKED", "APPOINTMENT_BOOKED", 30):
        a2 = Appointment(id=new_uuid(), case_id=c.id, patient_id=p.id, referral_id=ref.id, org_id=target.id, appointment_type="SPECIALIST_CONSULT", status="BOOKED", slot_start=t[0] + timedelta(days=3), slot_end=t[0] + timedelta(days=3, minutes=30), booked_at=t[0], mode="IN_PERSON", reschedule_of_id=a.id)
        db.add(a2)
        if a2.slot_end + timedelta(hours=2) < now and rng.random() < .85:
            a2.status, a2.attended_at = "ATTENDED", a2.slot_end; t[0] = a2.slot_end + timedelta(hours=2); ref.status = "COMPLETED"
            if go("APPOINTMENT_ATTENDED", "APPOINTMENT_ATTENDED", 0) and go("TREATMENT_OR_SURVEILLANCE_STARTED", "TREATMENT_STARTED", 24, {"kind": "TREATMENT"}) and rng.random() < .7 and go("CLOSED_COMPLETED", "CASE_CLOSED", 48, {"closure_type": "CLOSED_COMPLETED", "evidence": ["PATIENT_ATTENDED_SPECIALIST", "TREATMENT_STARTED"]}):
                c.closure_type, c.closed_at, c.closure_note = "CLOSED_COMPLETED", t[0], "Verified care started"
