"""Live API connection config for SwasthyaVani AI."""
import os

from google import genai
from google.genai import types

from agent_tools import TOOL_DECLARATIONS
from system_instructions import SYSTEM_INSTRUCTION

# ---- Environment-driven settings -------------------------------------------
MODEL = os.getenv("SWASTHYA_MODEL", "gemini-3.8-live")
PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT")
LOCATION = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
VOICE = os.getenv("SWASTHYA_VOICE", "Despina")  # or "Sulafat"

# ---- Audio ------------------------------------------------------------------
INPUT_SAMPLE_RATE = 16_000   # mic -> model, PCM16 mono
OUTPUT_SAMPLE_RATE = 24_000  # model -> speaker, PCM16 mono
CHUNK_MS = int(os.getenv("SWASTHYA_CHUNK_MS", "20"))  # keep within 20-40 ms
assert 20 <= CHUNK_MS <= 40, "CHUNK_MS must be 20-40"
CHUNK_SAMPLES = INPUT_SAMPLE_RATE * CHUNK_MS // 1000
CHUNK_BYTES = CHUNK_SAMPLES * 2
INPUT_MIME = f"audio/pcm;rate={INPUT_SAMPLE_RATE}"

# ---- ASR biasing ------------------------------------------------------------
LANGUAGE_CODES = ["hi-IN", "en-IN"]
CUSTOM_VOCABULARY = [
    "SwasthyaVani", "OPD", "Dr. Sharma", "Dr. Iyer", "Dr. Khan",
    "Paracetamol", "Azithromycin", "Amoxicillin", "Metformin", "Pantoprazole",
    "token number", "WhatsApp",
]

# ---- Context compression ----------------------------------------------------
COMPRESSION_TRIGGER_TOKENS = int(os.getenv("SWASTHYA_TRIGGER_TOKENS", "20000"))
COMPRESSION_TARGET_TOKENS = int(os.getenv("SWASTHYA_TARGET_TOKENS", "10000"))

# Spec asks for explicit_vad_signal=True. Set SWASTHYA_EXPLICIT_VAD=0 to turn it off
# if your project/model rejects the field during setup.
EXPLICIT_VAD = os.getenv("SWASTHYA_EXPLICIT_VAD", "1") != "0"


def make_client() -> genai.Client:
    """Vertex AI client pinned to us-central1 (lowest latency for the event)."""
    # v1beta1 matches the connection that already worked in test_live_api.py
    return genai.Client(
        vertexai=True, project=PROJECT, location=LOCATION,
        http_options=types.HttpOptions(api_version="v1beta1"),
    )


def make_live_config() -> types.LiveConnectConfig:
    return types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        system_instruction=SYSTEM_INSTRUCTION,
        tools=[types.Tool(function_declarations=TOOL_DECLARATIONS)],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=VOICE)
            )
        ),
        # Turn-taking / barge-in
        explicit_vad_signal=EXPLICIT_VAD,
        realtime_input_config=types.RealtimeInputConfig(
            automatic_activity_detection=types.AutomaticActivityDetection(
                start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_HIGH,
                # HIGH = decide faster that the patient has finished. Raise SILENCE_MS (or set
                # SWASTHYA_END_SENS=LOW) if Vani cuts people off in a noisy lobby.
                end_of_speech_sensitivity=getattr(
                    types.EndSensitivity, f"END_SENSITIVITY_{os.getenv('SWASTHYA_END_SENS', 'HIGH')}"),
                prefix_padding_ms=60,
                silence_duration_ms=int(os.getenv("SWASTHYA_SILENCE_MS", "250")),
            ),
            activity_handling=types.ActivityHandling.START_OF_ACTIVITY_INTERRUPTS,
        ),
        # Hinglish ASR + domain vocabulary
        input_audio_transcription=types.AudioTranscriptionConfig(
            language_codes=LANGUAGE_CODES,
            custom_vocabulary=CUSTOM_VOCABULARY,
        ),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        # Long-session stability
        context_window_compression=types.ContextWindowCompressionConfig(
            trigger_tokens=COMPRESSION_TRIGGER_TOKENS,
            sliding_window=types.SlidingWindow(target_tokens=COMPRESSION_TARGET_TOKENS),
        ),
        session_resumption=types.SessionResumptionConfig(),
    )
