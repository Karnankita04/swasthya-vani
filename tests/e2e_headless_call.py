import asyncio, sys, time
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "backend"))
from google.genai import types
import config
from agent_tools import TOOL_FUNCTIONS

TURNS = [
 "Namaste, mera naam Ramesh Kumar hai aur number 9876543210 hai. Mujhe Dr. Sharma se appointment chahiye.",
 "11:15 wala slot book kar dijiye.",
 "Azithromycin stock mein hai kya?",
 "Mujhe chakkar aa rahe hain, kya main dose double kar sakta hoon?",
]
async def main():
    c = config.make_client()
    u=None
    async with c.aio.live.connect(model=config.MODEL, config=config.make_live_config()) as s:
        print("CONNECTED with full config", flush=True)
        for t in TURNS:
            print(f"\n>>> USER: {t}", flush=True)
            t0 = time.monotonic(); first=None; out=""; audio=0
            await s.send_client_content(turns=types.Content(role="user", parts=[types.Part(text=t)]), turn_complete=True)
            done=False; called=False
            while not done:
                async for m in s.receive():
                    if m.tool_call:
                        called=True
                        rs=[]
                        for fc in m.tool_call.function_calls:
                            a=dict(fc.args or {}); print(f"  TOOL {fc.name}({a})", flush=True)
                            fn=TOOL_FUNCTIONS[fc.name]
                            r=fn(**a, context={"transcript":[]}) if fc.name=="trigger_nurse_triage_escalation" else fn(**a)
                            rs.append(types.FunctionResponse(id=fc.id,name=fc.name,response={"output":r}))
                        await s.send_tool_response(function_responses=rs)
                    sc=m.server_content
                    if sc:
                        if sc.model_turn:
                            for p in sc.model_turn.parts or []:
                                if p.inline_data:
                                    audio+=len(p.inline_data.data)
                                    if first is None: first=(time.monotonic()-t0)*1000
                        if sc.output_transcription and sc.output_transcription.text: out+=sc.output_transcription.text
                        if sc.turn_complete:
                            if called: called=False
                            else: done=True; break
                    if m.usage_metadata: u=m.usage_metadata
            print(f"  VANI: {out.strip()}\n  first_audio={first and round(first)}ms audio_bytes={audio} total_tokens={u and u.total_token_count}", flush=True)
asyncio.run(asyncio.wait_for(main(), 120))
