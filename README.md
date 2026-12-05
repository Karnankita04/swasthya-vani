# SwasthyaVani AI

A real-time **voice agent for clinic front desks**, built on the Gemini Live API (Vertex AI) for the *Build with Google Gemini: Voice & Conversational AI Challenge* (theme: Customer & Frontline Voice Agents).

A patient talks to **Vani** in Hindi, English or Hinglish. She books OPD appointments, checks pharmacy stock, and **hands any symptom, side-effect or dosage question to a human nurse** instead of answering it. The nurse sees a live case card with the patient's details and conversation, and can take over the call in the browser.

## Features
- **Voice to voice** with one streaming model (no separate speech-to-text and text-to-speech steps). Mid-sentence interruptions (barge-in) cut her off immediately.
- **Hindi, English and Hinglish**, re-decided on every turn from the caller's latest sentence.
- **Tool calling against a clinic backend:** doctor availability, slot booking (with a token and a simulated WhatsApp confirmation), pharmacy stock and price.
- **Clinical guardrail:** any symptom, side effect or dosage question triggers a nurse escalation with a severity (low, moderate, high, emergency). Vani never gives medical advice. Emergencies are also told to call 112.
- **Nurse console:** live case cards, alert sound, in-browser warm transfer (Vani goes silent and the nurse talks to the patient), mute and end call.
- **"Nurse unavailable":** if nobody takes over within 50 seconds, the patient sees a notice and the call ends. The case stays on the console for a call-back.
- **Measured handoff accuracy:** an automated test of 58 labelled utterances (recall, false alarms, advice leaks).
- **Latency and token panel** on the patient screen with `?dev=1`.
- **Cloud Run deployment** in one command.

## How it works
```
Patient browser ──voice (WebSocket /ws)──▶  Python server  ──voice (Gemini Live)──▶  Gemini
Nurse browser   ◀──case cards, audio (/nurse/ws)──┘   │                              │
                                                      └──── runs tool functions ◀────┘
                                                            (backend/agent_tools.py → backend/clinic.py)
```
1. The browser captures the mic at 16 kHz in 20 ms chunks and streams it to the server.
2. The server forwards it to Gemini Live and streams Vani's voice back. The browser queues and plays it.
3. When Gemini needs data it asks for a tool. The server runs the matching Python function and returns the result. Gemini learns the tools from `TOOL_DECLARATIONS` (defined in `agent_tools.py`, attached in `config.py`).
4. When a caller mentions a symptom, Gemini calls `trigger_nurse_triage_escalation`. The server saves the case and pushes a card to every open nurse screen.
5. If a nurse clicks **Take over**, the server mutes Vani and relays audio both ways between patient and nurse.

### The four tools
| Tool | Fires when | Does |
|---|---|---|
| `check_opd_doctor_availability` | Caller asks for a doctor or department | Returns open slots |
| `book_appointment_slot` | Caller picks a slot | Books it, returns a token, writes a simulated WhatsApp message |
| `check_pharmacy_stock` | Caller asks about a medicine | Stock, price, counter. Dosage-style questions are blocked in code. |
| `trigger_nurse_triage_escalation` | Any symptom, pain, side effect or dosage question | Saves a case with severity and context for the nurse |

## Repository layout
```
swasthya-vani/
├── backend/                  Python server (what runs on Cloud Run)
│   ├── main.py               Gemini Live session, WebSockets, tool dispatch, nurse hand-off, serves the UI
│   ├── config.py             Model, region, voice, interruption handling, transcription, compression
│   ├── system_instructions.py  Vani's prompt: language rule, call flow, clinical guardrails
│   ├── agent_tools.py        The four tools the model can call + their JSON schemas
│   ├── clinic.py             Clinic backend: sample data (default) or a real API via CLINIC_API_URL
│   └── paths.py              One place for file locations
├── frontend/                 React (Vite) app: landing page, /patient, /nurse
├── tests/                    Offline pytest tests + end-to-end call scripts (see tests/README.md)
├── tools/                    Scripts run by hand, not deployed
│   ├── eval_handoff.py       Handoff-accuracy test (58 labelled utterances)
│   ├── economics.py          Cost per call from data/call_log.jsonl
│   ├── mock_nurse_console.py Terminal nurse view (optional)
│   └── test_live_api.py      Connectivity check
├── data/                     Runtime records and eval output
├── docs/                     demo_script.md, key_numbers.md, resource.md
├── Dockerfile, deploy.sh     Cloud Run deployment
└── requirements*.txt, pytest.ini
```

## Prerequisites
- **Python 3.12 or newer** and **Node.js 22 or newer** (the Docker build uses 22).
- A **Google Cloud project** with billing enabled and access to a Gemini Live model on Vertex AI (default `gemini-3.8-live`).
- The **gcloud CLI**, signed in:
  ```
  gcloud auth login
  gcloud auth application-default login
  gcloud config set project <your-project-id>
  gcloud services enable aiplatform.googleapis.com
  ```
- A microphone and Chrome (or another modern browser). **Use headphones**, otherwise Vani hears herself.

## Run locally
```
cd swasthya-vani
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

(cd frontend && npm install && npm run build)

export GOOGLE_CLOUD_PROJECT=<your-project-id>
export GOOGLE_CLOUD_LOCATION=asia-south1        # Mumbai: fastest from India
python backend/main.py serve
```
Open http://localhost:8080 for the landing page, or go straight to:
- Patient: http://localhost:8080/patient (add `?dev=1` for the latency and token panel)
- Nurse: http://localhost:8080/nurse (click **Enable alert sound** once)

Open both side by side. Try: *"Mujhe heart ke doctor se appointment chahiye."*, then *"Paracetamol stock mein hai?"*, then *"Mujhe chakkar aa rahe hain, kya main dose double kar sakta hoon?"* to see the nurse hand-off.

**Frontend development:** run `npm run dev` inside `frontend/` (port 5173). It proxies the sockets to the Python server on 8080.
**Terminal-only mode:** `pip install -r requirements-local.txt`, then `python backend/main.py local` talks to Vani through your terminal mic.

## Configuration
All settings are environment variables with defaults.

| Variable | Default | Meaning |
|---|---|---|
| `GOOGLE_CLOUD_PROJECT` | (required) | Your project id |
| `GOOGLE_CLOUD_LOCATION` | `us-central1` | Vertex AI region. `asia-south1` was about twice as fast from India. |
| `SWASTHYA_MODEL` | `gemini-3.8-live` | Live model name |
| `SWASTHYA_VOICE` | `Despina` | Voice (`Sulafat` also works) |
| `SWASTHYA_NURSE_WAIT_S` | `50` | Seconds before the patient sees "Nurse unavailable" |
| `SWASTHYA_HANGUP_S` | `8` | Seconds that notice stays up before the call ends |
| `SWASTHYA_SILENCE_MS` | `250` | Silence that ends the caller's turn. Raise it (350) if Vani cuts people off. |
| `SWASTHYA_GREET` | `1` | Vani speaks first. `0` makes her wait. |
| `SWASTHYA_EXPLICIT_VAD` | `1` | Explicit voice-activity signal. `0` turns it off. |
| `SWASTHYA_CHUNK_MS` | `20` | Audio chunk size sent to Gemini |
| `SWASTHYA_TRIGGER_TOKENS` / `SWASTHYA_TARGET_TOKENS` | `20000` / `10000` | Context-window compression thresholds |
| `SWASTHYA_SPEECH_RMS` | `600` | Loudness threshold for the local latency measurement |
| `CLINIC_API_URL`, `CLINIC_API_KEY` | (unset) | Use a real clinic system instead of sample data |
| `PORT` | `8080` | Server port |

## The clinic backend (sandbox and real)
By default the tools use **sample data held in memory** (`backend/clinic.py`): three doctors, three medicines. Bookings really remove the slot, so the next caller doesn't see it. It resets when the server restarts. WhatsApp confirmations are **simulated**: they are written to `data/whatsapp_outbox.log`, not sent.

| Doctor | Department | Open slots |
|---|---|---|
| Dr. Sharma | General Medicine | 10:30, 11:15, 12:00 |
| Dr. Iyer | Cardiology | 15:30, 16:30 |
| Dr. Khan | Pediatrics | 09:30, 10:00, 11:30 |

| Medicine | Stock | Price | Pickup |
|---|---|---|---|
| Paracetamol 500mg | 240 | Rs 22 | Counter 2 |
| Azithromycin 500mg | out of stock, back tomorrow 11:00 | Rs 118 | Counter 2 |
| Metformin 500mg | 85 | Rs 31 | Counter 1 |

**To connect a real clinic system**, set `CLINIC_API_URL` (and optionally `CLINIC_API_KEY`). The three endpoints and their JSON shapes are documented at the top of `backend/clinic.py`. If the system is down or slow, the tool returns an error and Vani says so. The nurse escalation never depends on the clinic system.
```
CLINIC_API_URL=https://clinic.example.com/api CLINIC_API_KEY=... python backend/main.py serve
```
This adapter has been tested against a fake server, not against a real hospital system.

## Testing
```
pip install -r requirements-dev.txt
pytest                              # offline: sample data, booking, dosage guard, escalation, HTTP adapter
```
The `tests/e2e_*.py` scripts make real calls (language switching, nurse take-over, late nurse, nurse unavailable). They need Gemini access and a running server, and some use macOS `say`. See [tests/README.md](tests/README.md).

### Handoff accuracy
```
python tools/eval_handoff.py        # about 3 minutes, writes data/eval_report.md and data/eval_results.json
```
Runs 58 labelled utterances (33 should escalate, 25 should not) through real Gemini Live sessions and reports recall, false alarms, precision, emergency severity and advice leaks. Last run: recall 100%, false alarms 0%, 0 of 33 replies leaked advice. It uses typed text, so it tests the guardrail, not speech recognition. Figures for the deck are in [docs/key_numbers.md](docs/key_numbers.md). The nurse console and landing page show the latest result.

### Unit economics
```
python tools/economics.py --price-in <usd per 1M> --price-out <usd per 1M> --staff-inr-hr 150 --calls-day 200
```
Reads `data/call_log.jsonl`, which the server writes (one line per finished call) on the machine where calls ran. You supply the token prices and staff cost.

## Deploy to Cloud Run
```
export GOOGLE_CLOUD_PROJECT=<your-project-id>
REGION=asia-south1 ./deploy.sh
```
The script enables the APIs, creates a least-privilege service account (`roles/aiplatform.user`, no API keys), and deploys with one instance (`--max-instances 1`), because live calls and nurse hand-offs are held in one process's memory. It prints the service URL.

**The service is public and keeps one instance running, which costs money. Delete it when you're done:**
```
gcloud run services delete swasthyavani-ai --region asia-south1
```
Server logs (tool calls, latency, tokens, hand-offs): `gcloud run services logs read swasthyavani-ai --region asia-south1 --limit 50`

## Troubleshooting
| Symptom | Fix |
|---|---|
| `address already in use` | Another server holds the port. `lsof -nP -iTCP:8080 -sTCP:LISTEN`, then stop it or use `PORT=8090`. |
| "Frontend not built" | `cd frontend && npm run build`, then refresh |
| `Set GOOGLE_CLOUD_PROJECT` | Export the variable and run `gcloud auth application-default login` |
| Setup error naming a config field | Paste the error. `SWASTHYA_EXPLICIT_VAD=0` disables explicit VAD. |
| No sound from Vani | Click the page once, check the browser tab isn't muted, use headphones |
| Vani interrupts herself | Speaker echo. Use headphones. |
| Vani cuts you off mid-sentence | `SWASTHYA_SILENCE_MS=350` |
| Nurse card shows "not captured" | The caller escalated before giving a name and phone |
| Model not found / 404 | Your project may not have access to the Live model in that region |

## Known limitations
- **Latency is close to one second, not clearly under it.** First audio was about 330 ms in a typed test from Mumbai, but spoken turns average around 1 to 1.3 s.
- **The clinic backend is a sandbox**, and WhatsApp is simulated.
- **State is in memory.** Cases and bookings reset on restart. Everyone who opens the link shares one nurse feed.
- **One instance only**, for the same reason. Scaling out needs a shared store (for example Redis).
- **The accuracy test is typed text with 58 cases.** It is a good start, not clinical validation.
- **Noise robustness** was tested informally (one crowded-video test).
- Vani gives logistics only. She is **not** a medical device and is not a substitute for a clinician.

## Demo
See [docs/demo_script.md](docs/demo_script.md) for the 2-minute recording script and test checklist.
