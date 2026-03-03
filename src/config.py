from pydantic_settings import BaseSettings
import os

class Settings(BaseSettings):
    # API Keys
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    deepgram_api_key: str = os.getenv("DEEPGRAM_API_KEY", "")
    elevenlabs_api_key: str = os.getenv("ELEVENLABS_API_KEY", "")
    azure_speech_key: str = os.getenv("AZURE_SPEECH_KEY", "")
    azure_speech_region: str = os.getenv("AZURE_SPEECH_REGION", "eastus")
    assemblyai_api_key: str = os.getenv("ASSEMBLYAI_API_KEY", "")
    api_key: str = os.getenv("API_KEY", "your-secret-auth-key")

    # Twilio
    twilio_account_sid: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    twilio_auth_token: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    twilio_phone_number: str = os.getenv("TWILIO_PHONE_NUMBER", "")

    # Provider Selection
    stt_provider: str = os.getenv("STT_PROVIDER", "deepgram")  # azure, deepgram
    tts_provider: str = os.getenv("TTS_PROVIDER", "edge")      # azure, elevenlabs, edge

    # STT settings
    stt_model: str = "nova-2"
    stt_language: str = "en"
    stt_sample_rate: int = 16000

    # LLM settings
    llm_model: str = "gpt-4o-mini"
    max_response_tokens: int = 300

    # TTS settings
    tts_voice_id: str = "21m00Tcm4TlvDq8ikWAM"  # Default Rachel (ElevenLabs)
    tts_model: str = "eleven_turbo_v2_5"
    edge_voice: str = "en-IN-NeerjaExpressiveNeural"  # Indian English — closest to Sri Lankan

    # Persona settings
    default_persona: str = "visa_consultant"
    personas_dir: str = "personas"

    # Duplex settings
    interruption_threshold: float = 0.6
    silence_timeout_ms: int = 1000

    # App settings
    debug: bool = os.getenv("DEBUG", "false").lower() == "true"
    public_url: str = os.getenv("PUBLIC_URL", "")  # e.g. https://your-ngrok-url.ngrok-free.dev

    class Config:
        env_file = ".env"

settings = Settings()
