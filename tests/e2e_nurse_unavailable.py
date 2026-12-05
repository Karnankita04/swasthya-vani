"""Escalate by voice, never take over as nurse, expect: 'nurse_unavailable' then the call is closed by the server.

Start the server with a short wait first:
  SWASTHYA_NURSE_WAIT_S=8 SWASTHYA_HANGUP_S=3 PORT=8080 python backend/main.py serve
  python tests/e2e_nurse_unavailable.py          (macOS: uses `say` to speak the question)
"""
import asyncio, json, os, subprocess, tempfile, time, wave
import aiohttp

BASE = os.getenv("SV_URL", "http://localhost:8080")
S = tempfile.mkdtemp()


def speak(text):
    subprocess.run(["say", "-v", "Samantha", "-o", f"{S}/q.aiff", text], check=True)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", f"{S}/q.aiff", f"{S}/q.wav"], check=True)
    with wave.open(f"{S}/q.wav") as w:
        return w.readframes(w.getnframes())


async def main():
    pcm = speak("I have had chest pain and dizziness since morning. Can I double my paracetamol dose?")
    ev = {}
    async with aiohttp.ClientSession() as s:
        pat = await s.ws_connect(BASE + "/ws")

        async def feed():
            await asyncio.sleep(7)
            for i in range(0, len(pcm), 640):
                await pat.send_bytes(pcm[i:i + 640]); await asyncio.sleep(0.02)
            while not pat.closed:
                await pat.send_bytes(b"\0" * 640); await asyncio.sleep(0.02)

        f = asyncio.create_task(feed())
        t0 = time.time()
        async with asyncio.timeout(90):
            async for m in pat:
                if m.type == aiohttp.WSMsgType.TEXT:
                    e = json.loads(m.data)["type"]
                    if e in ("escalation", "nurse_unavailable"):
                        ev[e] = round(time.time() - t0, 1); print(e, "at", ev[e], "s")
        f.cancel()
    ok = "escalation" in ev and "nurse_unavailable" in ev
    print("PASS: patient saw nurse_unavailable and the server closed the call" if ok else f"FAIL: {ev}")


asyncio.run(main())
