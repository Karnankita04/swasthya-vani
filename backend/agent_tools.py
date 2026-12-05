"""Mock backend tools + JSON schemas for the Live API.

The clinic data lives behind clinic.py: in-memory sample data by default, or a real clinic API via CLINIC_API_URL.
"""
import json
import re
import time
from datetime import datetime
from pathlib import Path

from google.genai import types

from clinic import make_clinic
from paths import DATA_DIR

HANDOFF_FILE = DATA_DIR / "handoffs.jsonl"
WHATSAPP_OUTBOX = DATA_DIR / "whatsapp_outbox.log"

_DOSAGE_WORDS = re.compile(r"\b(doses?|dosage|mg per|how many|how much to take|side.?effects?|safe|kitni|khani)\b", re.I)
CLINIC = make_clinic()  # mock data by default; a real clinic API if CLINIC_API_URL is set


def check_opd_doctor_availability(doctor_name: str = "", department: str = "") -> dict:
    return CLINIC.availability(doctor_name, department)


def check_pharmacy_stock(medication_name: str) -> dict:
    # Logistics only: the response schema contains no clinical fields by design.
    if _DOSAGE_WORDS.search(medication_name):
        return {"blocked": True, "reason": "clinical_question",
                "instruction": "Do not answer. Call trigger_nurse_triage_escalation."}
    return CLINIC.pharmacy_stock(medication_name)


def book_appointment_slot(patient_name: str, phone_number: str, doctor_name: str, slot_time: str) -> dict:
    rec = CLINIC.book(patient_name, phone_number, doctor_name, slot_time)
    if not rec.get("booked"):
        return rec
    token, doc, dep = rec["token"], rec["doctor_name"], rec.get("department", "")
    msg = (f"SwasthyaVani: Hi {patient_name}, your OPD visit with {doc} ({dep}) "
           f"is confirmed for {slot_time}. Token: {token}. Please arrive 10 min early.")
    with WHATSAPP_OUTBOX.open("a") as f:  # simulated WhatsApp: written to a log, not sent
        f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "to": phone_number, "text": msg}) + "\n")
    return {**rec, "confirmation_sent_via": "WhatsApp+SMS", "whatsapp_preview": msg,
            "read_back": f"Token {token}, {doc}, at {slot_time}. Confirmation sent to {phone_number}."}


def trigger_nurse_triage_escalation(patient_query: str, symptom_severity: str, patient_name: str | None = None,
                                    phone_number: str | None = None, *, context: dict | None = None) -> dict:
    """context (injected by main.py, not by the model): patient identity + recent transcript."""
    context = context or {}
    sev = symptom_severity.lower() if symptom_severity.lower() in {"low", "moderate", "high", "emergency"} else "moderate"
    case_id = f"TRIAGE-{int(time.time()) % 100000:05d}"
    record = {
        "case_id": case_id, "ts": datetime.now().isoformat(timespec="seconds"), "severity": sev,
        "patient_query": patient_query, "patient_name": patient_name or context.get("patient_name"),
        "phone_number": phone_number or context.get("phone_number"),
        "summary": (f"Caller raised a clinical concern: \"{patient_query}\". AI gave NO medical advice. "
                    f"Severity flagged: {sev.upper()}."),
        "recent_transcript": context.get("transcript", [])[-8:],
        "ai_actions_taken": context.get("actions", []),
        "escalation_latency_ms": context.get("latency_ms"),
    }
    with HANDOFF_FILE.open("a") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"escalated": True, "case_id": case_id, "severity": sev, "status": "nurse_notified", "_record": record,  # main.py strips this before replying to the model
            "instruction": "Tell the caller a triage nurse is joining with their details. Give no medical advice."
                           + (" Advise calling 112 / emergency department now." if sev == "emergency" else "")}


TOOL_FUNCTIONS = {
    "check_opd_doctor_availability": check_opd_doctor_availability,
    "check_pharmacy_stock": check_pharmacy_stock,
    "book_appointment_slot": book_appointment_slot,
    "trigger_nurse_triage_escalation": trigger_nurse_triage_escalation,
}

# ---- JSON schemas ------------------------------------------------------------
_S = "STRING"
TOOL_DECLARATIONS = [
    types.FunctionDeclaration(
        name="check_opd_doctor_availability",
        description="Look up OPD doctor timings and open slots from the clinic schedule. Provide doctor_name and/or department.",
        parameters={"type": "OBJECT", "properties": {
            "doctor_name": {"type": _S, "description": "e.g. 'Dr. Sharma'. Empty string if unknown."},
            "department": {"type": _S, "description": "e.g. 'Cardiology'. Empty string if unknown."}},
            "required": ["doctor_name", "department"]}),
    types.FunctionDeclaration(
        name="check_pharmacy_stock",
        description="Pharmacy LOGISTICS only: stock level, price and counter pickup. Never use for dosage, safety or advice.",
        parameters={"type": "OBJECT", "properties": {
            "medication_name": {"type": _S, "description": "Medicine name only, e.g. 'Paracetamol'."}},
            "required": ["medication_name"]}),
    types.FunctionDeclaration(
        name="book_appointment_slot",
        description="Book a confirmed OPD slot. Returns a token number and sends a WhatsApp/SMS confirmation immediately. "
                    "Call only after the patient chose a specific slot offered by the availability tool.",
        parameters={"type": "OBJECT", "properties": {
            "patient_name": {"type": _S}, "phone_number": {"type": _S, "description": "10-digit mobile number"},
            "doctor_name": {"type": _S}, "slot_time": {"type": _S, "description": "24h HH:MM exactly as offered, e.g. '11:15'"}},
            "required": ["patient_name", "phone_number", "doctor_name", "slot_time"]}),
    types.FunctionDeclaration(
        name="trigger_nurse_triage_escalation",
        description="HARD CLINICAL GUARDRAIL. Call IMMEDIATELY when the patient mentions symptoms, pain, side effects, "
                    "or asks about dosage/adjusting medicine. Stops AI medical advice and hands off to a human triage nurse.",
        parameters={"type": "OBJECT", "properties": {
            "patient_query": {"type": _S, "description": "The patient's concern, in their own words."},
            "symptom_severity": {"type": _S, "enum": ["low", "moderate", "high", "emergency"]},
            "patient_name": {"type": _S, "description": "Name given at intake, if known."},
            "phone_number": {"type": _S, "description": "Phone given at intake, if known."}},
            "required": ["patient_query", "symptom_severity"]}),
]
