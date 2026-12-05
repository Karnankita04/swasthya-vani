I am planning to build a hackathon project which build with gemini.. 

Below is the prompt I used for creating the PPT for idea submission and now I want to start with the prototype..

"Act as my hackathon co-pilot for the "Build with Google Gemini: Voice & Conversational AI Challenge" under the "Customer & Frontline Voice Agents" theme. Help me refine, structure, and build out my idea—SwasthyaVani AI—using all of the following points and constraints:

1. Hackathon Theme & Core Requirements:
- Build a real-time, action-oriented Customer & Frontline Voice Agent (not a passive Q&A bot) using native voice-to-voice capabilities of Gemini (such as the Gemini Live API on Google Cloud).
- Handle natural spoken dialogue, sub-second latency, smooth turn-taking, and mid-sentence interruptions (barge-ins).
- Support Indic languages, regional accents, and code-switched speech (e.g., Hinglish or Tanglish) in noisy real-world Indian environments (storefronts, busy streets, call centers, vehicles, clinics).
- Ground responses in organizational knowledge and trigger real backend actions (updating databases/ledgers, booking slots, checking inventory/orders, raising tickets).
- Keep humans in control where judgment is needed, with smooth escalation/hand-off and visible response latency.
- Frame the submission clearly around: (a) Target User & Setting, (b) Operational Friction, (c) Action Execution Path, and (d) Commercial Viability / ROI at scale.
- Prepare a demo covering: live voice with turn-taking + at least one interruption, Indian/code-switched speech + realistic background noise, knowledge-grounded response, at least one real (or mocked) backend action, clear human hand-off, and visible latency (plus an optional post-call insights/analytics extension).

2. Core Idea — SwasthyaVani AI (Hospital Appointment Booking & Medicine Queries):
- Target User & Setting: Outpatients calling Tier-2/Tier-3 multi-specialty clinics or hospital OPDs from noisy environments, walk-in patients at clinic voice kiosks, and frontline receptionists/triage nurses who need live operational support and escalation handling.
- Operational Friction: Front-desk staff spend ~70% of call time answering repetitive questions about doctor availability, timings, and medicine stock; English-heavy portals/IVRs cause drop-offs; patients lack confidence that bookings actually went through.

3. Solving Patient Trust & Clinical Safety:
- Scope Medicine Queries to Operational Logistics Only: Restrict medicine queries to grounded hospital pharmacy stock availability, counter/pricing info, and reading back already-logged doctor prescription details—never AI diagnosis or treatment advice.
- Deterministic Verification ("Trust Loop"): Immediately book/update slots in the backend and trigger an instant WhatsApp/SMS confirmation with token number, doctor, and time while the patient is still on the call, paired with spoken vernacular read-back.
- Hard Clinical Guardrail & Warm Hand-Off: Whenever a patient asks about symptoms, pain, side effects, or dosage changes, block AI medical advice and escalate smoothly to a human triage nurse with a live call summary and preserved context.

4. Submission & Prototype Sections to Cover:
- Brief about the Idea, Opportunity & Differentiation (vs. rigid IVRs and ungrounded bots), Key Features, Process Flow, Wireframes/UI Mockups (Patient Voice/WhatsApp + Frontline Nurse Triage Console), System Architecture (Channels/Noise Layer, Gemini Live API + Vertex AI Search RAG + Cloud Run orchestrator, Hospital DB/WhatsApp APIs, Human Triage & BigQuery Analytics), Tech Stack, Gemini Enterprise Design, Unit Economics/ROI, and Hackathon Demo Checklist.

Based on these points, [specify what you want next—e.g., "write a crisp 150-word idea pitch", "design the Gemini Live function-calling tool schemas", or "outline a 2-minute demo script"]."

I have attached the document from google cloud to use Gemini live and few notes written from the resources.. 

"Hackathon:

- Go with Gemini live s2s model.
- gemini -- 3.8 live, 3.8 live extended thinking.. 
- Expected to use 3.8 live models
- Tool calling with the model, providing memory --- contextualized conversation..
- system instructions should be provided to the model.. 
- Switch language during the conversation
- Pay for input audio and input text same with the output..
- Semantic VAD (voice activity detection). (when to shut up and when to continue)
- Usage_metadata -> for token usage..
- Ask my agent to use this page: https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/live-api/best-practices
- Voices: Despina , Sulafat
- Languages support
- ADK -> Built by google -> Multi-agentic bot using Gemini live
- Region -> US central one (For latency issues)
- How to use RAG chatbot engine with Gemini 3.8 live? ---> Model can have access to tool call.. | Lot's of github repos where plug lot of RAG engine as a tool in gemini live
- Anti-gravity and neon and carbon models
- Deploy on cloud Run 
- Use harness, artifacts -- Google servicess.. 

**Feedback from the team after idea submission:**

In the prototype, demonstrate sub-second regional voice conversations with mid-sentence interruptions in noisy clinic lobby conditions, connected to live or sandboxed clinic scheduling and pharmacy APIs. Tracking handoff accuracy for symptom-related queries will also reinforce patient safety."

Now could you help me with the further plan.. 

Also, I am gonna use Vs code or intellij (not anti-gravity)
