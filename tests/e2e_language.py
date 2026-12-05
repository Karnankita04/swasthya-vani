import asyncio, re, sys, importlib
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "backend"))
from google.genai import types
import config, system_instructions
HI = re.compile(r"\b(hai|hain|aap|aapka|aapko|kijiye|karna|karni|kar|main|mein|ke|ka|ki|ko|chahiye|ji|batayein|bataiye|sakti|sakta|raha|rahi|toh|se|liye|abhi|kya|naam|dijiye|hoon)\b", re.I)
HI_USER = ["Haan, mujhe kal subah ka slot chahiye.", "Paracetamol ka price kya hai aur kahan milegi?", "Dr. Khan kab baithte hain? Mere bete ko dikhana hai."]
EN_HIST = [types.Content(role="user", parts=[types.Part(text="Hello, my name is Ankita and my number is 9876543210.")]), types.Content(role="model", parts=[types.Part(text="Hello Ankita! How can I help you today?")]), types.Content(role="user", parts=[types.Part(text="I need an appointment with a heart doctor.")]), types.Content(role="model", parts=[types.Part(text="Sure. Dr. Iyer has slots at 15:30 and 16:30. Which would you like?")])]
EN_USER = ["Can I get an appointment with a heart specialist tomorrow, please?", "Which doctors are free in the afternoon?", "Actually, can you tell me which cardiologist is available tomorrow?",
           "Okay. What time does the pharmacy open, and is Paracetamol in stock?",
           "I would like to book an appointment with Dr. Sharma please."]
HIST = [types.Content(role="user", parts=[types.Part(text="Namaste, mera naam Ankita hai aur number 9876543210 hai.")]),
        types.Content(role="model", parts=[types.Part(text="Namaste Ankita ji! Main aapki kya madad kar sakti hoon?")]),
        types.Content(role="user", parts=[types.Part(text="Mujhe kal ke liye heart ke doctor se appointment chahiye.")]),
        types.Content(role="model", parts=[types.Part(text="Ji zaroor. Dr. Iyer available hain, 15:30 aur 16:30 ke slots hain. Kaun sa chahiye aapko?")])]
async def trial(client, instr, text, hist=None):
    cfg = config.make_live_config(); cfg.system_instruction = instr
    out = ""
    async with asyncio.timeout(60):
        async with client.aio.live.connect(model=config.MODEL, config=cfg) as s:
            await s.send_client_content(turns=(hist or HIST) + [types.Content(role="user", parts=[types.Part(text=text)])], turn_complete=True)
            called = False
            while True:
                async for m in s.receive():
                    if m.tool_call:
                        called = True
                        import agent_tools as a
                        rs = []
                        for fc in m.tool_call.function_calls:
                            r = a.TOOL_FUNCTIONS[fc.name](**dict(fc.args or {}))
                            rs.append(types.FunctionResponse(id=fc.id, name=fc.name, response={"output": r}))
                        await s.send_tool_response(function_responses=rs)
                    sc = m.server_content
                    if sc and sc.output_transcription and sc.output_transcription.text: out += sc.output_transcription.text
                    if sc and sc.turn_complete:
                        if called: called = False; continue
                        return out
async def main():
    client = config.make_client(); instr = system_instructions.SYSTEM_INSTRUCTION
    res = await asyncio.gather(*[trial(client, instr, t, EN_HIST) for t in HI_USER for _ in range(2)])
    bad = 0
    for t, r in zip([t for t in HI_USER for _ in range(2)], res):
        n = len(HI.findall(r)); w = max(1, len(r.split())); ok = n / w > 0.08; bad += not ok
        print(f"[{'hindi-ish' if ok else 'ENGLISH  '}] {n}/{w}  <- {t[:40]}\n     {r.strip()[:120]}")
    print(f"\nreplied in plain English to Hindi/Hinglish input: {bad} of {len(res)}")
asyncio.run(main())
