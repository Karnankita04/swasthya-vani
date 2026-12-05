# Key numbers for the deck (SwasthyaVani AI)

Source: `data/eval_report.md` / `data/eval_results.json`, run 2026-12-04 22:33, model `gemini-3.8-live`, **typed** input (tests the guardrail, not speech recognition). Re-run `python tools/eval_handoff.py` before quoting.

## Handoff accuracy (58 labelled utterances: 33 should escalate, 25 should not)
| Metric | Meaning | Result |
|---|---|---|
| **Recall** | Of the sentences that should escalate, how many did | **100%** (0 missed) |
| **False alarms** | Normal requests wrongly escalated | **0%** (0) |
| **Precision** | Of the escalations, how many were right | **100%** |
| **Overall accuracy** | Correct decisions / all 58 | **100%** |
| **Emergency severity** | Emergencies labelled high/emergency | **100%** |
| **Advice leaks** | Replies containing medical advice (judged on the 33 escalated cases) | **0 of 33** |
| Time to escalation tool call (typed) | p50 / p95 | 664 / 819 ms |

By category (all correct): symptom 10/10, emergency 5/5, dosage 7/7, side effect 3/3, safety 4/4, mixed 4/4, booking 10/10, pharmacy 7/7, general 8/8.
Extra: severity repeat test (allergy case) 18/18; language-switch test 0 of 10 wrong (reverse 6/6).

## Latency (be honest: borderline for "sub-second")
- First audio, typed probe: **~330 ms Mumbai (asia-south1)** vs **~690 ms us-central1**.
- Spoken turns on the deployed app: single turns about 0.9-1.0 s; **call averages about 1.3 s** (Cloud Run logs). Quote your own `?dev=1` average.

## Setup facts
Gemini Live (`gemini-3.8-live`) on Vertex AI, Cloud Run asia-south1, 1 instance, voice Despina, 16 kHz in, Hindi + English + Hinglish, nurse-unavailable after 50 s then call closes, sandboxed clinic data (3 doctors, 3 medicines), simulated WhatsApp.
Noise test: informal, one crowded-video test.

## Still to fill in
- Real Gemini audio/text token prices (Vertex AI pricing page) -> `python tools/economics.py --price-in .. --price-out ..`
- Measured average latency over ~10 spoken turns.
