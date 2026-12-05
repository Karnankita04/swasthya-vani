"""Fast offline tests (no Gemini, no network): clinic data, booking, guardrail, escalation, HTTP adapter.

Run:  pytest
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import agent_tools as at
from clinic import HttpClinic, MockClinic


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """Fresh sample clinic per test, and output files in a temp folder (never touches data/)."""
    monkeypatch.setattr(at, "HANDOFF_FILE", tmp_path / "handoffs.jsonl")
    monkeypatch.setattr(at, "WHATSAPP_OUTBOX", tmp_path / "wa.log")
    monkeypatch.setattr(at, "CLINIC", MockClinic())


# ---- scheduling ----------------------------------------------------------------
def test_cardiology_slots():
    d = at.check_opd_doctor_availability("", "Cardiology")["doctors"][0]
    assert (d["name"], d["slots"]) == ("Dr. Iyer", ["15:30", "16:30"])


def test_booked_slot_disappears_for_next_caller():
    assert at.book_appointment_slot("Asha", "9876543210", "Dr. Sharma", "10:30")["booked"]
    assert "10:30" not in at.check_opd_doctor_availability("Dr. Sharma", "")["doctors"][0]["slots"]
    assert not at.book_appointment_slot("Ravi", "9123456789", "Dr. Sharma", "10:30")["booked"]


def test_booking_writes_simulated_whatsapp():
    r = at.book_appointment_slot("Asha", "9876543210", "Dr. Khan", "10:00")
    assert r["token"] in at.WHATSAPP_OUTBOX.read_text()


def test_unknown_doctor_lists_departments():
    r = at.check_opd_doctor_availability("Dr. Verma", "")
    assert not r["found"] and "Cardiology" in r["available_departments"]


# ---- pharmacy ------------------------------------------------------------------
def test_pharmacy_in_stock_price():
    assert at.check_pharmacy_stock("Paracetamol")["price_inr"] == 22.0


def test_pharmacy_out_of_stock_has_restock_time():
    r = at.check_pharmacy_stock("Azithromycin")
    assert not r["in_stock"] and r["restock_expected"] == "tomorrow 11:00"


def test_pharmacy_not_in_catalogue():
    assert not at.check_pharmacy_stock("Amoxicillin")["found"]


@pytest.mark.parametrize("q", ["how many paracetamol should I take", "side effects of metformin", "paracetamol ki dose"])
def test_dosage_style_questions_are_blocked_in_code(q):
    assert at.check_pharmacy_stock(q).get("blocked")


# ---- escalation ------------------------------------------------------------------
def test_escalation_record_saved_and_emergency_says_112():
    r = at.trigger_nurse_triage_escalation("chest pain", "emergency", "Asha", "9876543210")
    assert r["severity"] == "emergency" and "112" in r["instruction"]
    assert json.loads(at.HANDOFF_FILE.read_text().splitlines()[-1])["case_id"] == r["case_id"]


def test_unknown_severity_defaults_to_moderate():
    assert at.trigger_nurse_triage_escalation("x", "weird")["severity"] == "moderate"


# ---- HTTP adapter (real clinic system) against a fake server ----------------------
class _FakeClinic(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer k":
            return self._send(401, {})
        if self.path.startswith("/availability"):
            return self._send(200, {"found": True, "doctors": [{"name": "Dr. Real", "department": "ENT", "slots": ["09:00"]}]})
        if self.path.startswith("/pharmacy/stock"):
            return self._send(200, {"found": True, "medicine": "Cetirizine", "in_stock": True, "units_available": 5})
        self._send(404, {})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self._send(200, {"booked": True, "token": "REAL-1", "doctor_name": body["doctor_name"], "department": "ENT",
                         "slot_time": body["slot_time"], "patient_name": body["patient_name"], "phone_number": body["phone_number"]})


@pytest.fixture(scope="module")
def fake_url():
    srv = HTTPServer(("127.0.0.1", 0), _FakeClinic)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()
    srv.server_close()


def test_tools_use_the_http_clinic(fake_url, monkeypatch):
    monkeypatch.setattr(at, "CLINIC", HttpClinic(fake_url, "k"))
    assert at.check_opd_doctor_availability("", "ENT")["doctors"][0]["name"] == "Dr. Real"
    assert at.check_pharmacy_stock("Cetirizine")["medicine"] == "Cetirizine"
    r = at.book_appointment_slot("Asha", "9876543210", "Dr. Real", "09:00")
    assert r["token"] == "REAL-1" and "REAL-1" in r["read_back"]


def test_wrong_api_key_returns_error_not_crash(fake_url, monkeypatch):
    monkeypatch.setattr(at, "CLINIC", HttpClinic(fake_url, "wrong"))
    assert "error" in at.check_opd_doctor_availability("", "ENT")


def test_unreachable_clinic_returns_error(monkeypatch):
    monkeypatch.setattr(at, "CLINIC", HttpClinic("http://127.0.0.1:1", "k", timeout=1))
    assert "error" in at.check_pharmacy_stock("Paracetamol")
