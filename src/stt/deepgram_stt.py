import asyncio
import json
import logging
import websockets
from src.config import settings

logger = logging.getLogger(__name__)

DEEPGRAM_WS_URL = "wss://api.deepgram.com/v1/listen"

class StreamingSTT:
    def __init__(self):
        self.ws = None
        self.transcript_queue = asyncio.Queue()
        self._receive_task = None

    async def start(self):
        params = (
            f"?model={settings.stt_model}"
            f"&language={settings.stt_language}"
            f"&smart_format=true"
            f"&interim_results=true"
            f"&utterance_end_ms={settings.silence_timeout_ms}"
            f"&vad_events=true"
            f"&encoding=linear16"
            f"&sample_rate={settings.stt_sample_rate}"
            f"&channels=1"
        )
        headers = {"Authorization": f"Token {settings.deepgram_api_key}"}
        self.ws = await websockets.connect(DEEPGRAM_WS_URL + params, additional_headers=headers)
        self._receive_task = asyncio.create_task(self._receive_loop())
        logger.info("Deepgram STT session started")

    async def _receive_loop(self):
        try:
            accumulated = []  # collect is_final segments until speech_final
            async for message in self.ws:
                data = json.loads(message)
                msg_type = data.get("type")
                logger.debug(f"Deepgram msg: {msg_type}")

                if msg_type == "Results":
                    channel = data.get("channel", {})
                    alternatives = channel.get("alternatives", [{}])
                    transcript = alternatives[0].get("transcript", "") if alternatives else ""
                    is_final = data.get("is_final", False)
                    speech_final = data.get("speech_final", False)

                    logger.info(f"Deepgram: '{transcript}' | is_final={is_final} | speech_final={speech_final}")

                    if transcript and is_final:
                        accumulated.append(transcript)

                    # Only fire when user has FULLY finished speaking
                    if speech_final and accumulated:
                        full_text = " ".join(accumulated).strip()
                        accumulated = []
                        if full_text:
                            await self.transcript_queue.put({
                                "text": full_text,
                                "is_final": True,
                                "confidence": alternatives[0].get("confidence", 0) if alternatives else 0,
                            })

                elif msg_type == "UtteranceEnd":
                    # Fallback: flush any accumulated text if speech_final didn't fire
                    logger.info("Deepgram UtteranceEnd received")
                    if accumulated:
                        full_text = " ".join(accumulated).strip()
                        accumulated = []
                        if full_text:
                            await self.transcript_queue.put({
                                "text": full_text,
                                "is_final": True,
                            })

                elif msg_type == "Error":
                    logger.error(f"Deepgram error: {data}")

        except Exception as e:
            logger.error(f"STT loop error: {type(e).__name__}: {e}")

    async def send_audio(self, audio_bytes):
        if self.ws:
            try:
                await self.ws.send(audio_bytes)
            except Exception:
                pass

    async def get_transcript(self) -> dict:
        return await self.transcript_queue.get()

    async def stop(self):
        if self._receive_task:
            self._receive_task.cancel()
        if self.ws:
            await self.ws.close()
        logger.info("Deepgram STT session stopped")
