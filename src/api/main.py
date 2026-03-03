from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import asyncio
import logging

from src.stt.deepgram_stt import StreamingSTT
from src.llm.conversation import ConversationManager
from src.tts.tts_engine import stream_tts
from src.persona.prompt_builder import HybridPromptBuilder
from src.duplex.interruption_handler import InterruptionHandler
from src.config import settings

# Production: INFO level. Set DEBUG in .env for development.
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

app = FastAPI(title="PersonaPlex Voice Agent")

# ── CORS: restrict to known origins in production ─────────────────────────
ALLOWED_ORIGINS = ["http://localhost:8000", "http://127.0.0.1:8000"]
if settings.public_url:
    ALLOWED_ORIGINS.append(settings.public_url)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# ── Security constants ─────────────────────────────────────────────────────
MAX_TRANSCRIPT_CHARS = 500    # prevent prompt injection via long inputs
KNOWN_PERSONAS = {"visa_consultant", "customer_service", "teacher"}

prompt_builder = HybridPromptBuilder(settings.personas_dir)

@app.get("/health")
async def health(): return {"status": "healthy", "service": "personaplex"}

@app.websocket("/ws/voice")
async def voice_websocket(websocket: WebSocket):
    await websocket.accept()
    logger.info("Voice client connected from %s", websocket.client.host)

    try:
        init_msg = await asyncio.wait_for(websocket.receive_json(), timeout=5.0)
        persona_name = init_msg.get("persona", settings.default_persona)
    except Exception:
        persona_name = settings.default_persona

    # ── Guardrail: whitelist persona names ───────────────────────────────
    if persona_name not in KNOWN_PERSONAS:
        logger.warning("Unknown persona requested: %s — using default", persona_name)
        persona_name = settings.default_persona

    hybrid_prompt = prompt_builder.build(persona_name)
    await websocket.send_json({"type": "persona_loaded", "persona": hybrid_prompt.persona_name})

    from src.stt.stt_router import get_stt_provider
    stt = get_stt_provider()
    conv = ConversationManager(system_prompt=hybrid_prompt.system_prompt)
    interruption = InterruptionHandler()
    await stt.start()

    # ── Send greeting as soon as session opens ────────────────────────────
    greeting = (
        f"Thank you for calling {hybrid_prompt.organization or 'us'}. "
        f"This is {hybrid_prompt.persona_name} speaking. "
        f"How can I help you today?"
    )

    async def _greeting_gen():
        yield greeting

    greeting_buf = bytearray()
    async for chunk in stream_tts(_greeting_gen(), tts_provider=settings.tts_provider,
                                   edge_voice=settings.edge_voice):
        greeting_buf.extend(chunk)
    if greeting_buf:
        await websocket.send_json({"type": "agent_text", "text": greeting})
        await websocket.send_bytes(bytes(greeting_buf))
        await websocket.send_json({"type": "response_end"})

    async def receive_audio():
        try:
            while True:
                data = await websocket.receive_bytes()
                await stt.send_audio(data)
        except Exception:
            pass

    async def process():
        try:
            while True:
                transcript = await stt.get_transcript()
                if transcript.get("is_final") and transcript["text"].strip():
                    user_text = transcript["text"].strip()

                    # ── Guardrail: truncate excessively long inputs ───────
                    if len(user_text) > MAX_TRANSCRIPT_CHARS:
                        logger.warning("Transcript truncated (%d chars)", len(user_text))
                        user_text = user_text[:MAX_TRANSCRIPT_CHARS]

                    if interruption.is_agent_speaking:
                        interruption.user_started_speaking()
                    await websocket.send_json({"type": "transcript", "text": user_text})

                    conv.add_user_message(user_text)
                    interruption.agent_started_speaking()

                    response_text = []
                    async def token_gen():
                        async for event in conv.get_response():
                            if interruption.is_interrupted(): break
                            if event["type"] == "text":
                                response_text.append(event["content"])
                                yield event["content"]

                    audio_buffer = bytearray()
                    async for audio in stream_tts(
                        token_gen(),
                        tts_provider=settings.tts_provider,
                        api_key=settings.elevenlabs_api_key if settings.tts_provider == "elevenlabs" else "",
                        voice_id=settings.tts_voice_id,
                        edge_voice=settings.edge_voice
                    ):
                        if interruption.is_interrupted(): break
                        audio_buffer.extend(audio)

                    if response_text and not interruption.is_interrupted():
                        await websocket.send_json({"type": "agent_text", "text": "".join(response_text)})
                    if audio_buffer and not interruption.is_interrupted():
                        await websocket.send_bytes(bytes(audio_buffer))

                    interruption.agent_stopped_speaking()
                    await websocket.send_json({"type": "response_end"})
        except Exception as e:
            logger.error("Process loop error: %s", e)

    await asyncio.gather(receive_audio(), process())
    await stt.stop()
    logger.info("Voice session ended")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)


