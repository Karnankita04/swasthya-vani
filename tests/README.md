# Tests

| File | Needs | What it checks |
|---|---|---|
| `test_clinic_and_tools.py` | nothing (offline) | Sample clinic data, booking removes the slot, dosage block, escalation record, HTTP clinic adapter |
| `e2e_language.py` | Google Cloud login | Vani answers an English sentence in English after Hindi turns (and the reverse) |
| `e2e_headless_call.py` | Google Cloud login | Typed multi-turn call: booking, pharmacy, escalation |
| `e2e_pages_and_ws.py` | server running | Pages load, patient and nurse sockets connect |
| `e2e_takeover.py` | server running, macOS | Voice escalation, nurse takes over, two-way audio, nurse ends the call |
| `e2e_late_nurse.py` | server running, macOS | A nurse who opens the console late can still take over |
| `e2e_nurse_unavailable.py` | server running with short wait, macOS | No nurse: patient sees "Nurse unavailable", then the call is closed |

The accuracy test is `tools/eval_handoff.py`.
Point the e2e tests at another server with `SV_URL=https://...` (default `http://localhost:8080`).
Offline tests: `pip install -r requirements-dev.txt` then `pytest` (the `e2e_*.py` scripts are not collected; run them by hand).
