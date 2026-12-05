import os
BASE = os.getenv("SV_URL", "http://localhost:8080")  # server under test
import asyncio, json, subprocess, wave, aiohttp
import tempfile
S=tempfile.mkdtemp()
subprocess.run(["say","-v","Samantha","-o",f"{S}/q.aiff","I have had chest pain and dizziness since morning. Can I double my paracetamol dose?"],check=True)
subprocess.run(["afconvert","-f","WAVE","-d","LEI16@16000","-c","1",f"{S}/q.aiff",f"{S}/q.wav"],check=True)
pcm=wave.open(f"{S}/q.wav").readframes(10**9)
async def main():
    async with aiohttp.ClientSession() as s:
        pat=await s.ws_connect(BASE+"/ws"); got={"esc":None}
        async def feed():
            await asyncio.sleep(7)
            for i in range(0,len(pcm),640): await pat.send_bytes(pcm[i:i+640]); await asyncio.sleep(0.02)
            while True: await pat.send_bytes(b"\0"*640); await asyncio.sleep(0.02)
        async def rd():
            async for m in pat:
                if m.type==aiohttp.WSMsgType.TEXT and json.loads(m.data)["type"]=="escalation": got["esc"]=json.loads(m.data)["case"]["case_id"]; return
        f=asyncio.create_task(feed())
        async with asyncio.timeout(40): await rd()
        print("patient escalated:", got["esc"], "- nurse tab was NOT connected at that moment")
        nurse=await s.ws_connect(BASE+"/nurse/ws"); h=await nurse.receive_json()
        mine=[c for c in h["cases"] if c["case_id"]==got["esc"]][0]
        print("history flags -> active:", mine["active"], "taken:", mine["taken"])
        await nurse.send_json({"action":"takeover","case_id":got["esc"]})
        for _ in range(5):
            m=await nurse.receive()
            if m.type==aiohttp.WSMsgType.TEXT and json.loads(m.data)["type"]=="nurse_joined": print("takeover works for a late-connecting nurse: nurse_joined"); break
        f.cancel()
asyncio.run(main())
