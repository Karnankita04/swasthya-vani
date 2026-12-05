import os
BASE = os.getenv("SV_URL", "http://localhost:8080")  # server under test
import asyncio, json, aiohttp, sys
async def main():
    async with aiohttp.ClientSession() as s:
        r = await s.get(BASE+"/"); print("patient page", r.status)
        r = await s.get(BASE+"/nurse"); print("nurse page", r.status)
        nurse = await s.ws_connect(BASE+"/nurse/ws")
        print("nurse first msg:", (await nurse.receive_json())["type"])
        pat = await s.ws_connect(BASE+"/ws")
        types, audio = {}, 0
        silence = b"\x00" * 640
        async def feed():
            while True:
                await pat.send_bytes(silence); await asyncio.sleep(0.02)
        f = asyncio.create_task(feed())
        try:
            async with asyncio.timeout(25):
                async for m in pat:
                    if m.type == aiohttp.WSMsgType.BINARY: audio += len(m.data)
                    else:
                        e = json.loads(m.data); types[e["type"]] = types.get(e["type"], 0) + 1
                        if e["type"] == "transcript" and e["final"]: print("  ", e["role"], ":", e["text"])
                        if e["type"] == "error": print("ERROR", e)
        except TimeoutError: pass
        f.cancel()
        print("events:", types, "audio_bytes:", audio)
        await nurse.send_json({"action": "takeover", "case_id": "X"})
        print("takeover echo:", (await nurse.receive_json()))
asyncio.run(main())
