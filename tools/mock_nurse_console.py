"""Human Nurse Triage Console (CLI). Run in a second terminal next to main.py.

  python tools/mock_nurse_console.py            # live-tail new escalations
  python tools/mock_nurse_console.py --all      # also show past ones
  python tools/mock_nurse_console.py --demo     # inject a sample case to test the display
"""
import argparse
import json
import time

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from agent_tools import HANDOFF_FILE

R, Y, G, C, B, D, X = "\033[31m", "\033[33m", "\033[32m", "\033[36m", "\033[1m", "\033[2m", "\033[0m"
SEV = {"emergency": R, "high": R, "moderate": Y, "low": G}
W = 72


def render(c: dict) -> None:
    col = SEV.get(c["severity"], Y)
    bar = "=" * W
    print(f"\a\n{col}{bar}\n  INCOMING HAND-OFF  {c['case_id']}   severity: {c['severity'].upper()}   {c['ts']}\n{bar}{X}")
    print(f"{B}Patient :{X} {c.get('patient_name') or 'not captured'}   {B}Phone:{X} {c.get('phone_number') or 'not captured'}")
    print(f"{B}Concern :{X} {c['patient_query']}")
    print(f"{B}Summary :{X} {c['summary']}")
    if c.get("escalation_latency_ms"):
        print(f"{B}Voice latency at hand-off:{X} {c['escalation_latency_ms']} ms")
    if c.get("ai_actions_taken"):
        print(f"{B}AI actions so far:{X}")
        for a in c["ai_actions_taken"]:
            print(f"  {D}- {a}{X}")
    print(f"{B}Recent conversation:{X}")
    for t in c.get("recent_transcript", []):
        who = f"{C}Vani   {X}" if t["role"] == "model" else f"{B}Patient{X}"
        print(f"  {who}: {t['text']}")
    print(f"{col}{'-' * W}\n  AI gave NO medical advice. Please take over the call.\n{'-' * W}{X}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    if a.demo:
        from agent_tools import trigger_nurse_triage_escalation as t
        t("Meri dawai ke baad chakkar aa rahe hain", "moderate", context={
            "patient_name": "Ramesh Kumar", "phone_number": "9876543210", "latency_ms": 780,
            "transcript": [{"role": "patient", "text": "Azithromycin kitni khani hai?"}]})
    HANDOFF_FILE.touch()
    print(f"{B}SwasthyaVani - Nurse Triage Console{X}  {D}watching {HANDOFF_FILE.name} (Ctrl+C to quit){X}")
    with HANDOFF_FILE.open() as f:
        if not a.all:
            f.seek(0, 2)
        while True:
            line = f.readline()
            if line.strip():
                render(json.loads(line))
            else:
                time.sleep(0.2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
