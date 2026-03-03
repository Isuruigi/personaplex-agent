from src.config import settings
import logging

logger = logging.getLogger(__name__)

def get_stt_provider():
    """
    Factory to return the configured STT provider instance.
    """
    provider = settings.stt_provider.lower()
    
    if provider == "azure":
        from src.stt.azure_stt import AzureStreamingSTT
        logger.info("Using Azure Streaming STT")
        return AzureStreamingSTT(sample_rate=settings.stt_sample_rate)
    
    elif provider == "deepgram":
        from src.stt.deepgram_stt import StreamingSTT
        logger.info("Using Deepgram Streaming STT")
        return StreamingSTT()
    
    else:
        # Default fallback
        from src.stt.azure_stt import AzureStreamingSTT
        logger.warning(f"Unknown STT provider '{provider}', falling back to Azure")
        return AzureStreamingSTT(sample_rate=settings.stt_sample_rate)
