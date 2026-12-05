"""Unit economics from real calls.

main.py appends one line per call to call_log.jsonl (duration, tokens, turns, escalated...).
This script turns that into cost per call vs a human front-desk call.

You must supply the model price and your clinic assumptions: nothing here is a quoted price.

  python tools/economics.py --price-in 3.0 --price-out 12.0 --staff-inr-hr 150 --human-min 4 --calls-day 200
    --price-in / --price-out   USD per 1M tokens (look up gemini-3.8-live audio/text rates on the Vertex AI pricing page)
    --usd-inr                  exchange rate (default 85)
    --staff-inr-hr             fully loaded hourly cost of a front-desk person, INR
    --human-min                minutes a human spends on the same call (default: the AI call duration)
    --calls-day                routine calls/day the AI could absorb
    --deflect                  share of calls the AI completes without a human (default: measured from the log)
"""
import argparse
import json
import statistics
from pathlib import Path

LOG = Path(__file__).resolve().parent.parent / "data" / "call_log.jsonl"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--price-in", type=float, help="USD per 1M input tokens")
    ap.add_argument("--price-out", type=float, help="USD per 1M output tokens")
    ap.add_argument("--usd-inr", type=float, default=85.0)
    ap.add_argument("--staff-inr-hr", type=float, help="loaded hourly cost of one front-desk staff member, INR")
    ap.add_argument("--human-min", type=float, help="minutes a human takes for the same call")
    ap.add_argument("--calls-day", type=int, default=200)
    ap.add_argument("--deflect", type=float, help="fraction of calls fully handled by AI (0-1); default measured")
    a = ap.parse_args()

    if not LOG.exists():
        raise SystemExit("No call_log.jsonl yet. Make a few calls first (python backend/main.py serve).")
    calls = [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]
    calls = [c for c in calls if c["tokens_total"] > 0]
    n = len(calls)
    avg = lambda k: statistics.mean(c[k] for c in calls)
    dur_min = avg("duration_s") / 60
    esc = sum(c["escalated"] for c in calls) / n
    lat = [c["avg_latency_ms"] for c in calls if c["avg_latency_ms"]]

    print(f"Measured over {n} calls")
    print(f"  avg duration        {dur_min:.1f} min")
    print(f"  avg turns           {avg('turns'):.1f}")
    print(f"  avg tokens          in {avg('tokens_in'):,.0f}   out {avg('tokens_out'):,.0f}   total {avg('tokens_total'):,.0f}")
    print(f"  tokens per minute   {avg('tokens_total') / dur_min:,.0f}")
    print(f"  escalated to nurse  {esc:.0%}")
    if lat:
        print(f"  avg response latency {statistics.mean(lat):,.0f} ms")

    if a.price_in is None or a.price_out is None:
        print("\nPass --price-in and --price-out (USD per 1M tokens) to get cost per call.")
        return

    usd = (avg("tokens_in") * a.price_in + avg("tokens_out") * a.price_out) / 1e6
    inr = usd * a.usd_inr
    print(f"\nAI cost per call      Rs {inr:.2f}  (${usd:.4f})   = Rs {inr / dur_min:.2f} per minute")
    if a.staff_inr_hr:
        human_min = a.human_min or dur_min
        human = a.staff_inr_hr * human_min / 60
        deflect = a.deflect if a.deflect is not None else 1 - esc
        # escalated calls still cost AI time plus the nurse's time
        blended = inr + (1 - deflect) * human
        monthly_ai = blended * a.calls_day * 30
        monthly_human = human * a.calls_day * 30
        print(f"Human cost per call   Rs {human:.2f}  ({human_min:.1f} min at Rs {a.staff_inr_hr}/hr)")
        print(f"Blended cost per call Rs {blended:.2f}  (AI handles {deflect:.0%}, nurse handles the rest)")
        print(f"Per month at {a.calls_day} calls/day:  human Rs {monthly_human:,.0f}  vs  AI-first Rs {monthly_ai:,.0f}"
              f"  -> saving Rs {monthly_human - monthly_ai:,.0f} ({(1 - monthly_ai / monthly_human):.0%})")
        print("\nAssumptions are yours, not measured: staff cost, human call length, call volume, token prices.")


if __name__ == "__main__":
    main()
