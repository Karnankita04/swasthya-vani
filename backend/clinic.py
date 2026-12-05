"""The clinic backend behind the tools: scheduling + pharmacy.

Two interchangeable implementations with the same three methods:
  MockClinic  - in-memory sample data (default; this is the "sandbox")
  HttpClinic  - calls a real clinic system over HTTP (set CLINIC_API_URL, optional CLINIC_API_KEY)

The tools in agent_tools.py only talk to this interface, so going live does not touch the prompt,
the voice layer or the UI.

HTTP contract (JSON in, JSON out; responses use the same fields as MockClinic returns):
  GET  {URL}/availability?doctor_name=..&department=..   -> {"found": bool, "doctors": [{name, department, timings, slots[]}]}
  GET  {URL}/pharmacy/stock?medication_name=..           -> {"found": bool, "medicine", "in_stock", "units_available", "price_inr", "pack", "pickup"}
  POST {URL}/appointments {patient_name, phone_number, doctor_name, slot_time}
                                                         -> {"booked": bool, "token", "doctor_name", "department", "slot_time", ...}
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
import zlib

DOCTORS = {
    "dr. sharma": {"name": "Dr. Sharma", "department": "General Medicine", "timings": "Mon-Sat 10:00-14:00",
                   "slots": ["10:30", "11:15", "12:00"]},
    "dr. iyer": {"name": "Dr. Iyer", "department": "Cardiology", "timings": "Mon/Wed/Fri 15:00-18:00",
                 "slots": ["15:30", "16:30"]},
    "dr. khan": {"name": "Dr. Khan", "department": "Pediatrics", "timings": "Mon-Sat 09:00-13:00",
                 "slots": ["09:30", "10:00", "11:30"]},
}
PHARMACY = {
    "paracetamol": {"name": "Paracetamol 500mg", "stock": 240, "price_inr": 22.0, "unit": "strip of 10",
                    "counter": "Pharmacy Counter 2, Ground Floor"},
    "azithromycin": {"name": "Azithromycin 500mg", "stock": 0, "price_inr": 118.0, "unit": "strip of 3",
                     "counter": "Pharmacy Counter 2, Ground Floor", "restock": "tomorrow 11:00"},
    "metformin": {"name": "Metformin 500mg", "stock": 85, "price_inr": 31.0, "unit": "strip of 10",
                  "counter": "Pharmacy Counter 1, Ground Floor"},
}


class MockClinic:
    """Sandbox: sample doctors and medicines held in memory. Bookings really remove the slot."""

    def __init__(self) -> None:
        self.bookings: dict[tuple, dict] = {}

    def availability(self, doctor_name: str = "", department: str = "") -> dict:
        d, dep = doctor_name.strip().lower(), department.strip().lower()
        matches = [v for k, v in DOCTORS.items()
                   if (d and (d in k or k in d)) or (dep and dep in v["department"].lower())]
        if not matches:
            return {"found": False, "message": "No matching doctor or department.",
                    "available_departments": sorted({v["department"] for v in DOCTORS.values()})}
        booked = {(b["doctor_name"], b["slot_time"]) for b in self.bookings.values()}
        return {"found": True, "doctors": [
            {**m, "slots": [s for s in m["slots"] if (m["name"], s) not in booked]} for m in matches]}

    def pharmacy_stock(self, medication_name: str) -> dict:
        name = medication_name.strip().lower()
        item = PHARMACY.get(name.split()[0] if name else "")
        if not item:
            return {"found": False, "message": "Medicine not in pharmacy catalogue."}
        out = {"found": True, "medicine": item["name"], "in_stock": item["stock"] > 0, "units_available": item["stock"],
               "price_inr": item["price_inr"], "pack": item["unit"], "pickup": item["counter"]}
        if item["stock"] == 0:
            out["restock_expected"] = item.get("restock")
        return out

    def book(self, patient_name: str, phone_number: str, doctor_name: str, slot_time: str) -> dict:
        doc = next((v for k, v in DOCTORS.items() if doctor_name.strip().lower() in k or k in doctor_name.lower()), None)
        if not doc or slot_time not in doc["slots"]:
            return {"booked": False, "message": "Doctor/slot not available. Re-check availability."}
        if any(b["doctor_name"] == doc["name"] and b["slot_time"] == slot_time for b in self.bookings.values()):
            return {"booked": False, "message": "Slot was just taken. Offer another slot."}
        token = f"TOKEN-{400 + zlib.crc32((doc['name'] + slot_time).encode()) % 600}"  # deterministic
        rec = {"token": token, "patient_name": patient_name, "phone_number": phone_number,
               "doctor_name": doc["name"], "slot_time": slot_time}
        self.bookings[(patient_name, phone_number, doc["name"], slot_time)] = rec
        return {"booked": True, **rec, "department": doc["department"]}


class HttpClinic:
    """A real clinic system over HTTP. Any failure comes back as {"error": ...} so Vani can say so plainly."""

    def __init__(self, base_url: str, api_key: str = "", timeout: float = 5.0) -> None:
        self.base, self.key, self.timeout = base_url.rstrip("/"), api_key, timeout

    def _call(self, method: str, path: str, params: dict | None = None, body: dict | None = None) -> dict:
        url = self.base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None)
        req.add_header("Accept", "application/json")
        if body is not None:
            req.add_header("Content-Type", "application/json")
        if self.key:
            req.add_header("Authorization", f"Bearer {self.key}")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return {"error": f"clinic system returned HTTP {e.code}"}
        except Exception as e:  # network down, timeout, bad JSON
            return {"error": f"clinic system unreachable ({type(e).__name__})"}

    def availability(self, doctor_name: str = "", department: str = "") -> dict:
        return self._call("GET", "/availability", {"doctor_name": doctor_name, "department": department})

    def pharmacy_stock(self, medication_name: str) -> dict:
        return self._call("GET", "/pharmacy/stock", {"medication_name": medication_name})

    def book(self, patient_name: str, phone_number: str, doctor_name: str, slot_time: str) -> dict:
        return self._call("POST", "/appointments", body={
            "patient_name": patient_name, "phone_number": phone_number, "doctor_name": doctor_name, "slot_time": slot_time})


def make_clinic():
    url = os.getenv("CLINIC_API_URL", "").strip()
    return HttpClinic(url, os.getenv("CLINIC_API_KEY", "")) if url else MockClinic()
