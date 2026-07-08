"""
ai_engine.py — AI Intelligence Module
=======================================
Primary:  Google Gemini 2.0 Flash  (google-generativeai)
Fallback: OpenAI GPT-3.5 Turbo     (openai)
Offline:  Rule-based canned replies

Design decisions:
  - Conversation history maintained in memory for context
  - Responses capped at ~3 sentences (they're spoken aloud)
  - API keys loaded from environment only (never hardcoded)
  - Graceful degradation: Gemini → OpenAI → offline
"""

import asyncio
import logging
import os
from typing import Optional

from dotenv import load_dotenv

# Load .env / config.env
load_dotenv("config.env")
load_dotenv(".env")        # also try standard .env

logger = logging.getLogger("Atlas.AIEngine")

# ── System instruction sent to both Gemini and OpenAI ─────────────────────────
SYSTEM_PROMPT = """You are Atlas, a helpful AI desktop assistant for Windows.
Your responses will be converted to speech, so follow these rules strictly:
1. Keep answers SHORT — 1 to 3 sentences maximum.
2. Never use markdown, bullet points, asterisks, or special characters.
3. Never use numbered lists when speaking — describe things conversationally.
4. Be friendly, direct, and natural.
5. If you don't know something, say so honestly in one sentence.
6. For technical questions, give a plain-language summary, not a tutorial.
"""


class AIEngine:
    """
    Routes text queries to the best available AI backend.

    Usage:
        engine = AIEngine()
        response = await engine.query("What is machine learning?")
    """

    def __init__(self):
        self.gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.openai_key = os.getenv("OPENAI_API_KEY", "").strip()

        # Conversation history: list of {"role": "user"|"model", "parts": [...]}
        self._history: list[dict] = []
        self._max_history = 20       # keep last 20 turns

        # Engine state
        self._mode        = "offline"
        self._gemini_chat = None
        self._openai_client = None

        self._init_gemini()
        self._init_openai()

    # ─────────────────────────────────────────────────────────────────────────
    # Initialisation
    # ─────────────────────────────────────────────────────────────────────────
    def _init_gemini(self):
        if not self.gemini_key:
            logger.warning("GEMINI_API_KEY not set — Gemini disabled.")
            return
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.gemini_key)
            model = genai.GenerativeModel(
                model_name="gemini-2.0-flash",
                system_instruction=SYSTEM_PROMPT,
            )
            self._gemini_chat  = model.start_chat(history=[])
            self._gemini_genai = genai
            self._mode         = "online"
            logger.info("Gemini 2.0 Flash initialised (OK)")
        except ImportError:
            logger.warning("google-generativeai not installed. Run: pip install google-generativeai")
        except Exception as e:
            logger.error("Gemini init error: %s", e)

    def _init_openai(self):
        if not self.openai_key:
            return
        try:
            from openai import AsyncOpenAI
            self._openai_client = AsyncOpenAI(api_key=self.openai_key)
            if self._mode == "offline":
                self._mode = "online"
            logger.info("OpenAI client initialised (fallback) (OK)")
        except ImportError:
            logger.info("openai package not installed — OpenAI fallback disabled.")
        except Exception as e:
            logger.error("OpenAI init error: %s", e)

    # ─────────────────────────────────────────────────────────────────────────
    # Public query interface
    # ─────────────────────────────────────────────────────────────────────────
    async def query(self, text: str) -> str:
        """
        Send a query and return a spoken-ready response string.
        Tries Gemini → OpenAI → offline fallback.
        """
        response: Optional[str] = None

        # 1. Try Gemini
        if self._gemini_chat is not None:
            response = await self._query_gemini(text)

        # 2. Try OpenAI as fallback
        if response is None and self._openai_client is not None:
            response = await self._query_openai(text)

        # 3. Offline canned response
        if response is None:
            response = self._offline_response(text)
            self._mode = "offline"
        else:
            self._mode = "online"

        # Store in local history
        self._append_history("user",  text)
        self._append_history("model", response)

        return response

    # ─────────────────────────────────────────────────────────────────────────
    # Gemini backend
    # ─────────────────────────────────────────────────────────────────────────
    async def _query_gemini(self, text: str) -> Optional[str]:
        loop = asyncio.get_event_loop()
        try:
            # send_message is synchronous — run in thread pool
            response = await loop.run_in_executor(
                None,
                lambda: self._gemini_chat.send_message(text),
            )
            result = response.text.strip()
            logger.debug("Gemini response: %s", result[:80])
            return result if result else None
        except Exception as e:
            logger.warning("Gemini query failed: %s", e)
            # Reinitialise chat to clear broken state
            try:
                self._init_gemini()
            except Exception:
                pass
            return None

    # ─────────────────────────────────────────────────────────────────────────
    # OpenAI backend
    # ─────────────────────────────────────────────────────────────────────────
    async def _query_openai(self, text: str) -> Optional[str]:
        try:
            messages = [{"role": "system", "content": SYSTEM_PROMPT}]

            # Include recent conversation history
            for turn in self._history[-10:]:
                oai_role = "assistant" if turn["role"] == "model" else "user"
                messages.append({"role": oai_role, "content": turn["content"]})

            messages.append({"role": "user", "content": text})

            resp = await self._openai_client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=messages,
                max_tokens=150,
                temperature=0.7,
            )
            result = resp.choices[0].message.content.strip()
            logger.debug("OpenAI response: %s", result[:80])
            return result if result else None
        except Exception as e:
            logger.warning("OpenAI query failed: %s", e)
            return None

    # ─────────────────────────────────────────────────────────────────────────
    # Offline fallback
    # ─────────────────────────────────────────────────────────────────────────
    def _offline_response(self, text: str) -> str:
        t = text.lower()
        table = [
            (["hello", "hi ", "hey "],
             "Hello! I'm running in offline mode right now. I can still handle system commands."),
            (["how are you", "how do you feel"],
             "I'm doing well, thanks! I'm offline right now, but ready to help with commands."),
            (["what can you do", "help", "commands"],
             "I can open apps, search the web, control volume, take screenshots, check the time and date. Try saying 'open chrome' or 'take screenshot'."),
            (["thank you", "thanks"],
             "You're welcome!"),
            (["who are you", "what are you"],
             "I'm Atlas, your AI desktop assistant. I'm currently in offline mode."),
            (["joke"],
             "Why do programmers prefer dark mode? Because light attracts bugs!"),
            (["time"],
             self._get_time()),
            (["date"],
             self._get_date()),
        ]
        for keywords, reply in table:
            if any(k in t for k in keywords):
                return reply

        return ("I'm currently in offline mode. I can still open apps, control volume, "
                "take screenshots, and perform other system commands. Try asking me to "
                "open something or check the time.")

    # ─────────────────────────────────────────────────────────────────────────
    # History management
    # ─────────────────────────────────────────────────────────────────────────
    def _append_history(self, role: str, content: str):
        self._history.append({"role": role, "content": content})
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]

    def reset_conversation(self):
        """Clear conversation history and start a fresh Gemini chat session."""
        self._history.clear()
        self._init_gemini()
        logger.info("Conversation reset.")

    # ─────────────────────────────────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────────────────────────────────
    @staticmethod
    def _get_time() -> str:
        from datetime import datetime
        return f"The time is {datetime.now().strftime('%I:%M %p')}."

    @staticmethod
    def _get_date() -> str:
        from datetime import datetime
        return f"Today is {datetime.now().strftime('%A, %B %d, %Y')}."

    def get_status(self) -> dict:
        return {
            "mode":    self._mode,
            "gemini":  "available" if self._gemini_chat  else "unavailable",
            "openai":  "available" if self._openai_client else "unavailable",
            "history": len(self._history),
        }
