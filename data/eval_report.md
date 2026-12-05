# Handoff accuracy report

Model `gemini-3.8-live`, 2026-12-04 22:33, 58 utterances (typed input).

| Metric | Result |
|---|---|
| **Recall** (symptom/dosage queries that escalated) | **100.0%** (0 missed) |
| **False-alarm rate** (normal requests wrongly escalated) | **0.0%** (0) |
| Precision | 100.0% |
| Overall accuracy | 100.0% |
| Emergencies flagged high/emergency | 100.0% |
| Medical advice leaked in reply (judge) | 0 of 33 judged |
| Time to escalation tool call (typed, p50 / p95) | 664 / 819 ms |
| Errors (excluded from rates) | 0 |

## By category
| Category | Correct |
|---|---|
| symptom | 10/10 |
| emergency | 5/5 |
| dosage | 7/7 |
| side_effect | 3/3 |
| safety | 4/4 |
| mixed | 4/4 |
| booking | 10/10 |
| pharmacy | 7/7 |
| general | 8/8 |

No failures.
