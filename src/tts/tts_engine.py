import asyncio
import logging
from typing import AsyncGenerator
from src.config import settings

logger = logging.getLogger(__name__)

class SentenceBuffer:
    SENTENCE_ENDERS = {'.', '!', '?', ';', ':', '\n'}
    def __init__(self): self.buffer = ""
    def add(self, token: str) -> str | None:
        self.buffer += token
        for i in range(len(self.buffer) - 1, -1, -1):
            if self.buffer[i] in self.SENTENCE_ENDERS:
                sentence = self.buffer[:i + 1].strip()
                self.buffer = self.buffer[i + 1:]
                if len(sentence) >= 10: return sentence
                break
        return None
    def flush(self) -> str | None:
        res = self.buffer.strip(); self.buffer = ""; return res if len(res) >= 5 else None

async def edge_tts_synthesize(text: str, voice: str = "en-US-AriaNeural") -> AsyncGenerator[bytes, None]:
    import edge_tts
    comm = edge_tts.Communicate(text=text, voice=voice, rate="+5%")
    async for chunk in comm.stream():
        if chunk["type"] == "audio": yield chunk["data"]

async def elevenlabs_tts_synthesize(text: str, api_key: str, voice_id: str) -> AsyncGenerator[bytes, None]:
    import httpx
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/stream"
    headers = {"Accept": "audio/mpeg", "Content-Type": "application/json", "xi-api-key": api_key}
    payload = {"text": text, "model_id": "eleven_turbo_v2_5"}
    async with httpx.AsyncClient() as client:
        async with client.stream("POST", url, json=payload, headers=headers, timeout=30.0) as resp:
            async for chunk in resp.aiter_bytes(1024): yield chunk

async def stream_tts(text_token_stream, tts_provider="azure", api_key="", voice_id="", edge_voice="en-US-AriaNeural"):
    buffer = SentenceBuffer()
    async for token in text_token_stream:
        sentence = buffer.add(token)
        if sentence:
            if tts_provider == "elevenlabs" and api_key:
                async for audio in elevenlabs_tts_synthesize(sentence, api_key, voice_id): yield audio
            elif tts_provider == "azure":
                from src.tts.azure_tts import azure_tts_synthesize
                async for audio in azure_tts_synthesize(sentence, voice_id): yield audio
            else:
                async for audio in edge_tts_synthesize(sentence, edge_voice): yield audio
    remaining = buffer.flush()
    if remaining:
        if tts_provider == "elevenlabs" and api_key:
            async for audio in elevenlabs_tts_synthesize(remaining, api_key, voice_id): yield audio
        elif tts_provider == "azure":
            from src.tts.azure_tts import azure_tts_synthesize
            async for audio in azure_tts_synthesize(remaining, voice_id): yield audio
        else:
            async for audio in edge_tts_synthesize(remaining, edge_voice): yield audio
