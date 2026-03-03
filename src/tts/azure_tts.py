import asyncio
import logging
import azure.cognitiveservices.speech as speechsdk
from typing import AsyncGenerator
from src.config import settings

logger = logging.getLogger(__name__)

async def azure_tts_synthesize(
    text: str, 
    voice: str = "en-US-JennyNeural"
) -> AsyncGenerator[bytes, None]:
    """
    Synthesize text to MP3 bytes using Azure Neural TTS.
    Returns an async generator of audio chunks.
    """
    loop = asyncio.get_running_loop()

    def _synthesize():
        speech_config = speechsdk.SpeechConfig(
            subscription=settings.azure_speech_key, 
            region=settings.azure_speech_region
        )
        # Optimized for low bandwidth streaming
        speech_config.set_speech_synthesis_output_format(
            speechsdk.SpeechSynthesisOutputFormat.Audio16Khz32KBitRateMonoMp3
        )
        speech_config.speech_synthesis_voice_name = voice

        # Initialize synthesizer with no speaker output (we want the streams)
        synthesizer = speechsdk.SpeechSynthesizer(
            speech_config=speech_config, 
            audio_config=None
        )
        
        result = synthesizer.speak_text_async(text).get()
        
        if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
            return bytes(result.audio_data)
        else:
            logger.error(f"Azure TTS synthesis failed: {result.reason}")
            return b""

    # Azure SDK doesn't natively support easy async streaming of results in the same way 
    # as some other providers, so we fetch the full buffer and yield chunks.
    audio_data = await loop.run_in_executor(None, _synthesize)
    
    if audio_data:
        chunk_size = 4096
        for i in range(0, len(audio_data), chunk_size):
            yield audio_data[i:i + chunk_size]
