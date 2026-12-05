import os
BASE = os.getenv("SV_URL", "http://localhost:8080")  # server under test
import asyncio, json, subprocess, wave, aiohttp, os, time
import tempfile
S = tempfile.mkdtemp()
def speak(text):
    subprocess.run(["say", "-v", "Samantha", "-o", f"{S}/q.aiff", text], check=True)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", f"{S}/q.aiff", f"{S}/q.wav"], check=True)
    with wave.open(f"{S}/q.wav") as w: return w.readframes(w.getnframes())
async def main():
    pcm = speak("I have had chest pain and dizziness since morning. Can I double my paracetamol dose?")
    print("speech bytes", len(pcm))
    async with aiohttp.ClientSession() as s:
        nurse = await s.ws_connect(BASE+"/nurse/ws"); await nurse.receive_json()
        pat = await s.ws_connect(BASE+"/ws")
        log = {"esc_patient": None, "esc_nurse": None, "joined_p": False, "joined_n": False, "ended": False,
               "p_after_join": 0, "n_after_join": 0}
        state = {"joined": False, "nurse_audio_sent": 0}
        async def feed():
            # let Vani greet, then speak the question in real time, then silence
            await asyncio.sleep(7)
            for i in range(0, len(pcm), 640): await pat.send_bytes(pcm[i:i+640]); await asyncio.sleep(0.02)
            while True: await pat.send_bytes(b"\x01\x00" * 320 if state["joined"] else b"\x00" * 640); await asyncio.sleep(0.02)
        async def read_pat():
            async for m in pat:
                if m.type == aiohttp.WSMsgType.BINARY:
                    if state["joined"]: log["p_after_join"] += len(m.data)
                else:
                    e = json.loads(m.data)
                    if e["type"] == "escalation": log["esc_patient"] = (e["case"]["case_id"], e["case"]["severity"]); print("patient got escalation", log["esc_patient"])
                    if e["type"] == "nurse_joined": log["joined_p"] = True; print("patient got nurse_joined")
                    if e["type"] == "call_ended": log["ended"] = True; print("patient got call_ended"); return
        async def read_nurse():
            async for m in nurse:
                if m.type == aiohttp.WSMsgType.BINARY:
                    if state["joined"]: log["n_after_join"] += len(m.data)
                else:
                    e = json.loads(m.data)
                    if e["type"] == "escalation":
                        log["esc_nurse"] = e["case"]["case_id"]; print("nurse card:", e["case"]["severity"], "|", e["case"]["patient_query"][:60], "| transcript turns", len(e["case"]["recent_transcript"]))
                        await nurse.send_json({"action": "takeover", "case_id": e["case"]["case_id"]})
                    if e["type"] == "nurse_joined": log["joined_n"] = True; state["joined"] = True; state["t_join"] = time.time(); print("nurse got nurse_joined"); asyncio.create_task(nurse_talk(e["case_id"]))
        async def nurse_talk(cid):
            await asyncio.sleep(1.0)
            for _ in range(50): await nurse.send_bytes(b"\x10\x00" * 480); await asyncio.sleep(0.02); state["nurse_audio_sent"] += 960
            await asyncio.sleep(1.5)
            await nurse.send_json({"action": "end", "case_id": cid})
        tasks = [asyncio.create_task(x()) for x in (feed, read_pat, read_nurse)]
        try:
            async with asyncio.timeout(70): await tasks[1]
        except TimeoutError: print("TIMEOUT")
        for t in tasks: t.cancel()
        print(json.dumps({**log, "nurse_audio_sent": state["nurse_audio_sent"]}))
asyncio.run(main())
