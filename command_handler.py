"""
command_handler.py — Intent Classification & Routing
======================================================
Classifies user utterances into intents and dispatches to:
  1. system_actions.py  — for OS-level commands
  2. ai_engine.py       — for questions / chat
  3. memory.py          — for remember/recall operations
  4. voice_output.py    — for preference changes

Intent hierarchy (checked in order):
  memory commands → system commands → web commands → AI query
"""

import re
import logging
import math
from typing import Optional

from system_actions import SystemActions
from ai_engine import AIEngine
from voice_output import VoiceOutput
from memory import Memory

logger = logging.getLogger("Atlas.CommandHandler")


# ── Intent patterns ───────────────────────────────────────────────────────────
#  Each value is a list of regex patterns. First match wins.
PATTERNS: dict[str, list[str]] = {
    # ── Memory ──────────────────────────────────────────────────────────────
    "memory_set_name":    [r"my name is\s+(\w+)", r"call me\s+(\w+)", r"i(?:'m| am)\s+(\w+)"],
    "memory_get_name":    [r"what(?:'s| is) my name", r"do you know my name", r"who am i"],
    "memory_forget":      [r"forget (?:everything|me|my name)", r"clear memory"],
    "memory_frequent":    [r"(?:what|which) apps? (?:do i use|i use) (?:most|frequently)"],

    # ── Voice & settings ────────────────────────────────────────────────────
    "set_voice_male":     [r"(?:switch|change|use)\s+(?:to\s+)?male voice", r"male voice"],
    "set_voice_female":   [r"(?:switch|change|use)\s+(?:to\s+)?female voice", r"female voice"],
    "set_speed_slow":     [r"speak slower", r"slow(?:er)? (?:down|voice|speed)", r"talk slower"],
    "set_speed_fast":     [r"speak faster", r"faster (?:voice|speed)", r"talk faster"],
    "set_speed_normal":   [r"normal speed", r"reset speed"],
    "toggle_wakeword":    [r"toggle wake ?word", r"disable wake ?word", r"enable wake ?word",
                           r"always.?on mode"],

    # ── Time & date ─────────────────────────────────────────────────────────
    "get_time":           [r"what(?:'s| is) the time", r"current time", r"tell me the time",
                           r"what time is it"],
    "get_date":           [r"what(?:'s| is) (?:today'?s? )?date", r"current date",
                           r"what day is (?:it|today)"],

    # ── Volume control ──────────────────────────────────────────────────────
    "volume_up":          [r"volume up", r"increase (?:the )?volume", r"(?:make it |turn it )?louder",
                           r"turn up (?:the )?volume"],
    "volume_down":        [r"volume down", r"decrease (?:the )?volume",
                           r"(?:make it |turn it )?quieter", r"turn down (?:the )?volume",
                           r"lower (?:the )?volume"],
    "mute":               [r"^mute$", r"mute (?:the )?(?:volume|sound|audio)",
                           r"silence", r"unmute"],

    # ── Screenshot ──────────────────────────────────────────────────────────
    "screenshot":         [r"take (?:a )?screenshot", r"(?:capture|grab) (?:the )?screen",
                           r"screenshot"],

    # ── System power ────────────────────────────────────────────────────────
    "shutdown":           [r"shut ?down (?:the )?(?:computer|laptop|pc|system)?",
                           r"power off", r"turn off (?:the )?(?:computer|laptop|pc)"],
    "restart":            [r"restart (?:the )?(?:computer|laptop|pc|system)?",
                           r"reboot"],
    "lock":               [r"lock (?:the )?(?:screen|computer|pc)", r"lock screen"],
    "sleep":              [r"sleep (?:mode)?", r"hibernate"],

    # ── App control ─────────────────────────────────────────────────────────
    "open_app":           [r"(?:open|launch|start|run)\s+(.+)"],
    "close_app":          [r"(?:close|kill|exit|quit)\s+(.+)"],

    # ── Web ─────────────────────────────────────────────────────────────────
    "open_website":       [r"(?:open|go to|visit|navigate to)\s+([\w\.-]+\.(?:com|org|net|io|co|uk|in)\S*)",
                           r"open\s+(youtube|google|gmail|github|reddit|netflix|twitter|instagram|facebook|amazon|spotify|linkedin|whatsapp)"],
    "search_web":         [r"(?:search|google|look up|find)\s+(?:for\s+)?(.+)",
                           r"search (?:the )?(?:web|internet) (?:for\s+)?(.+)"],

    # ── Calculator ──────────────────────────────────────────────────────────
    "calculate":          [r"(?:calculate|compute|what(?:'s| is))\s+([\d\s\+\-\*\/\^\(\)\.]+)",
                           r"(?:what(?:'s| is))\s+([\d]+\s*[\+\-\*\/\^]\s*[\d]+)"],

    # ── Conversation resets ─────────────────────────────────────────────────
    "reset_chat":         [r"reset (?:chat|conversation|memory|context)",
                           r"start (?:over|fresh|new conversation)"],

    # ── Status ──────────────────────────────────────────────────────────────
    "status":             [r"(?:system|ai|atlas) status", r"how are you doing",
                           r"what(?:'s| is) your status"],

    # ── Help ────────────────────────────────────────────────────────────────
    "help":               [r"^help$", r"what can you do", r"show (?:me )?(?:commands|help)",
                           r"list commands"],
}


class CommandHandler:
    """
    Classifies an utterance and dispatches it to the right module.
    Returns a spoken-ready response string (or a sentinel constant for
    actions that need confirmation in main.py).
    """

    def __init__(self, ai_engine: AIEngine, voice_output: VoiceOutput, memory: Memory):
        self.ai      = ai_engine
        self.vo      = voice_output
        self.mem     = memory
        self.sys     = SystemActions()

    # ─────────────────────────────────────────────────────────────────────────
    # Main entry point
    # ─────────────────────────────────────────────────────────────────────────
    async def handle(self, text: str) -> Optional[str]:
        text = text.strip()
        self.mem.add_to_history("user", text)
        t = text.lower()

        response = await self._dispatch(t, text)

        if response and not response.startswith("__"):
            self.mem.add_to_history("atlas", response)

        return response

    async def _dispatch(self, t: str, raw: str) -> Optional[str]:
        """Check each intent in priority order and return first match."""

        # ── Memory operations ────────────────────────────────────────────────
        m = self._match("memory_set_name", t)
        if m:
            name = m.group(1).strip().title()
            self.mem.set("name", name)
            return f"Got it! I'll remember your name is {name}."

        if self._matches("memory_get_name", t):
            name = self.mem.get("name")
            return f"Your name is {name}." if name else \
                   "I don't know your name yet. Tell me by saying 'my name is …'."

        if self._matches("memory_forget", t):
            self.mem.clear()
            return "Memory cleared. I've forgotten everything."

        if self._matches("memory_frequent", t):
            apps = self.mem.get_frequent_apps(5)
            if apps:
                return f"Your most used apps are: {', '.join(apps)}."
            return "I haven't tracked any app usage yet."

        # ── Voice / settings ─────────────────────────────────────────────────
        if self._matches("set_voice_male", t):
            self.vo.set_voice("male")
            self.mem.set("preferred_voice", "male")
            return "Switched to male voice."

        if self._matches("set_voice_female", t):
            self.vo.set_voice("female")
            self.mem.set("preferred_voice", "female")
            return "Switched to female voice."

        if self._matches("set_speed_slow", t):
            self.vo.set_speed("slow")
            return "Speaking more slowly now."

        if self._matches("set_speed_fast", t):
            self.vo.set_speed("fast")
            return "Speaking faster now."

        if self._matches("set_speed_normal", t):
            self.vo.set_speed("normal")
            return "Back to normal speed."

        if self._matches("toggle_wakeword", t):
            return "__TOGGLE_WAKEWORD__"

        # ── Time & date ──────────────────────────────────────────────────────
        if self._matches("get_time", t):
            return self.sys.get_time()

        if self._matches("get_date", t):
            return self.sys.get_date()

        # ── Volume ───────────────────────────────────────────────────────────
        if self._matches("volume_up", t):
            return self.sys.volume_up()

        if self._matches("volume_down", t):
            return self.sys.volume_down()

        if self._matches("mute", t):
            return self.sys.mute_volume()

        # ── Screenshot ───────────────────────────────────────────────────────
        if self._matches("screenshot", t):
            return self.sys.take_screenshot()

        # ── System power ─────────────────────────────────────────────────────
        if self._matches("shutdown", t):
            return "__CONFIRM_SHUTDOWN__"

        if self._matches("restart", t):
            return "__CONFIRM_RESTART__"

        if self._matches("lock", t):
            return self.sys.lock_screen()

        if self._matches("sleep", t):
            return self.sys.sleep_mode()

        # ── Close app ────────────────────────────────────────────────────────
        m = self._match("close_app", t)
        if m:
            return self.sys.close_app(m.group(1).strip())

        # ── Open website (check before open_app to catch "open youtube") ─────
        m = self._match("open_website", t)
        if m:
            site = m.group(1).strip()
            self.mem.track_app_usage(site)
            return self.sys.open_website(site)

        # ── Open app ─────────────────────────────────────────────────────────
        m = self._match("open_app", t)
        if m:
            app = m.group(1).strip()
            # Some apps are actually websites
            if self._is_website_name(app):
                self.mem.track_app_usage(app)
                return self.sys.open_website(app)
            self.mem.track_app_usage(app)
            return self.sys.open_app(app)

        # ── Web search ───────────────────────────────────────────────────────
        m = self._match("search_web", t)
        if m:
            query = m.group(1).strip()
            return self.sys.search_google(query)

        # ── Calculator ───────────────────────────────────────────────────────
        m = self._match("calculate", t)
        if m:
            expr = m.group(1).strip()
            return self._calculate(expr)

        # ── Status ───────────────────────────────────────────────────────────
        if self._matches("status", t):
            st = self.ai.get_status()
            name = self.mem.get("name", "User")
            return (f"AI mode is {st['mode']}. "
                    f"Gemini is {st['gemini']}. "
                    f"I know your name is {name}.")

        # ── Help ─────────────────────────────────────────────────────────────
        if self._matches("help", t):
            return self._help_text()

        # ── Reset conversation ───────────────────────────────────────────────
        if self._matches("reset_chat", t):
            self.ai.reset_conversation()
            return "Conversation reset. Starting fresh!"

        # ── Fallback: send to AI ─────────────────────────────────────────────
        return await self.ai.query(raw)

    # ─────────────────────────────────────────────────────────────────────────
    # Pattern helpers
    # ─────────────────────────────────────────────────────────────────────────
    def _match(self, intent: str, text: str):
        """Return first regex match object for the intent, or None."""
        for pat in PATTERNS.get(intent, []):
            m = re.search(pat, text)
            if m:
                return m
        return None

    def _matches(self, intent: str, text: str) -> bool:
        return self._match(intent, text) is not None

    # ─────────────────────────────────────────────────────────────────────────
    # Utilities
    # ─────────────────────────────────────────────────────────────────────────
    WEBSITE_NAMES = {
        "youtube", "google", "gmail", "github", "reddit", "netflix",
        "twitter", "instagram", "facebook", "amazon", "spotify",
        "linkedin", "whatsapp", "twitch", "discord", "chatgpt",
    }

    def _is_website_name(self, name: str) -> bool:
        return name.lower().strip() in self.WEBSITE_NAMES or "." in name

    def _calculate(self, expr: str) -> str:
        try:
            # Safe eval — only allow math operators and digits
            safe_chars = set("0123456789 +-*/().^")
            expr_clean = expr.replace("^", "**")
            if all(c in safe_chars for c in expr.replace("**", "^^")):
                result = eval(expr_clean, {"__builtins__": {}}, {"sqrt": math.sqrt, "pi": math.pi})
                return f"The answer is {result}."
            return "I can only calculate numeric expressions."
        except ZeroDivisionError:
            return "You can't divide by zero!"
        except Exception:
            return f"I couldn't calculate that expression."

    def _help_text(self) -> str:
        return (
            "Here's what I can do: "
            "Open apps like Chrome, VS Code, or Notepad. "
            "Open websites like YouTube or Gmail. "
            "Search Google for anything. "
            "Control volume, take screenshots, check time and date. "
            "Remember your name and preferences. "
            "Answer questions using AI when online. "
            "Just speak naturally and I'll figure it out!"
        )
