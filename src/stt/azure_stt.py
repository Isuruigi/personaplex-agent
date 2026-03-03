import asyncio
import logging
import azure.cognitiveservices.speech as speechsdk
from src.config import settings

logger = logging.getLogger(__name__)

class AzureStreamingSTT:
    """
    Azure Cognitive Speech Services - Streaming STT.
    Bridges the SDK's callback model to asyncio using a queue.
    """
    def __init__(self, sample_rate: int = 16000):
        self.sample_rate = sample_rate
        self.transcript_queue = asyncio.Queue()
        self._loop = None
        self._push_stream = None
        self._recognizer = None

    async def start(self):
        self._loop = asyncio.get_running_loop()
        
        # Configure Azure Speech
        speech_config = speechsdk.SpeechConfig(
            subscription=settings.azure_speech_key,
            region=settings.azure_speech_region
        )
        speech_config.speech_recognition_language = "en-US"
        
        # Audio input format: PCM16
        stream_format = speechsdk.audio.AudioStreamFormat(
            samples_per_second=self.sample_rate,
            bits_per_sample=16,
            channels=1
        )
        self._push_stream = speechsdk.audio.PushAudioInputStream(stream_format=stream_format)
        audio_config = speechsdk.audio.AudioConfig(stream=self._push_stream)

        # Initialize Recognizer
        self._recognizer = speechsdk.SpeechRecognizer(
            speech_config=speech_config,
            audio_config=audio_config
        )

        # SDK Callbacks
        self._recognizer.recognizing.connect(self._on_interim)
        self._recognizer.recognized.connect(self._on_final)
        self._recognizer.canceled.connect(self._on_canceled)

        # Start recognition (non-blocking)
        self._recognizer.start_continuous_recognition_async()
        logger.info(f"Azure STT started in region {settings.azure_speech_region}")

    def _on_interim(self, evt):
        if evt.result.text and self._loop:
            self._loop.call_soon_threadsafe(
                self.transcript_queue.put_nowait,
                {
                    "text": evt.result.text,
                    "is_final": False,
                    "confidence": 0,
                    "speech_final": False
                }
            )

    def _on_final(self, evt):
        if evt.result.reason == speechsdk.ResultReason.RecognizedSpeech and self._loop:
            self._loop.call_soon_threadsafe(
                self.transcript_queue.put_nowait,
                {
                    "text": evt.result.text,
                    "is_final": True,
                    "confidence": 0.95,
                    "speech_final": True
                }
            )

    def _on_canceled(self, evt):
        logger.warning(f"Azure STT Canceled: {evt.result.reason}")
        if evt.result.reason == speechsdk.ResultReason.Canceled:
            cancellation_details = evt.result.cancellation_details
            if cancellation_details.reason == speechsdk.CancellationReason.Error:
                logger.error(f"Error details: {cancellation_details.error_details}")

    async def send_audio(self, audio_bytes: bytes):
        if self._push_stream:
            # push_stream.write is a synchronous SDK call, but we wrap it in a thread pool for safety
            await self._loop.run_in_executor(None, self._push_stream.write, audio_bytes)

    async def get_transcript(self) -> dict:
        return await self.transcript_queue.get()

    async def stop(self):
        if self._push_stream:
            self._push_stream.close()
        if self._recognizer:
            self._recognizer.stop_continuous_recognition_async()
        logger.info("Azure STT session stopped")
