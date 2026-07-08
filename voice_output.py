"""
voice_output.py — Text-to-Speech Module
========================================
Primary:  edge-tts  (Microsoft Azure Neural Voices, very natural)
Fallback: pyttsx3   (offline, Windows SAPI, robotic but reliable)

Audio playback priority: pygame → playsound → subprocess (Windows start)

Supports:
  - Male / female voice selection
  - Adjustable speed: slow / normal / fast
  - Volume control at TTS level
  - Async speak() — non-blocking when awaited
"""

import asyncio
import logging
import os
import tempfile

logger = logging.getLogger("Atlas.VoiceOutput")

# ── Voice tables ──────────────────────────────────────────────────────────────
EDGE_VOICES = {
    "male":   "en-US-GuyNeural",       # natural American male
    "female": "en-US-JennyNeural",     # natural American female
    "male_uk":   "en-GB-RyanNeural",
    "female_uk": "en-GB-SoniaNeural",
}

SPEED_MAP = {
    "slow":   "-25%",
    "normal": "+0%",
    "fast":   "+25%",
}


class VoiceOutput:
    """
    Unified TTS interface.

    Usage:
        vo = VoiceOutput(gender="male", speed="normal")
        await vo.speak("Hello world")
    """

    def __init__(self, gender: str = "male", speed: str = "normal", volume: str = "+0%"):
        self.gender  = gender
        self.speed   = speed
        self.volume  = volume
        self.engine  = self._detect_engine()
        self.voice   = EDGE_VOICES.get(gender, EDGE_VOICES["male"])
        self.rate    = SPEED_MAP.get(speed, "+0%")

        # pyttsx3 engine (lazy init)
        self._px3 = None

        logger.info("VoiceOutput: engine=%s  voice=%s  speed=%s", self.engine, self.voice, self.rate)

    # ─────────────────────────────────────────────────────────────────────────
    # Engine detection
    # ─────────────────────────────────────────────────────────────────────────
    def _detect_engine(self) -> str:
        try:
            import edge_tts        # noqa: F401
            return "edge_tts"
        except ImportError:
            logger.warning("edge-tts not found — using pyttsx3 fallback.")
            return "pyttsx3"

    # ─────────────────────────────────────────────────────────────────────────
    # Public API
    # ─────────────────────────────────────────────────────────────────────────
    async def speak(self, text: str):
        """
        Convert text to speech and play it.
        Always awaitable; blocks the coroutine until audio finishes.
        """
        if not text or not text.strip():
            return

        # Sanitise for TTS (remove markdown symbols)
        clean = self._sanitize(text)

        if self.engine == "edge_tts":
            success = await self._speak_edge(clean)
            if not success:
                self._speak_pyttsx3(clean)
        else:
            self._speak_pyttsx3(clean)

    # ─────────────────────────────────────────────────────────────────────────
    # edge-tts (primary)
    # ─────────────────────────────────────────────────────────────────────────
    async def _speak_edge(self, text: str) -> bool:
        """Generate MP3 via edge-tts and play it. Returns False on failure."""
        try:
            import edge_tts

            communicate = edge_tts.Communicate(
                text,
                voice=self.voice,
                rate=self.rate,
                volume=self.volume,
            )

            # Write to a temp MP3
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                tmp_path = f.name

            await communicate.save(tmp_path)
            await self._play_audio(tmp_path)

            # Cleanup
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

            return True

        except Exception as e:
            logger.error("edge-tts error: %s", e)
            return False

    # ─────────────────────────────────────────────────────────────────────────
    # Audio playback helpers
    # ─────────────────────────────────────────────────────────────────────────
    async def _play_audio(self, path: str):
        """Play an audio file. Tries pygame, then playsound, then OS fallback."""
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._play_audio_sync, path)

    def _play_audio_sync(self, path: str):
        """Synchronous audio playback (called in executor)."""
        # 1. pygame (best cross-version support for MP3 on Windows)
        try:
            import pygame
            pygame.mixer.init()
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            import time
            while pygame.mixer.music.get_busy():
                time.sleep(0.05)
            pygame.mixer.music.stop()
            pygame.mixer.quit()
            return
        except Exception as e:
            logger.debug("pygame playback failed: %s", e)

        # 2. playsound
        try:
            from playsound import playsound
            playsound(path, block=True)
            return
        except Exception as e:
            logger.debug("playsound failed: %s", e)

        # 3. Windows-native: start command (non-blocking but works)
        try:
            import subprocess
            subprocess.run(["start", "/wait", path], shell=True, check=False)
            return
        except Exception as e:
            logger.error("All audio playback methods failed: %s", e)

    # ─────────────────────────────────────────────────────────────────────────
    # pyttsx3 (fallback — offline, always available on Windows)
    # ─────────────────────────────────────────────────────────────────────────
    def _speak_pyttsx3(self, text: str):
        try:
            import pyttsx3

            if self._px3 is None:
                self._px3 = pyttsx3.init()
                voices = self._px3.getProperty("voices")
                # 0 = male (David/Mark on Windows), 1 = female (Zira on Windows)
                idx = 1 if self.gender == "female" else 0
                if voices and idx < len(voices):
                    self._px3.setProperty("voice", voices[idx].id)

                # Map speed to pyttsx3 rate (words per minute)
                wpm = {"slow": 140, "normal": 175, "fast": 210}.get(self.speed, 175)
                self._px3.setProperty("rate", wpm)
                self._px3.setProperty("volume", 1.0)

            self._px3.say(text)
            self._px3.runAndWait()

        except ImportError:
            logger.error("pyttsx3 not installed. Install it: pip install pyttsx3")
            print(f"[Atlas - text only]: {text}")
        except Exception as e:
            logger.error("pyttsx3 error: %s", e)
            print(f"[Atlas - text only]: {text}")

    # ─────────────────────────────────────────────────────────────────────────
    # Configuration helpers
    # ─────────────────────────────────────────────────────────────────────────
    def set_voice(self, gender: str):
        """Switch gender. Valid: 'male', 'female', 'male_uk', 'female_uk'."""
        self.gender = gender
        self.voice  = EDGE_VOICES.get(gender, EDGE_VOICES["male"])
        self._px3   = None    # Force re-init of pyttsx3 with new voice
        logger.info("Voice changed to: %s (%s)", gender, self.voice)

    def set_speed(self, speed: str):
        """Change speed. Valid: 'slow', 'normal', 'fast'."""
        self.speed = speed
        self.rate  = SPEED_MAP.get(speed, "+0%")
        self._px3  = None
        logger.info("Speed changed to: %s", speed)

    # ─────────────────────────────────────────────────────────────────────────
    # Utilities
    # ─────────────────────────────────────────────────────────────────────────
    @staticmethod
    def _sanitize(text: str) -> str:
        """Remove markdown / symbols that sound bad when spoken."""
        import re
        text = re.sub(r"\*{1,2}(.+?)\*{1,2}", r"\1", text)   # **bold** / *italic*
        text = re.sub(r"`{1,3}(.+?)`{1,3}", r"\1", text)      # `code`
        text = re.sub(r"#+\s*", "", text)                       # ## headings
        text = re.sub(r"[-•]\s+", "", text)                    # bullet points
        text = re.sub(r"\n+", " ", text)                        # newlines
        text = text.strip()
        return text
