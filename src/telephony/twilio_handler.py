"""
Twilio Phone Integration for PersonaPlex
----------------------------------------
Handles inbound phone calls via Twilio Media Streams.

Flow:
  1. Someone calls your Twilio number
  2. Twilio calls POST /twilio/inbound → we return TwiML connecting to our WebSocket
  3. Twilio opens WebSocket to /twilio/stream → streams mulaw 8kHz audio
  4. We decode mulaw → PCM16 → Deepgram STT → OpenAI LLM → edge-tts → mulaw → back to Twilio
"""

import asyncio
import base64
import json
import logging
import audioop
from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response

from src.stt.stt_router import get_stt_provider
from src.llm.conversation import ConversationManager
from src.tts.tts_engine import stream_tts
from src.persona.prompt_builder import HybridPromptBuilder
from src.duplex.interruption_handler import InterruptionHandler
from src.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/twilio", tags=["Twilio"])
prompt_builder = HybridPromptBuilder(settings.personas_dir)

# ── TwiML response ──────────────────────────────────────────────────────
TWIML_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Connect>
    <Stream url="wss://{host}/twilio/stream">
      <Parameter name="persona" value="{persona}" />
    </Stream>
  </Connect>
  <Say>Connecting you now. Please hold.</Say>
</Response>"""

@router.post("/inbound")
async def inbound_call(request: Request):
    """
    Twilio calls this webhook when someone dials your Twilio number.
    Validates Twilio signature before processing to prevent fake call injection.
    """
    # ── Twilio signature validation ───────────────────────────────────────
    if settings.twilio_auth_token:
        try:
            from twilio.request_validator import RequestValidator
            validator = RequestValidator(settings.twilio_auth_token)
            form_data = await request.form()
            params = dict(form_data)
            url = str(request.url)
            signature = request.headers.get("X-Twilio-Signature", "")
            if not validator.validate(url, params, signature):
                logger.warning("❌ Invalid Twilio signature — rejecting request from %s", request.client.host)
                return Response(content="Forbidden", status_code=403)
        except Exception as e:
            logger.error("Signature validation error: %s", e)
            return Response(content="Internal Error", status_code=500)

    host = request.headers.get("host", "localhost:8000")
    persona = settings.default_persona
    twiml = TWIML_TEMPLATE.format(host=host, persona=persona)
    logger.info("📞 Inbound call accepted — connecting to stream")
    return Response(content=twiml, media_type="application/xml")


@router.websocket("/stream")
async def media_stream(websocket: WebSocket):
    """
    Twilio Media Stream WebSocket.
    Receives base64-encoded mulaw 8kHz audio, transcodes to PCM16 for STT,
    then sends TTS output back as mulaw 8kHz.
    """
    await websocket.accept()
    logger.info("📞 Twilio call connected")

    persona_name = settings.default_persona
    stream_sid = None

    # Set up pipeline
    hybrid_prompt = prompt_builder.build(persona_name)
    stt = get_stt_provider()
    conv = ConversationManager(system_prompt=hybrid_prompt.system_prompt)
    interruption = InterruptionHandler()
    await stt.start()

    async def send_audio_to_twilio(text: str):
        """edge-tts MP3 → pydub → 8kHz mulaw → Twilio, streamed in 1-sec chunks with barge-in."""
        try:
            import io, edge_tts
            from pydub import AudioSegment

            # Collect edge-tts MP3 bytes (slower rate for natural feel)
            comm = edge_tts.Communicate(
                text=text,
                voice=settings.edge_voice,
                rate="-10%"  # slightly slower = more natural
            )
            mp3_buf = bytearray()
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    mp3_buf.extend(chunk["data"])

            if not mp3_buf or not stream_sid:
                return

            # Decode MP3 → 8kHz mono PCM16 → mulaw
            audio = AudioSegment.from_mp3(io.BytesIO(bytes(mp3_buf)))
            audio = audio.set_frame_rate(8000).set_channels(1).set_sample_width(2)
            mulaw = audioop.lin2ulaw(audio.raw_data, 2)

            # Stream in 1-second chunks (8000 bytes @ 8kHz mulaw)
            # Check for barge-in (user spoke) between each chunk
            CHUNK = 8000  # 1 second of audio
            for i in range(0, len(mulaw), CHUNK):
                # Barge-in: if user has a new transcript queued, stop immediately
                if not stt.transcript_queue.empty():
                    logger.info("📞 Barge-in detected — stopping playback")
                    await websocket.send_text(json.dumps({
                        "event": "clear",
                        "streamSid": stream_sid
                    }))
                    return

                chunk = mulaw[i:i + CHUNK]
                payload = base64.b64encode(chunk).decode("utf-8")
                await websocket.send_text(json.dumps({
                    "event": "media",
                    "streamSid": stream_sid,
                    "media": {"payload": payload}
                }))
                # Pace at real-time: 1 second of audio takes 1 second
                await asyncio.sleep(len(chunk) / 8000)

        except Exception as e:
            logger.error(f"📞 send_audio_to_twilio error: {e}")

    async def receive_audio():
        """Read Twilio media stream messages and feed audio to STT."""
        nonlocal stream_sid, persona_name
        try:
            while True:
                raw = await websocket.receive_text()
                msg = json.loads(raw)
                event = msg.get("event")

                if event == "start":
                    stream_sid = msg["start"]["streamSid"]
                    custom_params = msg["start"].get("customParameters", {})
                    persona_name = custom_params.get("persona", settings.default_persona)
                    logger.info(f"📞 Stream started: {stream_sid} | Persona: {persona_name}")

                    # Send greeting immediately so caller hears Priya first
                    greeting = (
                        f"Thank you for calling {hybrid_prompt.organization or 'CeylonVisa Consultants'}. "
                        f"This is {hybrid_prompt.persona_name} speaking. "
                        f"How can I help you today?"
                    )
                    logger.info(f"📞 Sending greeting: {greeting}")
                    asyncio.create_task(send_audio_to_twilio(greeting))  # non-blocking

                elif event == "media":
                    mulaw_bytes = base64.b64decode(msg["media"]["payload"])
                    pcm8 = audioop.ulaw2lin(mulaw_bytes, 2)
                    pcm16 = audioop.ratecv(pcm8, 2, 1, 8000, 16000, None)[0]
                    await stt.send_audio(pcm16)

                elif event == "stop":
                    logger.info("📞 Twilio stream stopped")
                    break
        except WebSocketDisconnect:
            logger.info("📞 Twilio WebSocket disconnected")
        except Exception as e:
            logger.error(f"📞 receive_audio error: {e}")

    async def process_and_respond():
        """Get STT transcripts, call LLM, TTS, send audio back to Twilio."""
        try:
            while True:
                transcript = await asyncio.wait_for(stt.get_transcript(), timeout=30.0)

                if not transcript.get("is_final") or not transcript["text"].strip():
                    continue

                user_text = transcript["text"].strip()
                logger.info(f"📞 User said: {user_text}")

                if interruption.is_agent_speaking:
                    interruption.user_started_speaking()

                conv.add_user_message(user_text)
                interruption.agent_started_speaking()

                # Collect full LLM response text
                response_text = []
                async for event in conv.get_response():
                    if interruption.is_interrupted():
                        break
                    if event["type"] == "text":
                        response_text.append(event["content"])

                if not response_text or interruption.is_interrupted():
                    interruption.agent_stopped_speaking()
                    continue

                full_text = "".join(response_text)
                logger.info(f"📞 Priya says: {full_text[:80]}...")

                # Stream via edge-tts (same voice as browser)
                await send_audio_to_twilio(full_text)

                interruption.agent_stopped_speaking()

        except asyncio.TimeoutError:
            logger.info("📞 30s silence — ending call processing")
        except Exception as e:
            logger.error(f"📞 process_and_respond error: {e}")

    # Run both tasks concurrently
    try:
        await asyncio.gather(receive_audio(), process_and_respond())
    finally:
        await stt.stop()
        logger.info("📞 Call pipeline cleaned up")
