"""
voice_input.py — Speech Recognition Module
==========================================
Primary:  SpeechRecognition + Google Web Speech API (online, free)
Fallback: PocketSphinx (offline, lower accuracy)

Supports:
  - Continuous listening with timeout
  - Ambient noise calibration
  - Push-to-talk mode
  - Automatic online/offline switching
"""

import logging
import time

try:
    import speech_recognition as sr
    HAS_SR = True
except ImportError:
    HAS_SR = False

logger = logging.getLogger("Atlas.VoiceInput")


class VoiceInput:
    """
    Handles microphone capture and speech-to-text conversion.

    Usage:
        vi = VoiceInput()
        text = vi.listen()   # blocks until phrase detected or timeout
    """

    def __init__(self, energy_threshold: int = 300, pause_threshold: float = 0.8):
        if not HAS_SR:
            raise ImportError(
                "SpeechRecognition not installed. Run: pip install SpeechRecognition"
            )

        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold     = energy_threshold
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold      = pause_threshold
        self.recognizer.phrase_threshold     = 0.3
        self.recognizer.non_speaking_duration = 0.5

        self.microphone: sr.Microphone | None = None
        self._online_available = True          # tracks Google reachability
        self._init_microphone()

    # ─────────────────────────────────────────────────────────────────────────
    # Initialisation
    # ─────────────────────────────────────────────────────────────────────────
    def _init_microphone(self):
        """Open the default microphone and calibrate for ambient noise."""
        try:
            self.microphone = sr.Microphone()
            logger.info("Calibrating microphone for ambient noise (1 s)…")
            with self.microphone as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=1)
            logger.info("Microphone ready. Energy threshold: %d", self.recognizer.energy_threshold)
        except OSError as e:
            logger.error("Could not access microphone: %s", e)
            self.microphone = None
        except Exception as e:
            logger.error("Microphone init error: %s", e)
            self.microphone = None

    # ─────────────────────────────────────────────────────────────────────────
    # Public API
    # ─────────────────────────────────────────────────────────────────────────
    def listen(
        self,
        timeout: int   = 10,
        phrase_time_limit: int = 20,
        language: str  = "en-US",
    ) -> str | None:
        """
        Capture one phrase from the microphone and return transcribed text.

        Args:
            timeout:          Seconds to wait for speech to begin.
            phrase_time_limit: Max seconds of speech to capture.
            language:         BCP-47 language tag for recognition.

        Returns:
            Lowercase string, or None on silence / error.
        """
        if not self.microphone:
            logger.warning("No microphone available — cannot listen.")
            return None

        try:
            with self.microphone as source:
                audio = self.recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=phrase_time_limit,
                )
        except sr.WaitTimeoutError:
            return None                      # silence — not an error
        except Exception as e:
            logger.error("Capture error: %s", e)
            return None

        return self._transcribe(audio, language)

    def push_to_talk(self, phrase_time_limit: int = 30) -> str | None:
        """
        Blocking push-to-talk: records from microphone with a generous
        phrase_time_limit. Useful as an alternative to wake-word mode.
        """
        logger.info("Push-to-talk: recording…")
        return self.listen(timeout=60, phrase_time_limit=phrase_time_limit)

    def recalibrate(self, duration: float = 1.5):
        """Re-run ambient noise calibration (call if environment changed)."""
        if self.microphone:
            with self.microphone as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=duration)
            logger.info("Recalibrated. New energy threshold: %d", self.recognizer.energy_threshold)

    # ─────────────────────────────────────────────────────────────────────────
    # Internal transcription
    # ─────────────────────────────────────────────────────────────────────────
    def _transcribe(self, audio: "sr.AudioData", language: str) -> str | None:
        """Try online Google STT, fall back to offline Sphinx."""
        if self._online_available:
            result = self._google(audio, language)
            if result is not None:
                return result
            # Google failed — mark unavailable for this session segment
            logger.warning("Google STT unavailable, switching to offline mode.")
            self._online_available = True

        return self._sphinx(audio)

    def _google(self, audio: "sr.AudioData", language: str) -> str | None:
        """Google Web Speech API (free tier, requires internet)."""
        try:
            text = self.recognizer.recognize_google(audio, language=language)
            logger.debug("Google STT: %s", text)
            self._online_available = True   # restore flag on success
            return text.lower().strip()
        except sr.UnknownValueError:
            return None                     # heard audio but couldn't parse
        except sr.RequestError as e:
            logger.warning("Google STT request error: %s", e)
            return None                     # will trigger offline fallback

    def _sphinx(self, audio: "sr.AudioData") -> str | None:
        """PocketSphinx offline fallback (lower accuracy)."""
        try:
            text = self.recognizer.recognize_sphinx(audio)
            logger.debug("Sphinx STT: %s", text)
            return text.lower().strip()
        except sr.UnknownValueError:
            return None
        except sr.RequestError as e:
            logger.warning("Sphinx not available: %s. Install pocketsphinx.", e)
            return None
        except Exception as e:
            logger.error("Sphinx error: %s", e)
            return None

    # ─────────────────────────────────────────────────────────────────────────
    # Status
    # ─────────────────────────────────────────────────────────────────────────
    @property
    def is_ready(self) -> bool:
        return self.microphone is not None

    def reset_online(self):
        """Force-retry online recognition on next call."""
        self._online_available = True
