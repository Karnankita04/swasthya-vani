"""SwasthyaVani AI - Gemini Live voice agent.

  python backend/main.py local   # mic/speaker on this machine, terminal log only
  python backend/main.py serve   # web server: patient UI at /, nurse console at /nurse (also what Cloud Run runs)
"""
import argparse
import array
import asyncio
import json
import math
import os
import sys
import time
from pathlib import Path

from google.genai import types

import config
from paths import DATA_DIR, DIST_DIR
from agent_tools import HANDOFF_FILE, TOOL_FUNCTIONS

CALL_LOG = DATA_DIR / "call_log.jsonl"
NURSE_WAIT_S = float(os.getenv("SWASTHYA_NURSE_WAIT_S", "50"))  # how long before "nurse unavailable"
UNAVAILABLE_HANGUP_S = float(os.getenv("SWASTHYA_HANGUP_S", "8"))  # banner stays this long before the call ends
EVAL_RESULTS = DATA_DIR / "eval_results.json"
C = {"dim": "\033[2m", "g": "\033[32m", "y": "\033[33m", "r": "\033[31m", "c": "\033[36m", "b": "\033[1m", "x": "\033[0m"}
SPEECH_RMS = int(os.getenv("SWASTHYA_SPEECH_RMS", "600"))  # local energy threshold, used for latency timing only
END_SILENCE_S = 0.5
GREET = os.getenv("SWASTHYA_GREET", "1") != "0"


def log(tag: str, msg: str, color: str = "dim") -> None:
    print(f"{C[color]}[{time.strftime('%H:%M:%S')}] {tag:<8}{C['x']} {msg}", flush=True)


def rms(pcm: bytes) -> float:
    a = array.array("h", pcm[: len(pcm) // 2 * 2])
    return math.sqrt(sum(x * x for x in a) / len(a)) if a else 0.0


class Metrics:
    """Latency + token tracking."""

    def __init__(self) -> None:
        self.last_voice = 0.0
        self.speech_end: float | None = None
        self.in_speech = False
        self.turn_latencies: list[float] = []
        self.awaiting_first_audio = False

    def on_mic(self, pcm: bytes) -> None:
        now = time.monotonic()
        if rms(pcm) >= SPEECH_RMS:
            self.last_voice, self.in_speech = now, True
        elif self.in_speech and now - self.last_voice >= END_SILENCE_S:
            self.in_speech = False
            self.speech_end = self.last_voice
            self.awaiting_first_audio = True

    def on_first_audio(self) -> float | None:
        if not (self.awaiting_first_audio and self.speech_end):
            return None
        self.awaiting_first_audio = False
        ms = (time.monotonic() - self.speech_end) * 1000
        self.turn_latencies.append(ms)
        return ms

    @property
    def last(self) -> float | None:
        return self.turn_latencies[-1] if self.turn_latencies else None

    @property
    def avg(self) -> float | None:
        return sum(self.turn_latencies) / len(self.turn_latencies) if self.turn_latencies else None

    def usage_line(self, u) -> str:
        f = lambda v: f"{v:.0f}" if v is not None else "-"
        return (f"tokens in={u.prompt_token_count or 0} out={u.response_token_count or 0} "
                f"tool={u.tool_use_prompt_token_count or 0} total={u.total_token_count or 0} | "
                f"latency last={f(self.last)}ms avg={f(self.avg)}ms")


async def _noop_emit(event: dict) -> None:
    return None


class AgentSession:
    """Transport-agnostic Live API loop.

    source: async iterator of 16 kHz PCM16 chunks.  sink: .play(bytes) / .clear().
    emit:   async callable receiving UI events (transcripts, latency, tools, escalations...).
    """

    def __init__(self, source, sink, emit=_noop_emit) -> None:
        self.source, self.sink, self.emit = source, sink, emit
        self.m = Metrics()
        self.transcript: list[dict] = []
        self.actions: list[str] = []
        self.patient: dict = {}
        self._in_buf, self._out_buf = "", ""
        self.human_joined = False
        self.human = None          # set to an async callable when a nurse takes over: Vani goes silent
        self.escalated = False
        self.started = time.time()
        self.last_usage = None
        self.tool_calls = 0

    def _log_call(self) -> None:
        """One line per call for unit-economics (see economics.py)."""
        u = self.last_usage
        rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "duration_s": round(time.time() - self.started, 1),
               "turns": len(self.m.turn_latencies), "avg_latency_ms": round(self.m.avg) if self.m.avg else None,
               "tokens_in": (u.prompt_token_count or 0) if u else 0, "tokens_out": (u.response_token_count or 0) if u else 0,
               "tokens_total": (u.total_token_count or 0) if u else 0, "tool_calls": self.tool_calls,
               "escalated": self.escalated, "human_joined": self.human_joined}
        with CALL_LOG.open("a") as f:
            f.write(json.dumps(rec) + "\n")

    async def run(self) -> None:
        try:
            await self._run()
        finally:
            if self.last_usage:
                self._log_call()

    async def _run(self) -> None:
        client = config.make_client()
        async with client.aio.live.connect(model=config.MODEL, config=config.make_live_config()) as session:
            log("session", f"connected model={config.MODEL} region={config.LOCATION} voice={config.VOICE}", "g")
            await self.emit({"type": "session", "model": config.MODEL, "region": config.LOCATION,
                             "voice": config.VOICE, "chunk_ms": config.CHUNK_MS})
            if GREET:  # Vani speaks first: hides the opening wait and starts the intake
                await session.send_client_content(
                    turns=types.Content(role="user", parts=[types.Part(
                        text="[Call connected. Greet the caller in warm Hinglish (Namaste) as Vani, in one short sentence, and ask for their name.]")]),
                    turn_complete=True)
            sender = asyncio.create_task(self._send(session))
            try:
                await self._receive(session)
            finally:
                sender.cancel()

    async def _send(self, session) -> None:
        async for chunk in self.source:
            self.m.on_mic(chunk)
            await session.send_realtime_input(audio=types.Blob(data=chunk, mime_type=config.INPUT_MIME))
        await session.send_realtime_input(audio_stream_end=True)

    async def _receive(self, session) -> None:
        while True:  # session.receive() yields per turn; loop for the whole call
            async for msg in session.receive():
                if msg.setup_complete:
                    log("session", "setup complete - speak now", "g")
                if msg.server_content:
                    await self._on_content(msg.server_content)
                if msg.tool_call:
                    await self._on_tool_call(session, msg.tool_call)
                if msg.usage_metadata:
                    u = msg.usage_metadata
                    self.last_usage = u
                    log("usage", self.m.usage_line(u), "c")
                    await self.emit({"type": "usage", "in": u.prompt_token_count or 0,
                                     "out": u.response_token_count or 0, "total": u.total_token_count or 0,
                                     "latency_last": self.m.last, "latency_avg": self.m.avg})
                if msg.go_away:
                    log("session", f"go_away: {msg.go_away.time_left} left; reconnect needed", "y")
                    await self.emit({"type": "notice", "text": "Session is about to be recycled"})

    async def _on_content(self, sc) -> None:
        if self.human:  # a nurse has the call: never let the AI talk over them
            return
        if sc.interrupted:
            await self.sink.clear()
            await self._flush("model", self._out_buf)
            self._out_buf = ""
            log("barge-in", "patient interrupted -> playback flushed", "y")
            await self.emit({"type": "interrupted"})
        if sc.input_transcription and sc.input_transcription.text:
            self._in_buf += sc.input_transcription.text
            await self.emit({"type": "transcript", "role": "patient", "text": self._in_buf, "final": False})
        if sc.output_transcription and sc.output_transcription.text:
            if self._in_buf:
                await self._flush("patient", self._in_buf)
                self._in_buf = ""
            self._out_buf += sc.output_transcription.text
            await self.emit({"type": "transcript", "role": "model", "text": self._out_buf, "final": False})
        if sc.model_turn:
            for part in sc.model_turn.parts or []:
                if part.inline_data and part.inline_data.data:
                    ms = self.m.on_first_audio()
                    if ms is not None:
                        log("latency", f"first audio {ms:.0f} ms after end of speech", "g" if ms < 1000 else "y")
                        await self.emit({"type": "latency", "ms": round(ms)})
                    await self.sink.play(part.inline_data.data)
        if sc.turn_complete:
            await self._flush("patient", self._in_buf)
            await self._flush("model", self._out_buf)
            self._in_buf = self._out_buf = ""

    async def _flush(self, role: str, text: str) -> None:
        text = text.strip()
        if text:
            self.transcript.append({"role": role, "text": text})
            log("patient" if role == "patient" else "vani", text, "b" if role == "patient" else "c")
            await self.emit({"type": "transcript", "role": role, "text": text, "final": True})

    async def _on_tool_call(self, session, tool_call) -> None:
        responses = []
        for fc in tool_call.function_calls:
            args = dict(fc.args or {})
            t0 = time.monotonic()
            fn = TOOL_FUNCTIONS.get(fc.name)
            if args.get("patient_name"):
                self.patient["name"] = args["patient_name"]
            if args.get("phone_number"):
                self.patient["phone"] = args["phone_number"]
            record = None
            try:
                if fc.name == "trigger_nurse_triage_escalation":
                    await self._flush("patient", self._in_buf)
                    self._in_buf = ""
                    result = fn(**args, context={"patient_name": self.patient.get("name"),
                                                 "phone_number": self.patient.get("phone"),
                                                 "transcript": self.transcript, "actions": self.actions,
                                                 "latency_ms": round(self.m.last) if self.m.last else None})
                    record = result.pop("_record", None)  # full case goes to the nurse, not back to the model
                else:
                    result = await asyncio.to_thread(fn, **args) if fn else {"error": f"unknown tool {fc.name}"}
            except Exception as e:  # never let a tool crash the call
                result = {"error": str(e)}
            ms = (time.monotonic() - t0) * 1000
            self.tool_calls += 1
            self.escalated = self.escalated or bool(record)
            self.actions.append(f"{fc.name}({json.dumps(args, ensure_ascii=False)})")
            log("tool", f"{fc.name}({args}) -> {ms:.1f} ms", "r" if record else "y")
            await self.emit({"type": "tool", "name": fc.name, "args": args, "ms": round(ms, 1),
                             "ok": not result.get("error")})
            if fc.name == "book_appointment_slot" and result.get("booked"):
                log("whatsapp", result["whatsapp_preview"], "g")
                await self.emit({"type": "whatsapp", "to": result["phone_number"], "text": result["whatsapp_preview"],
                                 "token": result["token"], "doctor": result["doctor_name"],
                                 "slot": result["slot_time"]})
            if record:
                await self.emit({"type": "escalation", "case": record})
            responses.append(types.FunctionResponse(id=fc.id, name=fc.name, response={"output": result}))
        await session.send_tool_response(function_responses=responses)


# ---------------------------------------------------------------- local mic/speaker (terminal only)
class LocalAudio:
    def __init__(self) -> None:
        import sounddevice as sd
        self.sd, self._q = sd, asyncio.Queue()
        self._buf, self._loop = bytearray(), asyncio.get_running_loop()

    async def mic(self):
        def cb(indata, frames, t, status):
            self._loop.call_soon_threadsafe(self._q.put_nowait, bytes(indata))
        with self.sd.RawInputStream(samplerate=config.INPUT_SAMPLE_RATE, channels=1, dtype="int16",
                                    blocksize=config.CHUNK_SAMPLES, callback=cb):
            while True:
                yield await self._q.get()

    def start_playback(self):
        def cb(outdata, frames, t, status):
            n = frames * 2
            chunk = bytes(self._buf[:n])
            del self._buf[:n]
            outdata[:] = chunk + b"\x00" * (n - len(chunk))
        s = self.sd.RawOutputStream(samplerate=config.OUTPUT_SAMPLE_RATE, channels=1, dtype="int16", callback=cb)
        s.start()
        return s

    async def play(self, data: bytes) -> None:
        self._buf.extend(data)

    async def clear(self) -> None:
        self._buf.clear()


async def run_local() -> None:
    audio = LocalAudio()
    out = audio.start_playback()
    log("local", f"mic {config.CHUNK_MS} ms chunks @ {config.INPUT_SAMPLE_RATE} Hz. Ctrl+C to quit.", "g")
    try:
        await AgentSession(audio.mic(), audio).run()
    finally:
        out.stop()


# ---------------------------------------------------------------- web server (patient UI + nurse console)
def _load_cases() -> list[dict]:
    if not HANDOFF_FILE.exists():
        return []
    out = []
    for line in HANDOFF_FILE.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out[-20:]


async def run_server() -> None:
    from aiohttp import WSMsgType, web

    patients: set = set()
    nurses: set = set()

    async def send_all(sockets: set, payload: dict) -> None:
        for ws in list(sockets):
            try:
                await ws.send_json(payload)
            except Exception:
                sockets.discard(ws)

    async def spa(request):
        index = DIST_DIR / "index.html"
        if not index.exists():
            return web.Response(status=503, text="Frontend not built. Run: cd frontend && npm install && npm run build")
        return web.FileResponse(index)

    async def home(request):
        # old shared links (/?dev=1) keep opening the patient screen
        if "dev" in request.query:
            raise web.HTTPFound("/patient?dev=1")
        return await spa(request)

    calls: dict = {}  # case_id -> {"ws": patient ws, "session": AgentSession, "nurse": nurse ws | None}

    async def patient_ws(request):
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=2**20)
        await ws.prepare(request)
        patients.add(ws)
        q: asyncio.Queue = asyncio.Queue()
        owned: list = []
        holder: dict = {}

        async def source():
            while True:
                chunk = await q.get()
                if chunk is None:
                    return
                sess = holder.get("sess")
                if sess and sess.human:      # nurse is live: patient audio goes to her, not to Gemini
                    await sess.human(chunk)
                    continue
                yield chunk

        class WsSink:
            async def play(self, data):
                await ws.send_bytes(data)

            async def clear(self):
                pass  # the browser flushes on the "interrupted" event

        async def emit(ev: dict) -> None:
            if not ws.closed:
                await ws.send_json(ev)
            if ev["type"] == "escalation":
                cid = ev["case"]["case_id"]
                calls[cid] = {"ws": ws, "session": holder["sess"], "nurse": None}
                owned.append(cid)
                await send_all(nurses, ev)
                asyncio.create_task(nurse_timeout(cid))

        async def nurse_timeout(cid: str) -> None:
            """No nurse took over within NURSE_WAIT_S: show the patient "Nurse unavailable"."""
            await asyncio.sleep(NURSE_WAIT_S)
            call = calls.get(cid)
            if not call or call["ws"].closed or call["session"].human or call["session"].human_joined:
                return
            ev = {"type": "nurse_unavailable", "case_id": cid}
            await call["ws"].send_json(ev)
            await send_all(nurses, ev)
            log("handoff", f"{cid}: no nurse answered in {NURSE_WAIT_S:.0f}s, patient shown nurse-unavailable; ending call", "y")
            await asyncio.sleep(UNAVAILABLE_HANGUP_S)   # let the patient read the message, then disconnect
            call = calls.get(cid)
            if call and not call["session"].human and not call["ws"].closed:
                await call["ws"].close()                # patient_ws cleanup logs the call and tells the nurses

        async def pump():
            async for m in ws:
                if m.type == WSMsgType.BINARY:
                    q.put_nowait(m.data)
            q.put_nowait(None)

        pump_task = asyncio.create_task(pump())
        sess = holder["sess"] = AgentSession(source(), WsSink(), emit)
        run_task = asyncio.create_task(sess.run())
        try:
            done, _ = await asyncio.wait({run_task, pump_task}, return_when=asyncio.FIRST_COMPLETED)
            if run_task in done and not run_task.cancelled():
                err = run_task.exception()
                if err and not sess.human:
                    log("error", repr(err), "r")
                    if not ws.closed:
                        await ws.send_json({"type": "error", "text": str(err)[:300]})
                if sess.human:       # AI session is gone but the human call continues until someone hangs up
                    await pump_task
        finally:
            # Patient hung up (or error): close the Gemini session so it stops billing; its `finally` writes the call log.
            run_task.cancel()
            pump_task.cancel()
            await asyncio.gather(run_task, pump_task, return_exceptions=True)
            patients.discard(ws)
            for cid in owned:
                call = calls.pop(cid, None)
                if call and call["nurse"] is not None:
                    await send_all(nurses, {"type": "patient_left", "case_id": cid})
            await ws.close()
        return ws

    async def nurse_ws(request):
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=2**20)
        await ws.prepare(request)
        nurses.add(ws)
        hist = _load_cases()
        for c in hist:  # the server knows who is still connected; the page can't guess from history alone
            call = calls.get(c["case_id"])
            c["active"] = bool(call and not call["ws"].closed)
            c["taken"] = bool(call and call["nurse"] is not None)
        await ws.send_json({"type": "history", "cases": hist})
        bound = None  # case this nurse tab is currently speaking to

        async def hang_up(cid, notify_patient=True):
            call = calls.pop(cid, None)
            if call:
                call["session"].human = None
                if notify_patient and not call["ws"].closed:
                    await call["ws"].send_json({"type": "call_ended"})
            await send_all(nurses, {"type": "call_ended", "case_id": cid})

        async for m in ws:
            if m.type == WSMsgType.BINARY:
                call = calls.get(bound)
                if call and not call["ws"].closed:
                    await call["ws"].send_bytes(m.data)   # nurse mic (24 kHz PCM16) -> patient speaker
            elif m.type == WSMsgType.TEXT:
                msg = json.loads(m.data)
                cid = msg.get("case_id")
                if msg.get("action") == "takeover":
                    call = calls.get(cid)
                    if not call or call["ws"].closed:
                        await ws.send_json({"type": "takeover_failed", "case_id": cid, "text": "Patient is no longer on the call."})
                    elif call["nurse"] not in (None, ws):
                        await ws.send_json({"type": "takeover_failed", "case_id": cid, "text": "Another nurse already took this call."})
                    else:
                        call["nurse"], bound = ws, cid

                        async def relay(chunk, _ws=ws):
                            await _ws.send_bytes(chunk)       # patient mic (16 kHz PCM16) -> nurse speaker
                        call["session"].human = relay
                        call["session"].escalated = True
                        call["session"].human_joined = True
                        ev = {"type": "nurse_joined", "case_id": cid}
                        await call["ws"].send_json({"type": "interrupted"})   # flush any AI speech in the patient's buffer
                        await call["ws"].send_json(ev)
                        await send_all(nurses, ev)
                        log("handoff", f"{cid}: nurse joined, AI muted", "g")
                elif msg.get("action") == "end" and cid in calls:
                    await hang_up(cid)
                    log("handoff", f"{cid}: nurse ended the call", "y")
                    bound = None
        if bound in calls:
            await hang_up(bound)
        nurses.discard(ws)
        return ws

    async def api_eval(request):
        if not EVAL_RESULTS.exists():
            return web.json_response({"available": False})
        return web.json_response({"available": True, **json.loads(EVAL_RESULTS.read_text())["summary"]})

    app = web.Application()
    app.add_routes([
        web.get("/", home),
        web.get("/patient", spa),
        web.get("/nurse", spa),
        web.get("/ws", patient_ws),
        web.get("/nurse/ws", nurse_ws),
        web.get("/api/eval", api_eval),
        web.get("/healthz", lambda r: web.Response(text="ok")),
    ])
    if (DIST_DIR / "assets").exists():
        app.router.add_static("/assets", DIST_DIR / "assets")
    port = int(os.getenv("PORT", "8080"))
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()
    log("server", f"patient UI  http://localhost:{port}/   nurse console  http://localhost:{port}/nurse", "g")
    await asyncio.Future()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["local", "serve"], nargs="?", default="local")
    args = ap.parse_args()
    if not config.PROJECT:
        sys.exit("Set GOOGLE_CLOUD_PROJECT (and run `gcloud auth application-default login`).")
    try:
        asyncio.run(run_local() if args.mode == "local" else run_server())
    except KeyboardInterrupt:
        pass
