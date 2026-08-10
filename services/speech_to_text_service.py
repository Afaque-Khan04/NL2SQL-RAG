"""
Speech-to-Text Service: Uses faster-whisper (small model) for local audio transcription.
No system ffmpeg required as PyAV bundles media decoders.
"""

import io
import logging
from typing import Tuple
from config import settings

logger = logging.getLogger("speech_to_text_service")


class SpeechToTextService:
    def __init__(self):
        self.model_size = settings.WHISPER_MODEL_SIZE
        self.device = settings.WHISPER_DEVICE
        self.compute_type = settings.WHISPER_COMPUTE_TYPE
        self._model = None

    @property
    def model(self):
        if self._model is None:
            # pyrefly: ignore [missing-import]
            from faster_whisper import WhisperModel
            logger.info(f"Loading faster-whisper model ({self.model_size}) on {self.device}...")
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type
            )
        return self._model

    def transcribe_audio_bytes(self, audio_bytes: bytes) -> Tuple[str, str, float]:
        """Transcribe raw audio bytes (WAV/MP3/WEBM) to text.
        
        Returns:
            Tuple of (transcribed_text, language_code, duration_seconds)
        """
        logger.info(f"Transcribing audio bytes ({len(audio_bytes)} bytes)...")
        audio_stream = io.BytesIO(audio_bytes)
        
        segments, info = self.model.transcribe(audio_stream, beam_size=5)
        transcribed_text = " ".join([segment.text.strip() for segment in segments])

        logger.info(f"Transcription complete: '{transcribed_text}' (lang={info.language}, duration={info.duration:.2f}s)")
        return transcribed_text, info.language, info.duration
